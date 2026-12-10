# Limitations and threats to validity

## Task coverage of the holdout

- **Resolved only.** All 81 holdout gold routes are resolved: 39 `listing_question`, 19
  `update_search`, 14 `start_search`, 9 `general_chat`.
- **No clarification gold, no open clarification.** No holdout case has clarification as the
  correct decision, and no holdout turn has an open clarification.
- **Where these capabilities appear.** Abstention and pending resolution are represented only
  in development: 9 synthetic open-clarification turns from one scenario family, 2 of them
  with clarification as gold. Two of these turns were the subject of post-run owner
  decisions.
- **Holdout accuracy is not routing accuracy overall.** It is not evidence about
  clarification behaviour.

## Dataset size and statistical uncertainty

- **Holdout:** 81 cases (one case ≈ 1.2 percentage points).
- **Development:** 58 cases.
- **Differences:** between pipelines, aggregate Effective Accuracy differs by at most 1 case
  and Strict Accuracy by at most 4. On Effective correctness each pair of pipelines disagrees
  on 4–5 cases, too few for a paired comparison with useful statistical power. No confidence
  intervals or significance tests are reported.

## Gold confidence and concentration of differences

- **Medium-confidence cases.** 10 holdout cases carry `confidence: medium`. Each pipeline is
  correct on 6 of them, on different cases; together they hold 12 of the 13 holdout
  Effective misses.
- **High-confidence cases.** On the other 71 cases Effective Accuracy is 71/71 (Jev), 71/71
  (Gemini 2.5 Flash) and 70/71 (Gemini 3.5 Flash-Lite). The one miss is RG2-D02.
- **Less certain labels.** Most holdout misses therefore fall on a small set of labels that
  the owner, as the only human annotator, considered less certain. Medium confidence does not
  mean these labels are wrong (`docs/results.md`, medium-confidence analysis).
- **RG1-U32.** One of these cases carries a stale `approved_move_to_diagnostics` review
  status from 2026-11-08. A later owner disposition (2026-11-09, `owner_keep`) kept it; no
  case-specific rationale is recorded (`docs/methodology.md` §4.2).

## Holdout exposure

- **Freeze before the runs.** The final holdout was frozen on 2026-11-11 and did not change
  afterwards.
- **Earlier holdout:**
  - before the freeze, six cases of the earlier (V1.2) holdout (RG1-Q01, RG1-Q08, RG2-A02,
    RG2-A03, RG1-P03, RG1-P07) were examined while the routing policy and their gold labels
    were being revised;
  - under the revised policy, three were relabelled (RG1-Q01, RG2-A02, RG2-A03), two pending
    cases depended on the old label of RG1-Q01 (RG1-P03, RG1-P07), and one is out of contract
    (RG1-Q08);
  - as a precaution, the six were recorded as exposed, and their split groups were moved out
    of the holdout under the exposure rule (`docs/methodology.md` §3.4);
  - no model outputs for these cases were viewed: the only recorded model run before the
    freeze was a smoke test on 13 development cases, none of them among the six;
  - the `model_outputs_viewed: false` flag of the 81 final cases records the state at freeze
    time.
- **Policy changes:** the routing policy and prompts were revised on 2026-11-11 (V1.3). The six
  cases above were relabelled or removed as a consequence of that revision.
- **Jev projection correction.** After the development error analysis, the Jev projection
  was corrected in V1.4. The correction was motivated solely by the development case
  RG4-ACCESS-X. It affects only turns with an open clarification, which none of the 81
  holdout cases has, so it cannot have changed any holdout result. Gold, Gemini instructions
  and Jev questions were not changed (private records).

## Gold labels

- **Labels:** the dataset owner maintained and finalized all gold labels and decided every
  disputed label.
- **Review coverage:**
  - 26 of 81 holdout cases were individually reviewed by the owner (2026-11-08/09); they were
    selected through review batches and annotator flags, not at random;
  - every holdout error of every pipeline, and all 10 medium-confidence cases, are among
    these 26;
  - the other 55 were checked after the experiment (2026-11-25) by an AI-assisted
    policy-consistency review, which agreed with the gold on all 55;
  - for 7 of those 55 the reviewer was not blind: it had earlier seen the gold or related
    context;
  - the reviewer applied the same policy text the routers were built on, and belongs to the
    same assistant family that wrote the synthetic cases;
  - the review is an additional consistency check, not independent human ground truth; all
    three pipelines are correct on these 55 cases under the fixed gold and scorer, so they add
    no difference to the observed counts, but a wrong label among them would still lower
    absolute accuracy.
- **No agreement measure:** there is no independent multi-human annotation and no
  inter-annotator agreement statistic.
- **Unsettled policy areas:** some labels depend on unsettled policy, for example
  postponement wording, disclosed needs and filtering requests. They reflect owner decisions.
- **Widened references:** for unidentified references, gold records the application's
  widened outcome. A router that abstains, as the Gemini instructions prescribe, is correct
  under Effective Accuracy but not under Strict Accuracy. On the holdout, this accounts for
  the whole Strict gap between Jev and Gemini 2.5 Flash (RG1-R06, RG1-R07).

## Development corrections after viewing predictions

- **What changed.** Three development gold routes were changed and a fourth confirmed after
  the predictions had been seen (`docs/methodology.md` §4.3). Two of the four concern an
  unsettled policy area. No holdout record was changed.
- **Observed effect.** Effective Accuracy on development changed from 53/58 to 55/58 for Jev,
  stayed at 54/58 for Gemini 2.5 Flash and changed from 50/58 to 51/58 for Gemini 3.5
  Flash-Lite. The development order of Jev and Gemini 2.5 Flash is reversed between the two
  gold versions on Strict and Effective Accuracy:
  - RG4-PETS-N moved Jev from incorrect to correct and Gemini 2.5 Flash from correct to
    incorrect;
  - RG4-ACCESS-S became correct for all three pipelines.
- **What the records show.** When the decisions were made, and the stated reason for each
  case.
- **Both versions reported.** Pre- and post-correction values are both reported
  (`docs/results.md`; suite `frozen_v1_4`).
- **Manifest rule text.** The historical dataset manifest's freeze rule ("never from Gemini
  or Jev outputs") states the intended basis of the labels, not the chronology. It is
  published unchanged.

## Literal Action Accuracy

- **Guess-gold cases.** On the two development guess-gold cases, Literal Action Accuracy
  compares a non-executed action guess and ignores `action_any_of`. It counts correct
  abstentions as misses: 2 for Gemini 2.5 Flash, 1 for Jev.
- **Abstentions.** It also counts abstentions with a matching action as correct.
- **How it is used here.** It is reported with its historical definition, after Effective and
  Strict Accuracy.

## Incomplete outcomes

- **What happens.** Jev returned no route in 4 cases (1 dev, 3 holdout).
- **Classification.** They count as incorrect. Under the historical classification they are
  not counted as critical or major errors.
- **Not evaluated.** The application's handling of an incomplete outcome (fallback,
  clarification, error) was not evaluated, so its consequences are unknown.
- **No harm ranking.** Error profiles that mix incomplete outcomes and wrong routes cannot be
  ranked by harm.

## Prompt–holdout overlap

- **Two substantive overlaps with the Gemini instructions:**
  - RG1-R04 has the exact wording "Does it have WiFi?";
  - RG1-C03 describes the same scenario as "Do any of them have a balcony?".
- **Four weaker overlaps with the Gemini instructions.** RG1-L01, RG1-L15, RG1-L17 and
  RG1-C07 are generic phrasings.
- **One overlap outside the prompts.** RG1-C20 ("Does it have a pool?") partially matches a
  phrase in a test file of the Jev response adapter in the original application. It is not a
  Gemini prompt example.
- **Timing.** The Gemini examples were in the prompt from 2026-09-23, before the dataset
  existed.
- **Jev.** It received equivalent rules but not these phrases.
- **Outcome.**
  - All three pipelines were correct on these seven cases under Effective Accuracy.
  - All three failed RG1-R04 under Strict Accuracy, through the widened-reference convention.
  - No causal effect can be established from one run.
- **Not verifiable here.** The prompt texts are not published, so this overlap analysis
  cannot be repeated from this repository.

## Different pipelines

- The pipelines differ in interface, instructions, request size and model.
- Results compare pipelines, not base models.
- The Jev question criteria were derived from the Gemini instructions.

## Repeated measurements

- **Published runs.** In the published runs each pipeline answered each case once.
- **Variance not reported.** Provider outputs and latency vary between runs. The variance
  was not measured.

## Latency

- **Client-side.** Measured from one location, with network and TLS included.
- **Different sessions.** Gemini 3.5 Flash-Lite ran in a separate session about 40 minutes
  after the other two pipelines.
- **Unstable p95.** With 81 calls, p95 is the 5th-slowest call.
- **Not base-model speed.** Latency describes the pipelines as configured. It is not the
  speed of a base model.

## Estimated cost

- **Basis.** Computed from provider-reported usage and the rates published in November 2026.
- **Not billed.** No invoice was inspected, and the Gemini billing tier was not recorded.
- **Stored estimates.** The recorded-caching value is the sum of stored per-call estimates.
  The full provider usage records are not shipped.
- **Sensitive to caching.** Implicit caching makes the Gemini estimate depend on run order and
  timing. The no-cache values bound this effect.
- **Provisional rates.** Rates were confirmed against the providers' current pages
  (2026-11-25), not against archived copies.

## Model availability

From 2026-12-01 Google routes `gemini-2.5-flash` to `gemini-3.5-flash-lite`. The historical
Gemini 2.5 Flash configuration therefore cannot be re-run. Model versions and prices may
change in general.

## What offline reproduction does not cover

- **Calculations only.** It recomputes the metrics from saved outputs. It does not repeat API
  calls, latency measurements or dataset construction.
- **Generators not preserved.** The generators of the original rescoring, latency and cost
  reports were not preserved. Their values were re-derived independently before
  publication. The latency and cost source report is not shipped.
- **Integrity.** Integrity verification detects changes relative to `MANIFEST.json`. It
  cannot prove byte-identity with the private originals.
- **New replacement modules.** Two pieces of the computation are new code that replaces
  unpublished originals:
  - `compat/` provides the five enums imported by the historical prediction format;
  - `offline_repro/latency_cost.py` provides the percentile function and the pricing
    constants.

  Their equivalence with the originals (enum members and values; percentile results; pricing
  constants and the per-call cost formula) was checked privately before publication. It is
  established by comparison, not by byte-identity, and cannot be re-checked from this
  repository. The public tests pin their values and edge cases.
- **Private-only statements.** Several statements rest on private records that are not
  shipped: prompt identity, thinking tokens, run timing details, the run chronology,
  the AI-assisted review and the equivalence checks of the replacement modules. They are
  marked in `docs/methodology.md` and listed in `docs/provenance.md`.
