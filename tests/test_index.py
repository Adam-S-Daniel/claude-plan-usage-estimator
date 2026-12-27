import copy
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

import usage_weights
from usage_weights import load_index, table_for, validate_index
from usage_weights.table import list_tables

ROOT = Path(__file__).resolve().parent.parent


def _entry(tid="2026-11-20", effective="2026-01-01T00:00:00Z", rate=12.35):
    return {"id": tid, "effective": effective, "usd_per_point": rate}


def _index(*entries):
    return {"schema": 1, "tables": list(entries)}


def _written(tmp_path, doc):
    path = tmp_path / "index.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def test_the_packaged_index_lists_its_tables_at_12_35():
    doc = load_index()
    assert [(e["id"], e["usd_per_point"]) for e in doc["tables"]] == [("2026-11-20", 12.35), ("2026-12-27", 12.35)]
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", doc["tables"][0]["effective"])


def test_the_prior_that_never_priced_is_not_listed():
    assert "atlas-2026-10-29" in list_tables()
    assert "atlas-2026-10-29" not in [e["id"] for e in load_index()["tables"]]


def test_list_tables_does_not_pick_up_the_index():
    assert (ROOT / "usage_weights" / "data" / "index.json").is_file()
    assert "index" not in list_tables()
    assert not (ROOT / "usage_weights" / "data" / "weights" / "index.json").exists()


def _instants_on_record():
    """Every `started` and `ended` instant in the committed runs and the committed readings."""
    found = []
    for path in sorted((ROOT / "data").glob("*/*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            for key in ("started", "ended", "at", "ts", "time"):
                if isinstance(row.get(key), str) and re.match(r"\d{4}-\d\d-\d\dT", row[key]):
                    found.append(row[key])
    return found


def test_every_instant_on_record_is_priced_by_2026_11_20():
    instants = _instants_on_record()
    assert len(instants) > 1000
    assert {table_for(i) for i in instants} == {"2026-11-20"}


def test_the_first_effective_precedes_every_instant_on_record():
    first = datetime.fromisoformat(load_index()["tables"][0]["effective"])
    assert first <= min(datetime.fromisoformat(i) for i in _instants_on_record())


def test_the_5_6_table_prices_from_a_weekly_reset_and_never_before():
    assert table_for("2027-01-11T16:59:59Z") == "2026-11-20"
    assert table_for("2027-01-11T17:00:00Z") == "2026-12-27"
    start = datetime.fromisoformat(load_index()["tables"][1]["effective"])
    reset = datetime(2026, 10, 26, 17, tzinfo=timezone.utc)
    assert (start - reset) % timedelta(days=7) == timedelta(0)


def test_table_for_takes_datetimes_and_strings():
    assert table_for(datetime(2026, 12, 9, 12, tzinfo=timezone.utc)) == "2026-11-20"
    assert table_for(datetime(2026, 12, 9, 12, tzinfo=timezone(timedelta(hours=-5)))) == "2026-11-20"
    assert table_for("2026-12-09T12:00:00Z") == "2026-11-20"
    assert table_for("2026-12-09T12:00:00-05:00") == "2026-11-20"


def test_an_instant_before_the_first_effective_is_refused_clearly():
    with pytest.raises(ValueError, match="before the first table's effective 2026-01-01T00:00:00Z"):
        table_for("2025-12-31T23:59:59Z", _index(_entry()))


def test_an_instant_with_no_zone_is_refused():
    with pytest.raises(ValueError, match="no time zone"):
        table_for("2026-12-09T12:00:00")
    with pytest.raises(ValueError, match="no time zone"):
        table_for(datetime(2026, 12, 9, 12))


@pytest.mark.parametrize("bad", ["yesterday", 5, None, True])
def test_a_non_instant_is_refused(bad):
    with pytest.raises(ValueError):
        table_for(bad)


def test_a_later_table_prices_from_its_effective_instant_and_never_before():
    two = _index(_entry("a", "2026-01-01T00:00:00Z"), _entry("b", "2027-01-04T05:00:00Z", 10.0))
    assert table_for("2027-01-04T04:59:59.999999Z", two) == "a"
    assert table_for("2027-01-04T05:00:00Z", two) == "b"
    assert table_for("2026-12-09T12:00:00Z", two) == "a"  # an earlier week keeps its table


def test_the_package_exports_the_index_functions():
    for name in ("table_for", "load_index", "validate_index"):
        assert name in usage_weights.__all__


def test_the_index_ships_as_package_data():
    import tomllib
    with open(ROOT / "pyproject.toml", "rb") as fh:
        data = tomllib.load(fh)["tool"]["setuptools"]["package-data"]["usage_weights"]
    assert "data/index.json" in data


def test_the_version_is_the_pyproject_version():
    import tomllib
    with open(ROOT / "pyproject.toml", "rb") as fh:
        assert tomllib.load(fh)["project"]["version"] == usage_weights.__version__ == "0.4.0"


def test_load_index_by_path(tmp_path):
    assert load_index(_written(tmp_path, _index(_entry())))["tables"][0]["id"] == "2026-11-20"


def _bad(mutate):
    doc = _index(_entry("2026-11-20", "2026-01-01T00:00:00Z"), _entry("atlas-2026-10-29", "2027-01-04T05:00:00Z", 9))
    mutate(doc)
    return doc


@pytest.mark.parametrize("mutate, why", [
    (lambda d: d.update(schema=2), "schema"),
    (lambda d: d.update(tables=[]), "non-empty"),
    (lambda d: d.update(tables="x"), "non-empty"),
    (lambda d: d["tables"].reverse(), "sorted and unique"),
    (lambda d: d["tables"][1].update(effective="2026-01-01T00:00:00Z"), "sorted and unique"),
    (lambda d: d["tables"][1].update(id="2026-11-20"), "duplicate id"),
    (lambda d: d["tables"][1].update(id="2099-01-01"), "no such weight table"),
    (lambda d: d["tables"][1].update(usd_per_point=0), "above zero"),
    (lambda d: d["tables"][1].update(usd_per_point=-3), "above zero"),
    (lambda d: d["tables"][1].update(usd_per_point=float("inf")), "above zero"),
    (lambda d: d["tables"][1].update(usd_per_point="12.35"), "above zero"),
    (lambda d: d["tables"][1].update(usd_per_point=True), "above zero"),
    (lambda d: d["tables"][1].update(effective="2027-01-04T05:00:00+00:00"), "ending in Z"),
    (lambda d: d["tables"][1].update(effective="2027-01-04"), "ending in Z"),
    (lambda d: d["tables"][1].update(effective="soon, Z"), "not an ISO 8601"),
    (lambda d: d["tables"][1].update(note="x"), "needs exactly"),
    (lambda d: d["tables"][1].pop("usd_per_point"), "needs exactly"),
    (lambda d: d["tables"].append("x"), "needs exactly"),
])
def test_validation_failures(mutate, why):
    with pytest.raises(ValueError, match=why):
        validate_index(_bad(mutate))


def test_the_sample_index_used_above_is_valid_before_mutation():
    assert validate_index(_bad(lambda d: None))["tables"][1]["id"] == "atlas-2026-10-29"


def test_a_non_dict_index_is_refused():
    with pytest.raises(ValueError, match="schema"):
        validate_index([])


def test_ids_are_checked_against_the_packaged_tables_only_when_asked():
    doc = _index(_entry("not-a-table"))
    with pytest.raises(ValueError, match="no such weight table"):
        validate_index(doc)
    assert validate_index(copy.deepcopy(doc), check_ids=False) is not None


def test_a_bad_index_file_is_refused_when_loaded(tmp_path):
    with pytest.raises(ValueError, match="above zero"):
        load_index(_written(tmp_path, _index(_entry(rate=0))))
