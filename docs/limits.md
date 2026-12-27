# Limits

What these tables can and cannot tell you.

- **One account, a few short runs and one week of evals.** Everything was measured on one Max 20x account
  (renamed Ultra). Other plans or accounts may weigh tokens differently.
- **The Opus cache-read weight is too high.** Tables `2026-11-20` and
  `2026-12-27` rest it on one all-models tick. A second run measured about 162M
  tokens per point for Opus 5.5 and 5.6, against the tables' 95M and 104M, and
  everyday use points lower still, to about 400M. For work that is mostly Opus
  cache reads, expect these tables to read high: by 26% over six weeks of the
  owner's own use. The new value waits for one more run at the usual rate (see
  run 4 in `method.md`).
- **Fable 1-hour cache writes rest on one all-models and one Fable-meter
  tick.** Their range is wide for that reason.
- **Fable rows were measured during the Fable 5.2 launch offer.** The Fable
  meter may be more generous then than later. Re-run the Fable blocks after
  the offer ends; `kit/blocks.py` and the plan need no changes.
- **Contexts under 200k tokens only.** Long-context calls may be weighted
  differently.
- **Not measured:** Haiku and Sonnet cache reads, uncached input on any model,
  and output separate from cache writes on Opus and Sonnet. Those rows are
  stand-ins (`assumed`, range 0.5 to 2 times the point) or `joint` (accurate
  for mixes like run 1's, roughly two-thirds cache writes and a quarter
  output).
- **Run 1 is one workload shape and two models.** Haiku, Fable and 1-hour cache
  writes were not in it. All its cache writes were 5-minute writes.
- **The 5.6 rows rest on a promotion and on logs.** They were measured while the
  plan counted use at an announced half rate, and use no log saw pushes them
  up. They hold for mixes like the evals': mostly output and 1-hour cache
  writes. Check them again once the promotion has ended.
- **Readings are whole percents.** A point is the finest step. Short work
  moves the meter less than one tick; estimates are for totals over many calls.
- **Meter lag could not be fully tested in run 1** (steady load hides it); run
  2's cache-write blocks showed 0 to 7 seconds.
- **No rate was changed by these runs, and nothing here is confirmed by the
  vendor.** The weights are inferred.
