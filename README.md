# Gemini vs Jev Router Benchmark: Offline Reproduction (V1.4c rev2)

This repository documents a completed routing experiment from a conversational hotel-booking
assistant: how three routing pipelines were implemented, how they were run on the same 139
labelled conversation turns, how their outputs were scored, and what results they produced.
It lets you recompute those results offline and without API keys. It repeats the
**calculations** on saved outputs; it cannot repeat the historical API calls. It does not
rank the pipelines or recommend one of them.

## Published write-up

This benchmark is featured in Eventum.ai's [Jev Builds: Booking Assistant Routing](https://www.eventum.ai/jev-builds/booking-assistant-routing). The article covers the experimental architecture, evaluation results, and limitations.

## Original Project — Booking AI

This benchmark is based on the conversation-routing component of Booking AI System, a
multi-turn conversational hotel-search assistant. Its architecture, behaviour and evaluation
are described in [Booking AI System — showcase](https://github.com/leylamehtiyeva/booking-ai-showcase).

The application's source code is not published.

## What was compared

The router decides what the assistant does with the latest user message:

- `start_search`
- `update_search`
- `listing_question` (about the hotels already shown)
- `general_chat`

It can also abstain with a reason, resolve references to shown hotels, and resolve an open
clarification. **The holdout set tests only part of this task** (see below).

| Pipeline | How it routes |
|---|---|
| **Jev 1.14.0 pipeline** (TypeSafe AI) | 1–5 independent multiple-choice questions about the same state, in one request (the number depends on the state; 1 or 3 on the holdout). A deterministic Python projection maps the answers to the route fields. It returns a route when the applicable answers are consistent, and `incomplete` (no route) when they contradict each other or leave a field undetermined. |
| **Gemini 2.5 Flash router** | One structured decision from a system instruction with JSON schema output (Google ADK / google-genai, Gemini Developer API). |
| **Gemini 3.5 Flash-Lite router** | The same Gemini router, instructions and schema, with a different model, run in a separate session. |

These are **pipelines**, not base models under identical prompts. They received the same
inputs and were scored with the same contract, but they differ in interface, execution path,
instruction text, request size and model. See [docs/methodology.md](docs/methodology.md) §2.

## What the holdout covers

All 81 holdout gold routes are resolved:

- 39 `listing_question` (22 about the shown set, 17 about one shown hotel);
- 19 `update_search`;
- 14 `start_search`;
- 9 `general_chat`.

The holdout has **no case where the correct decision is a clarification** and **no turn with
an open clarification**. Abstention and pending resolution appear only in development: 9
synthetic turns with an open clarification from one scenario family, of which 2 have a
clarification as gold. Holdout accuracy therefore measures routing of resolvable requests,
not every routing capability.

## Main results (holdout, 81 cases)

| Metric | Jev 1.14.0 pipeline | Gemini 2.5 Flash router | Gemini 3.5 Flash-Lite router |
|---|---:|---:|---:|
| Effective Routing Accuracy | 77/81 | 77/81 | 76/81 |
| Strict Accuracy | 76/81 | 74/81 | 72/81 |
| Literal Action Accuracy | 77/81 | 77/81 | 76/81 |
| Critical / Major errors | 1 / 0 | 2 / 2 | 5 / 0 |
| Incomplete (no route returned) | 3 | 0 | 0 |
| Latency p50 / p95 (client-side) | 0.467 s / 0.833 s | 2.168 s / 6.584 s | 1.432 s / 1.783 s |
| Estimated cost per 1K requests (recorded caching) | $0.093 | $1.055 | $1.373 |
| Estimated cost per 1K requests (no-cache sensitivity) | $0.093 | $1.756 | $1.407 |

How to read the table:

- **Differences are small.** Between pipelines, Effective Accuracy differs by at most 1
  case and Strict Accuracy by at most 4 cases out of 81 (one case ≈ 1.2 percentage points).
  They do not establish a ranking. Equal scores do not mean equal errors: on Effective
  correctness each pair of pipelines disagrees on 4–5 cases
  ([docs/results.md](docs/results.md), paired analysis).
- **Effective Accuracy by gold confidence:**

  | Gold confidence | Jev 1.14.0 | Gemini 2.5 Flash | Gemini 3.5 Flash-Lite |
  |---|---:|---:|---:|
  | High (71 cases) | 71/71 | 71/71 | 70/71 |
  | Medium (10 cases) | 6/10 | 6/10 | 6/10 |

  The only high-confidence Effective miss is RG2-D02 (Gemini 3.5 Flash-Lite). On the
  medium-confidence cases each pipeline is correct on 6, not on the same cases.
- **Strict and Effective.** The 2-case Strict difference between Jev and Gemini 2.5 Flash
  comes from two cases in which Gemini asks which hotel is meant, as its instructions
  prescribe, while gold records the application's widened answer. Both are correct under
  Effective Accuracy.
- **Incomplete outcomes are not assessed.** `incomplete` outcomes count as incorrect. What
  the application does with them was not evaluated.
- **Costs are estimates** under stated pricing assumptions, not billed amounts.

Development results, per-case errors and the medium-confidence analysis are in
[docs/results.md](docs/results.md).

## Run history

- **Holdout freeze.** The 81 holdout cases were frozen on 2026-11-11 and did not change
  afterwards.
- **Development.** The pipelines were evaluated on the development set. Development error
  analysis found a defect in the Jev projection's handling of open clarifications
  (RG4-ACCESS-X). It was corrected before the final evaluation. The corrected code path is
  not exercised by the holdout, which has no open-clarification turns.
- **Final evaluation (V1.4).** On 2026-11-12, at the frozen code version V1.4, Jev and
  Gemini 2.5 Flash ran in one interleaved session. Gemini 3.5 Flash-Lite ran about 40 minutes
  later in a separate session with the same router and instructions. Every pipeline answered
  each case once in the published runs.
- **Details.** The development analysis and the Jev projection correction are described in
  [docs/methodology.md](docs/methodology.md) §5.1; holdout exposure is discussed in
  [docs/limitations.md](docs/limitations.md).

## What you can reproduce here

From the frozen gold set, the 417 saved per-case predictions and the historical scoring code
(`historical/`), `scripts/reproduce.py` recomputes:

- every accuracy, error and incomplete count;
- p50 / p95 latency from the saved per-call latencies;
- the cost estimates from the saved per-call estimates and token counts.

It then checks 102 assertions against values copied from the historical reports
(`results/expected_results.json`). These are consistency checks of one set of calculations,
not 102 independent results. Their composition is in [docs/methodology.md](docs/methodology.md) §10.

## What you cannot reproduce here

- **The experiment itself.** The API calls, the latency measurements and the raw provider
  responses cannot be reproduced. Offline reproduction repeats calculations on saved
  responses.
- **Original application.** The source code of Booking AI System is not published; the
  application is described in
  [Booking AI System — showcase](https://github.com/leylamehtiyeva/booking-ai-showcase). The
  benchmark provides offline reproduction of the routing evaluation rather than the complete
  application.
- **The per-call cost estimates.** They are aggregated as stored. The full provider usage
  records they came from are not shipped.
- **A live rerun.** From 2026-12-01 `gemini-2.5-flash` requests are routed to another model,
  and provider outputs are not deterministic.

## Install

Tested with Python 3.11.8 (`requires-python >= 3.11`; other versions untested). The offline
reproduction has **no third-party runtime dependencies**: it uses only the Python standard
library. `pytest` is needed only for the test suite.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt      # pytest==9.0.2 (tests only)
```

The repository is run from the source tree; it is not an installable package. The tested
environment is listed in [docs/methodology.md](docs/methodology.md) §10.

## Reproduce

```bash
python scripts/reproduce.py
```

Exit code 0 means every assertion matched; 1 means a mismatch; 2 means a data, coverage or
selection error (a run that would check no assertion is an error, not a success). While it
runs, the script blocks Python-level network connections in its own process. This is an
in-process safeguard, not an operating-system sandbox.

Other commands:

```bash
python scripts/verify_integrity.py --with-results   # hashes, counts, coverage, and all assertions
pytest                                             # offline test suite (90 tests)
```

`verify_integrity.py` detects changes to the shipped files relative to `MANIFEST.json`. It
cannot prove that the historical files match the private originals; that claim rests on the
hashes recorded by the author.

## Evaluate your own router

The historical scorer can score predictions from another router against this gold set:
[docs/evaluate-your-router.md](docs/evaluate-your-router.md). The scoring contract is
specific to this application's routing task.

## Repository layout

| Path | Category | Content |
|---|---|---|
| `historical/` | historical (byte-identical) | frozen scorer, scoring contract and prediction format (`evaluation/tasks/router_gold/`) |
| `compat/` | new | compatibility module providing the five enums that the historical `predictions.py` imports; replaces the original application schema module (not shipped) |
| `offline_repro/` | new | reproduction wrapper; `latency_cost.py` reproduces the historical percentile function and pricing constants, replacing the unpublished telemetry module |
| `data/gold/` | historical | gold V1.4c rev2 (final) and V1.4 (run time), corrections log, V1.4c manifest |
| `data/predictions/` | historical | saved predictions, 3 pipelines × 2 splits (417 records) |
| `results/historical/` | historical | final rescoring, literal Action Accuracy definition, frozen per-run score reports |
| `results/expected_results.json` | derived | expected values copied from the historical reports, with source and SHA-256 |
| `scripts/`, `tools/`, `tests/`, `docs/` | new | publication infrastructure written for this repository |
| `LICENSE`, `DATA_LICENSE.md`, `LICENSES.md`, `NOTICE`, `LICENSE_STATUS.md` | new | licenses, their scope, attribution and Jev output publication permission |
| `MANIFEST.json` | new | SHA-256, category and provenance of every file |

The `compat/` and `offline_repro/latency_cost.py` modules are new code, not historical files.
Their equivalence with the unpublished originals was checked privately before publication
and cannot be re-checked from this repository; the public tests pin their values and
behaviour ([docs/provenance.md](docs/provenance.md)).

## Methodology and limitations

- [docs/methodology.md](docs/methodology.md): pipelines, dataset, ground truth, run history,
  metric definitions, latency, cost, reproducibility.
- [docs/results.md](docs/results.md): full tables, per-case errors, medium-confidence
  analysis, development before and after gold corrections.
- [docs/limitations.md](docs/limitations.md): coverage, sample size, holdout history, gold
  labels, development corrections, prompt overlap, single runs.
- [docs/provenance.md](docs/provenance.md): origin and hash of every file; which values can be
  recomputed from public data.

## Dataset provenance

- **Taskmaster-2.** 112 of the 139 cases are adapted from Taskmaster-2 (Google LLC,
  CC BY 4.0).
- **Synthetic.** 27 cases are synthetic, written by an AI assistant and reviewed by the
  dataset owner.
- **Language variants.** 32 routed messages (25 Taskmaster-derived, 7 synthetic) are
  colloquial language variants; the original wording is kept in each record.

Attribution and the list of modifications are in [NOTICE](NOTICE).

## License

- **Code:** MIT ([LICENSE](LICENSE)).
- **Golden Dataset and research documentation:** CC BY 4.0 ([DATA_LICENSE.md](DATA_LICENSE.md)),
  with the Taskmaster-2 attribution in [NOTICE](NOTICE).
- **Saved model outputs and historical reports:** not covered by either license. Eventum,
  the TypeSafe AI customer whose account issued the Jev API key, permitted publishing the
  saved Jev outputs, per-case predictions and evaluation results in this repository. This is
  permission to publish, not a license to reuse or redistribute the outputs; TypeSafe AI's
  agreement with Eventum prohibits using them for model distillation, for training a model to
  imitate the service or for developing a similar or competing product. See
  [LICENSES.md](LICENSES.md) and [LICENSE_STATUS.md](LICENSE_STATUS.md).

The scope of each license and the permission to publish the Jev outputs are described in
[LICENSES.md](LICENSES.md) and [LICENSE_STATUS.md](LICENSE_STATUS.md). The Booking AI
application itself is not part of this repository and is not licensed by it.
