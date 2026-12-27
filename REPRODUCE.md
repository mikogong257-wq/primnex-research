# Offline reproducibility

Test environment: Windows x64, Python 3.10.11, Node.js 24.19.0. Run with assertions enabled. Use the commands in README. On systems with a python3 executable use it in place of python. No package hooks or shell installers are needed.

1. The runner computes phrase-stratified bootstrap totals with 20,000 draws, seed 27122026. Expect 25 improvements and 0 losses. Percentile endpoints are 12 and 41 additional matches.
2. Node executes each static review snapshot from standard input. The middle condition keeps the time check and skips the voice check. Expect conflict allows 112, 112 and 0, with 48 ordinary approvals in every arm.
3. The sender, inbox and a temporary SQLite file execute 384 handoffs. Expected counts resolved per budget are 0, 64 and 112. Two separate checks cover preview expiration and expired grants.
4. The runner compares generated CSV and JSON bytes with the bundled results. Use --write only on a disposable copy when intentionally regenerating outputs. Keep LF endings. On Windows, preserve the included .gitattributes settings.

## Optional review console

With Python Playwright and a local Chromium installation, run `python -B console_demo.py friday` or `python -B console_demo.py opensky`. Pass --chrome followed by an installed Chrome executable if needed. Click the next button to run the next step. The browser context is offline. Close the window to exit. The --record option requires ffmpeg with libx264, captures successive rendered states and overwrites the corresponding PNG and MP4 files. Video duration is editorial.

## Verification and contributions

SHA256SUMS lists all originally released files except the manifest itself. Use `python -B verify.py` in a clean checkout. Please report reproducible discrepancies with the fixture name, runtime versions, expected count and observed count. Remove usernames, local paths and anything from real accounts. No live-device testing is required. For a suspected risk involving a real installation use the upstream project's private reporting process. Do not post private traces in a public issue.
