# Evaluate your own router

The historical scorer in `historical/evaluation/tasks/router_gold/scorer.py` can score the
predictions of any router against this gold set. It uses the same prediction format, the same
scoring contract and the same metric definitions as the published experiment
(`docs/methodology.md` §6). Nothing here calls a model: you run your router yourself and
score its saved outputs offline.

This is the evaluation code of one experiment, not a general benchmarking framework. The
scoring contract is specific to the routing task of one hotel-booking assistant (see
"Limits of the scoring contract" below).

## 1. What you need

- **Your router.** It must read the per-case input and return the six route fields described
  in §3.
- **The cases.** `data/gold/router_gold_v1_4c_primary.jsonl`, one JSON object per line. Give
  your router only `router_input` of each case (the same input every published pipeline
  received):
  - `user_message`: the latest user message;
  - `current_search`: the active search, or `null`;
  - `latest_result_context`: whether results are shown, and the shown hotels with
    `position`, `result_id` and `title`;
  - `discourse_context` (optional): the last answered question about the shown hotels;
  - `pending_clarification` (optional): an open clarification.

  The other fields of a case (`gold`, `annotation`, `source` and so on) are labels and
  provenance. Do not give them to your router.
- **A split.** `partition` is `dev` (58 cases) or `holdout` (81 cases). Score each split
  separately. The holdout contains only resolvable requests: no clarification gold and no
  open clarification (`docs/methodology.md` §3.3).
- **Python 3.11 or later.** No third-party packages are needed.

## 2. Example prediction record

Create a directory for your files next to the repository, not inside it (run from the
repository root):

```bash
mkdir -p ../my_router_runs
```

Write one JSON object per line, one line per case, in a file per system and split
(`../my_router_runs/my_router_holdout.jsonl`):

```json
{"case_id": "RG1-S02", "system": "my_router", "outcome": "complete", "route": {"action": "start_search", "decision_status": "resolved", "clarification_reason": "none", "result_scope": "not_applicable", "target_result_id": "", "pending_resolution": null}, "meta": {"latency_ms": 500.0, "model": "my-model-0.1"}}
```

## 3. Fields

The format is defined in `historical/evaluation/tasks/router_gold/predictions.py`. Other
top-level keys are rejected.

| Field | Required | Meaning |
|---|---|---|
| `case_id` | yes | the `case_id` of the gold case |
| `system` | yes | a free label for your router; it must be the same in every record of a file |
| `outcome` | yes | `complete`, `incomplete`, `invalid_response` or `api_error` |
| `route` | for `complete` only | the six route fields; must be `null` or absent for other outcomes |
| `partial_route` | no | for non-complete outcomes: the fields your router did determine (`null` = undetermined); diagnostic only |
| `error` | no | short error text for a failed call |
| `meta` | no | anything else (latency, tokens, model); ignored by the routing metrics |

Route fields (values are checked against the enums in `compat/app/schemas/conversation_route.py`):

| Field | Values |
|---|---|
| `action` | `start_search`, `update_search`, `listing_question`, `general_chat` |
| `decision_status` | `resolved`, `needs_clarification` |
| `clarification_reason` | `none`, `ambiguous_action`, `ambiguous_reference` |
| `result_scope` | `not_applicable`, `current_results`, `specific_result` |
| `target_result_id` | a string: the `result_id` of one shown hotel, or `""` |
| `pending_resolution` | `continue_pending`, `cancel_pending`, `unresolved`, `new_request`, or `null` on turns without an open clarification |

In a `complete` route every field except `pending_resolution` must be non-null.

## 4. Outcomes

- **`complete`:** your router returned a route. It is scored for Strict and Effective
  Accuracy and for severity.
- **`incomplete`:** your router ran but returned no route (for the Jev pipeline: the
  projection found contradictory answers).
- **`invalid_response`:** the model answered, but not with a valid decision.
- **`api_error`:** the call failed (timeout, rate limit, provider error).
- **Missing record:** the scorer scores a case without a record as `missing`. Do not write
  `missing` yourself.

Every non-complete outcome and every missing record stays in the denominator and counts as
incorrect. Its severity is `None` (a protocol failure), so it is not counted as a critical,
major or minor error, and it is not counted as safe.

## 5. How the scorer uses the fields

- **`case_id`** joins your record to the gold case. A duplicate `case_id`, or a `case_id`
  that is not a primary case, stops scoring with an error (with `--split dev` or
  `--split holdout`, records of the other split are skipped).
- **`system`** must be identical within a file; one file per system.
- **`route`** is compared with the gold route and its typed alternatives (§7).
- **`partial_route`** feeds only the per-field diagnostics.
- **`meta`** is copied into the report. Numeric `latency_ms`, `input_tokens`,
  `output_tokens` and `cost_usd` are summarized under `operational`. The scorer neither
  requires nor validates them.

## 6. Run the scorer

From the repository root (macOS or Linux; on Windows use `;` instead of `:` in `PYTHONPATH`):

```bash
PYTHONPATH=historical:compat python -m evaluation.tasks.router_gold.scorer \
    --gold data/gold/router_gold_v1_4c_primary.jsonl --split holdout \
    --predictions my_router=../my_router_runs/my_router_holdout.jsonl \
    --out ../my_router_runs/my_router_holdout_report.json
```

- **Keep your files outside the repository tree.** `scripts/verify_integrity.py` reports any
  file not listed in `MANIFEST.json` as `unlisted file` and fails. Store your predictions and
  reports in a separate directory.
- `PYTHONPATH` makes the unmodified historical modules and the compatibility enums
  importable.
- `--gold` is required in practice: the default path is the one from the original
  repository and does not exist here.
- `--predictions NAME=PATH` can be repeated. With exactly two systems the report also
  contains paired counts (`paired`).
- The table is printed to the terminal; `--out` writes the full report with per-case records
  (`cases`).
- **Missing records do not stop the run.** The scorer prints `WARNING my_router: N cases
  without prediction (scored as failures)` and still exits with 0. Check `complete_run` and
  `missing_case_ids` in the report.
- A malformed record (for example an unknown `action` value) stops the run with
  `PredictionError` and the case id.

To compare with the published pipelines on the same terms, add their saved predictions:

```bash
PYTHONPATH=historical:compat python -m evaluation.tasks.router_gold.scorer \
    --gold data/gold/router_gold_v1_4c_primary.jsonl --split holdout \
    --predictions my_router=../my_router_runs/my_router_holdout.jsonl \
    --predictions jev_1_14_0=data/predictions/holdout/jev_1_14_0.jsonl \
    --out ../my_router_runs/my_router_holdout_report.json
```

## 7. Reading the report

| Table row | Report key | Meaning |
|---|---|---|
| protocol failures | `protocol_failure_rate` | non-complete outcomes and missing records |
| strict routing | `strict_routing_accuracy` | Strict Accuracy: the raw route equals gold, or a `semantic_equivalent` alternative, on the scored fields |
| effective behavior | `effective_behavior_accuracy` | Effective Routing Accuracy: equal after the application's normalizations (`contract.FLOW_NORMALIZATIONS`); `flow_equivalent` alternatives count here |
| safe (no critical) | `safe_rate` | complete routes without a critical error |
| critical / major / minor | `severity` | error severity, computed after normalization |
| action acc (strict) | `strict.action_accuracy` | the frozen scorer's `action_correct`, over cases with resolved gold only |

- **Strict and Effective.** Strict asks whether the router's own output equals the gold
  record. Effective compares with gold after the deterministic normalizations of the frozen
  application contract; it is not an end-to-end test of the application. A prescribed
  abstention can be a Strict miss and an Effective hit (`docs/methodology.md` §4.1, §6).
- **Severity** (`contract.severity`, computed for complete routes after normalization):
  - critical: a persistent search change gold does not ask for (including `start_search`
    instead of `update_search`), or an answer about a different hotel than the identified one;
  - major: read-only but wrong (one hotel picked where gold answers for all shown hotels or
    abstains, a target that is not a shown hotel, a missed required clarification, a wrong
    read-only action or scope, a wrong pending resolution);
  - minor: an unnecessary clarification, a wrong clarification reason, a wrong guess on a
    non-executed field.

  Full definitions are in `docs/methodology.md` §6.
- **Incomplete.** Counted as incorrect with no severity. The scorer does not assess what an
  application does with an incomplete outcome, so a lower critical count achieved through
  incomplete outcomes does not mean safer behaviour.
- **Literal Action Accuracy** (the action field only, used in the published tables) is not
  printed by the scorer; it is `offline_repro.core.literal_action_correct`.
- **Single run, small sample.** One holdout case is about 1.2 percentage points. The scorer
  reports no confidence intervals.

## 8. Limits of the scoring contract

- **One application.** The route fields, the alternatives and the normalizations describe
  one assistant's routing task and its conversation flow. A router with different actions,
  fields or flow semantics cannot be scored meaningfully without a different contract.
- **Gold conventions.** Gold records the application's widened answer for some unidentified
  singular references (`docs/methodology.md` §4.1), and `ambiguous_action` gold carries a
  non-executed action guess with `action_any_of`. These conventions affect Strict Accuracy.
- **Normalizations are fixed.** `contract.FLOW_NORMALIZATIONS` encodes how this application
  executes certain routes. Effective Accuracy is defined relative to them.
- **Coverage.** The holdout covers only resolvable requests; clarification and pending
  handling appear only in a small synthetic development subset.
- **Exposure.** The gold set is published. Results of a router tuned on it are not
  comparable to results on unseen data.
- **Latency and cost.** The scorer only aggregates numbers you put in `meta`. The latency
  and cost methodology of the published runs is in `docs/methodology.md` §7–8. If you record
  `latency_ms`, `cost_usd`, `input_tokens`, `output_tokens`, `model_requested` and
  `model_served`, `offline_repro.core.load_predictions_checked` can check their values and
  your coverage of a split (`expected_system` and `expected_model` are optional); the
  historical scorer itself does not need them.
