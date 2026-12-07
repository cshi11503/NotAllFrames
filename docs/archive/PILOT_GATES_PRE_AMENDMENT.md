# Initial two-pair existing-dataset pilot gates

**Current status:** the exact four MVP-PT source clips have since been acquired under separate bounded approval and technically validated. Neither pair has passed scientific review; see [`SCIENTIFIC_ELIGIBILITY_REVIEW.md`](SCIENTIFIC_ELIGIBILITY_REVIEW.md). The metadata-only/pre-acquisition steps below are preserved as an audit record. The scientific acceptance gates remain unchanged. Passing them does not authorize model inference or expansion. See also [`ELIGIBILITY_FIRST_SELECTION_PROTOCOL.md`](ELIGIBILITY_FIRST_SELECTION_PROTOCOL.md), which applies to future candidates only.

## Before any source-video acquisition

1. The user approves the revised pilot plan.
2. The exact MVP annotation rows, pair key, questions, answers, and release version are rechecked from metadata.
3. A source-authorized per-video retrieval route is confirmed; the documented bulk archive route is not used.
4. Applicable annotation and source-media licenses are recorded and the discrepancy in MVP repository license indicators is resolved for intended use.
5. Stop if any of these conditions is unclear. No dataset substitution or bulk download without a new approval.

## Before any condition is eligible for evaluation

1. **Integrity and provenance:** preserve originals; record source identity in a private key, hashes, video decode metadata, frame rate, duration, dimensions, frame indices, timestamps, and transforms.
2. **Pair and history labels:** exact same question and opposite answers are independently verified against both E3-source histories. Preserve original answers and document any fixed label mapping.
3. **E0 ambiguity:** both external blinded reviewers judge final-frame-only evidence insufficient and identify no answer shortcut.
4. **E1 insufficiency:** both reviewers independently judge the equal-budget selected observations insufficient to distinguish the histories.
5. **E2 sufficiency:** both reviewers recover both correct answers from the same number of frames used in E1. If the decisive evidence is distributed and cannot be covered at that budget, the pair fails this comparison.
6. **E3-source/E3-model:** E3-source is human-only and verifies full history. Each E3-model budget (8, 16, 32, 64 frames) is assessed separately; it is eligible only if both reviewers find it sufficient and shortcut-free.
7. **Leakage:** hide labels, source identifiers, filenames, condition names, sampling policy, frame budget, annotation intervals, metadata, and ordering cues. Reject material camera/scene/appearance/temporal shortcuts that predict the label independently of queried evidence.
8. **Two independent reviews:** reviewers work separately on randomized opaque packets. The researcher is not an independent reviewer. A disagreement, uncertain validation, or failed criterion blocks the affected pair/condition; there is no researcher majority override.
9. **Offline technical checks:** label stripping, equal-budget comparisons, evidence-generation integrity, and metrics operate as specified before any later evaluation. These are offline checks only.

Both initial pairs must pass all applicable scientific and technical gates before expansion is considered. No additional dataset pairs, model downloads, GPU allocation, hosted requests, or inference are authorized by a gate pass alone.
