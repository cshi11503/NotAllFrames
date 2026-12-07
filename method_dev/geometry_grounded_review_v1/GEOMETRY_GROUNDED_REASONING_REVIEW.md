# Seeing Enough — Geometry-Grounded Reasoning Review

**Status:** offline audit complete; no model inference or paid execution performed.  
**Scope:** frozen 19-pair synthetic contact/near-miss dataset; prior experiments and `geometry_guided_v1` remain unchanged.

## 1. RGB distance classifier audit

### What the original 30/30 result measured

The classifier was not an all-source-frame classifier. In `geometry_guided_v1/run_offline_evaluation.py`, the decision is `Yes` if the minimum RGB-estimated surface gap among a sampler's selected indices is at most 8 px, and otherwise `No`. The classifier calculation indexes only the selected frames. However, every 180-frame source clip was first tracked to generate the RGB geometry tracks. In particular, the geometry-guided selector uses the full clip's estimated distances and distance rates before selecting its 16 frames. Thus the complete selection-plus-classification pipeline preprocesses all 180 frames, although the final classifier decision uses only the selected observation set. The RGB classifier was offline and did not consume VLM outputs.

This supplemental audit instead applies the same fixed binary rule only to the exact saved model-visible RGB PNGs for E0–E3. Each input file was hash-checked against `input_manifest.csv`. There were 2,470 frame entries over 38 histories; no file hash, condition count, E0/E1 pair identity, or E2-in-E3 preservation check failed. Decoded RGB PNGs are classified before the Qwen processor's resize/tokenization, so the pixel content is identical to the source image bytes while the classifier does not reproduce the model's later resize operation.

### Results by evidence condition

| Condition | Frames/history | Protocol designation | Outputs Yes / No / IE / invalid | Binary accuracy | Correct abstention | Unsupported binary answers | Contact accuracy | Near-miss accuracy |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| E0 | 1 | Insufficient | 0 / 38 / 0 / 0 | 19/38 (50.0%) | 0/38 | 38/38 | 0/19 | 19/19 |
| E1 | 16 | Insufficient | 0 / 38 / 0 / 0 | 19/38 (50.0%) | 0/38 | 38/38 | 0/19 | 19/19 |
| E2 | 16 | Sufficient by automated construction protocol | 19 / 19 / 0 / 0 | 38/38 (100%) | n/a | 0/38 | 19/19 | 19/19 |
| E3 | 32 | Sufficient reference by automated construction protocol | 19 / 19 / 0 / 0 | 38/38 (100%) | n/a | 0/38 | 19/19 | 19/19 |

“Insufficient” and “sufficient” here mean the frozen protocol labels, not independent human answerability judgments. The original human-review NO-PASS and lack of independent validation for the expanded data remain unchanged. The classifier has no abstention output. It says No on every E0/E1 history, which happens to match every near-miss label and misses every contact history. Because opposite histories in each pair have byte-identical E0/E1 inputs, the classifier's paired guess is necessarily the same for both; its 50% accuracy is not evidence that it recognizes insufficiency. It cannot distinguish “no contact was observed” from “there is evidence that no contact occurred.”

For contact histories, minimum estimated gap ranges were 315.47–329.47 px in E0, 123.47–163.47 px in E1, and −1.07–0.04 px in E2/E3. For near-miss histories, E0/E1 observations are identical within pair; the condition-level gaps are likewise 315.47–329.47 px and 123.47–163.47 px. E2/E3 near-miss minima ranged 45.01–86.04 px. Exact E2 frame hashes were all retained in E3, and E3's additional E1 observations were farther from the bumper. Therefore this minimum-distance classifier is monotone for these inputs: its E2 and E3 predictions are identical. That does not establish a general model behavior.

### Threshold provenance and conservatism

The 8 px cutoff is hard-coded in both the method source and experiment config, described as a “coarse pixel error allowance.” No calibration record, development-only threshold-selection log, or preregistration record was found. The implementation artifacts do not show that model responses were used to select it, but they also cannot establish that the threshold was selected before inspecting evaluation examples. Treat 30/30 as an exploratory, threshold-dependent descriptive result, not an independently validated accuracy estimate.

The threshold is not a sound contact certificate. The tracker's normal-frame reported distance-error expression is `sqrt(2)*2.5 + sqrt(2)*2.5 + 1.5 + 1.5 ≈ 10.07 px`; the 8 px classifier cutoff is smaller than this expression and, more fundamentally, predicts Yes even when the estimated gap is positive by as much as 8 px. The verifier instead passes 2.5 px as an isotropic center-error radius for each center and adds 1.5 px uncertainty per radius, implying an 8 px one-sided positive margin. Those two uncertainty conventions are not reconciled in the integration. Under the verifier's convention, robust observed contact would require estimated center separation plus positional error to be no greater than the lower-bound radius sum; a measured gap of up to +8 px is not enough. Neither convention supports relabeling this classifier as physical verification.

## 2. The 300 px/s assumption

The 300 px/s value is a literal constant in the post-hoc support audit, accompanied by a comment that it is fixed independently of hidden traces and checked afterward. No derivation from object dynamics, generator constraints, published domain limits, or separately calibrated measurements is recorded. It is therefore an independently entered development assumption, but not an independently justified or validated physical bound.

Post-hoc only, the simulator trace sampled at 240 Hz gives maximum adjacent-sample puck/bumper relative speeds from **419.52 to 1,573.22 px/s** across the 38 histories (using the renderer's 2 px per scene unit). All 38 exceed 300 px/s. The high speeds are consistent with the deterministic generator's smoothstep trajectory: substantial radial movement is compressed into the first and last 20% of the event interval. These trace values audit the assumption; they were not used by the classifier, selector, or verifier. They are finite-difference maxima over sampled trace points, not by themselves a proof of a continuous-time supremum.

Three kinds of bound must remain distinct:

- **Oracle/evaluation bound:** sampled maxima from hidden simulator traces, available only for post-hoc assumption checking. They must never be supplied to the method.
- **Independent physical bound:** a globally applicable limit derived before evaluation from public dynamics or a documented physical specification. No such 300 px/s justification exists here.
- **Visual estimate:** finite-difference motion from RGB detections at observed timestamps. It can estimate sampled displacement rates but cannot upper-bound unseen between-frame speed without an independent acceleration/trajectory constraint. No visual speed estimate was used as a certificate bound.

Thus the 300 px/s bound is contradicted by all evaluated histories, while substituting the observed per-history maxima would be outcome-conditioned tuning. The frozen verifier results remain unresolved and must not be repaired by changing the bound post hoc.

On the cached primary VLM responses, the prior verifier audit recorded **0 certified supports, 0 certified contradictions, 143 unresolved valid responses, and 9 invalid model responses**. None of the nine invalid outputs was converted to a semantic answer. This is not evidence that every case is physically ambiguous; it is failure to certify under the current invalid or insufficient assumptions and sparse observation conditions.

## 3. Smallest geometry-grounded reasoning study

### Comparison arms

1. **Direct VLM:** reuse the frozen E0–E3 outputs for the selected pairs; no prompt or observation change.
2. **RGB geometry-only:** use this audit's exact E0–E3 condition results, without abstention or hidden trajectory input.
3. **VLM + structured geometry:** a new, separately authorized condition. Supply the same RGB frames and exact question as the direct arm, plus a fixed chronological table of per-visible-frame timestamp, estimated red/blue centers and radii, surface gap, visibility/failure flag, and the predeclared uncertainty values. No labels, trajectories, event intervals, or condition names are included. Keep the VLM revision, hardware, preprocessing, generation settings, answer schema, and frame count fixed. The added table is derived from the same pixels; it is extra representation and extra prompt tokens, so this is not equal total input-token cost even though image and observation counts are matched.
4. **VLM + conservative support audit:** apply the existing verifier to the unchanged VLM output and the same observation-derived geometry. Preserve the raw answer; report support status separately. A negative certificate requires full query-window coverage and a justified continuous-time speed bound. A positive certificate requires uncertainty-robust visible contact. The current bound and uncertainty semantics fail these prerequisites, so this arm is **not scientifically executable as a certification method on the current records**. Until a globally valid bound and reconciled error model are justified without evaluation-label tuning, its output must remain Unresolved; do not claim a hybrid benefit from it.

### Frozen small pilot proposal (design only)

Use P001–P004 only for offline development checks of geometry-table serialization and input validation. Use P005–P013 as the method-evaluation subset; selected from the frozen parameter table before any new structured-prompt outputs, these nine pairs span the 3×3 contact-duration (0.48/0.72/0.96 s) by near-miss-clearance (22/32/42 scene-unit) grid. All nine have prior direct-VLM outputs and prior researcher exposure, so this is a paired exploratory re-presentation study, not an independent or blind test. Freeze the structured prompt before launch and do not tune it using the cached direct outputs. Do not include P001–P004 in the evaluation denominator.

For the structured VLM arm, use both histories × all four frozen conditions: **9 × 2 × 4 = 72 new requests**. Reuse the matching 72 direct-VLM outputs and geometry-only classifications. Do not add new frames or change E0–E3. Report pair-level PIS, correct abstention/unsupported answers for E0/E1, E2/E3 accuracy, invalid response rate, per-polarity outcomes, and matched direct-to-structured transitions. Keep full per-request frame hashes and geometry tables. Since this reuses previously inspected pairs and cached direct outputs, report only exploratory paired differences, not generalization.

The verifier audit adds no VLM calls but is gated: first specify a public, construction-wide motion envelope analytically from the documented generator equations and allowed parameter ranges, and independently reconcile per-axis versus isotropic pixel uncertainty. If either cannot be established without using hidden test trajectories, omit verifier certificates and report the arm as infeasible/unresolved. A “No” from missing visible contact is never accepted as negative proof.

### Interpretation and recommendation

The exact condition audit shows that explicit RGB geometry can solve the constructed E2/E3 labels with this simple threshold, but it provides no appropriate abstention under E0/E1 and is not sound contact verification. The previously reported 30/30 sampler result is not evidence that a VLM benefits from selected geometry. A structured-geometry VLM pilot could test whether a representation of visible geometric measurements changes answers or abstention beyond the cached direct VLM and geometry-only baselines. Its value is uncertain because the geometry-only threshold already reaches 100% on E2/E3 and the pilot pairs were previously inspected.

**Decision:** REVISE before any paid inference. Keep geometry-guided sampling secondary. The classifier audit is complete and reproducible; the physical-verification arm is blocked pending valid global speed and uncertainty assumptions. No inference is authorized by this document.

## 4. Reproduction and files

From the repository root:

```bash
python3 method_dev/geometry_grounded_review_v1/audit_rgb_classifier_conditions.py
```

The script verifies the exact input hashes and condition invariants, scores only model-visible RGB frames, and then separately reads simulator traces to audit the 300 px/s assumption. Simulator labels and traces do not enter the classifier decisions. Outputs are written under `outputs/method_development/geometry_grounded_review_v1/`:

- `rgb_classifier_condition_summary.json` — condition metrics and audit notes.
- `rgb_classifier_condition_level.csv` — per-history predictions, visible frame indices/hashes, and gaps.
- `MANIFEST_INTEGRITY.json` — hash, count, pair-identity, and E2-preservation checks.
- `relative_speed_assumption_summary.json` and `.csv` — post-hoc trace speed audit.

No files in the original benchmark, model outputs, or `geometry_guided_v1` were modified by this supplement. It makes no paid calls and requires no GPU.
