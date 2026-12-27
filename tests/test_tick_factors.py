import json
from pathlib import Path

import pytest

from kit import build_table as bt
from kit import tick_factors as tf
from usage_weights import TOKEN_TYPES, load_table

ROOT = Path(__file__).resolve().parent.parent
RUN = ROOT / "data" / "2026-12-24-evals"


def _factors():
    return json.loads((RUN / "factors.json").read_text(encoding="utf-8"))


def _doc(f_opus, f_sonnet, f_other, share=0.5):
    rows = []
    for i in range(24):
        p = {"opus_eval": 0.4 + 0.05 * (i % 7), "sonnet_eval": 0.3 + 0.07 * (i % 5),
             "other_logged": 0.1 * (i % 3), "rest_eval": 0.02 * (i % 4)}
        moved = f_opus * p["opus_eval"] + f_sonnet * p["sonnet_eval"] + f_other * p["other_logged"] + p["rest_eval"]
        rows.append({"day": "2026-12-24", "meter_points": moved * share, "excluded": None, "prior_points": p})
    return {"run": "r", "prior": "p", "priced_as": {}, "rate_share": share, "intervals": rows}


def test_known_factors_are_recovered_at_either_share():
    for share in (0.5, 1.0):
        got = tf.compute(_doc(0.9, 1.1, 0.7, share))["models"]
        assert got["claude-opus-5-6"]["point"] == pytest.approx(0.9)
        assert got["claude-sonnet-5-6"]["point"] == pytest.approx(1.1)


def test_an_excluded_interval_does_not_feed_the_fit():
    doc = _doc(0.9, 1.1, 0.7)
    doc["intervals"].append({**doc["intervals"][0], "meter_points": 50, "excluded": "known work with no token log"})
    assert tf.compute(doc)["models"]["claude-opus-5-6"]["point"] == pytest.approx(0.9)


def test_the_committed_factors_come_from_the_committed_intervals():
    got = tf.compute(json.loads((RUN / "intervals.json").read_text(encoding="utf-8")))
    want = _factors()
    assert got["variants"]["used"]["intervals"] == want["variants"]["used"]["intervals"] == 48
    for name, fit in want["variants"].items():
        for group, row in fit["factors"].items():
            assert got["variants"][name]["factors"][group] == pytest.approx(row, abs=2e-4)
    for model, row in want["models"].items():
        assert got["models"][model] == pytest.approx(row, abs=2e-4)


def test_2026_12_27_rebuilds_byte_for_byte():
    built = bt.dumps(bt.extend_table("2026-12-27", load_table("2026-11-20"), _factors()))
    assert built == (ROOT / "usage_weights" / "data" / "weights" / "2026-12-27.json").read_text(encoding="utf-8")


def test_2026_12_27_only_adds_rows():
    old, new = load_table("2026-11-20"), load_table("2026-12-27")
    rows = dict(new["meters"]["all_models"]["models"])
    f = _factors()
    for model, older in f["priced_as"].items():
        row = rows.pop(model)
        for t in TOKEN_TYPES:
            assert row[t]["point"] == old["meters"]["all_models"]["models"][older][t]["point"] * f["models"][model]["point"]
            assert row[t]["basis"] == ("joint" if t in ("output", "cache_write_1h") else "assumed")
    assert rows == old["meters"]["all_models"]["models"]
    assert new["meters"]["fable"] == old["meters"]["fable"]


def test_extend_refuses_the_wrong_base_or_a_row_it_has():
    with pytest.raises(ValueError, match="fitted against"):
        bt.extend_table("x", load_table("atlas-2026-10-29"), _factors())
    with pytest.raises(ValueError, match="already has a row"):
        bt.extend_table("x", {**load_table("2026-12-27"), "id": "2026-11-20"}, _factors())
