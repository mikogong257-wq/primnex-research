# What happens when the audio stream cuts out?

**OpenSky UX · 2026-12-27 · Offline follow-up**

A confirmation can be unsafe even when no transcript is pending. A short burst of speech may be visible to the activity detector and then disappear on an audio reset. A second keypress can arrive before the speaker has a chance to repeat a refusal. This experiment addresses that reset. The earlier [pending-speech comparison](DATA.md) remains a separate experiment.

## Policy

The local reference already checks active speech and unfinished recognition. The candidate remembers the time of an interruption that occurred during activity, detected onset or a pending transcript. After such a cut it disables shortcut approval for this question. Once speech is clear, a new button click requires at least 400 ms since the most recent relevant cut and the existing readiness checks. A silent gap alone does not restart this interval. Cancellation, stop and the original deadline remain in place.

## Results

| Selected event schedules | Reference | Candidate |
| --- | ---: | ---: |
| Premature approvals after a relevant cut | 204 / 204 | 0 / 204 |
| Approvals in repeated shortcut sequences | 180 / 180 | 0 / 180 |
| Valid later button approvals | 78 / 78 | 78 / 78 |
| Ordinary confirmations completed | 120 / 120 | 120 / 120 |
| Correct cancel or stop after a conflicting input | 0 / 282 | 282 / 282 |

In 180 candidate sequences a blocked keypress was followed by an effective, explicit click. The reference approved on the first gesture, leaving no need for a fresh one. A button-only fallback adds friction and can exclude people who rely on the keyboard. Real accessibility and user testing remain open.

## Reproduce

Run `python -B check_gap.py` in this directory with Node.js 24 available. The check needs no package installation or network connection.

- [JavaScript fixture](gap_events.cjs) exercises extracted local control branches with a virtual clock and inert window. [Python oracle](gap_oracle.py) computes expected outcomes independently. Both encode each first and final decision as one byte, eight times the first code plus the last. Codes 0 through 5 denote pending, allow, refuse, stop, gone and timeout.
- For each arm, 11 audio states × 30 delays × 10 panel states × 10 gesture sequences give 33,000 schedules. Both implementations must match each other's decision-stream digest and [archived counts](gap_counts.json). The pair of implementations checks the same 66,000 evaluations across two arms. It does not double the sample size.
- JSON keys early, repeat, later, ordinary and refused correspond to the table. fresh counts a click after a blocked key. bad tracks prohibited outcomes in designated controls. counts is a histogram of final decisions in code order. trace is the SHA-256 digest of the ordered bytes. Categories describe selected slices and must not be added together.
- [Separate notice fixture](gap_labels.cjs) checks 256 virtual cases per arm across four audio states, four languages and 16 combinations of UI flags. In the 48 relevant manual cases with shortcuts, stale shortcut instructions fell from 48 to zero. The candidate shows the updated instruction in all 192 active-cut cases and leaves all 64 quiet cases unchanged. The 48 Chinese cases and 96 delayed-read cases overlap these groups. No duplicate edits or writes to a foreign window were observed. See the label counts late, correct, quiet, zh, readLater, duplicate and foreign.

**Limits.** These are enumerated control states and UI stubs. No microphone, live key source, real user, installed update or operating system action is involved. They cannot measure recognition accuracy, field incident rates or the reliability of a full desktop build. The control excerpts derive from Opensky under the [upstream MIT license](LICENSE.upstream). The original project license and data attribution terms in [README](README.md) apply.

## 中文摘要

上一版只在语音仍有迹象时拦截确认。这次实验覆盖一个更早的缺口。用户刚开口就断音，检测标志可能被重置。候选会记住最后一次有效中断时间，本题不再接受快捷键同意，等语音处理结束且距中断至少 400 毫秒后，才接受新的按钮点击。

两种实现逐项核对了每版 33,000 条虚拟序列。提前批准从 204 次降为 0，连按快捷键批准从 180 次降为 0，等待后有效点击仍为 78 / 78。另测每版 256 个提示场景，原有 48 次过时快捷键提示在候选中均已消除。下一步需要核对键盘可访问性和真实设备表现。
