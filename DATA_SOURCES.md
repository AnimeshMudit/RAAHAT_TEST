# Data sources

PDFs in `data/` that feed the search index. Checked on 24 December 2026 by reading each file's own
text, not by contacting the owners. This is not legal advice.

**This repository is public, so every PDF here is being redistributed.** Text from them is also stored
in `faiss_index/index.pkl`, and earlier copies stay in git history even after a file is deleted.

| File | Owner | What the file says | May we redistribute? |
|---|---|---|---|
| `who_doing_what_matters_in_times_of_stress.pdf` | World Health Organization, 2020 | CC BY-NC-SA 3.0 IGO | **Yes**, non-commercially, with credit and the same licence for adaptations |
| `DBT-Crisis-Survival-Skills-Workbook.pdf` | Choosing Therapy, Inc., 2025 | "All rights reserved" on its pages | **No, not without permission.** Remove or get written permission |
| `PFA-Intro-low.pdf` | IFRC Reference Centre for Psychosocial Support, 2019 | Copyright notice; asks to be contacted about translation or adaptation | **Unclear.** Ask psychosocial.centre@ifrc.org |
| `Acceptance_and_Commitment_Therapy_Workbook.pdf` | metaFox GmbH, 2024 | No licence found | **Unclear.** Ask hello@metaFox.eu |
| `CBT-Group-Program-for-Depression-Patient-Manual.pdf` | University of Michigan (per earlier project notes) | Authors named; no licence found | **Unclear.** Ask the university |
| `Grounding-Exercise.pdf` | Abbe Knake (from file details) | No licence found | **Unclear.** Find the original source or replace |
| `Definitions and Examples of 15 Cognitive Distortions(1).pdf` | Compiled by the project team (from file details) | No source or licence given | **Unclear.** Confirm where the wording came from |

"Unclear" means no permission was found, so treat it as not allowed until confirmed.

After removing or replacing a PDF, rebuild the index (see the README).
