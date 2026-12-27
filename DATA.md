# Data dictionary · 2026-12-27

All CSV files use UTF-8, comma separators and a header. Flags are integers 0 and 1. Read loss_mask as a three-character string. Each study has a separate denominator. No audio, transcripts, private calendar fields or per-device identifiers are released.

## handoff.csv · 384 runs

The four binary design fields are ack_lost (discard initial reply), accept (scripted recipient choice), stop (stop waiting locally) and pre_probe (successful status query before a decision). The eight loss_mask values specify drops of replies after a decision, from left to right. Example 110 loses the first two. budget is 0, 1 or 3 post-decision queries. Stop at the first resolved decision. Suffixes beyond the budget are deliberately unused.

initial is the observed state before the optional pre-probe. final and after_reopen are the sender state and a fresh journal read. resolved marks agreement with the recipient's terminal choice. post_queries excludes the optional early probe. bodies counts body-bearing requests. Synthetic schedules are equally weighted. No probability of actual disconnection is assumed.

## veto.csv · 1,200 runs

Keys are arm, hz, gesture, manual_only and scenario. The arms are baseline, settle (shared time predicate only) and guarded (also block the hand gesture while speech is pending). Each crosses four Hz values, button/key, a binary approval policy, and 25 scripted schedules. group gives the primary comparison family.

- conflict includes onset, active, pending, split, overlap, gap and overload. The fixture supplies a refusal after the first manual gesture.
- renew includes retry, error, yes and faint_tick. A new manual gesture is supplied if still pending.
- ordinary covers normal, silent and settled. Other scenarios cover early/late input, manual exits, cancellation, automatic approval rules and sender checks.
- held marks that the instrumented confirmation was held open. waiting records the later active checkpoint where sampled. fresh marks a new gesture. These flags default to zero in scenarios without the checkpoint.
- outcome is the final review decision (allow, no, gone, stop or timeout). released counts listener cleanup where a listener exists. A card decision never invokes an OS action in this harness.

## mandarin.csv · 224 anonymous cells for 384 synthetic clips

One phrase and condition per row. Split voice uses 36 development texts spoken by a held-out synthesized voice. Split unseen uses 20 withheld texts across three synthesized voices. The rows contain no phrase text. Each of the four conditions combines normal or fast (1.4×) with quiet or speech interference (target +9 dB). n is 1 or 3 per cell. base and candidate are correct intent counts. gained and lost count the two discordant directions. literal columns count normalized exact text matches. veto and yes columns report denominators and intent matches on refusals/stops and explicit approvals respectively. These are subsets. Never sum them into n.

speech.json summarizes counts by split and condition. The bootstrap draws phrases within each split, retaining repeated cells across audio conditions, then divides pooled gains by 384. The interval quantifies sensitivity to phrase composition with voices fixed. No per-person inference is possible. The 288 development clips are excluded.

## Provenance

FRIDAY uses a sanitized slice of the 2026-12-27 local calendar preview code. Live networking, discovery and companion service entry points are omitted. The two JS snapshots contain only the required local OpenSky UX functions, an inert UI and test fixtures. guard.diff records their difference. The timing-only arm is derived at run time. Baseline and full candidate originated in a separate local fixture. Timing-only and the receipt grid were added for this release.

Mandarin cells were derived from matching original full-window, single CPU thread Whisper base Q5_1 records. Both arms shared the same input and primary read. The candidate adds refusal normalization and conditional secondary decoding. mandarin_candidate.cjs and its two companion modules expose this policy with injected dependencies. check.cjs uses a mock interpreter. The ASR engine, weights, synthesis inputs and decoder cache are excluded. The CSV is the starting point for the statistical reproduction.
