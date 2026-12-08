import json
from pathlib import Path

import pytest

from usage_weights import vectors
from usage_weights.__main__ import main


def test_packaged_vectors_pass():
    count, failures = vectors.run_vectors("v1")
    assert failures == []
    assert count >= 30


def test_ids_cover_every_fn_and_start_with_it():
    doc = vectors.load_vectors("v1")
    assert {c["fn"] for c in doc["cases"]} == set(vectors.FUNCTIONS)


def _write(tmp_path, cases):
    path = tmp_path / "v.json"
    path.write_text(json.dumps({"schema": 1, "cases": cases}), encoding="utf-8")
    return str(path)


def test_a_wrong_expectation_fails_by_id(tmp_path, capsys):
    cases = vectors.load_vectors("v1")["cases"]
    bad = next(c for c in cases if c["id"] == "reading_bounds.cli")
    bad["expect"] = [63, 65]
    assert main(["vectors", _write(tmp_path, cases)]) == 1
    captured = capsys.readouterr()
    assert "reading_bounds.cli" in captured.out
    assert "FAIL reading_bounds.cli" in captured.err


def test_an_error_that_does_not_happen_fails(tmp_path):
    case = {"id": "reading_bounds.x", "fn": "reading_bounds", "input": {"percent": 1, "reader": "cli"},
            "expect": {"error": "ValueError"}}
    count, failures = vectors.run_vectors(_write(tmp_path, [case]))
    assert count == 1 and [i for i, _ in failures] == ["reading_bounds.x"]


def test_an_unexpected_error_fails(tmp_path):
    case = {"id": "reading_bounds.x", "fn": "reading_bounds", "input": {"percent": 1, "reader": "nope"},
            "expect": [1, 2]}
    _, failures = vectors.run_vectors(_write(tmp_path, [case]))
    assert [i for i, _ in failures] == ["reading_bounds.x"]


def test_a_changed_weight_fails_the_estimate_vectors(monkeypatch):
    real = vectors.load_table

    def broken(name):
        table = real(name)
        row = table["meters"]["all_models"]["models"]["claude-opus-5-5"]["output"]
        row["point"] = row["point"] * 1.01
        return table

    monkeypatch.setattr(vectors, "load_table", broken)
    _, failures = vectors.run_vectors("v1")
    assert failures and all(i.startswith("estimate.") for i, _ in failures)


@pytest.mark.parametrize("case, why", [
    ({"id": "estimate.a", "fn": "estimate", "input": {}, "expect": 1, "extra": 1}, "exactly"),
    ({"id": "estimate.a", "fn": "nope", "input": {}, "expect": 1}, "unknown fn"),
    ({"id": "a", "fn": "estimate", "input": {}, "expect": 1}, "must start with"),
])
def test_malformed_files_are_refused(tmp_path, case, why):
    with pytest.raises(ValueError, match=why):
        vectors.load_vectors(_write(tmp_path, [case]))


def test_duplicate_ids_are_refused(tmp_path):
    case = {"id": "reading_bounds.a", "fn": "reading_bounds", "input": {}, "expect": 1}
    with pytest.raises(ValueError, match="duplicate"):
        vectors.load_vectors(_write(tmp_path, [case, case]))


def test_the_vector_data_ships_as_package_data():
    import tomllib
    with open(Path(__file__).resolve().parent.parent / "pyproject.toml", "rb") as fh:
        data = tomllib.load(fh)["tool"]["setuptools"]["package-data"]["usage_weights"]
    assert "data/vectors/*.json" in data
