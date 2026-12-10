"""Build results/expected_results.json from the historical reports (NEW publication tooling).

Every expected value is COPIED from a historical report; nothing is recomputed here.
Sources (verified in the pre-publication audits):
  * results/historical/v1_4c_rev2_rescoring.json   - routing values on V1.4c rev2 gold
  * latency_cost.json (historical, NOT shipped: it contains local absolute paths) - latency and cost
  * results/historical/score_report_v1_4/*.json   - frozen per-run reports on V1.4 gold

Usage:
  python tools/build_expected_results.py --latency-cost /path/to/latency_cost.json [--out results/expected_results.json]
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SYSTEMS = ("jev_1_14_0", "gemini_2_5_flash", "gemini_3_5_flash_lite")
SPLIT_SECTION = {"dev": "dev58_corrected", "holdout": "holdout81"}
ROUTING = {  # public metric -> key in v1_4c_rev2_rescoring.json
    "action_accuracy_literal": "action", "strict_accuracy": "strict", "effective_accuracy": "effective",
    "critical_errors": "critical", "major_errors": "major", "incomplete": "incomplete",
}
FROZEN_REPORT = {  # system -> (score_report file prefix, system key inside the report)
    "jev_1_14_0": ("gemini_vs_jev_v1.4", "jev"),
    "gemini_2_5_flash": ("gemini_vs_jev_v1.4", "gemini"),
    "gemini_3_5_flash_lite": ("gemini_3_5_flash_lite_v1.4", "gemini"),
}
LATENCY_COST_LOGICAL = "eval_runs:router_latency_cost_v1_4c_rev2/latency_cost.json"


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--latency-cost", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=REPO / "results" / "expected_results.json")
    args = ap.parse_args()

    resc_path = REPO / "results/historical/v1_4c_rev2_rescoring.json"
    resc = json.loads(resc_path.read_text())
    lc = json.loads(args.latency_cost.read_text())
    resc_src = {"file": "results/historical/v1_4c_rev2_rescoring.json", "sha256": sha256(resc_path)}
    lc_src = {"file": LATENCY_COST_LOGICAL, "sha256": sha256(args.latency_cost), "shipped": False}

    out = []
    for split, section in SPLIT_SECTION.items():
        for system in SYSTEMS:
            h = resc[section][system]
            for metric, key in ROUTING.items():
                v = h[key]
                exp = {"n": v["n"], "of": v["of"]} if metric.endswith("accuracy") or metric.endswith("literal") else v["n"]
                out.append({"suite": "primary", "gold": "v1_4c", "system": system, "split": split, "metric": metric,
                            "expected": exp, "comparison": "exact",
                            "source": {**resc_src, "pointer": f"{section}.{system}.{key}"},
                            "method": "frozen scorer on V1.4c rev2 gold" if metric != "action_accuracy_literal"
                                      else "literal action match (definition in results/historical/action_accuracy.json)"})
            e = lc[f"{system}/{split}"]
            for metric, key, comp in (("latency_p50_ms", "p50_ms", "exact"), ("latency_p95_ms", "p95_ms", "exact"),
                                      ("estimated_cost_per_1k_recorded_usd", "cost_per_1k_usd", "round4")):
                out.append({"suite": "primary", "gold": "v1_4c", "system": system, "split": split, "metric": metric,
                            "expected": e[key], "comparison": comp,
                            "source": {**lc_src, "pointer": f"{system}/{split}.{key}"},
                            "method": "telemetry.percentile over meta.latency_ms" if "latency" in metric
                                      else "sum(meta.cost_usd) / n * 1000 (aggregate of stored per-call estimates)"})
            sens = lc["_sensitivity_no_cache"].get(f"{system}/{split}", {})
            if "no_cache_per_1k" in sens:
                exp, ptr, method = sens["no_cache_per_1k"], f"_sensitivity_no_cache.{system}/{split}.no_cache_per_1k", \
                    "sum(input_tokens*input_rate + output_tokens*output_rate)/1e6 / n * 1000"
            else:
                # Jev: no cached tokens and free output, so the no-cache estimate equals the recorded one.
                assert e["usage_totals"]["billable_cached_input_tokens"] == 0
                exp, ptr = e["cost_per_1k_usd"], f"{system}/{split}.cost_per_1k_usd (usage_totals.billable_cached_input_tokens == 0)"
                method = "identity with recorded cost: no cached input, output free (historical Jev pricing)"
            out.append({"suite": "primary", "gold": "v1_4c", "system": system, "split": split,
                        "metric": "estimated_cost_per_1k_no_cache_usd", "expected": exp, "comparison": "round4",
                        "source": {**lc_src, "pointer": ptr}, "method": method})

    for system, (prefix, key) in FROZEN_REPORT.items():
        for split in ("dev", "holdout"):
            p = REPO / f"results/historical/score_report_v1_4/{prefix}_{split}.json"
            s = json.loads(p.read_text())["systems"][key]
            src = {"file": str(p.relative_to(REPO)), "sha256": sha256(p)}
            vals = {
                "strict_accuracy": ({"n": s["strict_routing_accuracy"]["n"], "of": s["strict_routing_accuracy"]["of"]}, "strict_routing_accuracy"),
                "effective_accuracy": ({"n": s["effective_behavior_accuracy"]["n"], "of": s["effective_behavior_accuracy"]["of"]}, "effective_behavior_accuracy"),
                "critical_errors": (s["severity"]["critical"]["n"], "severity.critical"),
                "major_errors": (s["severity"]["major"]["n"], "severity.major"),
                "minor_errors": (s["severity"]["minor"]["n"], "severity.minor"),
                "incomplete": (s["outcomes"]["incomplete"], "outcomes.incomplete"),
                "frozen_action_correct": ({"n": s["strict"]["action_accuracy"]["n"], "of": s["strict"]["action_accuracy"]["of"]}, "strict.action_accuracy"),
            }
            for metric, (exp, ptr) in vals.items():
                out.append({"suite": "frozen_v1_4", "gold": "v1_4", "system": system, "split": split, "metric": metric,
                            "expected": exp, "comparison": "exact", "source": {**src, "pointer": f"systems.{key}.{ptr}"},
                            "method": "frozen scorer on V1.4 gold (the gold used at run time)"})
    for i, a in enumerate(out, 1):
        a["id"] = f"A{i:03d}"
    doc = {
        "schema_version": 1,
        "description": "Expected historical values for offline reproduction. Values are copied from the historical "
                       "reports named in 'source'; none is recomputed by this file's builder.",
        "suites": {
            "primary": "final V1.4c rev2 values: 6 routing metrics + p50/p95 latency + recorded and no-cache "
                       "estimated cost, per system and split (10 x 3 x 2 = 60 assertions)",
            "frozen_v1_4": "consistency with the frozen per-run score reports on V1.4 gold "
                           "(7 metrics x 3 systems x 2 splits = 42 assertions)",
        },
        "comparisons": {"exact": "equality (integers, n/of pairs, latency milliseconds as stored)",
                        "round4": "equality after rounding to 4 decimals (the historical report stores 4 decimals)"},
        "assertions": [dict(sorted(a.items())) for a in out],
    }
    args.out.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(out)} assertions -> {args.out.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
