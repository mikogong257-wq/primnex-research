# Testing confirmation after an audio reset

OpenSky UX • bounded regression study • 27 December 2026

A ready panel can show no pending speech both after a silent gap and after a gap that erased an active onset. Test the two histories with the same next action. Check both the first response and the final decision after a second action. The 400 ms value is a design parameter. No human timing or error rates were measured.

## Reproduce

From this directory run `python -B postcut.py` with CPython 3.10+ and Node 24 on PATH. Tested with Python 3.10.11 and Node 24.19.0. No third-party packages, network, microphones, desktop actions or API keys. On a disposable copy only, `--write` recreates the output tables. The default command compares every byte against the archive. Keep LF line endings.

The input manifest pins eleven files from [the earlier public snapshot](https://github.com/mikogong257-wq/primnex-research/tree/4c3e7c58d0a9b3f35296599d260e2b506e25aac8). The existing [interruption study](INTERRUPTIONS.md) describes the 66,000 arm evaluations and the separate label check. The new driver also compares 1,200 observations to veto.csv. The pending-speech reference and the interruption reference are different. Data are synthetic.

## Read the tables

All output filenames start with postcut_. All counts refer to schedules. Overlapping subsets must not be added.

- pending.csv summarizes selected groups by arm. Counts cover the final decision and whether the harness provided a fresh gesture.
- sweep.csv crosses a shortcut lock (0 off, 1 on for this question) with a post-cut hold in milliseconds. An active cut occurs at time zero on a panel already ready. The first gesture occurs at each integer from 0 through 1200. Six sequences give 7,206 cases per setting and 172,944 evaluations across 24 settings. Each first/final decision pair is checked against a separate arithmetic predicate. The original display wait remains 400 ms.
- early counts button approvals at 0–399 (400 cases). lost counts blocked buttons and late_key counts accepted shortcuts at 400–1200 (801 each). repeat counts any approval across the five shortcut callbacks. retry counts an initially blocked shortcut followed by an accepted button 801 ms later. cancel counts refusals 1 ms after a button at 0–399. stop counts stops 1 ms after a shortcut. Each other denominator is 1,201. A shortcut callback contains no evidence about intention.
- ranges.csv losslessly groups equal outputs over inclusive consecutive delay ranges by setting and sequence. Codes 0–5 mean pending, allow, refuse, stop, gone and timeout.
- mutants.csv gives the number of first/final pairs differing from the unmodified Python specification for each single injected change. witnesses.csv gives the first differing tuple in loop order. coverage.csv counts changes detected at least once. The last four changes target follow-up actions and were added after inspecting the first thirteen. Subjects and changes were selected by design. These are not field bugs or an independent validation sample.

## Trace decoder

In gap_events.cjs stream 0 has no gap, 1 a quiet gap, 2 an onset, 3 active speech, 4 a decoder cleared after the cut, 5 a still busy decoder, 6 activity while overloaded, 7 a busy decoder without a cut, 8 activity then silence, 9 activity then onset, 10 activity resuming after a cut. For 8 and 9 the second gap is injected at 200 ms only if the first gesture is at or after 200 ms. It is never inserted mid-sequence.

Panels 0–9 represent ready, unread, unset, ready for 399 ms, at deadline, past deadline, aborted, unavailable, absent and ready for 400 ms. Sequences 0–4 are single button, shortcut, refuse, stop and foreign frame. Sequence 5 repeats the shortcut at offsets 0, 50, 199, 400 and 801 ms. Sequences 6–9 are shortcut then button (+801), button then refuse (+1), shortcut then stop (+1), and button then button (+400).

All suites use all 30 delays unless noted. Ordinary uses streams 0/1 and one_cut uses 3. Histories uses 1/2/3/4/8/9. These three and all_audio use panel 0 and sequences 0/1. All_panels extends all_audio to all panels. Full uses the entire grid. Coarse and edges use every stream and panel, sequences 0/1/5/6/7/8 and six delays. Coarse uses 0/200/400/600/800/1200 and edges uses 199/200/399/400/599/600. The latter catches an inclusive boundary error missed by coarse sampling. Both subsets were designed on this fixture.

## Attribution and limits

This is an independent adaptation of [Opensky](https://github.com/saadkamal/opensky). See LICENSE.upstream and LICENSE. Original test code is MIT licensed. Synthetic tables use CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). Credit PRIMNEX, FRIDAY and OpenSky UX offline experiments, 2026, with the repository URL and any modifications. OpenAI ChatGPT/Codex assisted with design, code, analysis and writing. No upstream assessment, human study or deployment is implied.

## 中文说明

用同一动作比较静音中断和有语音活动的中断，同时检查第一次操作与最后结果。等待 400 毫秒仍会放过全部 1,201 组连续快捷键。禁用本题快捷键能拦下这些序列，也会挡住等待期后的 801 个单次快捷键。测试只记录回调，无法识别用户意图。17 个故障变体中，后 4 个是查看首轮结果后加入的探索性测试。
