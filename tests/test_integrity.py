"""Integrity checks: manifest hashes, historical byte identity, tamper detection."""
import copy
import json

from scripts import verify_integrity as vi


def _manifest():
    return json.loads((vi.REPO / "MANIFEST.json").read_text())


def test_integrity_passes():
    assert vi.main([]) == 0


def test_historical_entries_are_byte_identical():
    for e in _manifest()["files"]:
        if e["category"] == "historical":
            assert e["original_sha256"] == e["sha256"]


def test_tampered_hash_is_detected():
    m = copy.deepcopy(_manifest())
    m["files"][0]["sha256"] = "0" * 64
    errors = vi.check_manifest(m)
    assert any("mismatch" in e for e in errors)


def test_missing_listed_file_is_detected():
    m = copy.deepcopy(_manifest())
    m["files"].append({"path": "data/does_not_exist.jsonl", "category": "new", "sha256": "0" * 64, "bytes": 0})
    assert any("missing file" in e for e in vi.check_manifest(m))


def test_derived_sources_are_recorded():
    for e in _manifest()["files"]:
        if e["category"] == "derived":
            assert e["sources"] and all("sha256" in s for s in e["sources"])
            assert e["transformation"]
