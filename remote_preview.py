"""Short-lived, one-directional device previews. No service, database or OS actions.

One Link per approved direction. A fresh session ID is assigned by the receiver
during pairing. The transport checks the pinned TLS peer before exchanging data.
"""
from dataclasses import dataclass
from hashlib import sha256
from threading import RLock
import hmac
import re
import secrets
import time
import unicodedata

from relay_fields import MEETING_ACCESS, extract
from remote_route import Unavailable

MODES = {"place_preview": "仅地点", "calendar_preview": "日程摘要", "text_preview": "全文"}
LIFETIME = 120
# Leave a small margin for an ahead-of-receiver clock. The receiver still
# rejects deadlines beyond 120 seconds, and never extends an existing one.
SEND_LIFETIME = LIFETIME - 5
MAX_REQUESTS = 128
PEER_STATES = frozenset(("pending", "accepted", "declined", "expired", "unknown"))
PRIVATE = re.compile(
    r"验证码|密[码钥]|口令|身份证|账号|银行卡|付款|支付|取件|门禁|提取码|"
    r"password|passcode|secret|authorization|bearer|token|apikey|otp|https?://|@|\d{6}",
    re.I,
)


LIMIT=2400
def clean(text):
    return isinstance(text,str) and 1<=len(text)<=LIMIT and all(c.isprintable() or c in "\n\t" for c in text)


def require(condition):
    if not condition:
        raise Unavailable("接力未获确认、内容不合规或请求已失效。")


def project(action, text):
    require(isinstance(action, str) and action in MODES and clean(text))
    result = extract(text, MODES[action])
    require(clean(result) and result.strip() and len(result) <= 512)
    # Only the canonical calendar format has a validated timestamp on line two.
    # Folding its separators would incorrectly classify every date as a PIN.
    checked = result
    if action == "calendar_preview":
        title, _, place = result.split("\n")
        checked = title + "\n" + place
    folded = re.sub(r"[\s_·()\-]+", "", unicodedata.normalize("NFKC", checked))
    require(not PRIVATE.search(folded) and not MEETING_ACCESS.search(folded))
    return result


_DATED_LINE = re.compile(r"(?m)^[ \t]*时间[ \t]*:[ \t]*[0-9]{4}[-年/]")
_CHINESE_TIME = re.compile(
    r"(?m)^([ \t]*时间[ \t]*:[ \t]*)([0-9]{4})年([0-9]{1,2})月([0-9]{1,2})日 +([0-9]{2}:[0-9]{2})[ \t]*$"
)


def phone_calendar_text(text):
    """Return a reviewable three-field draft, or None for ordinary messages.

    Keep the private link's text filter unchanged. Only the validated time
    field may be rendered with Chinese calendar units for that protocol.
    """
    require(clean(text))
    normalized = unicodedata.normalize("NFKC", text)
    if not _DATED_LINE.search(normalized):
        return None
    iso = _CHINESE_TIME.sub(lambda m: f"{m[1]}{m[2]}-{m[3]:0>2}-{m[4]:0>2} {m[5]}", normalized)
    title, timestamp, place = project("calendar_preview", iso).split("\n")
    date, clock = timestamp.removeprefix("时间：").split(" ")
    year, month, day = date.split("-")
    candidate = f"{title}\n时间：{year}年{month}月{day}日 {clock}\n{place}"
    return project("text_preview", candidate)


def valid_id(value):
    return isinstance(value, str) and re.fullmatch("[a-f0-9]{32}", value) is not None


def task_code(key):
    """Visual cross-check only. All protocol decisions still use the full request ID."""
    return f"{key[:4].upper()}-{key[-4:].upper()}" if valid_id(key) else ""


def task_label(key):
    code=task_code(key)
    return f"接力 {code} · " if code else ""


@dataclass(frozen=True, repr=False)
class Review:
    source: str
    target: str
    session: str
    request: str
    action: str
    body: str
    until: int
    deadline: float


class Link:
    def __init__(self, grant, network, pin, *, wall=time.time):
        require(isinstance(pin, str) and re.fullmatch("[a-f0-9]{64}", pin))
        self.grant, self.network, self.pin = grant, network, pin
        self.wall = wall
        self.lock = RLock()

    def check(self, ip, pin, action):
        require(isinstance(pin, str) and pin.isascii() and hmac.compare_digest(self.pin, pin))
        self.grant.authorize(self.network, ip, action)


class Sender(Link):
    """Transport calls take() exactly once, after the authenticated handshake."""
    def __init__(self, grant, network, pin, session, **kwargs):
        super().__init__(grant, network, pin, **kwargs)
        require(valid_id(session))
        self.session = session
        self.ready = None
        self.sent = {}

    def prepare(self, action, text):
        with self.lock:
            self.ready = None
            body = project(action, text)
            require(action in self.grant.allowed and not self.grant.revoked)
            self.ready = Review(self.grant.local.identity, self.grant.peer.identity,
                                self.session, secrets.token_hex(16), action, body,
                                int(self.wall()) + SEND_LIFETIME, self.grant.clock() + SEND_LIFETIME)
            return self.ready

    def cancel(self):
        with self.lock:
            self.ready = None

    def cancel_if_current(self, review):
        """A returning dialog must never cancel a newer review, even with identical text."""
        with self.lock:
            if self.ready is review:
                self.ready = None

    def _head(self, op, action, key):
        return dict(v=1, src=self.grant.local.identity, dst=self.grant.peer.identity,
                    session=self.session, op=op, action=action, id=key)

    def take(self, ip, pin, review, *, confirmed, current_text):
        with self.lock:
            require(review is self.ready and review is not None)
            self.ready = None
            require(confirmed is True and project(review.action, current_text) == review.body)
            self.check(ip, pin, review.action)
            require(review.session == self.session and review.source == self.grant.local.identity
                    and review.target == self.grant.peer.identity)
            require(self.grant.clock() < review.deadline and self.wall() < review.until
                    and len(self.sent) < MAX_REQUESTS and review.request not in self.sent)
            self.sent[review.request] = review.action
            return dict(self._head("preview", review.action, review.request),
                        body=review.body, until=review.until)

    def query(self, ip, pin, key=None):
        with self.lock:
            if key is None:
                self.check(ip, pin, "status")
                return self._head("status", "status", secrets.token_hex(16))
            require(valid_id(key) and key in self.sent)
            self.check(ip, pin, self.sent[key])
            return self._head("receipt", self.sent[key], key)

    def observe(self, ip, pin, expected_key, reply):
        """Validate a preview receipt from the authenticated connection."""
        with self.lock:
            require(valid_id(expected_key) and expected_key in self.sent)
            require(type(reply) is dict and reply.keys() == {"id", "state"}
                    and reply["id"] == expected_key and type(reply["state"]) is str
                    and reply["state"] in PEER_STATES)
            self.check(ip, pin, self.sent[expected_key])
            return reply["state"]


@dataclass(repr=False)
class Record:
    action: str
    digest: bytes
    until: int
    deadline: float
    body: str
    state: str = "pending"


class Inbox(Link):
    """Only the local device may accept or reject the displayed text."""
    def __init__(self, grant, network, pin, **kwargs):
        super().__init__(grant, network, pin, **kwargs)
        self.session = secrets.token_hex(16)
        self._records = {}

    def revoke(self):
        with self.lock:
            self.grant.revoke()
            self._records.clear()

    def discard_pending(self):
        """Keep the request tombstone so resubmission cannot recreate a preview."""
        with self.lock:
            for item in self._records.values():
                if item.state == "pending":
                    item.state, item.body = "expired", ""

    def _expire(self):
        for item in self._records.values():
            if item.state == "pending" and (
                self.wall() >= item.until or self.grant.clock() >= item.deadline
            ):
                item.body, item.state = "", "expired"

    def _check(self, ip, pin, action):
        try:
            self.check(ip, pin, action)
        finally:
            if self.grant.revoked:
                self._records.clear()
        self._expire()

    def receive(self, ip, pin, message):
        with self.lock:
            head = {"v", "src", "dst", "session", "op", "action", "id"}
            require(type(message) is dict and head <= message.keys())
            op, key, action = (message[k] for k in ("op", "id", "action"))
            require(type(message["v"]) is int and message["v"] == 1 and valid_id(key)
                    and message["src"] == self.grant.peer.identity
                    and message["dst"] == self.grant.local.identity
                    and message["session"] == self.session and isinstance(action, str)
                    and op in ("status", "preview", "receipt"))
            require(message.keys() == (head | {"body", "until"} if op == "preview" else head))
            require(action == "status" if op == "status" else action in MODES)
            self._check(ip, pin, action)
            if op == "status":
                return {"id": key, "state": "online"}
            item = self._records.get(key)
            if op == "preview":
                body, until = message["body"], message["until"]
                require(type(until) is int and clean(body))
                digest = sha256(body.encode("utf8")).digest()
                if item is not None:
                    require((item.action, item.digest, item.until) == (action, digest, until))
                else:
                    require(len(self._records) < MAX_REQUESTS)
                    require(not any(r.state == "pending" for r in self._records.values()))
                    source = "地点：" + body if action == "place_preview" else body
                    require(project(action, source) == body)
                    remaining = until - self.wall()
                    require(0 < remaining <= LIFETIME and not self.grant.revoked
                            and self.grant.clock() < self.grant.until)
                    item = Record(action, digest, until, self.grant.clock() + remaining, body)
                    self._records[key] = item
            require(item is None or item.action == action)
            return {"id": key, "state": item.state if item else "unknown"}

    def inspect(self, key):
        with self.lock:
            require(valid_id(key) and key in self._records)
            item = self._records[key]
            self._check(self.grant.peer.address, self.pin, item.action)
            require(item.state == "pending")
            return item.body

    def may_prefill(self, key, body):
        """Validate an already accepted text without retrieving it or changing its receipt."""
        return self._live_text(key,body,"accepted")

    def matches_pending(self, key, body):
        """A local view check. Never fetch, acknowledge or authorize import of the preview."""
        return self._live_text(key,body,"pending")

    def _live_text(self,key,body,state):
        if not valid_id(key) or not isinstance(body,str):return False
        with self.lock:
            item=self._records.get(key)
            if not item or item.state!=state or item.action!="text_preview":return False
            if state=="pending" and item.body!=body:return False
            now=self.grant.clock()
            # A wall-clock adjustment can shorten the local import window, never extend it.
            item.deadline=min(item.deadline,now+max(0,item.until-self.wall()))
            return (not self.grant.revoked and now<min(item.deadline,self.grant.until)
                    and hmac.compare_digest(item.digest,sha256(body.encode("utf8")).digest()))

    def decide(self, key, displayed, *, accept):
        with self.lock:
            require(type(accept) is bool and self.inspect(key) == displayed)
            item = self._records[key]
            item.body, item.state = "", "accepted" if accept else "declined"
            return displayed if accept else None
