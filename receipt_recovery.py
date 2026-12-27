"""Offline inspection only. No send, retry, permissions or database repair controls."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import sqlite3

from handoff_journal import APP_ID, MODES, STATES, UNRESOLVED, ReceiptJournal


@dataclass(frozen=True)
class Report:
    status: str
    message: str
    next_after: int | None = None


def inspect_file(path,*,limit=20,after=0,reference=None):
    if type(after) is not int or not 0<=after<2**63 or type(limit) is not int or not 1<=limit<=100:
        return Report("invalid","页码参数无效。每页 1 至 100 条，起点为非负整数。")
    source=Path(path)
    try:
        if source.is_symlink() or not source.is_file():
            return Report("missing","未找到可用的回执文件。没有新建记录，不能据此判断是否送达。")
        # Leave hot journals to the original application and refuse other database formats.
        if any(Path(str(source)+suffix).exists() for suffix in ("-journal","-shm","-wal")):
            return Report("busy","检测到未结束的写入或恢复文件。请保留同目录文件，稍后再查，勿重发。")
        with source.open("rb") as stream:
            header=stream.read(100)
        if (len(header)!=100 or header[:16]!=b"SQLite format 3\x00" or header[18:20]!=b"\x01\x01"
                or int.from_bytes(header[68:72],"big")!=APP_ID):
            return Report("invalid","文件不完整或并非兼容的回执库。已保留原件，请先核对，勿重发。")
        journal=ReceiptJournal(source,read_only=True)
        if reference is not None:
            if after!=0 or limit!=20:
                return Report("invalid","按短编号核对时请去掉分页参数。")
            try:
                found=journal.lookup_local(reference)
            except ValueError:
                return Report("invalid","请使用本机显示的 12 位短编号。")
            if not found:
                return Report("not_found","本机没有匹配记录，不能据此判断是否送达。请先核对，勿重发。")
            if len(found)>1:
                return Report("ambiguous","短编号对应多条记录，无法确认具体结果。请核对接收端，勿重发。")
            row=found[0]
            status="pending" if row["state"] in UNRESOLVED else "settled"
            return Report(status,f"仅查本机 · {row['reference']} · {MODES[row['kind']]}\n"
                          f"登记于 {row['created']} UTC · {STATES[row['state']]}")
        page=journal.recovery_page(limit=limit,after=after)
    except (sqlite3.OperationalError,OSError):
        return Report("unavailable","暂时无法读取回执。请保留原文件并核对接收端，勿重发。")
    except (sqlite3.DatabaseError,ValueError):
        return Report("invalid","回执数据未通过检查。未修复或覆盖原文件，请先核对，勿重发。")
    counts=page["counts"]
    if not sum(counts.values()):
        return Report("empty","回执库可读取，尚无预览记录。")
    outstanding=sum(counts[k] for k in UNRESOLVED)
    lines=[f"待核对 {outstanding} 条 · 结果未知 {counts['unknown']} · 等待接收 {counts['pending']} · 回执冲突 {counts['conflict']}",
           f"已接收预览 {counts['accepted']} · 已拒绝 {counts['declined']} · 已失效 {counts['expired']} · 发送前已阻止 {counts['not_sent']}",
           "接收预览仅代表文字已接收，应用是否执行仍需另行核对。"]
    if outstanding:
        if counts["conflict"]:
            lines.append(STATES["conflict"])
        if counts["unknown"] or counts["pending"]:
            lines.append("原会话有效时查原回执。会话已结束时核对接收端。请勿重复发送。")
        if not page["items"]:
            lines.append("当前页已结束，仍有较早的待核对事项。请从第一页查看。")
        else:
            lines.append("以下时间为 UTC，短编号只用于本机辨认。")
            for row in page["items"]:
                lines.append(f"{row['created']} · {row['reference']} · {MODES[row['kind']]} · {STATES[row['state']]}")
            if page["next"] is not None:
                lines.append(f"继续查看下一页，在原命令中将 --after 设为 {page['next']}。")
    return Report("pending" if outstanding else "settled","\n".join(lines),page["next"])


