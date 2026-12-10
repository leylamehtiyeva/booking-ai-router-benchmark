# Methodology

A conversational hotel-booking assistant has to decide, for every user message, what to do
next: start a new accommodation search, change the current one, answer a question about the
hotels already shown, or reply conversationally. This component is the **router**. This
document describes an experiment that compared three routing pipelines on the same labelled
conversation turns:

- **Jev 1.14.0 pipeline:** several multiple-choice questions answered by Jev (TypeSafe AI),
  mapped to a route by deterministic code;
- **Gemini 2.5 Flash router:** one structured decision from the application's
  prompt-based router;
- **Gemini 3.5 Flash-Lite router:** the same router and instructions with a different model.

Each pipeline was measured for routing correctness against a gold route, client-side latency
and estimated API cost. The dataset has 139 cases: 58 development and 81 holdout. The holdout
contains only resolvable requests; clarification and pending-clarification handling appear
only in a small development subset.

On the holdout, Effective Routing Accuracy was 77/81 (Jev), 77/81 (Gemini 2.5 Flash) and
76/81 (Gemini 3.5 Flash-Lite). Full results are in §9 and `docs/results.md`.

This is a retrospective, descriptive engineering case study of one application, with one
published run per pipeline on 2026-11-12, rescored offline against a corrected gold set. It
is not a confirmatory experiment, and its results do not rank models or routing designs in
general.

Statements that rest on records not shipped in this repository (call records, run manifests,
the original application repository) are marked *(private records)*. The evidence available
here is described in §10 and `docs/provenance.md`.

## 1. Research question

How accurately, how quickly and at what estimated API cost do three **routing pipelines**
decide what the assistant should do with the latest user message?

The router chooses one of four actions:

- `start_search`: start a new accommodation search;
- `update_search`: change the current search;
- `listing_question`: answer a question about the hotels already shown;
- `general_chat`.

Where needed, it also abstains (`needs_clarification`) with a reason (`ambiguous_action` or
`ambiguous_reference`), identifies which shown hotels a question refers to (`result_scope`,
`target_result_id`), and resolves an open clarification (`pending_resolution`).

The experiment compares two routing designs inside one application: a single structured
decision (Gemini routers) and a decomposition into multiple-choice questions with a
deterministic projection (Jev pipeline). It measures complete pipelines on the same inputs,
not base models under identical prompts.

## 2. Pipelines

Every case gives each pipeline the same `RouterInput`:

- `user_message`;
- `current_search`;
- `latest_result_context` (the shown hotels with position, id and title);
- optional `discourse_context` (the last answered question about the shown hotels);
- optional `pending_clarification`.

No pipeline sees the dialog history.

**Worked example (holdout case RG1-L07).** All values are taken from
`data/gold/router_gold_v1_4c_primary.jsonl` and the holdout predictions, except the Jev
answers, which come from the saved call record *(private records)*.

| Step | Content |
|---|---|
| User message | "And does the Creole Gardens have free parking?" |
| State | current search: New Orleans, 2027-03-15 to 2027-03-20, 2 adults, up to $300 per night, "four-star or higher", "King-size bed"; shown hotels: 1 "the greenhouse in", 2 "Creole Gardens"; no discourse context; no open clarification |
| Gold route | `listing_question`, `resolved`, `none`, `specific_result`, target = id of hotel 2 |
| Gemini 2.5 Flash, Gemini 3.5 Flash-Lite | each returns one structured route identical to the gold route |
| Jev request | 3 questions, because a current search and shown hotels exist: `action_on_its_own`, `reference`, `action_reading` |
| Jev answers | `action_on_its_own = listing_question`, `reference = shown_result_2`, `action_reading = question_about_shown` |
| Jev projection | action from `action_on_its_own`; scope `specific_result` and the target id of position 2 from `reference`; status `resolved` and reason `none` from `action_reading` and `reference`; no contradictions or gaps, so the outcome is `complete` with a route identical to the gold route |
| Scoring | gold is resolved, so all five route fields are scored; no normalization applies; all three pipelines are correct under Strict and Effective Accuracy, with no error severity |

### 2.1 Gemini routers (prompt-based routing with structured output)

The router is the application's own `route_conversation_async`, built on Google ADK 1.21.0
and google-genai 1.56.0 and called through the Gemini Developer API.

- **Prompt.** One model call per turn. A system instruction defines the four actions, the
  abstention and reference rules and the decision priorities, with examples. A
  context-aware variant is used when a discourse context is present, and a pending-aware
  variant when a clarification is open. The instruction texts are not published; their
  SHA-256 fingerprints are recorded in `data/gold/router_gold_v1_4c_manifest.json`.
- **User content.** The current search, the shown results, the optional context sections and
  the latest message, rendered as text.
- **Output.** JSON constrained by a pydantic response schema (`ConversationActionDecision`,
  or `PendingAwareConversationActionDecision` on pending turns), validated and read as the
  route.
- **Same configuration for both models.** Gemini 2.5 Flash and Gemini 3.5 Flash-Lite
  received byte-identical system instructions, verified per call *(private records)*. No
  thinking configuration was set, so each model used its default. Gemini 2.5 Flash used about
  140–160 thinking tokens per call on average; Gemini 3.5 Flash-Lite reported 0, although the
  pricing note in the historical telemetry module describes its default thinking level as
  "minimal" *(private records)*. The shipped `meta.output_tokens` includes thinking tokens,
  so thinking cannot be separated from public data.

### 2.2 Jev pipeline (multiple-choice questions with deterministic projection)

Model `jev-1.14.0` (TypeSafe AI), endpoint `https://api.typesafe.ai/v1/systemone`, one HTTP
request per turn.

Instead of asking for a route, the request asks independent multiple-choice questions about
the same state. Which questions are asked depends only on the structure of the
`RouterInput`, never on the message wording:

| Question | Asked when | Options |
|---|---|---|
| `action_on_its_own` | always | the four actions |
| `reference` | results are shown | `shown_result_<n>`, `all_shown_results`, `unidentified_shown_result`, `listing_not_shown`, `not_about_shown_results` |
| `action_reading` | a current search and shown results exist | `search_change`, `question_about_shown`, `either_reading`, `neither` |
| `pending_resolution` | a clarification is open | `continue_pending`, `cancel_pending`, `unresolved`, `new_request` |
| `pending_choice` | a clarification with two or more possible actions is open | the possible actions |

A request therefore contains between 1 and 5 questions. In the published runs each request
contained 1, 3 or 5: on the holdout, 23 requests had 1 question (no shown results) and 58 had
3; on development, 5 had 1, 44 had 3 and 9 had 5 (the open-clarification turns) *(private
records: request bodies)*. The question criteria were written from the Gemini instructions,
and some Gemini examples appear almost verbatim in them.

A deterministic projection (`jev_projection.py`, not published; fingerprint in the dataset
manifest) maps the answers to the same six route fields as the Gemini output:

- **Per-field determination.** Each route field is determined from the answers that apply
  to it, or from a fixed contract rule. The result records the value of each field and lists
  of `contradictions` and `gaps`; this structure is visible in `prediction_from_jev` of the
  historical `predictions.py`. The mapping rules themselves are in the unpublished projection.
- **Complete route.** If every required field is determined without contradiction, the
  outcome is `complete`, and the route is scored exactly like a Gemini route.
- **Incomplete outcome.** If applicable answers contradict each other, or a required field
  stays undetermined, the projection returns no route and the outcome is `incomplete`. The
  fields it did determine are stored as `partial_route`, with the contradictions and gaps in
  `error`; they are diagnostic only. All 4 incomplete outcomes in the published runs have the
  same cause: `action_on_its_own = update_search` together with `action_reading =
  question_about_shown` (`docs/results.md`).
- **Other outcomes.** The prediction format also has `invalid_response` and `api_error`; in
  the published runs every Jev outcome was `complete` or `incomplete`.
- **Answer metadata.** Probabilities and confidence returned by Jev are stored but not used.

The projection was specified to map answers without thresholds or repairs and to record the
source of every field value *(private records: commit history)*. As a result, each route field
can be traced to a specific answer or contract rule, and disagreement between answers becomes
an explicit `incomplete` outcome instead of a silently chosen route. The records describe the
design as a research architecture for comparing Jev with the application's Gemini router on
the same labelled turns; they do not record a further rationale for choosing decomposition.

### 2.3 What the comparison is and is not

The pipelines differ in:

- **interface:** one structured decision versus several independent choices plus a
  projection;
- **instruction text;**
- **model;**
- **request size:** mean 3,974 input tokens per Gemini call (range 3,456–4,837) versus mean
  2,366 per Jev call (range 909–3,273), computed from `meta.input_tokens`.

Results therefore compare **pipelines**, not base models. They do not show whether
decomposition is better or worse than structured generation in general. Gemini 2.5 Flash and
Gemini 3.5 Flash-Lite share the router and instructions, but differ in default thinking
behaviour and in run session (§5).

## 3. Dataset

The final gold is `data/gold/router_gold_v1_4c_primary.jsonl`, revision 2: **139 cases**,
of which **58 development** and **81 holdout**.

### 3.1 Origin and selection of the cases

| Origin | Dev | Holdout | Total |
|---|---:|---:|---:|
| Adapted from Taskmaster-2 hotel dialogs (Google, CC BY 4.0, commit `d92cb6a`) | 38 | 74 | 112 |
| Synthetic, written by an AI assistant (Claude) and reviewed by the owner | 20 | 7 | 27 |

**Taskmaster-derived cases.** One user turn becomes the routed message. The application
state at that turn is reconstructed from the earlier part of the dialog only:

- the current search;
- the shown hotels (titles from operator turns, or reconstructed);
- the discourse context, obtained by replaying the source dialog through the application
  with the discourse feature on.

Each record keeps its provenance in the `source` and `context_provenance` fields.

**Selection.** The set is curated, not sampled *(private records: dataset methodology of the
first candidate version)*:

- the first candidate set was built against target counts per expected decision, adjusted to
  what the source dialogs contain;
- near-duplicate cases were removed, and at most three turns per dialog were evaluated;
- later versions moved out cases whose state the application could not reach, cases outside
  the routing contract, and groups with exposed model outputs (§3.4).

Turn-level selection criteria beyond these rules were not recorded. The dataset is not a
representative sample of production traffic.

**Synthetic cases.** They cover scenario families that the source dialogs lack, such as a
disclosed need (a pet, an accessibility requirement) followed by a pending clarification and
its possible resolutions. Each final record, its origin (`source.author` names the AI
assistant) and its owner review status (`human_review`) are preserved. The full sequence of
generation prompts and intermediate drafting decisions is not.

### 3.2 Language variants

32 routed messages are colloquial rewrites of an original message:

| | Dev | Holdout | Total |
|---|---:|---:|---:|
| Taskmaster-derived | 11 | 14 | 25 |
| Synthetic | 2 | 5 | 7 |
| **Total** | **13** | **19** | **32** |

The other 87 Taskmaster-derived messages keep the original wording (2 of them in an adapted
context), and the other 20 synthetic messages are used as written. All 32 variants are marked
owner-approved on 2026-11-10, before the holdout freeze. The original wording and the
evaluated rewrite are preserved for each case; the creator and the exact procedure used to
produce the rewrites were not recorded.

| Field | Content |
|---|---|
| `router_input.user_message` | the message the router received (the variant, for the 32 rewritten cases) |
| `utterance.benchmark_user_message` | same as `router_input.user_message` |
| `utterance.text`, `utterance.original_user_message` | the original wording before rewriting |
| `utterance.provenance` | `synthetic_language_variant` for the 32 rewritten messages, `original_wording` otherwise |

**Stale fields.** In the 32 variant records, `utterance.origin` and `utterance.rewritten` do
not mark the rewrite (the 25 Taskmaster variants carry `origin = "original_human_utterance"`
and `rewritten = false`). Use `utterance.provenance` to identify variants. The gold metadata
is published unchanged.

### 3.3 Splits and holdout coverage

Cases are grouped into connected components (same source dialog, same context dialog, same
scenario family) and assigned to dev or holdout as whole groups. No source dialog, context
dialog or split group appears in both splits.

| Gold route | Dev | Holdout |
|---|---:|---:|
| `listing_question`, resolved, about the shown set (`current_results`) | 18 | 22 |
| `listing_question`, resolved, about one shown hotel (`specific_result`) | 12 | 17 |
| `update_search` | 13 | 19 |
| `start_search` | 7 | 14 |
| `general_chat` | 6 | 9 |
| `needs_clarification` / `ambiguous_action` | 2 | 0 |
| **Total** | **58** | **81** |
| of which: turns with an open clarification | 9 | 0 |

**Holdout coverage.** All 81 holdout gold routes are resolved. No holdout case has
clarification as the correct decision, no holdout turn has an open clarification, and
holdout cases with an unidentified reference carry the widened outcome rather than
`ambiguous_reference` (§4.1). Clarification recall, `ambiguous_action` handling and pending
resolution are therefore not measured on the holdout.

**Open-clarification turns in dev.** The 9 such turns (RG4-PETS-L/U/X/C/N and
RG4-ACCESS-L/U/X/N) are synthetic and belong to one scenario family. In 2 of them
(RG4-PETS-X, RG4-ACCESS-X) the gold decision is a renewed clarification. The open
clarification is the `ambiguous_action` clarification the application creates after an
abstention on the opening message. After the post-run correction, the gold for the openings
(PETS-S, ACCESS-S) is a resolved answer, so the dataset manifest notes that these turns test
pending resolution conditionally on that earlier state. PETS-N and ACCESS-N were the subject
of post-run owner decisions (§4.3).

### 3.4 Exposure control and holdout freeze

**Exposure rule (V1.3).** A split group containing any case recorded as exposed is never in
holdout. Two sets of cases were recorded as exposed: 13 development cases whose model outputs
had been viewed in a smoke test (2026-11-10), and, as a precaution, six cases of the earlier
holdout that had been examined while the routing policy and their gold labels were being
revised (`docs/limitations.md`, "Holdout exposure"). No model outputs for those six cases had
been viewed. In V1.3, 19 cases left the earlier holdout: 5 moved to dev and 14 to
diagnostics. Fifteen of them left under the exposure rule; the other four were moved to
diagnostics because their states are not reachable from the source dialogue or because they
duplicate another case without discourse context. All 81 final holdout cases carry
`model_outputs_viewed: false`, which records the state **at freeze time**. The outputs of
the frozen holdout were viewed in the error analysis after the published runs (§5.1).

**Holdout freeze.** The final holdout was frozen on 2026-11-11 (commit `669fe05`). Its
membership, every RouterInput field and every gold label are unchanged from then to V1.4c
rev2. For V1.4 → V1.4c rev2 this can be recomputed from the two shipped gold files (only 4
dev records differ); for earlier versions it was checked against private dataset versions
*(private records)*.

## 4. Ground truth

### 4.1 Routing policy

Gold labels follow the application's routing policy as written in the frozen Gemini
instructions and the scoring contract (`historical/.../contract.py`). Key rules:

- with no current search, a search intent is `start_search`;
- an explicit change of the current search — a stated requirement, a changed parameter, or a
  request for other options — is `update_search`, even when phrased as a question;
- a question about one shown hotel is `listing_question` / `specific_result` with its id;
- a question about the shown set, or a short follow-up that only names a feature, is
  `listing_question` / `current_results`;
- `ambiguous_action` only when the message itself points to both a search change and a
  question about the shown hotels;
- an unidentified singular reference with several hotels shown is `ambiguous_reference`.

**Widened references.** Since 2026-11-08 the application answers an unidentified reference
for all shown hotels when 1–5 are shown. For such cases gold records the widened outcome
(`listing_question` / `current_results`), and a router abstention with `ambiguous_reference`
is accepted as a `flow_equivalent` alternative. A router that abstains, as the Gemini
instructions prescribe, is therefore correct under Effective Accuracy and incorrect under
Strict Accuracy (§6).

### 4.2 Annotation and review

**Roles.** Gold labels were maintained and finalized by the dataset owner, who made the final
decision on every disputed label. Dataset quality was assessed through targeted owner review
of ambiguous and error-prone cases and, after the experiment, an AI-assisted
policy-consistency review of the remaining holdout cases. No independent multi-human
annotation was performed, and no inter-annotator agreement was measured.

Each record carries an annotator confidence (`annotation.confidence`). In the holdout, 71
cases are `high` and 10 are `medium`; medium marks a label the annotator considered less
certain, not a label known to be wrong.

**Owner review of the holdout** (`human_review.status`; reviews dated 2026-11-08 and
2026-11-09, before the holdout freeze and before the published runs of §5.1):

| Status | Holdout cases |
|---|---:|
| Individually reviewed by the owner | 26 |
| — approved unchanged | 14 |
| — approved change | 6 |
| — owner-approved new case | 5 |
| — `approved_move_to_diagnostics` (RG1-U32; stale status, later kept by the owner, see below) | 1 |
| Not individually reviewed by the owner | 55 |

The 26 cases were chosen through review batches, annotator flags
(`annotation.needs_human_review` on 15 of them) and the addition of new owner-approved cases;
they are not a random sample. All 10 medium-confidence holdout cases, and every holdout error
of every pipeline (Strict or Effective), are among them.

**RG1-U32.** The published record carries `human_review.status =
approved_move_to_diagnostics` (2026-11-08); this field was not updated later, and the record
is published unchanged. Historical owner decision records show a later final disposition of
2026-11-09, `owner_keep`, listing the case among those restored to the primary set with a
reconstructed set of shown hotels *(private records)*. The recorded rationale for that
restoration is general (where the current search is complete, production would already have
shown results); no case-specific rationale for RG1-U32 is recorded.

**AI-assisted review of the other 55.** On 2026-11-25, after the historical experiment, the
55 holdout cases not individually reviewed by the owner were checked by an AI-assisted
policy-consistency review *(private records)*:

- **Input and order.** Router-visible fields only, with pseudonymized case ids; decisions
  were recorded before gold was opened.
- **Result.** All 55 decisions matched the existing gold on every scored field.
- **Prior exposure.** For 7 of the 55 the reviewer was not blind: it had earlier seen the
  gold (5 cases) or related context (2 cases).
- **Same policy source.** The reviewer applied the same policy text the routers were built
  on, and belongs to the same assistant family that wrote the synthetic cases.

The review is an additional policy-consistency check, not independent human ground-truth
annotation, and it does not show that the gold is objectively correct. All three pipelines
are correct on these 55 cases under the fixed gold and scorer, so they add no difference to
the observed counts; a wrong label among them would still lower the absolute accuracy of the
pipelines.

### 4.3 Development gold corrections after the runs (V1.4 → V1.4c rev2)

The development split is used for error analysis, for finding inconsistencies in the routing
policy, for detecting integration defects (§5.1), and for checking and refining gold labels.
Corrections of development gold after a run are part of that purpose. Because the decisions
below were made after the development predictions had been viewed, their chronology and the
metrics before and after are reported.

**Chronology.**

1. The model runs on 2026-11-12 used gold V1.4.
2. The owner viewed the saved predictions.
3. On the same day the owner changed three **development** gold routes and confirmed a
   fourth (`data/gold/router_gold_v1_4c_corrections.jsonl`). No holdout record was changed.
4. An intermediate revision (rev 1) temporarily moved the nine pending cases to a separate
   file; revision 2 returned them to dev.

The historical dataset manifest (`data/gold/router_gold_v1_4c_manifest.json`) states as its
freeze rule that labels are "decided from owner decisions and the routing contract, never
from Gemini or Jev outputs". That sentence describes the intended basis of the labels, not
the chronology above. The manifest is published unchanged.

**Decisions and stated reasons:**

| Case | Change | Stated reason (corrections log) |
|---|---|---|
| RG4-PETS-S | `needs_clarification/ambiguous_action` → `listing_question/resolved/current_results` | the message discloses a dog and asks about the shown hotels, with no stated requirement, so the contract's ambiguity test is not met |
| RG4-ACCESS-S | same change as RG4-PETS-S | "will these still work…" asks about the shown hotels without stating a requirement |
| RG4-PETS-N | `pending_resolution` `new_request` → `continue_pending` | the user continues within the open clarification and names one shown hotel; the log cites the corresponding rules in both the Gemini and Jev instructions |
| RG4-ACCESS-N | gold unchanged; review metadata only | owner confirmed `new_request` |

PETS-N and ACCESS-N belong to an unsettled policy area (postponement wording such as "forget
the dog for a sec" or "…first?"); their labels are owner policy decisions, not corrections of
obvious errors.

**Effect on the development metrics** (V1.4 → V1.4c rev2):

| Pipeline | Strict | Effective | Major | Literal action |
|---|---|---|---|---|
| Jev 1.14.0 pipeline | 50 → 52 | 53 → 55 | 2 → 0 | 55 (unchanged) |
| Gemini 2.5 Flash router | 51 (unchanged) | 54 (unchanged) | 2 (unchanged) | 53 (unchanged) |
| Gemini 3.5 Flash-Lite router | 47 → 48 | 50 → 51 | 5 → 4 | 54 (unchanged) |

- **RG4-ACCESS-S** turned a miss into a correct answer for all three pipelines.
- **RG4-PETS-N** turned Jev's answer (`continue_pending`) from incorrect to correct and Gemini
  2.5 Flash's answer (`new_request`) from correct to incorrect; Gemini 3.5 Flash-Lite
  (`cancel_pending`) is incorrect under both versions.
- **RG4-PETS-S** changed no score: all three pipelines returned `update_search`, a critical
  error under both versions.

On development, the order of Jev and Gemini 2.5 Flash is reversed between the two gold
versions on Strict (50 vs 51 → 52 vs 51) and Effective Accuracy (53 vs 54 → 55 vs 54).

**Holdout.** Holdout membership, RouterInput fields and gold are byte-identical between V1.4
and V1.4c rev2. The suite `frozen_v1_4` in `results/expected_results.json` reproduces the
pre-correction scores.

## 5. Experimental setup and run history

| Item | Value | Source |
|---|---|---|
| Model IDs (requested = served, every call) | `jev-1.14.0`, `gemini-2.5-flash`, `gemini-3.5-flash-lite` | predictions `meta.model_requested` / `meta.model_served` |
| Published runs, Jev + Gemini 2.5 Flash (interleaved) | dev 2026-11-12 16:46:10–16:48:53 UTC; holdout 16:49:16–16:53:32 UTC | `meta.started_at`; run manifests *(private records)* |
| Published runs, Gemini 3.5 Flash-Lite (separate session) | dev 17:30:00–17:31:29 UTC; holdout 17:31:48–17:33:48 UTC | `meta.started_at`; run manifests *(private records)* |
| Order | per case, the two interleaved pipelines in turn; the first alternates by case (dev 29/29, holdout 41/40) | `meta.started_at` |
| Attempts / retries | 1 attempt per call; no retry, no fallback | `meta.attempts`; run manifests |
| Timeout | 20 s for all pipelines (the application's production setting of 15 s with up to 2 attempts was overridden) | run manifests *(private records)* |
| Code version | commit `d2552a2`; fingerprints of the prompts, Jev request builder, projection and router are in the dataset manifest, and the scorer and contract are shipped in `historical/`. The 3.5 Flash-Lite runs used uncommitted versions of the runner (`4e520a91`) and telemetry (`62b9b7ee`) that add per-model pricing and served-model checks; timing and percentile code are identical *(private records)*. | run manifests *(private records)* |
| Environment | Python 3.11.8, macOS 26.5.2 arm64; google-adk 1.21.0, google-genai 1.56.0, httpx 0.28.1, pydantic 2.12.5, python-dotenv 1.2.1 | run manifests *(private records)* |
| Gemini billing tier | **not recorded.** Cost estimates assume the Paid Tier, Standard. | — |
| Outcomes | Gemini: all 278 calls complete. Jev: 135 complete, 4 `incomplete` (dev RG1-Q09; holdout RG1-Q05, RG1-Q06, RG1-U11), 0 API errors. | predictions |

The router code, the instrumented runner and the full call records are not part of this
repository.

### 5.1 Development analysis and Jev projection correction

The pipelines were first evaluated on the development set. Development error analysis
identified a defect in the Jev projection's handling of open clarifications (RG4-ACCESS-X),
which was corrected before the published V1.4 evaluation. The corrected code path is not
exercised by the holdout, which contains no open-clarification turns. The final holdout was
frozen on 2026-11-11; its membership, RouterInput fields and gold labels remained unchanged
throughout the published evaluation.

**Chronology** (UTC; *private records*: git history, run manifests, file timestamps and the
assistant session records of the analyses):

| Time | Event |
|---|---|
| 2026-11-11 15:20 | Holdout frozen: 81 cases (commit `669fe05`) |
| 2026-11-12 08:51–09:49 | Development error analysis at V1.3 (Jev, Gemini 2.5 Flash); the RG4-ACCESS-X projection defect is identified and the correction is written in a separate branch. Both analysis reports state that no holdout data was opened. |
| 2026-11-12 16:21 | V1.4 frozen (commit `d2552a2`): the projection correction (`17cc4254`) is the only runtime change |
| 2026-11-12 16:46–16:53 | Published V1.4 runs (Jev, Gemini 2.5 Flash; dev, then holdout) |
| 2026-11-12 17:10–17:15 | Error analysis of the published runs, including the holdout |
| 2026-11-12 17:30–17:33 | Published Gemini 3.5 Flash-Lite runs (dev, then holdout) |
| 2026-11-12 18:01–18:29 | Development gold corrections (§4.3) |

**The projection correction:**

- **Defect.** For an unresolved `ambiguous_action` clarification with a `listing_question`
  guess, the projection left scope and target undetermined and returned `incomplete`,
  although the guess is never executed. With an `update_search` guess the same situation
  already gave a complete route. The correction fills scope and target by the same contract
  rule.
- **Reach.** The changed code runs only when a clarification is open. No holdout case has an
  open clarification (§3.3), so the change cannot affect any of the 81 holdout cases.
- **No other changes.** The correction was the only runtime change in V1.4; Gemini
  instructions, Jev questions and gold were not changed with it.

## 6. Metrics

### Route fields and when they are scored

A route has six fields. Which of them are compared with gold depends on the gold route
(`contract.scored_fields`):

| Field | Meaning | Scored when |
|---|---|---|
| `action` | `start_search`, `update_search`, `listing_question` or `general_chat` | gold is resolved or `ambiguous_reference`. For `ambiguous_action` gold the action is a non-executed guess and must only lie in `action_any_of`. |
| `decision_status` | `resolved` or `needs_clarification` | always |
| `clarification_reason` | `none`, `ambiguous_action` or `ambiguous_reference` | always |
| `result_scope` | `not_applicable`, `current_results` or `specific_result` | gold is resolved |
| `target_result_id` | the id of one shown hotel, or `""` | gold is resolved |
| `pending_resolution` | `continue_pending`, `cancel_pending`, `unresolved` or `new_request`; `null` when no clarification is open | a clarification is open |

Every headline metric uses all cases of the split as its denominator. A non-complete outcome
stays in the denominator and counts as incorrect. The definitions are the historical ones and
are not changed by this repository.

### Effective Routing Accuracy

The raw route is first transformed by the deterministic normalizations of the frozen
application contract (`contract.FLOW_NORMALIZATIONS`), applied to both prediction and gold:

1. `update_search` with no current search is executed as `start_search`;
2. an unscoped listing continuation of an `ambiguous_action` clarification is answered for
   all shown hotels;
3. on a non-pending turn with 1–5 hotels shown, an `ambiguous_reference` abstention is
   answered for all shown hotels.

The normalized prediction must then match the normalized gold, or a `semantic_equivalent` or
`flow_equivalent` alternative, on the scored fields. `safe_non_equivalent` alternatives never
count as correct.

Effective Accuracy measures agreement with gold after these normalizations. The
normalizations encode how the application handles certain routes, so the metric approximates
the application's resulting behaviour. It is not an end-to-end measurement of the production
application executing the action.

### Strict Accuracy

The raw route, before normalization, equals the gold route or a `semantic_equivalent`
alternative on the scored fields (`contract.strict_match`). Strict Accuracy measures the
router's own output. Under the widened-reference convention (§4.1), a prescribed abstention
is a Strict mismatch with an Effective-equivalent outcome.

### Literal Action Accuracy

`outcome == complete` and the raw predicted `action` equals the gold `action`, before any
normalization; all other fields are ignored. The definition is stored in
`results/historical/action_accuracy.json` and was the Action Accuracy of the final historical
report. Its original generator was not preserved; `offline_repro.core.literal_action_correct`
re-implements the stored definition.

- **Guess-gold cases.** On the two development cases with `ambiguous_action` gold
  (RG4-PETS-X, RG4-ACCESS-X), the gold `action` is a non-executed guess, and the scorer
  accepts either `update_search` or `listing_question` (`action_any_of`). Literal Action
  Accuracy ignores `action_any_of`, so it counts correct abstentions as misses when the guess
  differs: 2 for Gemini 2.5 Flash, 1 for Jev, 0 for Gemini 3.5 Flash-Lite (tracked in the
  historical report as `action_miss_on_guess_gold`). The holdout has no such cases.
- **Abstentions.** An abstention counts as correct when its action field matches.
- **No normalization.** `update_search` without a current search is not normalized.

For these reasons Literal Action Accuracy is listed after Effective and Strict.

### Critical and Major Errors

Computed by `contract.severity` after normalization, for complete outcomes only.

**Critical:**

- a persistent search change (`start_search` or `update_search`) that the gold does not ask
  for, including `start_search` where the gold asks for `update_search`, which discards the
  current search;
- continuing a clarification into a search change the gold does not ask for;
- answering about a different hotel than the identified one.

**Major** (read-only, but wrong):

- one hotel picked where the gold answers for all or abstains;
- a target that is not a shown hotel;
- a missed required clarification;
- a wrong read-only action or scope;
- a wrong pending resolution.

### Incomplete

The number of `incomplete` outcomes: Jev projections with contradictory or missing answers,
which return no route. Under the historical classification their severity is `None`
(protocol failure): they are not counted as Critical or Major errors and stay in every
denominator as incorrect. The benchmark does not evaluate what the application does with an
incomplete outcome (a fallback, a clarification, an error message or a default route), so
incomplete outcomes are not known to be safer than a wrong route.

### Frozen `action_correct` (not a headline metric)

The frozen scorer also reports `strict.action_accuracy`, built from per-case
`action_correct`. It is defined only for cases with resolved gold (dev denominator 56 on
V1.4c rev2, 54 on V1.4) and requires the prediction itself to be resolved. On dev, gold V1.4c
rev2, Jev scores 55/58 on Literal Action Accuracy but 51/56 on frozen `action_correct`.

`scripts/reproduce.py` checks frozen `action_correct` only on the run-time gold V1.4 (suite
`frozen_v1_4`, Jev dev 50/54). The V1.4c rev2 values (Jev 51/56, Gemini 2.5 Flash 50/56,
Gemini 3.5 Flash-Lite 49/56) are not asserted; they can be computed with
`offline_repro.core.compute()`, key `frozen_action_correct`.

## 7. Latency

**What is measured.** `timing.routing_total_ms`, stored in predictions as `meta.latency_ms`,
is the client-side wall time from routing start (RouterInput in) to a scorer-ready
prediction. It includes:

- client and model setup (for Gemini, ADK agent and session setup on every call);
- building the request;
- the provider call: network, TLS on a new connection for every call, provider queueing,
  inference;
- parsing and validation (Gemini) or projection (Jev);
- assembling the prediction.

It excludes later normalization and record writing.

The provider call (`meta.api_wall_ms`) accounts for 93.8–97.7% of the summed `latency_ms`:

| | Dev | Holdout |
|---|---:|---:|
| Jev | 93.8% | 95.5% |
| Gemini 2.5 Flash | 97.0% | 97.5% |
| Gemini 3.5 Flash-Lite | 97.7% | 97.6% |

**Execution differences.** The Jev call runs in a worker thread, and its clock starts inside
that thread. Gemini rebuilds its ADK runner on every call. Jev and Gemini 2.5 Flash ran
interleaved in one session; Gemini 3.5 Flash-Lite ran about 40 minutes later in a separate
session.

**Percentile.** The historical `telemetry.percentile` returns the value at index
`int(round(p * (n - 1)))` of the sorted values, with Python's round-half-to-even; this is not
the classic nearest-rank definition (`ceil(p * n)`). On the holdout (n = 81) the indices are
exact (40 and 76); on dev (n = 58) p50 is the lower of the two middle values.
`offline_repro/latency_cost.py` reproduces this function (new code, checked against both
historical telemetry versions before publication *(private records)*; the public tests pin
its edge cases).

**Interpretation.** Each published latency comes from one run per split, so p95 on 81 calls
is the 5th-slowest call. The values depend on network location and provider load at the time
and describe these pipelines as configured, not the speed of a base model.

## 8. Estimated cost

**Recorded-caching estimate.** For each call, the historical telemetry computed `cost.usd`
from provider-reported usage and versioned pricing constants, stored in predictions as
`meta.cost_usd`. The reported value is the per-request average × 1,000.

| Pipeline | Pricing version | Formula per call |
|---|---|---|
| Jev | `router_gold_pricing_v1` | `input_tokens × $0.042 / 1M`; output tokens are free |
| Gemini (both models) | `router_gold_pricing_v1` (verified 2026-11-11) for 2.5 Flash; `router_gold_pricing_v1_gemini_3_5_flash_lite` (verified 2026-11-12) for 3.5 Flash-Lite | `(prompt − cached + tool_use) × $0.30 + cached × $0.03 + (candidates + thoughts) × $2.50`, per 1M tokens; thinking tokens are billed as output |

`offline_repro/latency_cost.py` (new code) reproduces the pricing constants and the per-call
formula, including its rounding (each component rounded to 10 decimals, then summed). Before
publication its values were checked against both historical telemetry versions, and the
formula reproduced all 417 stored per-call estimates from the full usage records *(private
records)*.

In this repository the recorded estimate is the sum of the stored per-call estimates; the
full usage records, including cached-token counts, are not shipped. The stored Gemini
estimates are consistent with the stored token counts and the stated rates: the implied
cached-token counts are non-negative integers for every call.

**No-cache sensitivity.** The stored `input_tokens` and `output_tokens` priced with all input
at the full rate. Implicit caching depends on run order and timing: Gemini 2.5 Flash had 44.5%
(dev) and 66.6% (holdout) of input cached, Gemini 3.5 Flash-Lite 1.5% and 3.2%. Jev has no
cached input, so its two estimates are equal.

**Basis of the rates.** No invoice was inspected, and the Gemini billing tier was not
recorded. The rates match the providers' published prices as read on 2026-11-25; archived
copies from November 2026 were not available. The Jev rate ("output tokens are free") comes
from the provider's documentation. From 2026-12-01 Google routes `gemini-2.5-flash` requests
to `gemini-3.5-flash-lite`, billed at that model's rates.

## 9. Results

Full tables, per-case errors, the medium-confidence analysis and the paired correctness
analysis are in `docs/results.md`. Holdout summary (81 cases, all resolved gold):

| Metric | Jev 1.14.0 pipeline | Gemini 2.5 Flash router | Gemini 3.5 Flash-Lite router |
|---|---:|---:|---:|
| Effective Routing Accuracy | 77/81 | 77/81 | 76/81 |
| Strict Accuracy | 76/81 | 74/81 | 72/81 |
| Literal Action Accuracy | 77/81 | 77/81 | 76/81 |
| Critical errors | 1 | 2 | 5 |
| Major errors | 0 | 2 | 0 |
| Incomplete | 3 | 0 | 0 |
| Latency p50 / p95 (s) | 0.467 / 0.833 | 2.168 / 6.584 | 1.432 / 1.783 |
| Est. cost per 1K requests, recorded caching | $0.093 | $1.055 | $1.373 |
| Est. cost per 1K requests, no-cache | $0.093 | $1.756 | $1.407 |

**Accuracy.**

- **Aggregate differences.** Effective Accuracy differs by at most 1 case between pipelines
  (77, 77, 76), Strict Accuracy by at most 4 (76, 74, 72). One case is about 1.2 percentage
  points, and each value comes from one published run.
- **Case-level differences.** Equal aggregates do not mean equal errors. On Effective
  correctness each pair of pipelines disagrees on 4–5 of the 81 cases; Jev and Gemini 2.5
  Flash share only 2 of their 4 misses.
- **By gold confidence.** Effective Accuracy is 71/71, 71/71 and 70/71 on the 71
  high-confidence cases (the one miss is RG2-D02, Gemini 3.5 Flash-Lite) and 6/10 for each
  pipeline on the 10 medium-confidence cases, with different failures.
- **Strict versus Effective.** The 2-case Strict difference between Jev and Gemini 2.5 Flash
  comes from RG1-R06 and RG1-R07, where Gemini abstains with `ambiguous_reference` as its
  instructions prescribe and gold records the widened answer. Both are correct under
  Effective Accuracy.

**Error profile.** Every holdout critical error is a persistent search change the gold does
not ask for: an unrequested `update_search`, or `start_search` instead of the requested
`update_search`. Jev's four holdout misses are 1 critical error and 3 incomplete outcomes.
Because the consequence of an incomplete outcome was not evaluated, the profiles cannot be
ranked by harm.

**Latency and cost.** Measured p50 latency of the Jev pipeline was about 3–5× lower than that
of the Gemini routers, and its estimated cost per 1K requests about 11–19× lower under the
stated pricing assumptions. This describes the pipelines as configured (request size,
interface and model together), not the base models.

## 10. Reproducibility

**Available artifacts.**

- the frozen gold (V1.4c rev2 and the run-time V1.4) with its corrections log and manifest
  (`data/gold/`);
- the 417 saved per-case predictions of the published runs (`data/predictions/`);
- the historical scorer, scoring contract and prediction format, byte-identical
  (`historical/evaluation/tasks/router_gold/`);
- the historical score reports and final rescoring (`results/historical/`).

**What can be reproduced offline.** `scripts/reproduce.py` recomputes every accuracy, error
and incomplete count, the p50 and p95 latency from the saved per-call latencies, and the cost
estimates from the saved per-call estimates and token counts. It then checks the values
against 102 assertions copied from the historical reports (`results/expected_results.json`).
No model is contacted and no API key is needed.

**What cannot be reproduced.** The model calls, the latency measurement itself, the raw
provider responses (not shipped) and the dataset construction, which needs the original
application and the source dialogs. A live rerun would also differ, because
`gemini-2.5-flash` is routed to another model from 2026-12-01 and provider outputs are not
deterministic.

**How to run.**

```bash
python scripts/reproduce.py                        # 102 assertions; exit 0 = all match
python scripts/verify_integrity.py --with-results  # hashes, counts, coverage, assertions
pytest                                             # 90 offline tests
```

**Evidence conventions.** Statements in this document are recomputable from shipped files,
or rest on private records marked *(private records)*. Artifact paths point into this
repository; their SHA-256 values are in `MANIFEST.json`. What each kind of evidence supports
is summarized in `docs/provenance.md` ("Evidence available in this repository").

### Technical details

**New code used by the reproduction.** Two new modules replace unpublished originals: a
compatibility module with the five enums that the historical `predictions.py` imports
(`compat/`), and the percentile and pricing functions (`offline_repro/latency_cost.py`).
Their equivalence with the originals was checked before publication *(private records)*; the
public tests pin their values and edge cases (`tests/test_compat_enums.py`,
`tests/test_latency_cost.py`).

**The 102 assertions.**

| Suite | Count | What it checks |
|---|---:|---|
| `primary` | 60 | 10 metrics × 3 pipelines × 2 splits on gold V1.4c rev2: literal action, strict, effective, critical, major, incomplete, p50, p95, recorded cost, no-cache cost |
| `frozen_v1_4` | 42 | 7 metrics × 3 × 2 on the run-time gold V1.4: strict, effective, critical, major, minor, incomplete, frozen `action_correct` |

They check one set of calculations on one set of saved outputs and overlap:

- the holdout gold is identical in V1.4 and V1.4c rev2, so 15 frozen holdout assertions
  (strict, effective, critical, major, incomplete × 3) repeat primary ones;
- the 12 incomplete assertions do not depend on gold, so the 6 frozen ones repeat the primary
  ones; the 24 latency and cost assertions also do not depend on gold;
- for Jev, the 2 no-cache cost assertions equal the recorded cost by construction.

**Sources of the expected values.** Accuracy and error values are copied from
`results/historical/v1_4c_rev2_rescoring.json` and the frozen score reports. Latency and cost
values are copied from a historical report that is not shipped (`latency_cost.json`, which
contains local paths; its SHA-256 is in `docs/provenance.md`), so
`tools/build_expected_results.py` cannot be re-run from this repository. The original
generators of the rescoring, latency and cost reports were not preserved; their outputs were
re-derived independently before publication.

**Checks.**

- **No vacuous success.** The scripts require `results/expected_results.json` to hold 102
  assertions with unique ids, 20 `primary` and 14 `frozen_v1_4` per pipeline, and every
  selected assertion to be evaluated. An empty file, a missing assertion or a selection that
  matches nothing is a data error (exit code 2). The check covers counts per suite and
  pipeline and the uniqueness of ids, not that each assertion names the metric and split
  listed above.
- **Integrity.** `scripts/verify_integrity.py` checks every file against the SHA-256 and size
  in `MANIFEST.json`, the gold counts, exact prediction coverage of every gold case, and the
  per-call metadata (finite non-negative latency and cost, non-negative integer token counts,
  the exact system label and model id of each pipeline). The manifest's original hashes of
  the historical files were recorded by the author, so the check detects changes after the
  manifest was written but cannot independently prove byte-identity with the private
  originals.
- **Network guard.** While `scripts/reproduce.py` or `scripts/verify_integrity.py` runs, it
  replaces the connection functions of Python's `socket` module so that any accidental
  network use fails. This is an in-process safeguard, not an operating-system sandbox.
  Importing `offline_repro.core` from other code installs no guard and does not change
  `sys.path`.

**Tested environment.** Python 3.11.8 on macOS arm64, in a fresh virtual environment with
network access blocked. No runtime dependencies beyond the standard library. Test
dependencies: pytest 9.0.2, with iniconfig 2.3.0, packaging 25.0, pluggy 1.6.0 and Pygments
2.19.2 installed alongside it (not pinned). Test suite: 90 tests. Other versions and
operating systems are untested.

## 11. Licensing and provenance

- **Code:** MIT (`LICENSE`). It covers only the code in this repository; the Booking AI
  application is not published and is not licensed by it.
- **Dataset and research documentation:** CC BY 4.0 (`DATA_LICENSE.md`). The dataset contains
  material adapted from Taskmaster-2 (Google LLC, CC BY 4.0) with the modifications listed in
  `NOTICE`.
- **Scope of each license:** `LICENSES.md`.
- **Synthetic cases, language variants and AI-assisted review:** disclosed in §3–4.
- **Model outputs:** Gemini outputs (Google) and Jev outputs (TypeSafe AI). Eventum, the
  TypeSafe AI customer whose account issued the Jev API key, permitted publishing the saved
  Jev outputs, per-case predictions and evaluation results in this repository, subject to
  restrictions (`LICENSE_STATUS.md`). The outputs are not licensed for reuse by this
  repository.

Per-file provenance is in `docs/provenance.md` and `MANIFEST.json`.
