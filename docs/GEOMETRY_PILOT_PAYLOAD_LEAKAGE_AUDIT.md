# Geometry Pilot Payload and Leakage Audit

Audit date: 2026-12-06. Manifest v1 is preserved unchanged.

## Verified frozen payload properties

- Requested manifest SHA-256 matches exactly.
- 24 request rows: 4 pairs × 2 histories × 3 conditions.
- Eight requests per condition; the private key contains four positive and four negative histories in each condition.
- Visual-only and Geometry-augmented use identical ordered 16 frame indices per history and matching selected-frame hashes.
- Geometry-only carries no image bytes or frame paths; it contains 16 structured observation rows at the selected indices/timestamps.
- Question text and response schema are shared across conditions; only the modality-use instruction changes.
- The `model_input` fields are question, prompt, frame hashes, and structured observations. Inspection found no ground-truth labels, simulator state, hidden trajectory, private event window, or explicit contact classification in the prompt/input fields.
- 128 selected RGB PNG files were checked across eight histories; hashes matched the manifest. The visual and augmented conditions reuse these same selected-frame files (791,742 bytes per visual condition across the pilot as audited).

## Critical observation-budget issue

`prepare_geometry_pilot.py` loads every source RGB frame, applies the tracker across the full 180-frame videos, and calls `build_structured_observations(track, selected_indices, 30.0)`. The latter calculates relative velocity using the preceding/following source frames (`index-1`, `index+1`) and computes a rate from the full tracked sequence. Consequently, the geometry measurements are not derived solely from the 16 selected frames. All 128 selected geometry rows use at least one unselected neighbor; the audit identified 203 unique neighbor frames across the eight histories.

This does not introduce simulator labels or hidden trajectories, but it violates the intended matched observation budget and the frozen statement that structured observations originate from selected RGB frames. Visual-only vs Geometry-only/Augmented would therefore not differ solely by representation under a strict 16-frame observation budget.

Do not fix the frozen payload in place. Required change for a prospective v2: derive position, radii, surface distance and per-frame uncertainty from the selected images only; omit temporal derivative/rate fields, or declare the adjacent context as a distinct pre-registered additional observation budget and apply it consistently. The first option is the smaller correction.

## Metadata boundary

The outer manifest includes local-only `pair_id`, `history_id_local_only`, `condition`, and source paths with `contact`/`near_miss` directory components. Those fields and the private scoring key must not be serialized to the model endpoint, logs accessible to it, or prompt. The runner should construct remote inputs from a strict allowlist, not pass whole manifest rows.

## Tracker uncertainty statement

The structured prompt describes pixel error allowances as frozen tracker assumptions (nominal center/radius bounds, widened for partial silhouettes). They were validated only in this synthetic renderer and are not calibrated real-world confidence intervals. They must be described as synthetic tracker assumptions, not statistical confidence guarantees.

## 8px classifier audit

The frozen deterministic rule is: predict contact/Yes when the minimum selected-RGB estimated surface gap is at most 8 px; otherwise No. The offline reference reports 8/8 correct on the same eight previously exposed histories (4 positive, 4 negative), compared with constant-No at 4/8. The rule has no abstention, ignores its own measurement interval/uncertainty, and cannot establish absence of contact between selected frames. It is a threshold-based selected-observation classifier, not the full-interval contact proposition and not a physical certificate. No independent calibration record for 8 px was found. These exposed cases cannot establish held-out performance or tuning independence.

## Versioning requirement

Any data/prompt change that removes derivative fields must produce a separately named v2 manifest, scoring key, and hash. Keep the v1 manifest and all existing reference results intact. This audit makes no edits to either.
