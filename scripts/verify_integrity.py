"""Integrity verification of the offline benchmark candidate (NEW publication code).

    python scripts/verify_integrity.py               # manifest, dataset, predictions
    python scripts/verify_integrity.py --with-results  # also run every expected-value assertion

Checks:
  * every file listed in MANIFEST.json exists with the recorded SHA-256 and size;
  * historical files are byte-identical to their recorded original SHA-256;
  * derived files record their source SHA-256; in-repo sources are re-hashed;
  * no unlisted files (except caches);
  * gold: 139 cases = 58 dev + 81 holdout, unique ids, required fields;
  * predictions: exact case coverage per split, unique ids, required fields, valid metadata
    values (finite non-negative latency and cost, non-negative integer token counts) and the
    exact system label and model id of each historical system;
  * --with-results: the expected-results file has the standard composition (102 assertions)
    and every assertion matches.
Exit code 0 if everything passes, 1 otherwise. Python-level network connections are blocked
while it runs (offline_repro.core.offline_guard; not an operating-system sandbox).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from offline_repro import core  # noqa: E402  (no side effects on import)

IGNORED_PARTS = {"__pycache__", ".pytest_cache", ".venv", ".git"}
GOLD_REQUIRED = ("case_id", "partition", "primary_category", "router_input", "gold")
GOLD_ROUTE_REQUIRED = ("route", "scored_fields", "alternatives", "action_any_of")
EXPECTED_COUNTS = {"total": 139, "dev": 58, "holdout": 81}


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def check_manifest(manifest: dict) -> list[str]:
    errors = []
    listed = set()
    for e in manifest["files"]:
        p = REPO / e["path"]
        listed.add(e["path"])
        if not p.is_file():
            errors.append(f"missing file {e['path']}")
            continue
        if sha256(p) != e["sha256"] or p.stat().st_size != e["bytes"]:
            errors.append(f"hash/size mismatch {e['path']}")
        if e["category"] == "historical" and e.get("original_sha256") != e["sha256"]:
            errors.append(f"historical file not byte-identical to original: {e['path']}")
        if e["category"] == "derived":
            for src in e.get("sources", []):
                if src.get("in_repo") and sha256(REPO / src["path"]) != src["sha256"]:
                    errors.append(f"derived source changed: {src['path']} (for {e['path']})")
    for p in REPO.rglob("*"):
        rel = p.relative_to(REPO).as_posix()
        if p.is_file() and not (IGNORED_PARTS & set(p.relative_to(REPO).parts)) and rel != "MANIFEST.json" and rel not in listed:
            errors.append(f"unlisted file {rel}")
    return errors


def check_gold() -> list[str]:
    errors = []
    rows = [json.loads(l) for l in core.GOLD["v1_4c"].read_text(encoding="utf-8").splitlines() if l.strip()]
    ids = [r.get("case_id") for r in rows]
    counts = {"total": len(rows), "dev": sum(r.get("partition") == "dev" for r in rows),
              "holdout": sum(r.get("partition") == "holdout" for r in rows)}
    if counts != EXPECTED_COUNTS:
        errors.append(f"gold counts {counts} != {EXPECTED_COUNTS}")
    if len(set(ids)) != len(ids):
        errors.append("duplicate gold case ids")
    for r in rows:
        miss = [k for k in GOLD_REQUIRED if k not in r] + [f"gold.{k}" for k in GOLD_ROUTE_REQUIRED if k not in r.get("gold", {})]
        if miss:
            errors.append(f"{r.get('case_id')}: missing {miss}")
    return errors


def check_predictions() -> list[str]:
    errors = []
    for split in core.SPLITS:
        cases = core.load_gold(split)
        for system in core.SYSTEMS:
            try:
                core.load_system_predictions(system, split, cases)
            except (core.CoverageError, Exception) as exc:  # noqa: BLE001 - report every failure
                errors.append(f"{system}/{split}: {exc}")
    return errors


def check_results() -> list[str]:
    """Every assertion of the standard set must be checked and match; checking none is a failure."""
    try:
        expected = core.load_expected()
        core.check_expected_composition(expected)
        rows = core.check(expected)
    except (core.CoverageError, core.ExpectedResultsError) as exc:
        return [str(exc)]
    errors = [f"{r['id']} {r['system']} {r['split']} {r['metric']}: expected {r['expected']} got {r['actual']}"
              for r in rows if r["status"] != "MATCH"]
    if len(rows) != core.expected_count():
        errors.append(f"{len(rows)} assertions checked, expected {core.expected_count()}")
    return errors


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Integrity verification (offline).")
    ap.add_argument("--with-results", action="store_true", help="also run every expected-value assertion")
    args = ap.parse_args(argv)
    with core.offline_guard():
        manifest = json.loads((REPO / "MANIFEST.json").read_text(encoding="utf-8"))
        sections = {"manifest": check_manifest(manifest), "gold": check_gold(), "predictions": check_predictions()}
        if args.with_results:
            sections["results"] = check_results()
    for name, errs in sections.items():
        print(f"{name:12} {'OK' if not errs else 'FAIL'}" + ("" if not errs else ""))
        for e in errs:
            print(f"   - {e}")
    n_files = len(manifest["files"])
    print(f"manifest files: {n_files}")
    return 1 if any(sections.values()) else 0


if __name__ == "__main__":
    raise SystemExit(main())
