# claude-plan-usage-estimator

Predict how much of a Claude subscription's weekly allowance a piece of work
used, from its token counts by type.

This repo holds dated weight tables, one estimate function, the measurement
kit that produced the tables, the data from the four measurement runs, and the
method. It is one account's measurements (Max 20x, now called Ultra). It takes
no data from other accounts and it is not a usage monitor: it turns token
counts you already have into points. A point is 1% of the weekly allowance on
one meter.

## Weights

Millions of tokens that move a meter by one point (1 / weight), with the range
in parentheses. `measured` rows were fitted on their own, `joint` rows were
measured only together with other token types, `assumed` rows are stand-ins
(range is a factor of 2 either way), `published` rows are copied from an
outside table. Details are in `usage_weights/data/weights/`.

<!-- weights:begin -->

All-models weekly meter: millions of tokens per point (range), table `2026-12-27`.

| Model | Token type | M tokens per point | Basis |
| --- | --- | --- | --- |
| claude-opus-5-6 | input | 3.29 (1.65 to 6.58) | assumed |
| claude-opus-5-6 | output | 0.622 (0.519 to 0.692) | joint |
| claude-opus-5-6 | cache_read | 104 (52 to 208) | assumed |
| claude-opus-5-6 | cache_write_5m | 4.33 (2.17 to 8.67) | assumed |
| claude-opus-5-6 | cache_write_1h | 4.33 (3.62 to 4.82) | joint |
| claude-sonnet-5-6 | input | 5.21 (2.61 to 10.4) | assumed |
| claude-sonnet-5-6 | output | 0.779 (0.698 to 0.954) | joint |
| claude-sonnet-5-6 | cache_read | 205 (103 to 411) | assumed |
| claude-sonnet-5-6 | cache_write_5m | 5.45 (2.73 to 10.9) | assumed |
| claude-sonnet-5-6 | cache_write_1h | 5.45 (4.89 to 6.68) | joint |
| claude-fable-5-2 | input | 0.7 (0.35 to 1.4) | assumed |
| claude-fable-5-2 | output | 0.303 (0.268 to 0.318) | measured |
| claude-fable-5-2 | cache_read | 39.9 (31.8 to 64) | measured |
| claude-fable-5-2 | cache_write_5m | 0.921 (0.861 to 1.03) | measured |
| claude-fable-5-2 | cache_write_1h | 1.21 (0.822 to 1.41) | measured |
| claude-opus-5-5 | input | 3 (1.5 to 6) | assumed |
| claude-opus-5-5 | output | 0.567 (0.532 to 0.588) | joint |
| claude-opus-5-5 | cache_read | 94.7 (88 to 140) | measured |
| claude-opus-5-5 | cache_write_5m | 3.95 (3.7 to 4.09) | joint |
| claude-opus-5-5 | cache_write_1h | 3.95 (1.97 to 7.9) | assumed |
| claude-sonnet-5-5 | input | 5 (2.5 to 10) | assumed |
| claude-sonnet-5-5 | output | 0.747 (0.725 to 0.77) | joint |
| claude-sonnet-5-5 | cache_read | 197 (98.5 to 394) | assumed |
| claude-sonnet-5-5 | cache_write_5m | 5.23 (5.08 to 5.39) | joint |
| claude-sonnet-5-5 | cache_write_1h | 5.23 (2.61 to 10.5) | assumed |
| claude-haiku-5-5 | input | 15 (7.5 to 30) | assumed |
| claude-haiku-5-5 | output | 3.3 (1.65 to 6.6) | assumed |
| claude-haiku-5-5 | cache_read | 850 (425 to 1700) | assumed |
| claude-haiku-5-5 | cache_write_5m | 23 (11.5 to 46) | assumed |
| claude-haiku-5-5 | cache_write_1h | 23 (11.5 to 46) | assumed |

Fable weekly meter: millions of tokens per point (range), table `2026-12-27`.

| Model | Token type | M tokens per point | Basis |
| --- | --- | --- | --- |
| claude-fable-5-2 | input | 0.35 (0.175 to 0.7) | assumed |
| claude-fable-5-2 | output | 0.142 (0.14 to 0.144) | measured |
| claude-fable-5-2 | cache_read | 24.6 (23.3 to 47.7) | measured |
| claude-fable-5-2 | cache_write_5m | 0.609 (0.507 to 0.622) | measured |
| claude-fable-5-2 | cache_write_1h | 0.603 (0.444 to 0.871) | measured |

<!-- weights:end -->

## Quick start

```
pip install .
python -m usage_weights estimate --table 2026-12-27 calls.jsonl
```

One record per line: `{"model": "claude-opus-5-5", "usage": {...}}` with a raw
API usage object, or `"tokens": {"output": 1000, ...}`, or the token types as
flat keys. The output is JSON: points with a low and high, and the split by
model, token type and basis.

```python
from usage_weights import estimate, load_table
table = load_table("2026-12-27")
records = [{"model": "claude-fable-5-2", "tokens": {"output": 1_000_000}}]
e = estimate(records, table, meter="all_models")
print(e.points, e.low, e.high)
```

## Pin a table

Always name a table id (`load_table("2026-12-27")`); there is no "latest", so
your numbers do not move under you. Pin the release tag of this repo too.
Tables are never edited after release: a new measurement is a new dated file.

## Table index

`usage_weights/data/index.json` says which table prices an instant. It sits
beside the `weights/` folder, not in it, so `list_tables()` does not list it.
It holds the tables that price, in order, each `{id, effective, usd_per_point}`:
`effective` is a UTC instant (`...Z`) and `usd_per_point` is what one point is
worth, in dollars, for a record that has no token counts. A table prices what
happens from its `effective` instant on, so a new table never changes an
earlier week.

```python
from usage_weights import table_for, load_index
table_for("2026-12-09T12:00:00Z")   # "2026-11-20"; also takes an aware datetime
load_index()                        # the packaged index, validated
```

`table_for` returns the id of the last entry whose `effective` is not after the
instant, and raises `ValueError` for an instant before the first entry or one
with no time zone. `load_index` (and `validate_index`) refuse an index that is
unsorted or has equal instants, repeats an id, names a table that is not in
`weights/`, or has a rate that is not above zero.

Today the index lists two tables, both at 12.35 dollars a point: `2026-11-20`,
and `2026-12-27`, which adds rows for Opus 5.6 and Sonnet 5.6 and prices from
2027-01-11T17:00:00Z. The first table's `effective` is 2025-01-01T00:00:00Z,
which is before the first run on record (2026-11-19), so every instant before
the second table resolves to it; it is the one backdated entry.
`atlas-2026-10-29` is a prior that never priced anything and is not listed.

Rules for changing it:

- Released tables and index entries are never edited. A new table is a new
  entry at the end.
- A new entry's `effective` is a weekly reset of the account at least 14 days
  after the release, so a week is priced by one table and a consumer has time to
  pin the release before the table takes effect.
- A consumer pins a commit of this repo, takes the table for a time from its
  pinned index and never follows "latest".

## Test vectors

`usage_weights/data/vectors/v1.json` holds language-neutral cases (`id`, `fn`,
`input`, `expect`) for the token split, model resolution, `estimate`, the meter
readers' bounds and `api_usd`. `v2.json` holds the cases for `table_for`, each
with its index inline so the cases do not depend on the tables a release ships.
A new function gets a new vector file; a released vector file is never edited,
because consumers pin it by checksum. Another implementation of these rules runs
the cases that apply to it; this repo's CI runs all of them:

```
python -m usage_weights vectors
```

It runs every packaged vector file (name one, such as `v2`, to run only it),
prints how many pass and exits 1, naming each failing id, on any mismatch.
The file ships with the package, so a consumer that pins a commit gets the cases
that match the code and tables it pinned. Version 0.2.0 added the vectors and
`delta_bounds`; version 0.3.0 adds the table index, `table_for` and `v2.json`.
No weight table or estimate changed in either. Version 0.4.0
adds table `2026-12-27`; no released table or index entry changed.

## Run the kit

`kit/blocks.py` drives the workload, `kit/normalize.py` turns its output into a
run folder, `kit/fit.py` and `kit/intervals.py` analyze it, and
`kit/build_table.py` writes the table. `kit/tick_factors.py` compares a new
model with an older one from work already done, at no cost. Warning: a full table costs real
allowance and API-priced dollars (the second run cost about $96 and moved the
all-models meter about 8 points). Read [docs/method.md](docs/method.md) first.
The fit needs `pip install ".[fit]"`. The committed runs are in `data/`.

## Limits

One account, contexts under 200k tokens, Fable rows measured during
a launch offer, and several rows are stand-ins. The Opus cache-read weight is
known to be too high, by at least 1.5 times. See [docs/limits.md](docs/limits.md).

## License

Apache-2.0. See [LICENSE](LICENSE).
