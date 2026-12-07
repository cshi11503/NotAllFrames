# Expanded Contact Study v1 — Status and Reproducibility

**State:** Dataset frozen; automated construction validation passed; model inference not run. This is a separate version from the completed one-pair pilot.

## Frozen scope

- Legacy pilot: 1 pair, 8 valid effective responses preserved and reused. The original human-review eligibility decision remains **NO-PASS**; the two unresolved legacy flags remain disclosed.
- Expansion: 19 new pairs; 38 six-second clips; 6,840 full-source frames at 30 fps and 1280×720.
- Total primary design: 20 pairs and 160 effective requests = 152 new requests plus the 8 existing pilot responses. No legacy request will be rerun.
- New requests by condition: E0 38, E1 38, E2 38, E3 38. The frozen manifest has 38 one-frame, 76 sixteen-frame, and 38 thirty-two-frame requests (2,470 new model-input frames total).
- New image payload total in the frozen request manifest: 15,284,982 bytes.

## Frozen physical design

The 19 new pairs use an 18-run, four-factor, three-level pairwise-orthogonal array plus one center point. Levels are balanced 6/7/6 across each factor:

- Analytic contact dwell: 0.48, 0.72, 0.96 seconds (event-window duration 0.8, 1.2, 1.6 seconds; contact occupies 60% of that window).
- Near-miss minimum clearance: 22, 32, 42 scene units (44, 64, 84 rendered pixels).
- Approach distance: 100, 110, 120 scene units. This is the controlled speed manipulation; per-pair realized mean and maximum speeds are recorded from the generated trajectory.
- Event start: 2.2, 2.4, 2.6 seconds.

Within each pair, the contact and near-miss histories use the same renderer, objects, camera, background, clip duration, and initial/final images. E0 and E1 inputs are byte-identical across the two histories. E1 and E2 each contain 16 frames. E2/E3 include event-interior frames. The model sees only ordered image inputs and the frozen question; private labels, condition names, event windows, and simulator traces are held in a separate analysis key.

## Validation outcome

The exact-index supplemental Stage A validation passed for 4/4 pairs. Stage B reports 15/15 passing. The full supplemental report [`automated_validation_report_supplemental_v3.json`](../../data/synthetic_physics/expanded_contact_study_v1/automated_validation_report_supplemental_v3.json) reports 19/19 passing, zero automated failures, 266 passed properties, and 38 properties not automatically establishable (14 pass and 2 unknown per pair).

The checks cover simulator labels, analytic contact dwell and clearance, complete sampled traces, initial/final equality, source rendering and hashes, E0/E1 identity, equal E1/E2 budgets, event coverage, input ordering and integrity, label stripping, and background/camera consistency outside object masks. The two unknown properties per pair are absence of every unintended trajectory shortcut and human answerability. These checks do not prove that people or models find the clips answerable, nor do they establish that E2 differs only in the queried physical fact.

The first Stage A audit is preserved at `stage_a_validation.json`. It reported a false trace-state mismatch because the checker recomputed positions at rounded six-decimal timestamps. The corrected supplemental audit validates against exact fixed-step sample indices and the recorded six-decimal coordinate precision; it did not change physical assumptions or tolerances. The initial failed report was not overwritten.

## Frozen hashes and provenance

- Design SHA-256: `fa780fbab7e2c061845c32de244058381b913150c96ce0a38f39411bc147dcee`
- Private analysis-key SHA-256: `ebd161dd67794660acb6b4400a886728c57b0b500f4d79c6c6694ba3e3184f4b`
- Public label-free request-manifest SHA-256: `b834b4496ad53894a1fce13013c41b7b2305b13573d1ce30a876c05dd6b624e3`
- Frozen primary config SHA-256: `87eb0333857df3d26cf9dc5314ebc95bf0a7076d1706618dc7335d4687e553ba`
- Pre-expansion legacy archive: `data/synthetic_physics/archive/legacy_pilot_pre_expansion_20261205.tar.gz` (7,430,762 bytes; SHA-256 `8e2aebea3f05aca1158ad00794dd28c3f2edc6213212b329722df4a40f783471`; inventory includes hashes for 1,623 files).

The archive includes the legacy pair, reviewer packages and submissions, original and post-H200 result records, failed OOM/FA2 attempts, human NO-PASS, protocol amendment, and prior course deliverables. Original project artifacts remain in place and have not been modified.

## Reproduce checks and assets

From the repository root:

```bash
python3 scripts/expanded_contact_dataset.py
python3 scripts/build_expanded_paper_assets.py
python3 -m unittest discover -s tests -v
cd docs/expanded_study_v1 && tectonic seeing_enough_expanded_v1.tex
```

The generator is deterministic and refuses design changes or overwrites. The full offline test suite passed **64 tests** on this build. Tests use no model outputs beyond the preserved, already completed legacy pilot and make no inference calls.

## Inference and sampling baselines

The expanded primary evaluation is disabled and has not run. Do not use the private analysis key in prompts or model requests. The proposed common hardware control is H200 + original SDPA + BF16 for every new E0–E3 request; this awaits a resource/cost estimate and separate approval. No GPU resource was started for this expansion.

The post-primary sampling comparison is specified in [`sampling_baselines_v1.json`](../../configs/sampling_baselines_v1.json). Uniform, seeded-random, and motion-based baselines would add 114 requests if primary E2 is confirmed index-identical to the privileged oracle event-aware baseline. These baseline requests are excluded from the 160-request primary target and require separate approval.

## Publication status and blockers

- The six-page RSS-style PDF is an interim pre-inference manuscript, not a conference submission. It reports only the legacy pilot as empirical VLM evidence; expanded results fields are explicitly pending.
- Author names/affiliations require confirmation.
- Before Phase 5: estimate 152-request runtime and cost, validate the H200 launch configuration against the frozen label-free manifest, and request spending approval. The prior human-review NO-PASS and legacy concerns must remain visible in any paper or presentation.
- No model inference, weight download, paid request, or GPU allocation was made in this expansion.
