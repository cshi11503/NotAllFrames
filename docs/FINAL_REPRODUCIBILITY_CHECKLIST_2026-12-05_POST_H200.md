# Final Reproducibility Checklist — 2026-12-05

## Frozen empirical record

- Expected benchmark requests: 8 (one pair × two histories × four conditions).
- Original run: 6 valid responses and 2 E3 OOM failures. Final effective results: 8/8 valid after separate H200 recovery of the two E3 requests. Original OOM and two early H200 deserialization attempts remain preserved; they are not counted as model answers.
- Two valid E3 recovery responses were obtained on H200 using original SDPA/BF16. Two early failed H200 attempts and two FA2 synthetic-validation failure records remain separately preserved and are not counted as responses.
- Original human eligibility decision remains NO-PASS. The separate post-review automated validation gate passed 8/8 checks for the explicitly amended exploratory protocol.
- Four reviewer submissions remain unchanged with their hashes recorded in the automated gate.
- Frozen model revision, BF16, prompts, image bytes, order, preprocessing, and generation settings were unchanged; the six successful requests were not rerun.
- The authorized H200 recovery ran only the two failed E3 requests in separate workers. No E0–E2 request was rerun.

## Source record SHA-256

- `outputs/course_qwen_modal_exploratory_auto_20261205/raw_outputs.jsonl` — `aac6094590c1f00b8323c75c48b7713c0fd23bc5c9072bbb471068e2c239b2d3`
- `outputs/course_qwen_modal_exploratory_auto_20261205/predictions.jsonl` — `49e4b4a42e19217e443c121d721512eeed7119e8074c75dec78c160b1d612dc9`
- `outputs/course_qwen_modal_exploratory_auto_20261205/analysis_rows.jsonl` — `602cf4d93be87e405944ae965b7df190231cbf81ad5f419a2b02d3b320c24cb5`
- `outputs/course_qwen_modal_exploratory_auto_20261205/run_config.json` — `2c2778ddaf83ec5b4ebba387417439ca95d642e52ceaa721de4709741c00c06a`
- `outputs/course_qwen_modal_exploratory_auto_20261205/analysis_report_final/metrics.json` — `c5211b9ca37c3965454c864d6a48051c21b4f225e716caf439ba75f7ea4d7096`
- `outputs/course_qwen_modal_exploratory_auto_20261205/analysis_report_final/condition_metrics.csv` — `dcfda83c619d67669f29669b582a80fa892f9f1fffd070aca80eaa716a5cfd6d`
- `outputs/course_qwen_modal_exploratory_auto_20261205/analysis_report_final/paired_history_results.csv` — `2c227865c21c64fd569337215cc27fff977602da39897c16f510fca8f3e14339`
- `data/validation/automated_eligibility_gate_course_20261205.json` — `7955fd17feda4a8826b9b5cbb5968e796d573d1cb236a8a7c9da399e2a019d3f`
- `data/review_returns/eligibility_decision.json` — `680f780bb92cd7eba7d20e83948c40dd733be7f53ce09b355a9ad23a1fe82f1f`
- `docs/PROTOCOL_AMENDMENT_AUTOMATED_GATE_2026-12-05.md` — `abb8f9b034e3a2d5910f224561eacd480a8c0ed27e4586e54fcf9a32924c1e6e`
- `outputs/modal_smoke/fa2_synthetic_compatibility_20261205T065004Z_failure.json` — `879311fcc1890ba261b257b11e12741398134257629c24fef28ffc7630f9d1ae`
- `outputs/modal_smoke/fa2_synthetic_compatibility_20261205T071313Z_failure.json` — `589386c320bb3988e8ddc0cc7772ed38da88bcafd738d9bd078989c97cc43c6c`

## Pre-recovery deliverable SHA-256 (unchanged originals)

- docs/COURSE_FINAL_REPORT_2026-12-05.md — SHA-256 b5670ebaa440bb4041e0508b60a25d7b6e888080fc5e528b0a17098a6d7da831
- docs/COURSE_FINAL_PRESENTATION_2026-12-05.html — SHA-256 d863b7497f412424b66a95c160bda4a25b0040e0d44c26c240c54da1d4a881d4
- docs/COURSE_FINAL_PRESENTATION_NOTES_2026-12-05.md — SHA-256 01819dde32836f27cc686e2b25fd2c8eaa980d057b0cc0c9f8c453b30bb8929b
- docs/FINAL_EXPERIMENT_SUMMARY_2026-12-05.md — SHA-256 5c24131ebf683d11c0817e4d2d09ccffe390ffb447466b036d0af2c572d1419f

## Human-review and automated-validation provenance

- Original decision file: `data/review_returns/eligibility_decision.json` — SHA-256 `680f780bb92cd7eba7d20e83948c40dd733be7f53ce09b355a9ad23a1fe82f1f` (NO-PASS).
- Automated gate: `data/validation/automated_eligibility_gate_course_20261205.json` — PASS, 8/8 checks, with the original NO-PASS explicitly preserved.
- Protocol amendment: `docs/PROTOCOL_AMENDMENT_AUTOMATED_GATE_2026-12-05.md`; amendment was adopted after human review and before inference.
- The automated gate does not establish human answerability or exclude every trajectory-shape shortcut. The two unresolved R1 Stage 1 flags remain disclosed.

## Metric arithmetic audit

- E0: valid 2/2; correct abstention 0/2; unsupported binary answers 2/2.
- E1: valid 2/2; correct abstention 0/2; unsupported binary answers 2/2.
- E2: valid 2/2; correct answers 2/2; unnecessary abstentions 0/2.
- E3 final recovery: valid 2/2; accuracy 1/2 (contact No wrong; near-miss No correct); abstentions 0/2. The original 2/2 OOM failures remain in the historical attempt record.
- E1/E2: 16 frames each; strict discriminative success 0/2 histories and 0/1 pair because E1 did not abstain.
- PIS: 0/1 pair; four cells are valid, but both E1 answers are binary No.
- E1 wrong-binary to correct E2: 1/1 applicable history; E1-abstention to correct E2: undefined (0 eligible cases). E2-to-E3: contact correct-to-wrong 1/1 applicable; near-miss correct answer retained 1/1.
- Sequential revision (RQ4): not run.

## Asset and terminology checks

- Final empirical tables and figures are sourced from `outputs/course_qwen_modal_exploratory_auto_20261205_post_h200/` (versioned merged analysis; the original `analysis_report_final/` remains unchanged) only; `outputs/mock_only/` and the earlier mock dry-run analysis are excluded.
- The final report labels the study one-pair exploratory synthetic case study, not a human-validated benchmark.
- The report distinguishes correctness from evidence-aware answering, finite constructed ambiguity from global identifiability, and original OOM attempts from valid H200 E3 responses.
- The report identifies physical-verifier, reasoning/observation, cascade, and conflict-graph work in a separate preliminary-development section; none is used as empirical VLM evidence.
- Presentation uses actual generated benchmark frames and all eight effective valid response summaries; no mock outputs or fabricated E3 results are used.
- Post-recovery plot/table counts were checked against `outputs/course_qwen_modal_exploratory_auto_20261205_post_h200/metrics.json`, `condition_metrics.csv`, `merged_analysis_rows.jsonl`, and the successful H200 recovery JSONL. The pre-recovery canonical files remain unchanged.

## OOM and failed FA2 records

- Original E3 failures: request IDs `2c3b9b8915502748d15b081e` and `4da6c50435273a33bcff68dc`, preserved in `raw_outputs.jsonl` with remote CUDA OOM traces.
- Failed FA2 synthetic-validation attempts are preserved at the two paths listed above; they did not yield benchmark responses.
- No E0/E1/E2 request was rerun. The two E3 recovery requests each used one fresh H200 worker in the successful serialized-result run.


## H200 recovery audit

- Successful recovery records: `outputs/course_qwen_modal_e3_recovery_h200_sdpa_20261205_run4_serialized/recovery_attempts.jsonl`.
- Recovery status: `outputs/course_qwen_modal_e3_recovery_h200_sdpa_20261205_run4_serialized/recovery_status.json`.
- Machine-readable and readable success audit: `docs/H200_E3_RECOVERY_SUCCESS_AUDIT_2026-12-05.json` and `.md`; earlier failed attempts remain in `docs/H200_E3_RECOVERY_ATTEMPT_AUDIT_2026-12-05.*`.
- H200 identity/capacity: NVIDIA H200, 139.813 GiB; both requests passed BF16, pinned revision, SDPA class, and ordered frame-hash checks. Peak allocated/reserved was 85.303/89.682 GiB per request. Model load was 8.956 s and 9.409 s; inference was 65.703 s and 65.806 s.
- Execution amendment: E0–E2 were on L40S; E3 was on H200. Model, BF16, backend, prompt, frames, preprocessing, and generation settings were unchanged.
- Original raw outputs, original OOM records, six valid earlier responses, human NO-PASS, and protocol amendment were not modified.
- Original pre-recovery deliverables are snapshotted under `docs/pre_recovery_2026-12-05/`.
- Effective metrics are in `outputs/course_qwen_modal_exploratory_auto_20261205_post_h200/metrics.json`; row-level data and merged predictions are beside it.
