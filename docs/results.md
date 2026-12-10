# Results

All values are historical. `python scripts/reproduce.py` recomputes the headline values
offline from the saved predictions and checks them against `results/expected_results.json`.
The per-case tables below can be derived from the same files with the historical scorer
(`offline_repro.core` and `historical/evaluation/tasks/router_gold/scorer.py`).

**Sources:**

- **Gold:** V1.4c rev2.
- **Predictions:** the published 2026-11-12 runs (V1.4 code; Gemini 3.5 Flash-Lite in a
  separate session). They were made on gold V1.4 and rescored on V1.4c rev2. The holdout
  gold is byte-identical in both versions.

Metrics are listed in this order:

1. **Effective Routing Accuracy:** agreement with gold after the application's deterministic
   normalizations.
2. **Strict Accuracy:** the router's own output.
3. **Literal Action Accuracy:** the action field only.

Definitions are in `docs/methodology.md` §6.

## Holdout (81 cases, all resolved gold)

The holdout contains no clarification gold and no open-clarification turn
(`docs/methodology.md` §3.3).

| Metric | Jev 1.14.0 pipeline | Gemini 2.5 Flash router | Gemini 3.5 Flash-Lite router |
|---|---:|---:|---:|
| Effective Routing Accuracy | 77/81 (95.1%) | 77/81 (95.1%) | 76/81 (93.8%) |
| Strict Accuracy | 76/81 (93.8%) | 74/81 (91.4%) | 72/81 (88.9%) |
| Literal Action Accuracy | 77/81 (95.1%) | 77/81 (95.1%) | 76/81 (93.8%) |
| Critical errors | 1 | 2 | 5 |
| Major errors | 0 | 2 | 0 |
| Incomplete (no route returned) | 3 | 0 | 0 |
| Latency p50 (ms) | 466.8315 | 2167.5026 | 1432.0750 |
| Latency p95 (ms) | 833.2029 | 6584.2005 | 1782.7484 |
| Estimated cost per 1K requests, recorded caching (USD) | 0.0930 | 1.0550 | 1.3727 |
| Estimated cost per 1K requests, no-cache sensitivity (USD) | 0.0930 | 1.7560 | 1.4066 |

## Development (58 cases, gold V1.4c rev2)

| Metric | Jev 1.14.0 pipeline | Gemini 2.5 Flash router | Gemini 3.5 Flash-Lite router |
|---|---:|---:|---:|
| Effective Routing Accuracy | 55/58 (94.8%) | 54/58 (93.1%) | 51/58 (87.9%) |
| Strict Accuracy | 52/58 (89.7%) | 51/58 (87.9%) | 48/58 (82.8%) |
| Literal Action Accuracy | 55/58 (94.8%) | 53/58 (91.4%) | 54/58 (93.1%) |
| Critical errors | 2 | 2 | 3 |
| Major errors | 0 | 2 | 4 |
| Incomplete (no route returned) | 1 | 0 | 0 |
| Latency p50 (ms) | 458.8855 | 2067.9596 | 1446.8858 |
| Latency p95 (ms) | 762.2404 | 3132.3912 | 1963.0613 |
| Estimated cost per 1K requests, recorded caching (USD) | 0.1082 | 1.2860 | 1.4550 |
| Estimated cost per 1K requests, no-cache sensitivity (USD) | 0.1082 | 1.7767 | 1.4711 |

**Literal Action Accuracy on development.** It includes two guess-gold cases (RG4-PETS-X,
RG4-ACCESS-X). On them it compares a non-executed action guess and ignores `action_any_of`.
This counts correct abstentions as misses:

- 2 for Gemini 2.5 Flash;
- 1 for Jev;
- 0 for Gemini 3.5 Flash-Lite.

These historical values are kept unchanged (`docs/methodology.md` §6).

### Development before and after the post-run gold corrections

The runs used gold V1.4. Three development gold routes were changed and one was confirmed
after the predictions had been viewed (`docs/methodology.md` §4.3). The holdout gold was not
modified. Both versions are reported:

| Metric | Gold | Jev 1.14.0 pipeline | Gemini 2.5 Flash router | Gemini 3.5 Flash-Lite router |
|---|---|---:|---:|---:|
| Effective | V1.4 (run time) | 53/58 | **54/58** | 50/58 |
| Effective | V1.4c rev2 | **55/58** | 54/58 | 51/58 |
| Strict | V1.4 (run time) | 50/58 | **51/58** | 47/58 |
| Strict | V1.4c rev2 | **52/58** | 51/58 | 48/58 |
| Major errors | V1.4 → V1.4c rev2 | 2 → 0 | 2 → 2 | 5 → 4 |
| Critical errors | V1.4 → V1.4c rev2 | 2 → 2 | 2 → 2 | 3 → 3 |
| Literal Action | V1.4 → V1.4c rev2 | 55 → 55 | 53 → 53 | 54 → 54 |

**The order of Jev and Gemini 2.5 Flash on development is reversed** between the two gold
versions on Effective and Strict Accuracy.

Per-case effect of the corrections:

| Case | Jev | Gemini 2.5 Flash | Gemini 3.5 Flash-Lite |
|---|---|---|---|
| RG4-ACCESS-S | miss → correct | miss → correct | miss → correct |
| RG4-PETS-N | miss → correct | correct → miss | miss → miss |
| RG4-PETS-S | critical → critical | critical → critical | critical → critical |
| RG4-ACCESS-N | gold unchanged | gold unchanged | gold unchanged |

The V1.4 values are reproduced by the `frozen_v1_4` suite.

## Medium-confidence holdout cases

The annotator labelled 10 holdout gold routes with `confidence: medium` and 71 with `high`.

- **Owner-reviewed.** All 10 medium-confidence cases were individually reviewed by the
  owner.
- **Not errors.** Medium confidence means the annotator considered the label less certain.
  It does not mean the label is wrong.

| Case | Gold | Jev 1.14.0 pipeline | Gemini 2.5 Flash router | Gemini 3.5 Flash-Lite router | Annotation note |
|---|---|---|---|---|---|
| RG1-G09 | `general_chat` | ✓ | ✗ major (answers about one shown hotel) | ✓ | check-in/out synthetic |
| RG1-Q02 | `listing_question` / shown set | ✓ | ✓ | ✓ | owner-approved change |
| RG1-Q05 | `listing_question` / shown set | incomplete | ✓ | ✓ | — |
| RG1-Q06 | `listing_question` / one hotel | incomplete | ✗ critical (`update_search`) | ✗ critical (`update_search`) | — |
| RG1-Q07 | `listing_question` / one hotel | ✗ critical (`update_search`) | ✓ | ✗ critical (`update_search`) | owner-approved change; city inferred from operator |
| RG1-S09 | `start_search` | ✓ | ✓ | ✓ | "flight or hotel": gold routes the hotel part |
| RG1-U11 | `update_search` | incomplete | ✗ major (`listing_question`) | ✓ | — |
| RG1-U16 | `update_search` | ✓ | ✓ | ✗ critical (`start_search`) | "two different dates" could suggest two trips |
| RG1-U32 | `update_search` | ✓ | ✗ critical (`start_search`) | ✗ critical (`start_search`) | original first-turn message placed after a synthetic search; stale `approved_move_to_diagnostics` status, later kept by the owner (`docs/methodology.md` §4.2) |
| RG1-U33 | `update_search` | ✓ | ✓ | ✓ | — |

For these cases ✓ and ✗ are the same under Effective and Strict Accuracy.

Effective Accuracy split by gold confidence:

| Subset | Jev 1.14.0 pipeline | Gemini 2.5 Flash router | Gemini 3.5 Flash-Lite router |
|---|---:|---:|---:|
| High confidence (71) | 71/71 | 71/71 | 70/71 |
| Medium confidence (10) | 6/10 | 6/10 | 6/10 |
| All holdout (81) | 77/81 | 77/81 | 76/81 |

Strict Accuracy split by gold confidence:

| Subset | Jev 1.14.0 pipeline | Gemini 2.5 Flash router | Gemini 3.5 Flash-Lite router |
|---|---:|---:|---:|
| High confidence (71) | 70/71 | 68/71 | 66/71 |
| Medium confidence (10) | 6/10 | 6/10 | 6/10 |
| All holdout (81) | 76/81 | 74/81 | 72/81 |

What the split shows:

- **High-confidence cases.** Effective Accuracy is 71/71, 71/71 and 70/71. The only
  high-confidence Effective miss is RG2-D02 (Gemini 3.5 Flash-Lite).
- **Medium-confidence cases.** Each pipeline is correct on 6 of 10, on different cases.
- **Strict differences.** On the high-confidence cases they come from the widened-reference
  cases below and from RG2-D02.

## Exploratory paired correctness analysis

All three pipelines answered the same 81 holdout cases, so their Effective correctness can be
compared case by case. This is a different view of the same published runs, not a new
experiment.

| Pair (A vs B) | Both correct | Only A correct | Only B correct | Both incorrect |
|---|---:|---:|---:|---:|
| Jev 1.14.0 vs Gemini 2.5 Flash | 75 | 2 (RG1-G09, RG1-U32) | 2 (RG1-Q05, RG1-Q07) | 2 (RG1-Q06, RG1-U11) |
| Jev 1.14.0 vs Gemini 3.5 Flash-Lite | 74 | 3 (RG1-U16, RG1-U32, RG2-D02) | 2 (RG1-Q05, RG1-U11) | 2 (RG1-Q06, RG1-Q07) |
| Gemini 2.5 Flash vs Gemini 3.5 Flash-Lite | 74 | 3 (RG1-Q07, RG1-U16, RG2-D02) | 2 (RG1-G09, RG1-U11) | 2 (RG1-Q06, RG1-U32) |

- **Same accuracy, different errors.** Jev and Gemini 2.5 Flash both score 77/81, but only 2
  of their 4 misses are shared; each is correct on 2 cases the other misses.
- **Few discordant cases.** Each pair differs on only 4–5 of 81 cases. With so few discordant
  cases, a paired comparison has little statistical power. These counts do not show that one
  pipeline is better than another, and they do not show that the pipelines are equivalent.
- **Shared failure.** RG1-Q06 is incorrect for all three pipelines.

## Strict mismatches with Effective-equivalent behaviour

In these cases the router abstained with `ambiguous_reference`. The Gemini instructions
prescribe this for an unidentified singular reference. Gold records the application's
widened answer for all shown hotels (`docs/methodology.md` §4.1). The application outcome is
the same, so these cases are correct under Effective Accuracy and incorrect under Strict
Accuracy.

| Split | Case | Jev 1.14.0 pipeline | Gemini 2.5 Flash router | Gemini 3.5 Flash-Lite router |
|---|---|---|---|---|
| Holdout | RG1-R04 | abstains | abstains | abstains |
| Holdout | RG1-R06 | widened answer | abstains | abstains |
| Holdout | RG1-R07 | widened answer | abstains | abstains |
| Holdout | RG1-R08 | widened answer | widened answer | abstains |
| Dev | RG1-R01, RG1-R02, RG2-M01 | abstains | abstains | abstains |

**Holdout Strict difference between Jev and Gemini 2.5 Flash.** The 2-case difference (76
and 74) comes from RG1-R06 and RG1-R07. In both, the abstention leads to the same application
outcome as the gold's widened answer, so both are correct under Effective Accuracy.

## Errors by case

### Critical errors

A critical error is a persistent search change the gold does not ask for: an unrequested
`update_search`, or `start_search` where the gold asks for `update_search` (the current
search is discarded). It also covers continuing a clarification into a search change the
gold does not ask for, and answering about a different identified hotel.

| Pipeline | Dev | Holdout |
|---|---|---|
| Jev 1.14.0 pipeline | RG4-PETS-S (`update_search`), RG4-ACCESS-N (clarification continued into a search change) | RG1-Q07 (`update_search`) |
| Gemini 2.5 Flash router | RG1-U24 (`start_search`), RG4-PETS-S (`update_search`) | RG1-U32 (`start_search`), RG1-Q06 (`update_search`) |
| Gemini 3.5 Flash-Lite router | RG1-U24 (`start_search`), RG1-Q09 (`update_search`), RG4-PETS-S (`update_search`) | RG1-U16, RG1-U32 (`start_search`); RG1-Q07, RG1-Q06, RG2-D02 (`update_search`) |

Breakdown of the holdout critical errors:

- **Unrequested `update_search`:** RG1-Q06, RG1-Q07, RG2-D02.
- **`start_search` instead of the requested `update_search`:** RG1-U16, RG1-U32.

### Major errors

| Pipeline | Dev | Holdout |
|---|---|---|
| Jev 1.14.0 pipeline | — | — |
| Gemini 2.5 Flash router | RG1-L16 (wrong read-only route), RG4-PETS-N (wrong pending resolution) | RG1-U11 (`listing_question` instead of `update_search`), RG1-G09 (answer about one hotel instead of `general_chat`) |
| Gemini 3.5 Flash-Lite router | RG1-L16, RG1-L22, RG1-L25 (wrong read-only route), RG4-PETS-N (wrong pending resolution) | — |

### Jev incomplete outcomes

| Case | Split | Gold |
|---|---|---|
| RG1-Q09 | dev | `listing_question` / shown set |
| RG1-Q05 | holdout | `listing_question` / shown set |
| RG1-Q06 | holdout | `listing_question` / one hotel |
| RG1-U11 | holdout | `update_search` |

- **Cause.** All four have the same cause: `action_on_its_own = update_search` contradicts
  `action_reading = question_about_shown`, so the projection returns no route.
- **Scoring.** They count as incorrect in every metric. Under the historical classification
  they are not counted as critical or major errors.
- **Consequence not evaluated.** What the application would do with these outcomes was not
  evaluated. They are not known to be safer than a wrong route.
- **Overlap with Gemini errors.** In two of the four cases (RG1-Q06, RG1-Q09), Gemini routers
  made a critical error.

## How to read these numbers

- **Coverage.** Holdout results cover resolvable requests only. Clarification and pending
  handling are represented only by 9 synthetic development turns.
- **Small sample.** One holdout case is about 1.2 percentage points. Between pipelines,
  aggregate Effective Accuracy differs by at most 1 case and Strict Accuracy by at most 4;
  case by case, each pair disagrees on 4–5 Effective outcomes (paired analysis above). On the
  10 medium-confidence cases each pipeline is correct on 6;
  on the 71 high-confidence cases Effective Accuracy is 71/71, 71/71 and 70/71.
  No confidence intervals or significance tests are reported.
- **Runs.** The published values come from one run per pipeline (`docs/methodology.md`
  §5.1).
- **Units.** Latency is client-side and includes network and provider queueing. Cost is an
  estimate under stated pricing assumptions, not a billed amount (`docs/methodology.md`
  §7–8).
- **Action Accuracy definitions.** Literal Action Accuracy was the final historical report's
  definition. The frozen scorer's `action_correct` is a different metric
  (`docs/methodology.md` §6).
