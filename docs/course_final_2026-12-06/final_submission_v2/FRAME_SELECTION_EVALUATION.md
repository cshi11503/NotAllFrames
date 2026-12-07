# Frame Selection Evaluation — Current Evidence

## Status

The offline frame-selection study is complete; the VLM sampling comparison is not. The frozen 114-request manifest in `outputs/expanded_primary_h200_20261205/sampling_baselines_v1/` covers 19 pairs / 38 histories, 16 frames per history, and three new strategies (Uniform, seeded Random, Motion-based). The fourth strategy is privileged Oracle Event-aware and reuses the existing E2 frame indices for 38 histories. All 114 new request IDs are unique, source hashes were checked, and manifests are label-free. No inference has been run.

Do not combine its 38-history planned sample with offline geometry-guided results on the 30-history P005–P019 cohort without an explicitly harmonized reanalysis.

## Offline coverage comparison (P005–P019 only)

| Strategy | Contact-frame coverage | Negative closest approach within ±2 frames | Interpretation |
|---|---:|---:|---|
| Uniform | 8.9% | 8/15 | Low event-frame coverage on this cohort. |
| Seeded Random | 9.6% | 8/15 | Similar contact coverage; high redundancy. |
| Motion-based | 37.7% | 15/15 | Stronger event and approach coverage than geometry-guided. |
| Minimum-distance | 72.9% | 15/15 | Highest listed non-oracle contact coverage; more redundant. |
| Geometry-guided | 31.0% | 15/15 | Exceeds Uniform, below Motion and Minimum-distance on contact coverage. |
| Oracle event-aware | 45.2% | 15/15 | Privileged reference; not deployable. |

These are 16 selected frames from source videos of 180 frames. Samplers that scan the full RGB source receive 180-frame access; 16 is the VLM input budget, not the total pipeline observation or compute cost. Geometry-guided selection inspected RGB only. Event-window and contact-frame coverage were separately defined in source CSVs; values above report contact-frame coverage where available and closest-approach capture on negative histories, not model accuracy.

The geometry-only 8 px threshold classifier was 30/30 on geometry, uniform, motion, minimum-distance, and oracle selections, and 29/30 on seeded random in this 30-history subset. On the full saved E0–E3 condition images, a separate audit found 38/38 for both E2 and E3 and 19/38 descriptive raw matches for E0/E1. This is an uncalibrated binary proximity rule, with no abstention, not a physical contact certificate. It cannot establish that improved frame coverage causes better VLM answers.

## Interpretation and decision

Higher event coverage has **not** been shown to improve VLM accuracy because none of these sampling strategies has its own VLM outputs. Motion-based and minimum-distance sampling outperform geometry-guided selection on the reported positive-event coverage; minimum-distance also has the strongest offline coverage, while the geometry selector reduces some redundancy relative to minimum-distance. No non-oracle sampling method has been compared against Oracle E2 at the VLM level.

**GO** for preserving and analyzing the already frozen manifest. **REVISE / approval required** before running its 114 paid calls. The separate 60-request geometry-guided VLM comparison is also pending and must not be merged into the 114-request manifest. No more method tuning is justified before a fair frozen comparison is approved.
