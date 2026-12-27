# PRIMNEX · FRIDAY and OpenSky UX

**How should an assistant behave when evidence arrives late?** FRIDAY explores how to tell whether a recipient accepted a task without resending its contents. OpenSky UX explores what to do when a click arrives before a spoken refusal has been decoded.

[FRIDAY](https://primnex.cn/en/friday/) · [OpenSky UX](https://primnex.cn/en/opensky/) · [中文项目介绍](https://primnex.cn/friday/) · [Data dictionary](DATA.md) · [Reproduction notes](REPRODUCE.md)

| Experiment | Measured result | Boundary |
|---|---|---|
| FRIDAY receipt recovery | 112 of 128 schedules resolved with up to 3 queries. All 384 runs sent one body each. | In-memory peers, live SQLite, no calendar writes |
| OpenSky UX approval timing | Premature approvals in 112 constructed conflicts dropped from 112 to 0. The timing-only control remained at 112. | Scripted transcripts, virtual clock, no OS input |
| Mandarin intent audit | 267 to 292 matches out of 384. Explicit approvals stayed at 0 out of 4. | Synthetic speech, aggregate reanalysis only |

## New experiment · 27 December 2026

[Audio interruption and repeated gestures / 断音与连续确认](INTERRUPTIONS.md) covers 33,000 virtual schedules per arm and a separate prompt check. Two independent implementations agree. After an active cut, premature approvals fell from 204/204 to 0/204. The button-only fallback still needs accessibility testing.

## Run locally

Use Python 3.10+ and Node.js 24 on your PATH. No API keys, cloud models or package installation are needed for the core experiments. Use a disposable working copy.

```sh
python -B -X utf8 demo.py friday --step
python -B -X utf8 demo.py opensky --step
python -B -X utf8 run.py --check
node check.cjs
python -B check_gap.py
```

The first two commands walk through the actual test modules. The check command recomputes the two executable studies and reanalyzes anonymous phrase counts. It exits on a mismatch. A PASS means the outputs match the released fixtures. It is not an assurance of real-world safety.

## Watch the offline runs

[FRIDAY video · 36 s](friday.mp4) · [OpenSky UX video · 30 s](opensky.mp4)

![FRIDAY console after the second lookup](friday.png)

![OpenSky UX console after the pending speech check](opensky.png)

These silent videos display actual console states for six seconds each. The pacing is edited and does not measure latency. The console is a review interface for isolated modules. It shows no real phone, live microphone, production account or desktop interaction.

## 中文说明

FRIDAY 是跨设备协作的核心项目，OpenSky UX 是桌面交互方向的落地实验。这里公开的是可独立运行的代码子集、故障复现、候选改动和匿名实验计数。FRIDAY 在同一进程中模拟两端，OpenSky UX 注入音频帧与转写结果。普通话研究可从统计表复算，原始音频与解码环境未公开。

已知限制包括原会话失效后的状态恢复、噪声导致的额外确认，以及明确同意样本过少。请勿将任一候选直接用于真实授权。贡献时请使用合成输入，不要提交个人录音、设备标识、密钥或真实日志。

## Provenance and license

PRIMNEX develops FRIDAY. OpenSky UX is an independent adaptation of [Opensky by Saad Kamal and contributors](https://github.com/saadkamal/opensky). The frozen local review harness includes modified upstream fragments. Its baseline describes that snapshot only. See [upstream MIT notice](LICENSE.upstream). This release does not represent an upstream security assessment.

Original code and documentation are available under the [MIT license](LICENSE). PRIMNEX releases its synthetic experimental tables and summaries (*.csv, speech.json, gap_counts.json) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Credit “PRIMNEX, FRIDAY and OpenSky UX offline experiments, v1.0, 2026”, link the repository and indicate changes. The same attribution license applies to our console recordings and stills. No rights to model weights, source audio or third-party branding are granted.

AI tools assisted with experiment harnesses, release preparation, analysis and documentation. This repository contains research artifacts. No peer review, production deployment of the candidates or third-party endorsement is claimed.
