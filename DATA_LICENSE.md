# Data and documentation license: CC BY 4.0

The Golden Dataset and the research documentation in this repository are licensed under the
**Creative Commons Attribution 4.0 International License (CC BY 4.0)**:
https://creativecommons.org/licenses/by/4.0/ (legal code:
https://creativecommons.org/licenses/by/4.0/legalcode).

Copyright (c) 2026 Leyla Mehtiyeva, except for third-party material identified below, which
remains under its own terms.

## Covered material

| Path | Content |
|---|---|
| `data/gold/router_gold_v1_4c_primary.jsonl` | final Golden Dataset V1.4c rev2 (139 cases: 58 development, 81 holdout) |
| `data/gold/router_gold_v1_4_primary.jsonl` | gold V1.4, used at run time |
| `data/gold/router_gold_v1_4c_corrections.jsonl` | correction log V1.4 → V1.4c rev2 |
| `data/gold/router_gold_v1_4c_manifest.json` | dataset manifest V1.4c rev2 |
| `README.md`, `docs/*.md` | research documentation |

## Origin of the dataset

- **112 cases are adapted from Taskmaster-2** (TM-2-2020, hotels domain), published by
  Google LLC under CC BY 4.0. The adapted material includes the routed user messages
  (original wording or owner-approved language variants) and the dialog context used to
  reconstruct each case. The modifications are listed in `NOTICE`. The Taskmaster-2 material
  remains subject to its own CC BY 4.0 license and attribution requirements; this license does
  not replace them.
- **27 cases are synthetic.** They were written by an AI assistant (Claude) and reviewed by the
  dataset owner. They contain no Taskmaster-2 text.
- **Annotations** (gold routes, scored fields, alternatives, review and provenance metadata)
  were created for this benchmark.

## Attribution

When you share this dataset or an adaptation of it:

1. **This dataset.** Credit "Gemini vs Jev Router Benchmark, Golden Dataset V1.4c rev2,
   Leyla Mehtiyeva (2026)", link to this license, and indicate whether you made changes.
2. **Taskmaster-2.** Keep the attribution in `NOTICE`: the authors (Bill Byrne, Karthik
   Krishnamoorthi, Saravanan Ganesh, Amit Dubey, Kyu-Young Kim, Andy Cedilnik, Google LLC), the
   source link, the CC BY 4.0 license link, and the statement that the material was modified.

## Not covered

The following are not licensed under CC BY 4.0 by this file:

- saved model outputs;
- the historical reports that contain them;
- code.

See `LICENSES.md`.

CC BY 4.0 grants no trademark or patent rights. "Gemini", "Jev", "Taskmaster" and "Google" are
names of their respective owners. Their use here is descriptive and implies no endorsement.
