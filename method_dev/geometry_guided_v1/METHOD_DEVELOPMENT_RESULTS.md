# Geometry-Guided Evidence Selection and Verification — Offline Results

**Version:** `geometry_guided_v1`  
**Scope:** offline method development on the frozen 19-pair synthetic contact dataset  
**Model calls:** none; cached primary outputs are read-only in the support audit and demo  
**Inference recommendation:** GO to a separately approved, bounded selector comparison; do not run it from this package.

## 1. Frozen experiment status

| Track | Status | Requests/outputs | Result |
|---|---|---:|---|
| Legacy one-pair pilot | Complete and preserved | 8 effective responses (6 original valid plus 2 H200 E3 recoveries); original OOMs retained | Legacy human-review eligibility remains NO-PASS. |
| Expanded primary E0–E3 | Complete and frozen | 152 attempts; 143 valid, 9 invalid | E0/E1: 0/76 abstained and 76/76 unsupported binary answers. E2: 38/38 correct. E3: 13/29 valid correct, 16/29 valid incorrect, 9/38 invalid. |
| Sampling VLM baselines | Not run | Earlier 114-request plan remains separate and unrun | No model results for uniform, random, or motion selection. |
| 48-request diagnostic | Complete and frozen | 48 attempts; 35 parser-valid, 13 invalid | All 35 valid outputs were “No”; full-denominator accuracy 18/48. |
| Expanded automated validation | Complete | 19 new pairs / 38 histories | Frozen automated gate passed. The expansion was not independently human validated; the original human NO-PASS and unresolved shortcut concerns remain. |

The original source data, inference results, invalid responses, and human-review records were not edited. The 48-request diagnostic and earlier physical-verifier/cascade/conflict-graph studies remain separate from the VLM primary results.

## 2. Implemented prototype

Files:

- [`geometry_guided.py`](geometry_guided.py): RGB segmentation/tracking and five deployable sampling rules.
- [`run_offline_evaluation.py`](run_offline_evaluation.py): frozen-set selection, evaluation-only simulator join, plots, local demo, and cached-output support audit.
- [`tests/test_geometry_guided.py`](tests/test_geometry_guided.py): isolated offline tests.
- [`README.md`](README.md): assumptions, method definitions, commands, and leakage boundary.
- Machine-readable results: `outputs/method_development/geometry_guided_v1/`.

The selector API accepts ordered RGB arrays and a frame rate. It uses HSV color masks for the red puck and blue bumper, connected-component/circle fitting, estimated disk radii, surface separation, local distance rate, minima, approach/departure cues, and context observations. It returns exactly 16 unique frame indices in chronological order.

The geometry-guided rule is fixed as follows: six proximity-ranked observations with three-frame non-maximum suppression; four strongest closing-rate observations and four strongest opening-rate observations with two-frame suppression; two fixed broad-context points at 20% and 80% of the clip; then deterministic proximity/rate-ranked fill for collisions. It is a small interpretable baseline, not a learned or validated active-perception method.

The selector never receives a label, simulator trace, event interval, E2 index, private key, or prior model response. The evaluation wrapper joins whole-video RGB fingerprints to hidden annotations only after it has produced the non-oracle selections. The existing frozen E2 indices are used only as the privileged event-aware reference.

## 3. RGB tracking validation

All 38 histories (6,840 full-resolution frames, 1280×720 RGB at 30 fps) were tracked using image pixels only. Simulator geometry was joined after tracking for error calculation.

| Tracking measure | Result |
|---|---:|
| Missing-object/tracking failures | 0 / 6,840 frames |
| Mean center error, averaged over histories and both disks | 0.87 px |
| Largest per-history center-error mean | 1.27 px |
| Largest per-history 95th-percentile center error | 1.65 px |
| Largest per-history maximum center error | 1.84 px |
| Mean red-puck radius error | 0.283 px |
| Mean blue-bumper radius error | 0.008 px |
| Mean surface-distance error | 0.429 px |
| Largest per-history 95th-percentile surface-distance error | 1.32 px |
| Mean tracking time per 180-frame clip | 1.13 s |

The frozen 2.5 px center and 1.5 px radius uncertainty allowances covered these observed errors in this renderer. They are not validated uncertainty bounds for real images. The tracker relies on known saturated colors, disk geometry, and a fixed neutral background; it gives no evidence of real-world tracking generalization.

## 4. Equal-budget selection comparison

Each method selected exactly 16 distinct source frames per history. Summary values below are means over 15 pre-existing expansion-stage pairs (P005–P019; 30 histories), with contact and near-miss results separated. These pairs were not used to tune this selector, but they had already been seen in the earlier VLM experiment and researcher inspection; they are therefore not blind or independent held-out data.

| Method | Contact-frame coverage, contact histories | Closest approach within ±2 frames, near-miss histories | Event-window coverage, both classes | Approach + departure coverage, both classes | Mean selected pairs ≤3 frames apart, contact / near-miss | RGB threshold classifier accuracy (contact / near-miss) |
|---|---:|---:|---:|---:|---:|---:|
| Uniform | 8.9% | 8/15 | 15/15 | 13/15 and 13/15 contact; 15/15 and 15/15 near-miss | 0.00 / 0.00 | 15/15 / 15/15 |
| Seeded random | 8.9% | 7/15 | 15/15 contact; 14/15 near-miss | 10/15 and 8/15 contact; 10/15 and 9/15 near-miss | 4.53 / 4.80 | 14/15 / 15/15 |
| Motion | 37.7% | 15/15 | 15/15 | 15/15 and 15/15 | 13.47 / 14.40 | 15/15 / 15/15 |
| Minimum-distance-only | 72.9% | 15/15 | 15/15 | 11/15 and 14/15 contact; 15/15 and 15/15 near-miss | 35.00 / 42.00 | 15/15 / 15/15 |
| **Geometry-guided** | **31.0%** | **15/15** | **15/15** | **15/15 and 15/15** | **8.27 / 12.33** | **15/15 / 15/15** |
| Oracle event-aware (frozen E2) | 45.2% | 15/15 | 15/15 | 15/15 and 15/15 | 16.93 / 16.93 | 15/15 / 15/15 |

“Contact-frame coverage” is the fraction of simulator-labeled contact frames in the full contact history included among the 16 selected frames. “Closest approach” is scored only for near-miss histories against the simulator-derived minimum during the event opportunity interval. “Approach/departure coverage” is also a post-hoc simulator-derived metric, not information provided to the selector. Event-window coverage saturates at 15/15 for nearly every method because the opportunity interval is relatively long and the input clip has only 180 frames.

The geometry-only classifier predicts contact when the minimum **RGB-estimated** selected-frame surface gap is ≤8 px. This is a tolerance-based proximity baseline, not an exact contact detector or certificate. Pair-level discriminative coverage was recomputed: a pair is covered only when the contact history's selected min gap is ≤8 px and the matched near-miss min gap is >8 px. Geometry-guided, uniform, motion, minimum-distance, and oracle all cover 15/15 pairs; seeded random covers 14/15. Thus the geometry-guided sampler has no demonstrated pair-discriminative advantage beyond contact-frame coverage and temporal diversity on this previously exposed set. It does not show that the VLM contributes beyond geometry.

Interpretation: geometry-guided selection improves contact-frame coverage over uniform (31.0% vs 8.9%) and captures the near-miss closest approach within two frames for 15/15 rather than 8/15 histories. It covers less contact time than motion, minimum-distance, or oracle sampling. It has substantially fewer close-spaced frame pairs than motion and minimum-distance sampling, but more than uniform. The result is a trade-off, not dominance or a general superiority claim. The four development pairs (P001–P004) showed the same qualitative pattern and remain included only for development reporting.

## 5. Compute and visual artifacts

| Method | Mean selector runtime/history | Mean full RGB preprocessing + selection/history |
|---|---:|---:|
| Uniform | 0.063 ms | 1.117 s |
| Seeded random | 1.441 ms | 1.119 s |
| Motion | 150.485 ms | 1.268 s |
| Minimum-distance-only | 0.080 ms | 1.117 s |
| Geometry-guided | 0.208 ms | 1.117 s |
| Frozen E2 oracle index reuse | 0 ms measured here | 1.117 s RGB tracker cost retained for comparable offline measurement |

The main cost is tracking the entire source clip, not choosing 16 frames. Thus the model receives 16 frames, but this is not a pipeline that only observes 16 frames. It requires a full-clip RGB pass first.

Actual visual outputs:

- [`P008 contact distance/selection plot`](../../outputs/method_development/geometry_guided_v1/figures/P008_yes_distance_selection.png)
- [`P008 near-miss distance/selection plot`](../../outputs/method_development/geometry_guided_v1/figures/P008_no_distance_selection.png)
- [`Method comparison plot`](../../outputs/method_development/geometry_guided_v1/figures/selection_comparison.png)
- [`Interactive local RGB demo`](../../outputs/method_development/geometry_guided_v1/demo/index.html)

The demo uses actual source frames, RGB tracking overlays, the distance curve, selected-frame marks, uniform comparison, and one cached E2 model response. It performs no live model call. Dataset clips are stored as PNG frame sequences, so the demo plays the original frame sequence rather than a fabricated video file.

## 6. Physical evidence support audit

The existing conservative verifier was called on all 152 cached primary responses, using only condition-visible RGB detections, a public full-clip question window, lower/upper estimated radii, and a fixed 300 px/s relative-speed assumption. Its output statuses were 143 unresolved evidence and 9 invalid model responses; it issued zero positive or negative certificates. No response was corrected, relabeled, or converted from invalid to valid.

This audit cannot be claimed as a valid physical-certificate evaluation: a post-hoc check against simulator traces found that the assumed 300 px/s bound was exceeded in all 38 histories (maximum observed ≈1,573 px/s). The bound was not changed after seeing this result. The zero-certificate outcome therefore provides no soundness evidence and does not establish objective physical ambiguity. Sparse E0–E3 observations also do not cover the complete six-second opportunity window, so non-contact is not inferred from the absence of a visibly overlapping frame. Physical certification is excluded from effective method contributions and retained as a failed exploratory component, limitation, and possible future direction.

## 7. Cached VLM comparison and decision

No new VLM calls were made. The already-frozen E2 model responses are used only as the event-aware reference: 30/30 valid and correct on P005–P019. There are no model responses for the new uniform, random, motion, or geometry-guided manifests. The geometry-only 30/30 result and the existing E2 30/30 result leave no accuracy headroom in this evaluation slice; no incremental VLM reasoning gain can be claimed.

**Recommendation updated by the geometry-augmented reasoning revision:** do not launch the old 60-request geometry-guided-versus-uniform experiment. The six-strategy reanalysis finds no pair-level geometry-discrimination advantage beyond sampling coverage on the already exposed comparison slice. A separate four-pair, three-condition reasoning pilot is frozen under `outputs/method_development/geometry_guided_v1/pilot_v1/`; it tests Visual-only vs Geometry-only vs Geometry-augmented with matched frames, question, schema, and Qwen configuration. It contains 24 cells and zero compatible cached responses. Do not use these exposed cases as held-out evaluation. No inference was launched; request execution requires explicit approval of the exact manifest and cost estimate. The physical verifier remains excluded from method contributions because its fixed speed-bound assumption failed.

## 8. Scientific and reproducibility limits

- The study is one deterministic 2-D red-disk/blue-disk renderer and one pretrained VLM; no generalization claim follows.
- No expanded pair received independent human validation. The legacy reviewer NO-PASS and two unresolved shortcut concerns remain. The later automated validation gate does not reverse that decision.
- P005–P019 were not blind to prior model outputs or researcher inspection.
- Event-window and contact-frame metrics use hidden simulator annotations only after selection and are evaluation metrics, not selector inputs.
- The 8 px classifier is a tolerance-based proximity rule; it is not contact verification.
- The physical verifier returned no certificates, and its fixed motion-bound assumption failed the post-hoc consistency check.
- The 114-request sampling-model baseline remains pending. The course project’s six primary VLM conclusions remain unchanged.

## 9. Reproduction and tests

From the repository root:

```bash
python3 -m unittest discover -s method_dev/geometry_guided_v1/tests -v
python3 method_dev/geometry_guided_v1/run_offline_evaluation.py
```

Validation performed for this version: 4 isolated method tests pass; the complete existing repository test suite passes 69/69 tests. The evaluation script is CPU/offline only and makes no model or network requests. All derived tables, hashes, selected indices, plots, audit records, and the demo are under `outputs/method_development/geometry_guided_v1/`.
