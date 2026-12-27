# Method

How the weights in `usage_weights/data/weights/` were measured. Times are UTC.

## The question

The weekly allowance on a Claude subscription is shown as a percent on two
meters: all models, and Fable (which can use at most half of the week). The
vendor publishes no formula; it says only that usage depends on conversation
length, features, model and effort. Outside measurers have fitted weighted
token counts (a weight per model and token type). The prior used here is the
Atlas ADE table, "Plan usage burn data"
(https://atlas-ade.dev/docs/plan-usage-burn-data/, model a5v3, checked
2026-10-29, one Ultra account). The earlier she-llac reverse engineering
(https://she-llac.com/claude-limits, 2026-01-25) gives the Haiku to Opus ratio
and the "credits" idea; its absolute numbers no longer fit this account.

Two runs tested the prior on one Max 20x account and replaced what they could.
Weights are points per million tokens; a point is 1% of the week on that meter.

## Readings are inequalities

Both ways of reading the meter show whole percents.

- The CLI returns a fraction with two decimals on every call (`seven_day` for
  all models, `seven_day_overage_included` for Fable). It truncates, so a
  reading of 67 means the true value is in [67, 68). It is taken when the
  call starts.
- A 5-minute usage collector polls the usage endpoint. It rounds to the nearest
  percent, so 67 means [66.5, 67.5). Run 2 settled this: with rounding every
  reading fits; with truncation no weights fit.

Using both readers where they overlap gives half-point steps. Every reading
becomes two inequalities on the model: the meter value at that time, which is a
start offset plus the sum over token types of weight times tokens charged so
far, lies inside the reading's range.

## Charge at call end

A call's tokens count once the call has ended. Charging each call at its start,
or spreading it over its run, fits no set of weights. In run 2's cache-write
blocks each all-models tick showed on the first probe after a call ended, 0 to
7 seconds later, so there is no minutes-long lag.

## The linear-program fit (`kit/fit.py`)

Unknowns: one start offset per meter, the free weights (one per meter), and a
margin d. Each reading with range [lo, hi) gives `lo + d <= V` and
`V <= hi - 1e-6 - d`. Weights are at least 0. The point estimate maximizes d.
A tolerance lets d go as low as -0.03 points, because a few readings taken a
second or two around another call's end miss by 0.003 to 0.019 points. The
range of each weight is its smallest and largest value with d held at the
tolerance. The fit is described by `fit-spec.json`:

- `free`: weights to fit; their token types share one weight (uncached input
  is counted with 5-minute cache writes, as it was under 1,500 tokens all night).
- `fixed`: types too small to fit, held at a factor times the prior (Opus
  output and cache writes at 1.22 times the prior, from run 1; Haiku probes at
  the prior).
- `charge`: `end`, `start` or `linear`.

Three solves run: the collector as a rounding reader (the real one), the
collector as a truncating reader (a what-if, which is infeasible) and CLI
readings only.

## The interval method (`kit/intervals.py`)

When token types cannot be separated (run 1, real agent work), use ticks. A
tick is the first CLI all-models reading at a new value. Between two ticks the
meter moved exactly one point. Sum the prior's points for the tokens charged in
that interval; the factor is 1 divided by that sum, how many times the prior
the workload moved the meter. Tokens are charged at call end or spread over
each call's run; the two differ by 3% at most.

## Guarding a run against outside use (`kit/guard.py`)

Any call that is not the kit's moves the meter without the kit's tokens and
biases a fitted weight low. `kit/blocks.py` guards in three stages.

- **Before.** It looks for other `claude` processes and transcripts changed in
  the last 10 minutes, and refuses to start until clear. `--allow-outside-use`
  overrides, and the run is marked `unguarded`. It prints what it cannot see
  (other devices, Claude chat, scheduled tasks and routines) and a suggested
  quiet `--start`. `--idle-minutes N` probes an idle stretch first. A tick with
  no kit tokens there is outside use; on small plans the stretch is short, so it
  is advisory.
- **During.** Each block does the same unit of work per call, so each whole
  point costs about the same tokens; an interval with under half the median kit
  prior points of the others is flagged. A meter that should not move (the
  Fable meter in a block that uses no Fable model) is watched, and
  `--gap-minutes N` leaves probed idle gaps between blocks. A tick between two
  readings both inside an idle stretch is outside use or meter lag. The first
  reading must be 10 seconds past the stretch's start, since the last call before
  it can still tick for up to 7 seconds.
- **After.** Transcripts stamped inside the run window are listed. The kit's own
  calls run with `--no-session-persistence`, so they leave none.

The driver writes `guard.json` (the `guard` record, for example
`{"other_sessions_seen": 0, "idle_minutes": 240, "idle_ticks": 0, "unguarded": false}`,
and the evidence rows `kind`, `at`, `detail`). `kit/intervals.py` reads it and
puts `evidence` and a `grade` on every interval: `clean` (no evidence),
`corrected` (every item has a recorded `correction`) or `contaminated`. Only
`clean` and `corrected` intervals feed `kit/build_table.py`. `kit/fit.py`
refuses a run whose `guard.json` has uncorrected evidence, because outside use
shifts every later reading. Runs with no `guard.json`, the two committed ones,
were kept clean by scheduling (quiet windows) and are graded by schedule only:
their intervals carry no `grade` and count as usable.

## Runs from everyday use (segments)

A guarded run spends allowance on purpose. Everyday logged work can also be
fitted, with no new spending, if outside use is kept out. Such a run marks
each call and reading with a `segment`: a stretch with no known outside use
(no session that leaves no log, no scheduled run, nothing the service counted
beyond the logs). `kit/fit.py` gives each meter its own offset in each
segment, and a reading sees only its own segment's calls, so whatever moved
the meter between segments drops out. Only the weights get ranges; the
offsets are nuisance values. A log that keeps only five-minute sums says when
a call ended only to within its window; charge mode `bounds` holds each
reading's low side to the most that could have been charged (every call at its
window's start) and its high side to the least (every call at its window's
end), which is sound but less precise than exact times. Use the meter you can see nothing of (a chat,
another device) still enters a segment unseen: it can only push the fitted
weights up, or make the fit infeasible.

The AI usage dashboard writes such runs from its own logs and meter readings
(`tools/export-kit-run.mjs` in its repository), one segment
per stretch with no cloud trace, scheduled run or uncounted tokens within 15
minutes. Checked 2026-12-05 on synthetic data shaped like it (one model, 32
hours in two segments, 131 readings in whole percents, the meter charging 0.8
of the table): the fit was feasible and held each true value, but the ranges
were wide, about 0.2 to 1.9 times the table for output, 0.07 to 2.0 for cache
reads and 0 to 1.9 for cache writes, because whole-percent readings and token
kinds that rise together pin each weight only loosely. Read a fit from
everyday use by its ranges, not by `point`, which is only the solution with
the widest margin. It can show a table value to be out of range; it cannot
replace a measuring run.

The first real run, exported 2026-12-05 once about half the event sessions
linked to cloud traces, had 89 segments (144 hours, 521 calls, 878 readings,
no CLI readings). The all-models meter rose 38 points, of which the current
table explains 32. With charge mode `bounds` and tolerance 0.03 the fit is
infeasible. No segment is infeasible alone; dropping one 2.75-hour segment
(2026-11-10, no cloud session active, mostly Opus cache reads, the all-models
meter up 2 points and the Fable meter flat) makes the other 88 feasible. Use
the logs never saw, or the timing of the two meter steps, is the likely cause;
it was not confirmed. The full set first fits at tolerance 0.138. Without that
segment only a few weights are pinned, and two sit far above the table: Sonnet
1-hour cache write, 2.09 to 2.94 on the all-models meter against an assumed
0.19, and Fable cache read, 0.1305 to 0.1356 on the Fable meter against a
measured 0.0407. Opus cache read (0.0005 to 0.008) sits just under the table's
0.0106, and Fable 1-hour cache write fits on the all-models meter but sits
under the table on the Fable meter (1.08 to 1.45 against 1.66). The rest run from 0
to several times the table. Use the logs never saw pushes fitted weights up, so
these two may be inflated by it rather than wrong in the table; the table was
left as it is until a measuring run of those two types settles it. Repeat the fit as
more traces link (the dashboard's `tools/refit-weights.sh`).

## Run 1: a mixed workload

79 Opus runs then 106 Sonnet runs of real agent tasks (742 calls, 12 fixtures,
no judge calls) from 08:00 to 08:50 on 2026-11-19. Cache writes were 62% (Opus)
to 72% (Sonnet) of the prior's points, output 20% to 30%, cache reads 7% to 8%.
The meter went from 37 to 42. The factors were about 1.2 for Opus and 1.5 for
Sonnet. Because the mix is fixed, run 1 measures output and cache writes only
together, which is why those rows have basis `joint`.

## Run 2: one type at a time (`kit/blocks.py`)

Synthetic calls with no tools, no settings and thinking off. An environment
variable sets the prompt-caching mode per call. Plain-English filler text is
framed as a load test, because unframed filler drew safety-classifier refusals.

| Block | What each call does |
| --- | --- |
| out | writes a 4,500-word story (about 9k output tokens) |
| cr | re-sends one fixed prompt of about 173k tokens (one warm call first), replies "ok" |
| cw5 | a fresh 173k-token prompt each time, 5-minute cache, one call at a time |
| cw1h | the same with 1-hour caching |

Each block runs until the all-models meter is a set number of points above its
first reading. Dollar and minute limits are safeties only, and `--stop-at
seven_day=97` ends the whole run at a level the account must not pass. Small probe calls
every 10 seconds add readings between calls during the cache-write blocks.
Run 2 used Fable 5.2 for all four blocks and Opus 5.5 for one cache-read block,
from 08:00 to 08:50 on 2026-11-20.

## Run 3: a new model against an old one (`kit/tick_factors.py`)

Nothing was spent on this run. From 2026-12-22 to 2026-12-27 thousands of eval
runs on Opus 5.6 and Sonnet 5.6 ran on the account, and each recorded its
tokens by type, its call end times and the CLI's meter readings. With about
19,600 readings, most ticks are known to within seconds, so the meter moved
exactly one point between two of them. The question is one number per model:
how many times the 5.5 model's weights the 5.6 model moves the meter.

- **Price.** Each interval's tokens are priced with table `2026-11-20`, 5.6 as
  5.5 of the same family. Eval runs are charged at each call's end. Other
  logged use is known in five-minute windows and spread evenly over each.
- **Share.** The vendor announced that plan use counted half from 2026-12-21 to
  2027-01-03, so the meter's movement is divided by 0.5. The fit cannot check
  this: a different share would scale both factors alike.
- **Leave out.** Of 90 intervals, 34 overlap work known to have run with no
  token log, 5 have a tick not known to a minute, and 3 fall at
  the start of the first day, two of which rose about 1.6 times as fast as the
  logs explain, cause unknown. That last cut was made after seeing the data; `with_unexplained_rise` puts them
  back.
- **Fit.** Least squares over the other 48, with a factor for Opus evals, one
  for Sonnet evals and one for all other logged use, so that how well the table
  prices ordinary work does not bend the first two.

The factors are 0.91 for Opus 5.6 (0.82 to 1.09) and 0.96 for Sonnet 5.6 (0.78
to 1.07). Each range is the 95% bootstrap range, widened to hold three other
fits: the later days alone, the intervals with little other use, and one that
also fits the eval runs' other models (mostly Fable judge calls), which the main
fit holds at the table. The main fit misses an interval's one point by 0.06 on
average. Both ranges include 1, so neither model can be told from its 5.5
version. The two factors trade off: their total is known better than either.

The meter was partly reset in the middle of this run (99 to 78, 2026-12-27
00:39 to 00:44). No interval spans it, and intervals before and after it took
about the same tokens per point.

Cache writes were 99% 1-hour writes, which table `2026-11-20` prices as a
stand-in equal to 5-minute writes. The factor therefore measures the 5.6 weight
of this mix, not a clean ratio of the two models.

## Run 4: Opus cache reads again (`kit/plan.opus-cache-read.json`)

Everyday use disagreed with the Opus cache-read weight. Over the six reset weeks
from 2026-11-09 to 2026-12-20, before any promotion, table `2026-12-27` put the
owner's logged use 26% above the meter. Fitting Opus cache reads as their own
factor (12-hour bins, non-negative least squares) gave 0.23 times the table (95%
bootstrap range 0.09 to 0.40) and 0.97 for everything else.

So the `cr` block ran again on 2026-12-27, for one whole meter point on Opus 5.5
and one on Opus 5.6. Ticks are known to a fraction of a second. At the announced
half rate, a point took 322M cache-read tokens on Opus 5.5 and 310M on Opus 5.6
beside its small other use. Divided by 0.5, both weights are 0.0062, or about
162M tokens per point (152M to 173M).

Three results now disagree:

| Source | Points per million tokens | Times table `2026-12-27` |
| --- | --- | --- |
| Run 2 (in the tables) | 0.0106 (0.0072 to 0.0114) | 1 |
| Run 4, divided by 0.5 | 0.0062 (0.0058 to 0.0065) | 0.58 |
| Everyday use, six weeks | 0.0024 (0.0009 to 0.0042) | 0.23 |

- Run 2's value is the weakest: one tick, right after a cache-write block.
- Run 4 brings the six weeks' error from 26% to about 15%.
- If the offer did not halve cache reads, run 4 means 0.0031, 0.29 times the
  table. That lies inside the everyday range and brings the error to about 5%.
  Logged use during the offer has too few Opus cache reads to test it.

The same block at the usual rate, after the offer ends on 2027-01-03, separates
the last two: a point would take about 162M tokens or about 322M. Until then no
table changes, because a released table is never edited.

## Putting the runs together (`kit/build_table.py`)

- Fable rows come straight from run 2's fit. Both meters are fitted, so the
  Fable meter has its own table (it is not exactly twice the all-models one).
- Opus cache read is run 2's fit. Run 1's pure-Opus intervals give a factor k
  for the whole mix; with cache read's measured weight and its share s of the
  interval's prior points, the shared factor for the rest is
  f = (k - s r) / (1 - s), where r is the measured Opus cache-read weight over
  the prior's. Opus output and cache writes get weight f times the prior.
- Sonnet output and cache writes get run 1's factor times the prior.
- A joint range is never narrower than 3% either side of its point. Two
  intervals of the same Opus mix gave factors 2.3% either side of their mean,
  and the Sonnet factor rests on a single interval.
- Table `2026-12-27` is table `2026-11-20` with two rows added. A 5.6 weight is
  the 5.5 weight times run 3's factor: `joint` for output and 1-hour cache
  writes, `assumed` for the rest. Cache reads were 10% of the Opus evals'
  points and 8% of the Sonnet evals', too little to separate.
- Everything else is a stand-in: `assumed`, with a range of 0.5 to 2 times the
  point. That factor comes from the directly measured weights, which landed
  between 0.53 and 1.79 times the prior.

## What was held fixed and what was checked

- Held fixed: model, prompts (synthetic or fixed fixtures), no tools, thinking
  off in run 2, contexts under 200k tokens.
- Background: in run 1 the meter sat at 37 for 9.5 hours before the window, so
  other use was under 0.1 points an hour. In run 2 the collector's readings
  before and after the window were flat, and no other use of the account ran
  in the window.
- The Fable meter stayed flat all night in run 1 (no Fable calls), a check
  that nothing else ran.
- Fable 5.2's cache-read price reproduces the CLI's dollar figure for the
  cache-read block ($8.27 computed, $8.29 reported).
