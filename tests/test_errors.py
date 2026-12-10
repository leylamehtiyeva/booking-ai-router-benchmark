"""Failure modes: missing, duplicate, unknown records, missing fields, wrong expected values."""
import json
import shutil

import pytest

from offline_repro import core

SRC = core.predictions_path("gemini_2_5_flash", "dev")


def _lines():
    return [l for l in SRC.read_text().splitlines() if l.strip()]


def _write(tmp_path, lines):
    p = tmp_path / "preds.jsonl"
    p.write_text("\n".join(lines) + "\n")
    return p


def test_missing_prediction(tmp_path):
    with pytest.raises(core.CoverageError, match="missing predictions"):
        core.load_predictions_checked(_write(tmp_path, _lines()[1:]), core.load_gold("dev"))


def test_duplicate_prediction(tmp_path):
    lines = _lines()
    with pytest.raises(core.CoverageError, match="duplicate case ids"):
        core.load_predictions_checked(_write(tmp_path, lines + [lines[0]]), core.load_gold("dev"))


def test_unknown_case(tmp_path):
    lines = _lines()
    rec = json.loads(lines[0])
    rec["case_id"] = "RG9-UNKNOWN"
    with pytest.raises(core.CoverageError, match="unknown cases"):
        core.load_predictions_checked(_write(tmp_path, lines[1:] + [json.dumps(rec)]), core.load_gold("dev"))


def test_missing_required_meta_field(tmp_path):
    lines = _lines()
    rec = json.loads(lines[0])
    del rec["meta"]["latency_ms"]
    with pytest.raises(core.CoverageError, match="missing meta fields"):
        core.load_predictions_checked(_write(tmp_path, [json.dumps(rec)] + lines[1:]), core.load_gold("dev"))


def test_missing_file(tmp_path):
    with pytest.raises(core.CoverageError, match="missing predictions file"):
        core.load_predictions_checked(tmp_path / "absent.jsonl", core.load_gold("dev"))


def test_incorrect_expected_value_is_reported(tmp_path, monkeypatch):
    exp = core.load_expected()
    target = next(a for a in exp["assertions"] if a["suite"] == "primary" and a["metric"] == "strict_accuracy")
    target["expected"] = {"n": target["expected"]["n"] + 1, "of": target["expected"]["of"]}
    rows = core.check(exp, suites=("primary",))
    bad = [r for r in rows if r["status"] == "MISMATCH"]
    assert [r["id"] for r in bad] == [target["id"]]

    from scripts import reproduce  # noqa: WPS433
    p = tmp_path / "expected.json"
    p.write_text(json.dumps(exp))
    monkeypatch.setattr(core, "EXPECTED", p)
    monkeypatch.setattr(core, "load_expected", lambda path=p: json.loads(p.read_text()))
    assert reproduce.main(["--suite", "primary"]) == 1


def test_coverage_error_exit_code(tmp_path, monkeypatch):
    from scripts import reproduce  # noqa: WPS433
    broken = tmp_path / "dev"
    broken.mkdir()
    shutil.copy(SRC, broken / "gemini_2_5_flash.jsonl")
    (broken / "gemini_2_5_flash.jsonl").write_text("\n".join(_lines()[1:]) + "\n")
    monkeypatch.setattr(core, "predictions_path",
                        lambda system, split: broken / f"{system}.jsonl" if (system, split) == ("gemini_2_5_flash", "dev")
                        else core.DATA / "predictions" / split / f"{system}.jsonl")
    assert reproduce.main(["--suite", "primary"]) == 2
