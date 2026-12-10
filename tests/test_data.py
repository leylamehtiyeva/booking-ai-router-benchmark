"""Gold and prediction loading, counts and coverage."""
import json

from offline_repro import core


def test_gold_counts_and_unique_ids():
    rows = [json.loads(l) for l in core.GOLD["v1_4c"].read_text().splitlines() if l.strip()]
    ids = [r["case_id"] for r in rows]
    assert len(rows) == 139
    assert sum(r["partition"] == "dev" for r in rows) == 58
    assert sum(r["partition"] == "holdout" for r in rows) == 81
    assert len(set(ids)) == 139


def test_gold_sources():
    rows = [json.loads(l) for l in core.GOLD["v1_4c"].read_text().splitlines() if l.strip()]
    kinds = [r["source"]["kind"] for r in rows]
    assert kinds.count("taskmaster2_hotels") == 112
    assert kinds.count("synthetic") == 27


def test_frozen_loader_split_sizes():
    assert len(core.load_gold("dev")) == 58
    assert len(core.load_gold("holdout")) == 81


def test_predictions_cover_each_split_exactly():
    for split in core.SPLITS:
        cases = core.load_gold(split)
        for system in core.SYSTEMS:
            preds = core.load_predictions_checked(core.predictions_path(system, split), cases)
            assert len(preds) == len(cases)
            assert {p.case_id for p in preds} == {c.case_id for c in cases}


def test_predictions_models_match_system():
    for split in core.SPLITS:
        cases = core.load_gold(split)
        for system, (model, _kind) in core.SYSTEMS.items():
            for p in core.load_predictions_checked(core.predictions_path(system, split), cases):
                assert p.meta["model_requested"] == model
                assert p.meta["model_served"] == model
