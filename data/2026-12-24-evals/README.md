# Run 3: eval runs on Opus 5.6 and Sonnet 5.6

Everyday eval runs, 2026-12-22 to 2026-12-27, measured from their own records.
No run was made for this. The plan counted use at half the usual rate all week.

Files:

- `intervals.json`: one row per interval between two meter ticks: `day` (US
  Eastern standard time), `meter_points` it moved, `excluded` (why it is left
  out, or null), and `prior_points`, what its tokens come to at the usual rate
  in table `2026-11-20` with each 5.6 model priced as the 5.5 model of its
  family. `opus_eval` and `sonnet_eval` are the 5.6 eval calls, `rest_eval` the
  eval runs' other models, `other_logged` all other logged use of the account.
  The calls themselves are not here, because they include the owner's own work.
- `factors.json`: output of `kit/tick_factors.py`.

Reproduce:

    python kit/tick_factors.py data/2026-12-24-evals/intervals.json
