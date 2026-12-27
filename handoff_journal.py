"""Crash-safe preview metadata for the offline relay candidate.

No worker, credentials, replay queue or stored message content. A transport must
authenticate the peer before calling observe(). Local history grants no rights.
"""
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3

from remote_preview import MODES, PEER_STATES, Sender, require, valid_id
from remote_route import Unavailable


APP_ID=0x4D494B4F
SCHEMA=2
STATES={
    "unknown":"交付结果未知。请先核对原回执，勿重发。",
    "pending":"对端收到预览，尚未确认接收。请先核对，勿重发。",
    "accepted":"对端已接收预览。应用执行结果未确认。",
    "declined":"对端拒绝了预览。",
    "expired":"预览已失效。",
    "not_sent":"发送前校验未通过，未交给传输层。",
    "conflict":"最终回执互相矛盾，请在接收端核对，勿重发。",
}
FINAL=frozenset(("accepted","declined","expired","not_sent"))
UNRESOLVED=frozenset(STATES)-FINAL
_DDL_V1="""CREATE TABLE preview_receipt(
    ref TEXT PRIMARY KEY NOT NULL CHECK(length(ref)=64),
    binding TEXT NOT NULL CHECK(length(binding)=64),
    kind TEXT NOT NULL CHECK(kind IN ('calendar_preview','place_preview','text_preview')),
    state TEXT NOT NULL CHECK(state IN ('unknown','pending','accepted','declined','expired')),
    created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)"""
_DDL=_DDL_V1.replace("'declined','expired'","'declined','expired','not_sent'")
_SCHEMAS={1:_DDL_V1,SCHEMA:_DDL}
_HAS_CONFLICTS=0x100  # Older clients must refuse a ledger with contradictory evidence.
_CONFLICT_DDL="""CREATE TABLE receipt_conflict(
    ref TEXT PRIMARY KEY NOT NULL REFERENCES preview_receipt(ref),
    counter TEXT NOT NULL CHECK(counter IN ('accepted','declined','expired')),
    observed TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)"""


def _source(db):
    """Only constant SQL. Keep the original verdict intact, including its timestamp."""
    if not db.execute("PRAGMA user_version").fetchone()[0] & _HAS_CONFLICTS:
        return "preview_receipt"
    return """(SELECT p.rowid AS rowid,p.ref,p.kind,p.created,
        CASE WHEN c.ref IS NULL THEN p.state ELSE 'conflict' END AS state,
        coalesce(c.observed,p.updated) AS updated
        FROM preview_receipt p LEFT JOIN receipt_conflict c ON p.ref=c.ref)"""


def _digest(*values):
    return sha256(json.dumps(values,separators=(",",":")).encode("utf8")).hexdigest()


def _identity(sender,key,action):
    require(valid_id(key) and action in MODES)
    grant=sender.grant
    return (_digest("request",key),_digest("scope-v1",key,sender.session,
            grant.local.identity,grant.peer.identity,sender.pin,action))


def _display_row(row):
    ref,kind,state,created,updated=row
    if (not isinstance(ref,str) or not re.fullmatch(r"[0-9a-f]{64}",ref)
            or kind not in MODES or state not in STATES):
        raise sqlite3.DatabaseError("回执字段异常，暂停显示。")
    try:
        for stamp in (created,updated):
            if datetime.strptime(stamp,"%Y-%m-%d %H:%M:%S").isoformat(" ")!=stamp:
                raise ValueError
    except (TypeError,ValueError) as error:
        raise sqlite3.DatabaseError("回执时间异常，暂停显示。") from error
    return dict(reference=ref[:12],kind=kind,state=state,created=created,updated=updated)


class ReceiptJournal:
    """Use a separate file, with explicit first-time creation and short transactions."""

    def __init__(self,path,*,create=False,read_only=False):
        if read_only and create:
            raise ValueError("只读检查不能新建回执库。")
        self.read_only=read_only
        self.path=Path(path).resolve()
        if create:
            # Exclusive create prevents resetting a valid or damaged journal.
            with self.path.open("xb"):
                pass
            with closing(sqlite3.connect(self.path.as_uri()+"?mode=rw",uri=True)) as db:
                db.execute("PRAGMA synchronous=EXTRA")
                with db:
                    db.execute("BEGIN IMMEDIATE")
                    db.execute(_DDL)
                    db.execute(f"PRAGMA application_id={APP_ID}")
                    db.execute(f"PRAGMA user_version={SCHEMA}")
        with self._open() as db:
            if db.execute("PRAGMA quick_check").fetchall()!=[("ok",)]:
                raise sqlite3.DatabaseError("回执记录不完整，请先核对，勿重发。")

    @contextmanager
    def _open(self,*,write=False):
        if self.read_only and write:
            raise sqlite3.OperationalError("只读检查不能更新回执。")
        mode="ro" if self.read_only else "rw"
        # mode=rw allows SQLite to roll back a hot journal, never to create a
        # replacement database just because an older file has disappeared.
        with closing(sqlite3.connect(self.path.as_uri()+"?mode="+mode,uri=True,timeout=3)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA synchronous=EXTRA")
            with db:
                if not write:
                    db.execute("PRAGMA query_only=ON")
                db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                version=db.execute("PRAGMA user_version").fetchone()[0]
                base=version & ~_HAS_CONFLICTS
                expected=(_CONFLICT_DDL,) if version & _HAS_CONFLICTS else None
                if (db.execute("PRAGMA application_id").fetchone()!=(APP_ID,) or
                        base not in _SCHEMAS or
                        db.execute("PRAGMA journal_mode").fetchone()!=("delete",) or
                        db.execute("PRAGMA synchronous").fetchone()!=(3,) or
                        db.execute("SELECT sql FROM sqlite_master WHERE name='receipt_conflict' COLLATE NOCASE").fetchone()!=expected or
                        db.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='preview_receipt'").fetchone()!=(_SCHEMAS[base],)):
                    raise sqlite3.DatabaseError("回执库版本或结构异常，暂停交付。")
                # The flag, table and first contradiction are committed atomically.
                # A detached row would otherwise vanish in the display's LEFT JOIN.
                if version & _HAS_CONFLICTS and db.execute("""
                        SELECT NOT EXISTS (SELECT 1 FROM receipt_conflict) OR EXISTS (
                            SELECT 1 FROM receipt_conflict c
                            LEFT JOIN preview_receipt p ON p.ref=c.ref
                            WHERE p.ref IS NULL OR p.state NOT IN ('accepted','declined','expired')
                               OR c.counter NOT IN ('accepted','declined','expired')
                               OR p.state=c.counter
                        )""").fetchone()!=(0,):
                    raise sqlite3.DatabaseError("冲突记录与原回执不一致，请核对接收端，勿重发。")
                yield db

    def reserve(self,sender,key,action):
        ref,binding=_identity(sender,key,action)
        with self._open(write=True) as db:
            inserted=db.execute("""INSERT INTO preview_receipt(ref,binding,kind,state)
                VALUES(?,?,?,'unknown') ON CONFLICT(ref) DO NOTHING""",(ref,binding,action))
            require(inserted.rowcount==1)

    def _mark_not_sent(self,sender,key,action):
        """Only the sender that just reserved this request can prove no handoff."""
        ref,binding=_identity(sender,key,action)
        with self._open(write=True) as db:
            if (db.execute("PRAGMA user_version").fetchone()[0] & ~_HAS_CONFLICTS)==1:
                # Never migrate an existing ledger in place. Keep legacy 'unknown'.
                return
            changed=db.execute("""UPDATE preview_receipt SET state='not_sent',updated=CURRENT_TIMESTAMP
                WHERE ref=? AND binding=? AND kind=? AND state='unknown'""",(ref,binding,action))
            require(changed.rowcount==1)

    @contextmanager
    def _receipt_write(self,sender,key,action,identity):
        # Only local checks under the SQLite lock. The channel was authenticated
        # before entry. Never extend the grant to account for a busy database.
        grant=sender.grant
        def check_scope():
            if grant.revoked or grant.clock()>=grant.until:
                grant.revoke()
                raise Unavailable("原会话已结束，请在接收端核对，勿重发。")
            require(sender.grant is grant and action in grant.allowed
                    and sender.sent.get(key)==action and _identity(sender,key,action)==identity)

        with self._open(write=True) as db:
            check_scope()
            yield db
            check_scope()  # Roll back even the conflict table if authority changed.

    def _observe(self,sender,key,action,state,*,unwritten=()):
        require(state in PEER_STATES and all(s in PEER_STATES for s in unwritten))
        ref,binding=_identity(sender,key,action)
        with self._receipt_write(sender,key,action,(ref,binding)) as db:
            # Apply only local evidence together. Never retransmit the request.
            for observation in (*unwritten,state):
                result=self._record(db,ref,binding,action,observation)
                if result=="conflict":
                    break
            return result

    @staticmethod
    def _record(db,ref,binding,action,state):
        old=db.execute("SELECT state FROM preview_receipt WHERE ref=? AND binding=? AND kind=?",
                       (ref,binding,action)).fetchone()
        require(old and old[0] in PEER_STATES)
        version=db.execute("PRAGMA user_version").fetchone()[0]
        if version & _HAS_CONFLICTS and db.execute(
                "SELECT 1 FROM receipt_conflict WHERE ref=?",(ref,)).fetchone():
            return "conflict"
        if old[0]==state:
            return state
        # Late non-final packets cannot undo a decision. Contradictions
        # between final receipts require manual investigation.
        if old[0] in FINAL:
            if state not in FINAL:
                return old[0]
            if not version & _HAS_CONFLICTS:
                db.execute(_CONFLICT_DDL)
                db.execute(f"PRAGMA user_version={version | _HAS_CONFLICTS}")
            db.execute("INSERT INTO receipt_conflict(ref,counter) VALUES(?,?)",(ref,state))
            # Commit the warning before the caller rejects the contradictory reply.
            return "conflict"
        if state=="unknown":
            return old[0]
        changed=db.execute("""UPDATE preview_receipt SET state=?,updated=CURRENT_TIMESTAMP
                            WHERE ref=? AND state=?""",(state,ref,old[0]))
        require(changed.rowcount==1)
        return state

    def history(self,limit=20):
        require(type(limit) is int and 1<=limit<=100)
        with self._open() as db:
            rows=db.execute(f"""SELECT ref,kind,state,created,updated FROM {_source(db)}
                ORDER BY rowid DESC LIMIT ?""",(limit,)).fetchall()
        return [_display_row(row) for row in rows]

    def lookup_local(self,reference):
        """Return zero, one or two display rows. Two means ambiguous, never choose one."""
        if not isinstance(reference,str) or not re.fullmatch("[0-9a-fA-F]{12}",reference):
            raise ValueError("需要 12 位本机短编号。")
        with self._open() as db:
            rows=db.execute(f"""SELECT ref,kind,state,created,updated FROM {_source(db)}
                WHERE ref GLOB ? LIMIT 2""",(reference.lower()+"*",)).fetchall()
        return [_display_row(row) for row in rows]

    @staticmethod
    def _unresolved(db,limit,after):
        counts=dict.fromkeys(STATES,0)
        source=_source(db)
        for state,count in db.execute(f"SELECT state,count(*) FROM {source} GROUP BY state"):
            if state not in STATES:
                raise sqlite3.DatabaseError("未知的回执状态。")
            counts[state]=count
        # The ledger is append-only. Use insertion order rather than wall time or
        # OFFSET so a decision arriving between pages does not hide another row.
        records=db.execute(f"""SELECT rowid,ref,kind,state,created,updated FROM {source}
            WHERE rowid>? AND state IN ('unknown','pending','conflict') ORDER BY rowid LIMIT ?""",
            (after,limit+1)).fetchall()
        return {"counts":counts,"items":[_display_row(r[1:]) for r in records[:limit]],
                "next":records[limit-1][0] if len(records)>limit else None}

    def recovery_page(self,*,limit=20,after=0):
        """Local display cursor only. No packet IDs, credentials or transport access."""
        require(type(limit) is int and 1<=limit<=100 and type(after) is int and 0<=after<2**63)
        with self._open() as db:
            return self._unresolved(db,limit,after)

    def summary(self):
        with self._open() as db:
            page=self._unresolved(db,20,0)
            counts=page["counts"]
            rows=page["items"]
            if len(rows)<20:
                rows.extend(_display_row(row) for row in db.execute(f"""
                    SELECT ref,kind,state,created,updated FROM {_source(db)}
                    WHERE state IN ('accepted','declined','expired','not_sent')
                    ORDER BY rowid DESC LIMIT ?""",(20-len(rows),)))
        if not rows:
            return "本机暂无预览记录。"
        pending=sum(counts[k] for k in UNRESOLVED)
        lines=[f"本机预览 {sum(counts.values())} 条，待核对 {pending} 条（结果未知 {counts['unknown']} 条，等待确认 {counts['pending']} 条，回执冲突 {counts['conflict']} 条）。",
               "待核对项优先（UTC）。短编号仅用于本机辨认，不能恢复授权或重发。"]
        if counts["unknown"] or counts["pending"]:
            lines.append("原会话有效时可查原回执。会话已结束时，请在接收端核对。")
        for row in rows:
            lines.append(f"{row['created']} · {MODES[row['kind']]} · {row['reference']} · {STATES[row['state']]}")
        if page["next"] is not None:
            lines.append(f"还有 {pending-len(rows)} 条待核对，可分页查看。")
        return "\n".join(lines)


@dataclass
class _Wait:
    """UI-only state. No body, network callback, retry or durable authority."""
    deadline: float
    until: int
    state: str="unknown"
    reason: str="waiting"
    unwritten: tuple[str,...]=()


_WAIT_NOTES={
    "waiting":"等待原回执，勿重复发送。",
    "stopped":"已在本机停止等待。没有撤回对端预览，可查询原回执。",
    "timeout":"本机等待超时，未确认对端结果。请查原回执，勿重发。",
    "closed":"原会话已结束，请在接收端核对，勿重发。",
}


class TrackedSender(Sender):
    """Only use on the sending side of an authenticated preview session."""

    def __init__(self,*args,journal,**kwargs):
        super().__init__(*args,**kwargs)
        self.journal=journal
        self._waits={}

    def take(self,ip,pin,review,*,confirmed,current_text):
        with self.lock:
            packet=super().take(ip,pin,review,confirmed=confirmed,current_text=current_text)
            reserved=False
            try:
                # Do not expose the packet until the unknown state is durable.
                self.journal.reserve(self,review.request,review.action)
                reserved=True
                self.check(ip,pin,review.action)
                require(self.grant.clock()<review.deadline and self.wall()<review.until)
            except BaseException as error:
                self.sent.pop(review.request,None)
                # Duplicate/failed reservations must not rewrite an earlier attempt.
                # If interrupted or unable to commit, recovery stays conservative.
                if reserved and isinstance(error,Unavailable):
                    self.journal._mark_not_sent(self,review.request,review.action)
                raise
            self._waits[review.request]=_Wait(review.deadline,review.until)
            return packet

    def wait_status(self,key):
        """Render local state without making a network request or changing a receipt."""
        with self.lock:
            require(valid_id(key) and key in self._waits)
            wait=self._waits[key]
            reference=_digest("request",key)[:12]
            if wait.state=="conflict":
                note="冲突尚未写入本机记录。" if wait.unwritten else ""
                return dict(reference=reference,state="conflict",reason="conflict",message=note+STATES["conflict"])
            if wait.unwritten:
                return dict(reference=reference,state="unknown",reason="storage_error",
                            message="回执保存未确认。重启后记录可能不完整，请在接收端核对，勿重发。")
            if wait.state in FINAL:
                return dict(reference=reference,state=wait.state,reason="resolved",message=STATES[wait.state])
            now=self.grant.clock()
            if self.grant.revoked or now>=self.grant.until:
                wait.reason="closed"
            elif wait.reason=="waiting" and (now>=wait.deadline or self.wall()>=wait.until):
                wait.reason="timeout"
            return dict(reference=reference,state=wait.state,reason=wait.reason,message=_WAIT_NOTES[wait.reason])

    def stop_waiting(self,key):
        """Leave any newer draft, the original receipt and peer decision intact."""
        with self.lock:
            status=self.wait_status(key)
            if status["reason"]=="waiting":
                self._waits[key].reason="stopped"
                return self.wait_status(key)
            return status

    def observe(self,ip,pin,expected_key,reply):
        """Called for a reply on an authenticated channel, never for model output."""
        with self.lock:
            incoming=super().observe(ip,pin,expected_key,reply)
            require(expected_key in self._waits)
            action=self.sent[expected_key]
            wait=self._waits[expected_key]
            try:
                state=self.journal._observe(self,expected_key,action,incoming,unwritten=wait.unwritten)
            except (sqlite3.Error,OSError):
                # At most one copy of each of the five peer states, in arrival
                # order. No payload or authority is cached and no retry is scheduled.
                wait.unwritten=tuple(dict.fromkeys((*wait.unwritten,incoming)))
                if len(FINAL.intersection((wait.state,*wait.unwritten)))>1:
                    wait.state="conflict"
                raise
            if wait.state=="conflict":
                require(state=="conflict")
            wait.unwritten=()
            wait.state=state
            if state=="conflict":
                raise Unavailable(STATES[state])
            return state
