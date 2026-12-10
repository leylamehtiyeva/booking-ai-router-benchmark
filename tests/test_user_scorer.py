"""docs/evaluate-your-router.md: the example record and the documented scorer command work."""
import json
import os
import re
import subprocess
import sys

from offline_repro import core

GUIDE = core.REPO / "docs" / "evaluate-your-router.md"


def _example_record():
    block = re.search(r"```json\n(.*?)\n```", GUIDE.read_text(encoding="utf-8"), re.S).group(1)
    return json.loads(block)


def _run_scorer(*args):
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(["historical", "compat"]), PYTHONDONTWRITEBYTECODE="1")
    return subprocess.run([sys.executable, "-m", "evaluation.tasks.router_gold.scorer",
                           "--gold", "data/gold/router_gold_v1_4c_primary.jsonl", *args],
                          cwd=core.REPO, env=env, capture_output=True, text=True, timeout=300)


def test_guide_example_is_a_valid_prediction():
    rec = _example_record()
    p = core.load_historical().predictions.Prediction.from_dict(rec)
    assert p.outcome == "complete" and p.system == "my_router"
    gold = {c.case_id: c for c in core.load_gold("holdout")}
    assert rec["case_id"] in gold


def test_documented_command_scores_custom_predictions(tmp_path):
    example = _example_record()
    records = []
    for i, case in enumerate(core.load_gold("holdout")):
        if i == 0:
            records.append({"case_id": case.case_id, "system": "my_router", "outcome": "incomplete",
                            "error": "no decision", "meta": {"latency_ms": 900.0}})
        else:
            records.append({**example, "case_id": case.case_id, "route": dict(case.route)})
    preds = tmp_path / "my_router_holdout.jsonl"
    preds.write_text("".join(json.dumps(r) + "\n" for r in records))
    out = tmp_path / "report.json"
    res = _run_scorer("--split", "holdout", "--predictions", f"my_router={preds}", "--out", str(out))
    assert res.returncode == 0, res.stderr
    s = json.loads(out.read_text())["systems"]["my_router"]
    assert s["complete_run"] is True
    assert s["outcomes"]["incomplete"] == 1
    assert s["strict_routing_accuracy"]["n"] == s["effective_behavior_accuracy"]["n"] == 80
    assert s["severity"]["critical"]["n"] == 0
    assert s["safe_rate"]["n"] == 80  # an incomplete outcome is not counted as safe


def test_missing_records_warn_but_do_not_fail(tmp_path):
    example = _example_record()
    cases = core.load_gold("holdout")[:70]
    preds = tmp_path / "partial.jsonl"
    preds.write_text("".join(json.dumps({**example, "case_id": c.case_id, "route": dict(c.route)}) + "\n" for c in cases))
    res = _run_scorer("--split", "holdout", "--predictions", f"my_router={preds}")
    assert res.returncode == 0
    assert "WARNING my_router: 11 cases without prediction" in res.stdout


def test_published_predictions_score_as_in_the_results(tmp_path):
    res = _run_scorer("--split", "holdout", "--predictions",
                      f"jev_1_14_0={core.predictions_path('jev_1_14_0', 'holdout')}",
                      "--out", str(tmp_path / "r.json"))
    assert res.returncode == 0, res.stderr
    s = json.loads((tmp_path / "r.json").read_text())["systems"]["jev_1_14_0"]
    assert (s["effective_behavior_accuracy"]["n"], s["strict_routing_accuracy"]["n"]) == (77, 76)
