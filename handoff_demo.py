"""Scripted calendar handoff using two in-memory peers and a disposable ledger."""
from pathlib import Path
from tempfile import TemporaryDirectory

from calendar_map_preview import CalendarInbox
from handoff_journal import ReceiptJournal, TrackedSender
from receipt_recovery import inspect_file
from remote_route import Access, Network, Node, Unavailable


class CalendarLab:
    """No socket, microphone, OS intent or real account. Only one synthetic task."""

    notice = "主题：虚构读书会\n时间：2099-12-31 14:30\n地点：图书馆南门\n备注：仅本机保留"

    def __init__(self, path):
        pc = Node("demo-pc", 1, "100.100.2.1")
        phone = Node("demo-phone", 1, "100.100.2.2")
        a, b = Network(pc, (phone,)), Network(phone, (pc,))
        self.seconds = 0
        self.src, self.dst = (pc.address, "a"*64), (phone.address, "b"*64)
        scope = {"calendar_preview", "status"}
        def grant(net, peer):
            return Access(net, peer.identity, scope, confirmed=True, clock=lambda: self.seconds)
        def wall():
            return 2_000_000_000 + self.seconds
        self.journal = ReceiptJournal(path, create=True)
        self.phone = CalendarInbox(grant(b, pc), lambda: b, self.src[1], wall=wall)
        self.pc = TrackedSender(grant(a, phone), lambda: a, self.dst[1], self.phone.session,
                                journal=self.journal, wall=wall)
        self.review = self.pc.prepare("calendar_preview", self.notice)
        self.key = self.review.request
        self.place = None
        self.transcript = []

    def exchange(self, packet):
        # Do not retain body text, credentials, or a replayable request.
        self.transcript.append((packet["op"], "body" in packet))
        return self.phone.receive(*self.src, packet)

    def offer(self, *, lose_reply=False):
        packet = self.pc.take(*self.dst, self.review, confirmed=True, current_text=self.notice)
        reply = self.exchange(packet)
        if not lose_reply:
            self.pc.observe(*self.dst, self.key, reply)
        return self.status()

    def decide(self, *, accept):
        self.place = self.phone.accept_summary(self.key, self.phone.inspect(self.key), accept=accept)

    def check_receipt(self, *, lose_reply=False):
        reply = self.exchange(self.pc.query(*self.dst, self.key))
        if not lose_reply:
            self.pc.observe(*self.dst, self.key, reply)
        return self.status()

    def status(self):
        return self.pc.wait_status(self.key)

    def map_input(self, *, confirmed):
        if self.place is None:
            raise Unavailable("没有可核对的地点。")
        return self.phone.map_preview(self.place, self.place.place, self.review.body, confirmed=confirmed)


def walkthrough():
    with TemporaryDirectory() as folder:
        lab = CalendarLab(Path(folder)/"example.db")
        lab.offer(lose_reply=True)
        summary = lab.phone.inspect(lab.key)
        lab.decide(accept=True)
        # The original session still exists. Stopping the local wait does not
        # undo what the other side has already accepted.
        stopped = lab.pc.stop_waiting(lab.key)
        before = inspect_file(lab.journal.path, reference=stopped["reference"])
        verified = lab.check_receipt()
        after = inspect_file(lab.journal.path, reference=stopped["reference"])
        preview = lab.map_input(confirmed=True)
        return "\n".join([
            "米可 · 离线演练 | 全部为虚构数据，未连接真实设备",
            "", "1  电脑只发送一次日程摘要，首次回执丢失。手机核对并接收了以下内容。",
            summary, "", "2  电脑仍无法确认结果。", stopped["message"], before.message,
            "", "3  在原会话中只查询回执，没有再次发送正文。",
            verified["message"], after.message,
            "", "4  在模拟手机上单独确认地点。", f"地图输入预览 · {preview['query']}",
            "未写入日历，未打开地图，未启动导航。演练记录随退出清除。"
        ])


if __name__ == "__main__":
    print(walkthrough())
