# Geometry-augmented reasoning diagnostic — frozen offline preparation

## Decision

**GO to owner review of a bounded 24-request diagnostic; NO-GO for inference until the manifest and cost are explicitly approved.** No model, search, or paid request was made during this preparation. This pilot is a matched reasoning test, not another sampler-vs-uniform comparison and not a held-out evaluation.

## Offline six-strategy reanalysis

Source: frozen `frame_selection_by_history.csv`, P005–P019 (15 matched pairs, 30 histories), previously exposed to model runs and researcher inspection. No hyperparameters were changed. Exact recomputation is in `outputs/method_development/geometry_guided_v1/SIX_STRATEGY_REANALYSIS.md` and `.json`.

| Method | Contact-frame coverage | No closest ±2 | Approach/departure Yes; No | Local redundant pairs Yes; No | Distinct 1s bins Yes; No | Mean spacing frames | Paired 8px-discriminative coverage | Selector ms | Full preprocess s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Uniform | 8.9% | 8/15 | 13/15,13/15; 15/15,15/15 | 0.00,0.00 | 6.00,6.00 | 11.93 | 15/15 | 0.063 | 1.117 |
| Seeded random | 8.9% | 7/15 | 10/15,8/15; 10/15,9/15 | 4.53,4.80 | 5.67,5.60 | 10.52 | 14/15 | 1.441 | 1.119 |
| Motion | 37.7% | 15/15 | 15/15,15/15; 15/15,15/15 | 13.47,14.40 | 2.73,2.67 | 3.59 | 15/15 | 150.485 | 1.268 |
| Minimum distance | 72.9% | 15/15 | 11/15,14/15; 15/15,15/15 | 35.00,42.00 | 1.87,1.87 | 1.18 | 15/15 | 0.080 | 1.117 |
| Geometry guided | 31.0% | 15/15 | 15/15,15/15; 15/15,15/15 | 8.27,12.33 | 4.53,4.67 | 7.72 | 15/15 | 0.208 | 1.117 |
| Oracle event aware (privileged) | 45.2% | 15/15 | 15/15,15/15; 15/15,15/15 | 16.93,16.93 | 2.20,2.20 | 2.48 | 15/15 | 0.000 | 1.117 |

Interpretation: geometry guidance improves contact-frame coverage vs uniform and trades temporal redundancy against the motion/minimum-distance selectors. It does not improve pair-level discriminative coverage: the deterministic 8px RGB classifier is already 30/30 for uniform, motion, minimum-distance, geometry-guided, and oracle in this exposed slice. Its geometry-only classifier is therefore not evidence of added VLM value. Full-clip RGB tracking is the dominant preprocessing cost (~1.12 s/history); geometry-guided selection adds ~0.21 ms.

## Frozen pilot

- Four expansion pairs: P005, P006, P007, P008; their eight histories are balanced contact/near-miss.
- Selection rule: first four pair IDs in lexicographic order from P005–P019. This was fixed without inspecting any outputs from the three new conditions.
- **Prior exposure:** all selected pairs and both histories per pair appeared in the previous Qwen primary experiment, the offline geometry sampling evaluation, and researcher inspection. Results cannot be treated as independent or held out.
- Each history uses the same 16 geometry-guided frame indices in Visual-only and Geometry-augmented. Geometry-only receives tracker observations for those same timestamps and no image bytes.
- Three conditions, same question and answer schema: Visual-only; Geometry-only language reasoning; Geometry-augmented visual reasoning.
- Qwen config: `Qwen/Qwen2.5-VL-7B-Instruct`, revision `cc594898137f460bfe9f0759e9844b3ce807cfb5`, BF16, SDPA, H200 target, max 128 new tokens. Existing model default generation settings remain unchanged.
- Eight clips × three conditions = **24 maximum requests**. Exact-compatible archived reuse: **0**; cached E2 responses have different frame selection and/or prompt bytes. Retries: zero.
- Evaluation: accuracy and macro F1; class precision/recall; parser validity; response distribution; positive/negative accuracy; pair-level both-history accuracy; matched transitions A→B, A→C, B→C. Geometry-only 8px classifier and constant-No are offline references. With four pairs, describe counts only; no significance or generalization claim.
- Stop after the frozen cells; no retuning or expansion on these cases. Keep invalid outputs as invalid. No physical certificate is calculated or claimed.

Manifest and score key are under `outputs/method_development/geometry_guided_v1/pilot_v1/`. `pilot_manifest.json` has SHA-256 recorded in `pilot_manifest.sha256`. Gold labels are isolated in `private_scoring_key.json` and not copied into prompts or `model_input` payloads.

### Cost estimate

Prior H200 run metered delta: $7.37428 / 152 requests. Linear estimate for 24 requests: **$1.16436**. A preliminary planning range including startup overhead is **$1.50–$2.00**. Neither is a quote or provider-enforced cap; verify current Modal pricing/billing before execution and obtain approval first.

## Reproduction (offline only)

```bash
python3 method_dev/geometry_guided_v1/analyze_sampling_results.py
python3 method_dev/geometry_guided_v1/prepare_geometry_pilot.py
python3 -m unittest discover -s method_dev/geometry_guided_v1/tests -v
python3 method_dev/geometry_guided_v1/update_demo.py
```

After separately approved inference only, score raw records without rerunning calls:

```bash
python3 method_dev/geometry_guided_v1/score_geometry_pilot.py path/to/approved_raw_responses.jsonl
```

## Scope and limitations

The structured observations are estimates from the existing synthetic-domain RGB tracker. Center and radius bounds are frozen heuristics validated only on this renderer, not calibrated confidence intervals. This Qwen2.5-VL family can receive text-only input in principle, but the existing remote image endpoint has not been exercised in a text-only mode. The manifest specifies the condition/payload contract; adapter compatibility must be confirmed offline before any live run. No geometry-augmented answer is present in the demo until actual inference is approved and performed.

The physical verifier returned no certificates under its fixed 300 px/s assumption, which was exceeded in every one of 38 histories (maximum approximately 1,573 px/s). The bound was not changed. Physical certification is not an effective method contribution; it remains a failed exploratory component and possible future direction.
