# License and publication status

The license structure is in `LICENSES.md`. Status of each publication gate:

| Gate | Subject | Status |
|---|---|---|
| G1 | License for the code | **Chosen: MIT** (`LICENSE`). Rights in individual files have not been independently verified (see below). |
| G2 | Dataset license and attribution | **Chosen: CC BY 4.0** (`DATA_LICENSE.md`), Taskmaster-2 attribution in `NOTICE`. |
| G3 | Publication of saved Jev outputs | **Permission to publish confirmed by Eventum**, the TypeSafe AI customer whose account issued the Jev API key, for the saved Jev outputs, per-case predictions and evaluation results in this repository, subject to the conditions below. This is permission to publish, not a reuse license. |
| S1 | Publication of application schema modules | **Resolved by not publishing them.** A new compatibility module (`compat/`) provides the five enums the scorer needs. |

## What has not been verified

- **Ownership of the historical files.** The historical evaluation files in `historical/` come
  from the owner's private repository and are licensed by the owner as their author. Their
  authorship has not been independently audited. The extent of AI-assisted authorship and any
  third-party contribution have not been assessed.
- **Provider outputs and permission.**
  - The Gemini outputs (Google) and the Jev outputs (TypeSafe AI) in `data/predictions/` and
    in the per-case records in `results/historical/` are included by the owner's decision.
    They are not licensed by this repository.
  - The Jev API key used in the runs was issued through Eventum's account with TypeSafe AI.
    Eventum is the Customer under the TypeSafe AI Master Customer Agreement (MCA).
    Section 4.2 of the MCA transfers to the Customer any rights TypeSafe AI has in outputs,
    to the extent such rights exist.
  - Eventum confirmed that the saved Jev outputs, per-case predictions and evaluation results
    may be published in this repository. Eventum does not require attribution. The permission
    was given by Eventum, not by TypeSafe AI. The correspondence itself is not part of this
    repository.
  - The permission covers publication in this repository only. It is not a license to reuse,
    redistribute or build on the Jev outputs, and this repository grants no such license.
  - MCA Section 2.3(b) prohibits using the outputs for model distillation, for training a
    model to imitate the service, and for developing a similar or competing product.
  - Historical reports containing Jev records (`results/historical/score_report_v1_4/gemini_vs_jev_v1.4_*.json`,
    `results/historical/v1_4c_rev2_rescoring.json`) fall within the evaluation results covered
    by Eventum's permission. This section records that permission; it is not an independent
    audit of ownership or third-party rights in the outputs.
- **Third-party terms in general.** Third-party rights other than the Taskmaster-2 CC BY 4.0
  terms have not been reviewed.

## Scope

The licenses apply only to the files in this repository. The Booking AI application, from
which the historical evaluation files were taken, is **not** published and is **not**
licensed by this repository.
