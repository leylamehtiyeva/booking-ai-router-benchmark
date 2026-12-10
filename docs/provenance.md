# Provenance of every file

Generated together with `MANIFEST.json`. Categories:

- **historical:** byte-identical copy of an original artifact;
- **derived:** deterministic transformation of historical artifacts;
- **new:** publication infrastructure written for this repository, including two modules that
  replace unpublished originals (see "Replacement modules").

Origins use logical names:

- `Booking_ai_agent@<commit>:<path>` is a file in the original application repository at that
  commit;
- `eval_runs:<path>` is a file in the private run-output directory of the experiment.

Neither location is shipped in this repository.

**What the hashes prove.** The SHA-256 values below and in `MANIFEST.json` let a reader detect
any change to the shipped files after publication. The "original" hashes were recorded by
the author from the private sources. A reader cannot independently confirm that a shipped
file is byte-identical to its private original.

## Historical files

| Path | Origin | SHA-256 | Publication gate |
|---|---|---|---|
| `historical/evaluation/__init__.py` | Booking_ai_agent@d2552a2:evaluation/__init__.py | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | — |
| `historical/evaluation/tasks/__init__.py` | Booking_ai_agent@d2552a2:evaluation/tasks/__init__.py | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | — |
| `historical/evaluation/tasks/router_gold/__init__.py` | Booking_ai_agent@d2552a2:evaluation/tasks/router_gold/__init__.py | `0dcf1d703db6606ce2b075f5d351c5de6581a77fb2aa6473d7e28346761a2a71` | — |
| `historical/evaluation/tasks/router_gold/scorer.py` | Booking_ai_agent@d2552a2:evaluation/tasks/router_gold/scorer.py | `a2ebca8c785ad824a786120f610ce76775844db8f277c04510a53f1e39088b3e` | — |
| `historical/evaluation/tasks/router_gold/contract.py` | Booking_ai_agent@d2552a2:evaluation/tasks/router_gold/contract.py | `c1817e38445e22e1b50cd10b921cce5ca71b56cdb943b7ab34b567cfcbbf5856` | — |
| `historical/evaluation/tasks/router_gold/predictions.py` | Booking_ai_agent@d2552a2:evaluation/tasks/router_gold/predictions.py | `e502f5999646477b55059af439a1043d9713ee279864b0f1dd01878dd8a54f09` | — |
| `data/gold/router_gold_v1_4c_primary.jsonl` | evaluation/datasets/router/router_gold_v1_4c_primary.jsonl (rev 2, uncommitted) | `0b0aba84b505ba6d3c34007ea95451e7e5f4ec4c96ab0c616810ab412c4aa7a8` | G2 |
| `data/gold/router_gold_v1_4c_corrections.jsonl` | evaluation/datasets/router/router_gold_v1_4c_corrections.jsonl (rev 2, uncommitted) | `f0481dc8f24b712d571520d3f3142e5415a55122621931c4230fb754fb7c2151` | G2 |
| `data/gold/router_gold_v1_4c_manifest.json` | evaluation/datasets/router/router_gold_v1_4c_manifest.json (rev 2, uncommitted) | `e30c2bed7ba187b01a0c43b19ada33b1ab0bfa0e6837bd4e49c8ca6b08e36540` | G2 |
| `data/gold/router_gold_v1_4_primary.jsonl` | Booking_ai_agent@d2552a2:evaluation/datasets/router/router_gold_v1_4_primary.jsonl | `a7bcd4de3c43c7c59a7c8929f91b8ab8c45be77afdef60592b63401f5be4bf33` | G2 |
| `data/predictions/dev/jev_1_14_0.jsonl` | eval_runs:gemini_vs_jev_v1.4/dev_run/derived/predictions/jev_predictions.jsonl | `4ad48672da85ab75e8e384c1785d07d7fd21bf3ff427d6080f3a2abdf2983a52` | G3 (Jev outputs) |
| `data/predictions/holdout/jev_1_14_0.jsonl` | eval_runs:gemini_vs_jev_v1.4/holdout_run/derived/predictions/jev_predictions.jsonl | `5fbba6c77f6ec59c19b42fa439a294ff368ab913ef7b333f99df6f14324a1d24` | G3 (Jev outputs) |
| `data/predictions/dev/gemini_2_5_flash.jsonl` | eval_runs:gemini_vs_jev_v1.4/dev_run/derived/predictions/gemini_predictions.jsonl | `ca5c6efd567b390340c848584baa7710cb8ac6035b718ba6932d7e03a433ec07` | - |
| `data/predictions/holdout/gemini_2_5_flash.jsonl` | eval_runs:gemini_vs_jev_v1.4/holdout_run/derived/predictions/gemini_predictions.jsonl | `7e96e7ca1bbcad01933aab5233cd66eed3ccacebaee758ede24267b6d2a4f9e5` | - |
| `data/predictions/dev/gemini_3_5_flash_lite.jsonl` | eval_runs:gemini_3_5_flash_lite_v1.4/dev_run/derived/predictions/gemini_predictions.jsonl | `94f49f5299c405e377b33c9829e8662bf38d61f7d6f98396876c57823c433ccb` | - |
| `data/predictions/holdout/gemini_3_5_flash_lite.jsonl` | eval_runs:gemini_3_5_flash_lite_v1.4/holdout_run/derived/predictions/gemini_predictions.jsonl | `0f2875fc0ee1a510fb3a3bc164d1b704191434d80774b6070952508610edf6c3` | - |
| `results/historical/v1_4c_rev2_rescoring.json` | eval_runs:router_gold_v1_4c_rev2_report/v1_4c_rev2_rescoring.json | `e39b622871fc2b2d07c43a981c31f51e9ce45aa45e1d071e354285b597ead78a` | G3 (contains Jev records) |
| `results/historical/action_accuracy.json` | eval_runs:gemini_3_5_flash_lite_v1.4/action_accuracy/action_accuracy.json | `ed1ce9c4975bd7e99f4b90abdd289cf52f8002402f026f759d576606bdc9a755` | - |
| `results/historical/score_report_v1_4/gemini_vs_jev_v1.4_dev.json` | eval_runs:gemini_vs_jev_v1.4/dev_run/derived/score_report.json | `0ca41b26ebd84e692afa3bf194ccf00d92a9b7076e7295840ba14067c7aaaf23` | G3 (contains Jev records) |
| `results/historical/score_report_v1_4/gemini_vs_jev_v1.4_holdout.json` | eval_runs:gemini_vs_jev_v1.4/holdout_run/derived/score_report.json | `bb9b9ff190b2524e9f1133e4d74f37b0fc25e0513237c3e9080ae1f30ba139cd` | G3 (contains Jev records) |
| `results/historical/score_report_v1_4/gemini_3_5_flash_lite_v1.4_dev.json` | eval_runs:gemini_3_5_flash_lite_v1.4/dev_run/derived/score_report.json | `827db634a0ec886063833b7e9ea20ee6d0091f1320fda042cba59443bc3e7c05` | - |
| `results/historical/score_report_v1_4/gemini_3_5_flash_lite_v1.4_holdout.json` | eval_runs:gemini_3_5_flash_lite_v1.4/holdout_run/derived/score_report.json | `85443a98fb455feba4b7cff4766e531bb2e91c238e726ff8d312a5a6796d9e2a` | - |

Gates:

- **G2:** dataset license and attribution (CC BY 4.0, `DATA_LICENSE.md`, `NOTICE`);
- **G3:** Eventum, the TypeSafe AI customer whose account issued the Jev API key, permitted publishing the saved Jev outputs, per-case predictions and evaluation results in this repository, subject to the restrictions described in `LICENSE_STATUS.md`. This is permission to publish, not a reuse license.

The code license (MIT) and the treatment of the application schema modules are settled; see
`LICENSE_STATUS.md`.

**Final gold not committed.** The final gold V1.4c rev2 files were frozen on 2026-11-12 but
are not committed in the application repository; their manifest records them as "binding once
committed". The holdout records are byte-identical to gold V1.4, committed at `d2552a2`.

**Dataset manifest text.** The freeze rule in `router_gold_v1_4c_manifest.json` ("never from
Gemini or Jev outputs") is historical text and is published unchanged. It does not describe
the chronology of the development corrections, which were decided after the predictions had
been viewed (`docs/methodology.md` §4.3).

**V1.4 dataset manifest.** `router_gold_v1_4c_manifest.json` records the SHA-256 of the V1.4
dataset manifest (`base.manifest_sha256`). That manifest is not shipped: it is not needed for
reproduction and contains references to unpublished documents. Gold V1.4 itself
(`router_gold_v1_4_primary.jsonl`) is shipped.

## Replacement modules (new code)

Two new modules replace unpublished originals. They are **not** historical files and are not
byte-identical to anything.

| New file | Replaces (not shipped) | Original SHA-256 |
|---|---|---|
| `compat/app/schemas/conversation_route.py` | application schema module; source of the five enums imported by the historical prediction format: Booking_ai_agent@d2552a2:app/schemas/conversation_route.py | `bc59bbe3d09be9900d243006413c1416b3de846e7710787d5eae78bd51fbac47` |
| `offline_repro/latency_cost.py` | historical telemetry module, version used by the Gemini 3.5 Flash-Lite runs: telemetry.py (uncommitted working-tree version used by the Gemini 3.5 Flash-Lite runs) | `62b9b7ee6128ff582dd194510c9548d9f6db390a77089925b0e9a7c2004a8fdb` |
| `offline_repro/latency_cost.py` | historical telemetry module, version used by the Jev and Gemini 2.5 Flash runs: Booking_ai_agent@d2552a2:evaluation/tasks/router_gold/telemetry.py | `f9c6db895fe97984097fc14396f3dcdec9e0e8e8031f8b937e54efba4a2b7b0d` |

- `compat/app/schemas/conversation_route.py` defines only the five enums imported by the
  historical `predictions.py` (`ConversationAction`, `ResultScope`, `ConversationDecisionStatus`,
  `ClarificationReason`, `PendingResolution`), with the original class names, members, values,
  order and base classes. Nothing else from the original module is reproduced.
- `offline_repro/latency_cost.py` reproduces the historical percentile function, the pricing
  constants and the per-call cost formula with its rounding.
- **Equivalence.** Before publication both modules were compared with the originals: enum
  members and values; percentile results on 20,006 value lists at 8 percentiles; pricing
  constants; the per-call cost formula on 100,000 random usages and on all 417 stored
  per-call estimates. No difference was found *(private records)*. This comparison cannot be
  repeated from this repository. `tests/test_compat_enums.py` and `tests/test_latency_cost.py`
  pin the values and edge cases.

## Other unpublished files

Eight further files of the original set are not shipped: application modules that the original
schema module imports, two package markers, and the V1.4 dataset manifest. None of them is
needed to reproduce the results. Their names and hashes are not published. Instead the
repository records one aggregate commitment:

- **Commitment (SHA-256):** `bc768f9fd3804946bbc58999592fb35b93487fabdac410efbcbb3941afedce3b`
- **Method:** SHA-256 of the sorted lines `<file SHA-256>  <origin>`, one per file, joined by
  newlines with a trailing newline.

The commitment lets the author later demonstrate which files were withheld. It does not let a
reader verify the content of those files, and it reveals nothing about them.

## Derived files

**`results/expected_results.json`.** `tools/build_expected_results.py` copies values (no
recomputation) from the listed historical reports.

- `latency_cost.json` is not shipped, because it contains local absolute paths. Its SHA-256
  is recorded instead. As a result the tool cannot be re-run from this repository.
- **Determinism:** re-running the tool on the same sources yields the same output SHA-256.

Sources:

| Source | SHA-256 | Shipped |
|---|---|---|
| `eval_runs:router_latency_cost_v1_4c_rev2/latency_cost.json` | `fd93af9401035360931ca129390182b0d214736a0566e4d5f2f2b554e8119102` | no |
| `results/historical/score_report_v1_4/gemini_3_5_flash_lite_v1.4_dev.json` | `827db634a0ec886063833b7e9ea20ee6d0091f1320fda042cba59443bc3e7c05` | yes |
| `results/historical/score_report_v1_4/gemini_3_5_flash_lite_v1.4_holdout.json` | `85443a98fb455feba4b7cff4766e531bb2e91c238e726ff8d312a5a6796d9e2a` | yes |
| `results/historical/score_report_v1_4/gemini_vs_jev_v1.4_dev.json` | `0ca41b26ebd84e692afa3bf194ccf00d92a9b7076e7295840ba14067c7aaaf23` | yes |
| `results/historical/score_report_v1_4/gemini_vs_jev_v1.4_holdout.json` | `bb9b9ff190b2524e9f1133e4d74f37b0fc25e0513237c3e9080ae1f30ba139cd` | yes |
| `results/historical/v1_4c_rev2_rescoring.json` | `e39b622871fc2b2d07c43a981c31f51e9ce45aa45e1d071e354285b597ead78a` | yes |

## New files

Everything else listed in `MANIFEST.json` with category `new`.

## Evidence available in this repository

### Recomputed from shipped files

| Value | Computed from |
|---|---|
| Effective, Strict and Literal Action Accuracy; critical, major and minor errors; incomplete counts; frozen `action_correct` | gold + predictions + historical scorer and contract |
| Per-case errors, medium-confidence analysis, development before and after corrections | the same, with gold V1.4 and V1.4c rev2 |
| Latency p50 / p95; share of the provider call | `meta.latency_ms`, `meta.api_wall_ms` (stored measurements) |
| Recorded-caching cost | sum of stored `meta.cost_usd` |
| No-cache cost | stored `meta.input_tokens` / `meta.output_tokens` × pricing constants in `offline_repro/latency_cost.py` (new code; see "Replacement modules") |
| Implied Gemini cache shares | stored `meta.cost_usd` and token counts with the stated rates |
| Requested and served model ids, attempts, run start times and order | stored `meta` fields |
| Dataset composition, splits, holdout coverage, review status, exposure flags, overlap annotations, language variants | gold records |
| Holdout identity between V1.4 and V1.4c rev2 | the two shipped gold files |

### Rests on historical or private records not shipped

| Statement | Record |
|---|---|
| Latency measurement itself, the per-call cost computation from full usage (cached tokens), thinking tokens | call records |
| Byte-identical Gemini system instructions per call; prompt and Jev question texts; prompt fingerprints | call records, original application repository |
| Byte-identity of `historical/` files with the private originals | original application repository |
| Equivalence of `compat/` and `offline_repro/latency_cost.py` with the unpublished originals | private equivalence check |
| Holdout unchanged since the 2026-11-11 freeze (versions before V1.4) | private dataset versions |
| Development analysis and chronology, the Jev projection change and its scope, no gold or prompt change with it | run manifests, application repository history, assistant session records of the 2026-11-12 analyses |
| Owner decision to keep RG1-U32 | historical owner decision records (2026-11-09), original application repository |
| AI-assisted review of 55 holdout cases | private review records |
| Expected latency and cost values | `latency_cost.json` (not shipped) |
| Timeout and production settings, environment of the runs | run manifests, application `ARCHITECTURE.md` |
