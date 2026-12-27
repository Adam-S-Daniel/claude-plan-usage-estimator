# Run 4: Opus cache reads again, on two models

A check of one weight, for issue 29.
`kit/blocks.py` with `kit/plan.opus-cache-read.json`: one prompt of about 171k
tokens sent again and again, 12 calls at a time, first to Opus 5.5 and then to
Opus 5.6. The run took 13 minutes (2026-12-27 23:25 to 23:39 UTC) with no
failed call, while the plan counted use at an announced half rate.

| Meter step | Model | Calls | Cache reads | M tokens per point at the usual rate (range) |
| --- | --- | --- | --- | --- |
| 94 to 95 | Opus 5.5 | 1,878 | 321.9M | 162 (153 to 173) |
| 95 to 96 | Opus 5.6 (first 23 calls Opus 5.5) | 1,833 | 314.0M | 161 (152 to 172) |

Both weights are 0.0062 points per million tokens. That is 0.58 times table
`2026-12-27`'s Opus 5.5 weight and 0.64 times its Opus 5.6 stand-in. The outside
table (`atlas-2026-10-29`) has 170M tokens per point.

**This rests on the half rate.** `fit.json` holds the weights as the meter
moved, 0.0031, and the table above doubles them. If cache reads were not halved
like everything else, the usual-rate weight would be 0.0031 (about 322M tokens
per point). The run cannot tell the two apart. Everyday use from before the
offer points to the lower one; see run 4 in `docs/method.md`. No table uses
this run yet.

**Guard.** The run was started from a Claude Code session on the same machine,
which stayed idle, so `guard.json` says `unguarded`. No transcript shows a call
during the run, the meter stood still for the 5 idle minutes before it, and at
most four small cloud calls (about 0.02 points) fell near its end.

Files: `calls.jsonl` and `readings.jsonl` as in night 2, `guard.json`,
`fit-spec.json` (the small fixed types are held at half of table `2026-12-27`),
`fit.json` and `intervals.json`.

Reproduce (needs `pip install ".[fit]"`):

    python kit/fit.py data/2026-12-27-opus-cr
    python kit/intervals.py data/2026-12-27-opus-cr --prior 2026-12-27
