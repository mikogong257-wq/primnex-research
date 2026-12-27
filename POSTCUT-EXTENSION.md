# How much does timing coverage buy?

This extension uses the fixed inputs in [POSTCUT.md](POSTCUT.md). The delay analysis reuses its seeded variants. The keyboard test is a separate two-button browser prototype. No installed OpenSky instance, live audio or human subjects are involved.

## Reproduce the three layers

1. Use Python 3.10+ and Node.js 24. Run `python -B postcut.py` to check inputs and the original comparisons.
2. Run `python -B postcut_sampling.py` to check all 593,775 equal-budget subsets. This standard-library script needs the same Node.js and Python dependencies.
3. For the optional browser study use Python with playwright 1.64.1 and a Chromium executable. Set the CHROME_PATH environment variable to the browser executable, or use Playwright's installed Chromium. Run `python -B postcut_browser.py`. The recorded setup used Python 3.10.11, Node.js 24.19.0, Chrome 159.0.8154.59, headless, Windows. Other engines and versions may differ. The page is constructed locally. No model, web service or microphone is called. The sample times on the page are logical times, not measured input latency.

Default execution checks byte equality. Use --write only in a disposable directory to regenerate the CSV for an alternative condition. Preserve the original files and record the engine version.

## Delay subsets

Fix all 11 audio histories, 10 panel states and sequences 0/1/5/6/7/8. Given any six of the 30 delays this costs 3,960 schedules. For each seeded change and delay, postcut_by_delay.csv gives the number of schedules differing in either response, the first alone, and the final alone. These overlap. The script combines bit masks over all six-element subsets. Each row in postcut_sample_hist.csv counts subsets detecting exactly k changes under one observation rule. It does not count independent users or independent replications.

Both responses and the final alone give the same distribution for the number of distinct changes detected. A final-only check misses 1,188 of the 13,801 divergent variant–schedule pairs across all 30 delays. The joint check detects all 17 seeded changes for 63,210 of 593,775 subsets (10.65%). This comparison is retrospective. The fault set and the grid were chosen by the experiment designers.

## Browser test

The model routes a confirmation button click only after 400 ms. F8 stands for an unavailable shortcut. A native button and a second version that rejects repeats and requires a fresh keyboard press are exercised with the same Playwright input sequences. The fresh version checks keydown and keeps a Space activation flag until keyup, clearing it on blur. It does not classify all possible sources of click events. Tab moves focus from the heading to the first button. A second Tab reaches Cancel.

In postcut_browser.csv, ms is the isolated gesture time or the second time in a two-stage sequence. Isolated trials use 0, 399, 400, 401 and 800 ms. In the other trials the first press is at 399 ms and the second event is at 400, 401 or 800 ms. repeat_enter sends a second keydown without a release. span_space releases the original Space. retry_enter and retry_space deliver two complete presses. The recorded outcomes are the final decision, confirm click count and count of repeated keydown events. The 37 sequences per implementation contain six threshold-crossing holds and six retries. Browser activation can expose a click to a controller even when the registered shortcut has been disabled. Native activation accepted all six holds. The second prototype rejected all six while preserving all six retries. These are synthetic events on a minimal page. This does not establish accessibility compliance or product behavior.

## 中文摘要

在同样 3,960 个用例的预算下穷举所有六时点组合。能检出全部 17 个故障的组合占 10.65%。另用真实 Chromium 浏览器运行独立双按钮原型，逻辑时钟跨过 400 毫秒时，原生按钮会把持续按键转成有效点击。增加按键起始时间和重复事件检查后，6 个跨界长按均未触发批准，6 个松开重按均可正常确认。这里没有真人、麦克风或已安装应用的测试。

Code and documentation follow LICENSE. Synthetic data are CC BY 4.0, credited to PRIMNEX, OpenSky UX offline experiments, 2026. See POSTCUT.md for provenance and AI assistance.
