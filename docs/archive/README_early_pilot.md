# Seeing Enough

Pilot on whether VLM answers respond to the discriminative value of new physical evidence, not merely the number of observations.

This is a small diagnostic pilot, not a novelty claim. The scientific question is whether a VLM distinguishes observations that carry decisive physical evidence from equal-sized observations that do not, and abstains when the history cannot be distinguished.

## Pilot status

- The user approved **metadata verification and selective-source feasibility research for exactly two MVP pairs**. This does not authorize source-video acquisition.
- The four annotation rows and pair mappings are verified at Hub revision `335f313b2b1c42c955d5c53f4ca7e66ce70b96eb`. Metadata-only ZIP range inspection confirmed all four clips in the official Perception Test validation archive and none in the official sample archive. Selective retrieval is technically feasible; acquisition is still NO-GO pending separate approval.
- E0 is the final frame; E1 and E2 are independent equal-frame-budget conditions, respectively insufficient and discriminative; E3-source is for human validation only; E3-model is a separate 8/16/32/64-frame candidate representation.
- The original L01/C01 manual recording plan is preserved as an archived alternative in [`docs/archive/RECORDING_GUIDE_L01_C01.md`](docs/archive/RECORDING_GUIDE_L01_C01.md). It is not the active pilot.
- Two external reviewers must independently approve candidate ambiguity, evidence sufficiency, and shortcut controls. The researcher’s own judgment is not independent validation.
- No model inference, weights, GPU allocation, or hosted call is authorized.

## Phase 1 deliverables

- [`docs/RELATED_WORK.md`](docs/RELATED_WORK.md) and [`docs/NOVELTY_MATRIX.csv`](docs/NOVELTY_MATRIX.csv): three independent literature reviews with confirmed/possible/unverified overlap.
- [`docs/DATASET_FEASIBILITY.md`](docs/DATASET_FEASIBILITY.md): dataset access, candidate annotations, licensing and scientific eligibility.
- [`docs/CANDIDATE_VALIDATION.md`](docs/CANDIDATE_VALIDATION.md): exact four-row verification, pair mapping, licensing evidence, selective-access investigation, and acquisition decision.
- [`docs/REVISED_PILOT_PLAN.md`](docs/REVISED_PILOT_PLAN.md): proposed two-pair pilot, controls and approval gates.
- [`docs/archive/RECORDING_PROTOCOL.md`](docs/archive/RECORDING_PROTOCOL.md): preserved ten-pair manual protocol, archived alternative.
- `data/templates/`: per-video ground-truth schema, E0–E3 evidence annotation CSV, recording sheet, frozen manifest CSV/schema, and model response schema.
- `src/prepare_conditions.py`, `src/prepare_e3_candidates.py`, and `src/render_conditions.py`: prepare controlled observation manifests and derived frames. E3-source is excluded from model inputs.
- `src/inference.py`: model-independent response contract and disabled Qwen/hosted adapter placeholders.
- `src/evaluate.py`: pair-weighted metrics including abstention, unsupported answers, paired consistency, recovery accuracy, and revision.
- [`docs/RESOURCE_ESTIMATE.md`](docs/RESOURCE_ESTIMATE.md): Qwen2.5-VL-7B-Instruct storage/workload planning.

No source-video acquisition or inference is underway. The official Perception Test source materials are marked CC BY 4.0, while the MVP annotation license scope remains unclear because its GitHub and Hugging Face indicators differ. Any source-video acquisition requires separate user approval. Do not use the archived manual instructions unless the public-data route fails and the pilot is explicitly redirected.
