# Reproducibility Checklist — Final Submission v4

## Frozen experiments preserved

- [x] Legacy one-pair records preserved; original human-review NO-PASS unchanged.
- [x] Expanded primary evaluation: 152 independent requests, 38 per E0–E3; original raw output hash in the project audit: `803d76f8ec580d8995e40769d11644ab26fc9f9b2653176282b12fa3c3cee1bf`.
- [x] Forty-eight-request diagnostic preserved; original parser decisions retained; raw SHA-256 `0fe065cff508402da1bf78cd6f3dc140730a18660310e28af75a65f9ab51bc82`.
- [x] Sampling comparison preserved: 114 new requests (38 Uniform, 38 seeded Random, 38 Motion) plus 38 reused E2 references. Manifest SHA-256 `303712e781e9b21256cc66f2e4290af535a684c3abca97810698fb98975487cd`; raw output SHA-256 `2455f7e21065cbb6f4636daf3196bafa12c349fa5fdaa3be70ded548ba18f4bf`; evaluation rows SHA-256 `26c1e2611119adb83fe787d6062fbeb4e03fdfe4662de081a83731bca78f0de8`.
- [x] Dense32 follow-up: 38 Dense32 requests plus a 4-request E2 reproduction check (P001, P002); one attempt each. Request manifest SHA-256 `7e8473eff379c9ec3a3f8b3209b71ce4c162ff3ac98fb585649c6c2734ee88db`; raw results SHA-256 `6bf86cb2d1227d3499b35c13c35384114352f16b7405683f81b82bdb25c4112b`; per-request rows in `dense32_request_results.csv`. Raw files are in git-ignored `outputs/dense32_v1/`.
- [x] Geometry Pilot v2 raw records and frozen parser decisions preserved. Manifest SHA-256 `a55503d81c734a91c555e64d58a7b39eb6c6ad798a8fb7ed93cb1c5f547da976`.
- [x] Physical identifiability audit copied to `audit/`; no new verifier or CPU pilot was executed.
- [x] 60-request geometry-guided VLM and 72-request geometry-grounded reasoning experiments remain pending and were not launched.

## Numerical checks

- [x] Primary E0/E1: 38/38 No per condition; 0/38 appropriate abstentions and 38/38 unsupported binary responses per condition; raw label matches 19/38.
- [x] Primary E2: 38/38. E3: 13/38 full denominator, 13/29 valid-only, 16 valid errors, 9 parser-invalid.
- [x] PIS 0/19; transitions: 13 persistent correct, 16 valid correct-to-incorrect, no valid incorrect-to-correct transitions, 9 invalid E3. Independent requests; not belief revision.
- [x] Dense32: contact 0/19, near-miss 15/19, 12/38 invalid; all 26 valid answers No (confidence 0.9); 19/19 contact histories correct under E2 became not correct. E2 reproduction check 4/4.
- [x] Sampling: Uniform 21/38, Random 21/38, Motion 29/38, reused Oracle E2 38/38. Coverage outcomes use distinct definitions and denominators.
- [x] Geometry Pilot v2: Visual-only 8/8; Geometry-only 0/8 (2 parser-valid IE, 6 invalid); RGB+Geometry 4/8 (4 Yes, 2 valid IE, 2 invalid). All eight invalid outputs hit 128 generated tokens and contain IE in incomplete JSON; frozen scoring remains invalid.
- [x] Physical audit: 4 cases with validated opposing witnesses, 3 negative-identifiable under case-specific stronger checks, 1 positive certificate; post-hoc eight-case audit only.
- [x] The 300 px/s visual speed assumption was violated on all 38 histories; zero certificate coverage is not physical ambiguity.

## Provenance and limitations

- [x] Model: Qwen2.5-VL-7B-Instruct revision `cc594898137f460bfe9f0759e9844b3ce807cfb5`; BF16; original SDPA; H200; frozen prompts and preprocessing for the 19-pair primary and sampling comparisons.
- [x] Geometry Pilot v2 was separately run on H200/BF16/SDPA with the same pinned model, three representation conditions, 128 output-token ceiling.
- [x] Expanded data validation was automated only. Legacy human-review NO-PASS, shortcut concerns, and lack of independent human validation remain.
- [x] 8 px RGB threshold is uncalibrated and not a physical certificate.
- [x] All percentages in the paper and summary have explicit denominators. Pair is the primary unit for the 19-pair work; four- and eight-case supplements are reported separately.
- [x] E2/E3 are independent-condition requests.
- [x] Dense32 used the same model revision, BF16/SDPA, prompt, parser and `max_new_tokens=128` on H200 (`src/course_engine/modal_app_dense32.py`). Inputs: the stored E2 PNGs plus 16 frames from `render_frame_at_time()`. Re-rendering all 608 E2 frames matched them pixel-for-pixel. Frames regenerated from code match the frozen package pixel-for-pixel (2,470/2,470 model-input frames); only PNG compression bytes differ.
- [x] Reproduce Dense32: `python scripts/dense32_experiment.py build`, then `download`, `run --conditions Dense32`, `results`, `export`. `run` creates new paid requests. The RGB-rule check on the same inputs is offline: `python scripts/dense32_rgb_rule.py` writes `dense32_rgb_rule_results.csv` (Dense32 38/38, E2 control 38/38).

## Build and package checks

- [x] v4 report source compiled locally with Tectonic; PDF rendered to images for inspection.
- [x] Presentation HTML uses local `figures/` and `assets/` resources; no remote model or external service is invoked by opening it.
- [x] `validate_package_v4.py` verifies required files, report pages, local presentation assets, figure paths, citation keys, and required result phrases; `FILE_MANIFEST_SHA256_v4.txt` records delivery-file hashes.
- [ ] Submit the proposal artifacts in the course portal slots if they are separate from the final report/presentation.
