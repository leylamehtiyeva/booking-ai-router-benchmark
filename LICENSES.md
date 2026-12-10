# License scope map

This repository contains material under different terms. Use this map to find the terms that
apply to each path.

| Path | Terms | Notes |
|---|---|---|
| `compat/`, `offline_repro/`, `scripts/`, `tools/`, `tests/` | **MIT** (`LICENSE`) | New code written for this repository. |
| `historical/evaluation/` (scorer, scoring contract, prediction format, package markers) | **MIT** (`LICENSE`) | Historical evaluation code from the owner's private repository, published byte-identical. The owner licenses these files as their author. See `LICENSE_STATUS.md`. |
| `pyproject.toml`, `requirements*.txt`, `MANIFEST.json` | **MIT** (`LICENSE`) | Repository infrastructure. |
| `data/gold/` | **CC BY 4.0** (`DATA_LICENSE.md`) | Golden Dataset. Material adapted from Taskmaster-2 (Google LLC, CC BY 4.0) remains subject to its own attribution requirements (`NOTICE`). |
| `README.md`, `docs/` | **CC BY 4.0** (`DATA_LICENSE.md`) | Research documentation. |
| `NOTICE`, `LICENSE`, `DATA_LICENSE.md`, `LICENSES.md`, `LICENSE_STATUS.md` | — | License and attribution texts. |
| `data/predictions/` | **Not licensed by this repository** | Saved outputs of Gemini models (Google) and of Jev (TypeSafe AI), normalized to route fields, with per-call measurements. The owner included them so that the published results can be verified. Neither MIT nor CC BY 4.0 applies to them; any terms of the respective providers continue to apply. Eventum, the TypeSafe AI customer whose account issued the Jev API key, permitted publishing the saved Jev outputs, per-case predictions and evaluation results in this repository. This is permission to publish, not a reuse license; TypeSafe AI's agreement with Eventum restricts use of the outputs (`LICENSE_STATUS.md`, G3). |
| `results/historical/` | **Not licensed by this repository** | Historical reports. They combine metrics with per-case records of the same model outputs and are provided for verification. They have the same status as `data/predictions/`. |
| `results/expected_results.json` | **Not licensed by this repository** | Values copied from the historical reports, with their sources. |

## Not part of this repository

The following are not published here and are not licensed by any file in this repository:

- the Booking AI application;
- its live router implementations, prompts and Jev questions;
- its original schema and telemetry modules;
- the raw provider call records;
- every other unpublished component.

The `compat/` module and `offline_repro/latency_cost.py` are new code. They are not copies of
those modules.
