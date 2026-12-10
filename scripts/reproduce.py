"""Offline reproduction of the historical benchmark metrics (NEW publication code).

    python scripts/reproduce.py                 # all suites, all systems (102 assertions)
    python scripts/reproduce.py --suite primary
    python scripts/reproduce.py --exclude-system jev_1_14_0
    python scripts/reproduce.py --json out.json

Exit codes: 0 all assertions match; 1 at least one mismatch; 2 data, coverage or selection
error (including a selection that contains no assertions; argparse errors also exit with 2).
No network access, no API keys, no model calls: the script recomputes metrics from saved
predictions with the unmodified historical scorer (see docs/methodology.md). While it runs,
Python-level network connections are blocked (offline_repro.core.offline_guard; an in-process
safeguard, not an operating-system sandbox).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from offline_repro import core  # noqa: E402  (no side effects on import)


def fmt(v):
    if isinstance(v, dict):
        return f"{v['n']}/{v['of']}"
    if isinstance(v, float):
        return f"{v:.4f}"
    return str(v)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--suite", choices=("primary", "frozen_v1_4", "all"), default="all")
    ap.add_argument("--exclude-system", action="append", default=[], choices=sorted(core.SYSTEMS))
    ap.add_argument("--json", type=Path, help="write all comparison rows to this file")
    args = ap.parse_args(argv)
    excluded = tuple(dict.fromkeys(args.exclude_system))
    if set(excluded) >= set(core.SYSTEMS):
        ap.error("all systems are excluded; nothing would be checked")
    suites = core.SUITES if args.suite == "all" else (args.suite,)
    with core.offline_guard():
        try:
            expected = core.load_expected()
            core.check_expected_composition(expected)
            rows = core.check(expected, suites=suites, exclude_systems=excluded)
            want = core.expected_count(suites, excluded)
            if len(rows) != want:
                raise core.ExpectedResultsError(f"{len(rows)} assertions checked, expected {want} for this selection")
        except (core.CoverageError, core.ExpectedResultsError) as exc:
            print(f"DATA ERROR: {exc}", file=sys.stderr)
            return 2
    width = max(len(r["metric"]) for r in rows)
    current = None
    for r in rows:
        if (r["suite"], r["split"]) != current:
            current = (r["suite"], r["split"])
            print(f"\n[{r['suite']}] split={r['split']}")
        print(f"  {r['id']} {r['system']:22} {r['metric']:{width}}  expected={fmt(r['expected']):>10}  "
              f"actual={fmt(r['actual']):>10}  {r['status']}")
    bad = [r for r in rows if r["status"] != "MATCH"]
    by_suite = {s: sum(1 for r in rows if r["suite"] == s) for s in suites}
    print(f"\nassertions checked: {len(rows)} {by_suite}; mismatches: {len(bad)}")
    if excluded:
        print(f"excluded systems (not checked): {list(excluded)}")
    if args.json:
        args.json.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
