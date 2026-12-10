"""Offline-only execution and dependency closure."""
import importlib.util
import json
import socket
import subprocess
import sys

import pytest

from offline_repro import core

FORBIDDEN = ("google", "litellm", "aiohttp", "dotenv", "fastapi", "streamlit", "apify_client", "openai", "uvicorn",
             "httpx")
ALLOWED_PROJECT = {
    # NEW compatibility layer (five enums only)
    "app", "app.schemas", "app.schemas.conversation_route",
    # historical, byte-identical
    "evaluation", "evaluation.tasks", "evaluation.tasks.router_gold", "evaluation.tasks.router_gold.scorer",
    "evaluation.tasks.router_gold.contract", "evaluation.tasks.router_gold.predictions",
}


def test_network_is_blocked():
    with pytest.raises(core.OfflineViolation):
        socket.create_connection(("example.com", 443), timeout=1)
    with pytest.raises(core.OfflineViolation):
        socket.getaddrinfo("example.com", 443)


def test_no_forbidden_or_live_modules_after_full_run():
    core.check(core.load_expected())
    loaded = {m.split(".")[0] for m in sys.modules}
    assert not (loaded & set(FORBIDDEN)), loaded & set(FORBIDDEN)
    project = {m for m in sys.modules if m.split(".")[0] in ("app", "evaluation")}
    assert project <= ALLOWED_PROJECT, project - ALLOWED_PROJECT


def test_historical_modules_come_from_historical_dir():
    for mod in (core.hist_scorer, core.hist_predictions):
        assert str(core.HISTORICAL) in mod.__file__


def test_enums_come_from_compat_layer():
    core.load_historical()
    mod = sys.modules["app.schemas.conversation_route"]
    assert str(core.COMPAT) in mod.__file__


def _module_names(root):
    names = set()
    for path in root.rglob("*.py"):
        parts = list(path.relative_to(root).with_suffix("").parts)
        if parts[-1] == "__init__":
            parts = parts[:-1]
        names.add(".".join(parts))
    return names


def test_only_the_allowed_modules_are_shipped():
    """historical/ and compat/ contain exactly the modules the offline path needs - nothing else."""
    shipped = _module_names(core.HISTORICAL) | _module_names(core.COMPAT)
    assert shipped == ALLOWED_PROJECT, shipped ^ ALLOWED_PROJECT
    for name in ALLOWED_PROJECT:
        assert importlib.util.find_spec(name) is not None, name


def _fresh_python(code):
    """Run code in a new interpreter (no conftest guard), with the repository importable."""
    prelude = f"import sys; sys.path.insert(0, {str(core.REPO)!r})\n"
    out = subprocess.run([sys.executable, "-B", "-c", prelude + code], cwd=core.REPO, capture_output=True,
                         text=True, timeout=300)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout.strip().splitlines()[-1])


def test_plain_import_has_no_global_side_effects():
    """`import offline_repro.core` leaves socket, sys.path and the historical packages untouched."""
    res = _fresh_python("""
import json, socket
before = (socket.socket.connect, socket.socket.connect_ex, socket.create_connection, socket.getaddrinfo)
path_before = list(sys.path)
import offline_repro.core as core
after = (socket.socket.connect, socket.socket.connect_ex, socket.create_connection, socket.getaddrinfo)
r = {"socket_unchanged": before == after, "path_unchanged": sys.path == path_before,
     "historical_not_loaded": not ({"evaluation", "app"} & set(sys.modules))}
core.load_historical()
r["path_unchanged_after_load"] = sys.path == path_before
r["socket_unchanged_after_load"] = after == (socket.socket.connect, socket.socket.connect_ex,
                                             socket.create_connection, socket.getaddrinfo)
print(json.dumps(r))
""")
    assert res == {k: True for k in res} and len(res) == 5, res


def test_clis_block_the_network_while_running():
    """Both CLIs install the guard for the run and remove it afterwards."""
    res = _fresh_python("""
import json, socket
from offline_repro import core
from scripts import reproduce, verify_integrity
original = socket.getaddrinfo
seen = {}

def probe(name, real):
    def wrapped(*a, **k):
        try:
            socket.getaddrinfo("localhost", 80)
            seen[name] = "allowed"
        except core.OfflineViolation:
            seen[name] = "blocked"
        return real(*a, **k)
    return wrapped

core.check = probe("reproduce", core.check)
rc_r = reproduce.main(["--suite", "primary", "--exclude-system", "jev_1_14_0", "--exclude-system", "gemini_3_5_flash_lite"])
core.load_gold = probe("verify_integrity", core.load_gold)
rc_v = verify_integrity.main([])
print(json.dumps({"seen": seen, "rc": [rc_r, rc_v], "restored": socket.getaddrinfo is original}))
""")
    assert res == {"seen": {"reproduce": "blocked", "verify_integrity": "blocked"}, "rc": [0, 0], "restored": True}, res
