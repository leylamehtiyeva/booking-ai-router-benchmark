"""Metadata value checks, empty or incomplete assertion selections, and CLI argument errors."""
import copy
import json

import pytest

from offline_repro import core
from scripts import reproduce
from scripts import verify_integrity as vi

SRC = core.predictions_path("gemini_2_5_flash", "dev")
SPEC = core.SYSTEMS["gemini_2_5_flash"]


def _records():
    return [json.loads(l) for l in SRC.read_text().splitlines() if l.strip()]


def _write(tmp_path, records):
    p = tmp_path / "preds.jsonl"
    p.write_text("".join(json.dumps(r) + "\n" for r in records))
    return p


def _load(tmp_path, records, **expected):
    return core.load_predictions_checked(_write(tmp_path, records), core.load_gold("dev"), **expected)


# ----------------------------------------------------------------------------- A1: metadata values

BAD_META = [
    ("latency_ms", -1.0), ("latency_ms", float("nan")), ("latency_ms", float("inf")), ("latency_ms", "812"),
    ("latency_ms", True), ("latency_ms", None),
    ("cost_usd", -0.0001), ("cost_usd", float("nan")), ("cost_usd", "0.001"), ("cost_usd", False),
    ("input_tokens", -1), ("input_tokens", 1.5), ("input_tokens", True), ("input_tokens", "120"),
    ("output_tokens", -5), ("output_tokens", None), ("output_tokens", 10.0),
    ("model_requested", ""), ("model_requested", "   "), ("model_requested", None), ("model_requested", 3),
    ("model_served", ""), ("model_served", ["gemini-2.5-flash"]),
]


@pytest.mark.parametrize("field,value", BAD_META, ids=[f"{f}={v!r}" for f, v in BAD_META])
def test_invalid_meta_value_is_rejected_with_case_and_field(tmp_path, field, value):
    recs = _records()
    recs[3]["meta"][field] = value
    cid = recs[3]["case_id"]
    with pytest.raises(core.CoverageError) as exc:
        _load(tmp_path, recs)
    assert f"{cid}: meta.{field}" in str(exc.value)


@pytest.mark.parametrize("value", ["", "  ", None, 7])
def test_invalid_system_label_is_rejected(tmp_path, value):
    recs = [dict(r, system=value) for r in _records()]
    with pytest.raises(core.CoverageError, match=f"{recs[0]['case_id']}: system must be a non-empty string"):
        _load(tmp_path, recs)


def test_non_object_meta_is_rejected(tmp_path):
    recs = _records()
    recs[0]["meta"] = ["latency_ms"]
    with pytest.raises(core.CoverageError, match=f"{recs[0]['case_id']}: meta must be an object"):
        _load(tmp_path, recs)


def test_custom_system_and_model_are_accepted_without_expectations(tmp_path):
    """Predictions of another router keep their own system label and model ids."""
    recs = _records()
    for r in recs:
        r["system"] = "my_router"
        r["meta"]["model_requested"] = r["meta"]["model_served"] = "my-model-0.1"
    assert len(_load(tmp_path, recs)) == 58
    assert len(_load(tmp_path, recs, expected_system="my_router", expected_model="my-model-0.1")) == 58


def test_expected_system_and_model_must_match_exactly(tmp_path):
    recs = _records()
    recs[0]["system"] = "jev"
    recs[1]["meta"]["model_requested"] = "gemini-2.5-pro"
    recs[2]["meta"]["model_served"] = "gemini-2.5-flash-lite"
    with pytest.raises(core.CoverageError) as exc:
        _load(tmp_path, recs, expected_system=SPEC.record_system, expected_model=SPEC.model)
    msg = str(exc.value)
    assert f"{recs[0]['case_id']}: system is 'jev', expected 'gemini'" in msg
    assert f"{recs[1]['case_id']}: meta.model_requested is 'gemini-2.5-pro'" in msg
    assert f"{recs[2]['case_id']}: meta.model_served is 'gemini-2.5-flash-lite'" in msg


def test_all_417_historical_predictions_pass_the_strict_checks():
    n = 0
    for split in core.SPLITS:
        cases = core.load_gold(split)
        for system in core.SYSTEMS:
            n += len(core.load_system_predictions(system, split, cases))
    assert n == 417


# ----------------------------------------------------------------------------- A2: no success without checks

@pytest.mark.parametrize("expected", [{}, {"assertions": []}, {"assertions": None}, []])
def test_empty_expected_results_raise(expected):
    with pytest.raises(core.ExpectedResultsError, match="no assertions"):
        core.check(expected)
    with pytest.raises(core.ExpectedResultsError):
        core.check_expected_composition(expected)


def test_selection_without_assertions_raises():
    exp = core.load_expected()
    only_jev = {"assertions": [a for a in exp["assertions"] if a["system"] == "jev_1_14_0"]}
    with pytest.raises(core.ExpectedResultsError, match="no assertions selected"):
        core.check(only_jev, exclude_systems=("jev_1_14_0",))


def test_unknown_suite_or_system_selection_raises():
    exp = core.load_expected()
    with pytest.raises(core.ExpectedResultsError, match="suite"):
        core.check(exp, suites=("primary_v2",))
    with pytest.raises(core.ExpectedResultsError, match="suite"):
        core.check(exp, suites=())
    with pytest.raises(core.ExpectedResultsError, match="unknown systems"):
        core.check(exp, exclude_systems=("jev_1_14",))


def test_partial_selection_is_still_allowed():
    rows = core.check(core.load_expected(), suites=("primary",),
                      exclude_systems=("jev_1_14_0", "gemini_2_5_flash"))
    assert len(rows) == core.expected_count(("primary",), ("jev_1_14_0", "gemini_2_5_flash")) == 20
    assert {r["system"] for r in rows} == {"gemini_3_5_flash_lite"}
    assert all(r["status"] == "MATCH" for r in rows)


def test_standard_composition_is_102():
    core.check_expected_composition(core.load_expected())
    assert core.expected_count() == 102
    assert core.expected_count(("primary",)) == 60 and core.expected_count(("frozen_v1_4",)) == 42


def test_incomplete_or_duplicated_composition_raises():
    exp = core.load_expected()
    fewer = copy.deepcopy(exp)
    fewer["assertions"].pop()
    with pytest.raises(core.ExpectedResultsError, match="unexpected composition"):
        core.check_expected_composition(fewer)
    dup = copy.deepcopy(exp)
    dup["assertions"].append(copy.deepcopy(dup["assertions"][0]))
    with pytest.raises(core.ExpectedResultsError, match="duplicate assertion ids"):
        core.check_expected_composition(dup)


def _use_expected(monkeypatch, tmp_path, expected):
    p = tmp_path / "expected.json"
    p.write_text(json.dumps(expected))
    monkeypatch.setattr(core, "load_expected", lambda path=p: json.loads(p.read_text()))


@pytest.mark.parametrize("variant", ["empty", "missing_one"])
def test_reproduce_fails_on_empty_or_incomplete_expected(monkeypatch, tmp_path, capsys, variant):
    exp = core.load_expected()
    if variant == "empty":
        exp["assertions"] = []
    else:
        exp["assertions"] = [a for a in exp["assertions"] if a["id"] != "A001"]
    _use_expected(monkeypatch, tmp_path, exp)
    assert reproduce.main(["--suite", "primary"]) == 2
    assert "DATA ERROR" in capsys.readouterr().err


def test_verify_integrity_fails_on_empty_expected(monkeypatch, tmp_path):
    _use_expected(monkeypatch, tmp_path, {"assertions": []})
    errors = vi.check_results()
    assert errors and "no assertions" in errors[0]


# ----------------------------------------------------------------------------- A3: CLI argument errors

def test_excluding_every_system_is_an_argument_error(capsys):
    args = []
    for s in core.SYSTEMS:
        args += ["--exclude-system", s]
    with pytest.raises(SystemExit) as exc:
        reproduce.main(args)
    assert exc.value.code == 2
    assert "all systems are excluded" in capsys.readouterr().err


def test_reproduce_single_suite_and_system_exclusion_succeed():
    assert reproduce.main(["--suite", "frozen_v1_4", "--exclude-system", "jev_1_14_0"]) == 0
