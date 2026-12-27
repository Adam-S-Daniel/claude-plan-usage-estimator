#!/usr/bin/env python3
"""How a new model's tokens move the meter, as a factor on an older model's weights.

Usage: tick_factors.py INTERVALS_JSON [--out FACTORS_JSON]

Each interval runs between two meter ticks, so the meter moved a known number
of points in it. `prior_points` are the points its tokens come to with the new
models priced as the older ones, in four groups: Opus eval runs, Sonnet eval
runs, the eval runs' other models, and everything else logged. The least
squares fit finds the factors f in
  meter_points / rate_share = f_opus x opus + f_sonnet x sonnet
                              + f_other x other + rest
`f_other` absorbs how well the prior prices ordinary work, so it does not bend
the two factors wanted. Ranges are the 95% bootstrap range over intervals,
widened to hold the `from_dec_24`, `quiet` and `rest_free` fits. See docs/method.md, "Run 3".
Needs numpy.
"""
import argparse
import json

import numpy as np

SEED, DRAWS = 0, 4000
GROUPS = ("opus_eval", "sonnet_eval", "other_logged")
WANTED = {"claude-opus-5-6": 0, "claude-sonnet-5-6": 1}
QUIET_SHARE = 0.3  # of a meter point: most other logged use in a "quiet" interval


def _solve(rows, share, groups=GROUPS):
    a = np.array([[r["prior_points"][g] for g in groups] for r in rows])
    held = [0.0 if "rest_eval" in groups else r["prior_points"]["rest_eval"] for r in rows]
    y = np.array([r["meter_points"] / share - h for r, h in zip(rows, held)])
    f = np.linalg.lstsq(a, y, rcond=None)[0]
    rng = np.random.default_rng(SEED)
    picks = rng.integers(0, len(y), (DRAWS, len(y)))
    boot = np.array([np.linalg.lstsq(a[i], y[i], rcond=None)[0] for i in picks])
    low, high = np.percentile(boot, [2.5, 97.5], axis=0)
    rmse = float(np.sqrt(np.mean((a @ f - y) ** 2))) * share
    return {"intervals": len(y), "rmse_meter_points": round(rmse, 4),
            "factors": {g: [round(float(v), 4) for v in (f[i], low[i], high[i])] for i, g in enumerate(groups)}}


def compute(doc):
    share = doc["rate_share"]
    used = [r for r in doc["intervals"] if r["excluded"] is None]
    fits = {
        "used": _solve(used, share),
        "from_dec_24": _solve([r for r in used if r["day"] >= "2026-12-24"], share),
        "quiet": _solve([r for r in used if r["prior_points"]["other_logged"] * share <= QUIET_SHARE], share),
        "rest_free": _solve(used, share, (*GROUPS, "rest_eval")),
        "with_unexplained_rise": _solve([r for r in doc["intervals"] if r["excluded"] in (None, "unexplained rise")], share),
    }
    models = {}
    for model, i in WANTED.items():
        mine = [fits[k]["factors"][GROUPS[i]] for k in ("used", "from_dec_24", "quiet", "rest_free")]
        models[model] = {"point": mine[0][0], "low": min(m[1] for m in mine), "high": max(m[2] for m in mine)}
    return {"run": doc["run"], "prior": doc["prior"], "priced_as": doc["priced_as"], "rate_share": share,
            "models": models, "variants": fits}


def dumps(obj):
    return json.dumps(obj, indent=1) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("intervals")
    ap.add_argument("--out")
    args = ap.parse_args(argv)
    with open(args.intervals, encoding="utf-8") as fh:
        text = dumps(compute(json.load(fh)))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text)
    print(text, end="")


if __name__ == "__main__":
    main()
