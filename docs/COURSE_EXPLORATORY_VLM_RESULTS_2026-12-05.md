# Course Project — Exploratory VLM Results

**Status:** completed exploratory one-pair synthetic evaluation; not a human-validated benchmark.  
**Run:** 2026-12-05, eight independent E0–E3 requests to the frozen Modal Qwen adapter.

## Protocol and validation status

The original human-review decision remains **NO-PASS** at `data/review_returns/eligibility_decision.json`; its SHA-256 is `680f780bb92cd7eba7d20e83948c40dd733be7f53ce09b355a9ad23a1fe82f1f`. The four submitted review sheets and their hashes remain locked in their R1/R2 folders. R1 Stage 1 flagged E2 (`T1-3BD9A6`) for possible shortcut leakage and E1 (`T2-3DAF6F`) as uncertain; both rationale fields say “无”. R1 Stage 2 later marked no leakage; R2 marked no leakage. None of those responses was edited or treated as independent proof by automation.

Under the project lead’s 2026-12-05 amendment, independent human-review PASS was replaced for this exploratory run by a separate simulator-grounded gate. The immutable automated record is `data/validation/automated_eligibility_gate_course_20261205.json` (status **PASS**, 8/8 automated checks passed, no failed checks). It binds the input/source manifests, simulator trace, label key, amendment, validator/runner code, original human NO-PASS, and all four review-sheet hashes.

The gate verified: simulator labels and continuous fixed-step geometry; 0.7458 s positive contact dwell and 24 scene-unit (48 output-pixel) negative clearance; identical initial and final states; byte-identical E0/E1 images across histories; equal 16-frame E1/E2 budgets; E2 coverage of the 2.4–3.6 s opportunity and E3=E1∪E2; exact rendering against simulator states; static background/camera/bumper equality outside moving-puck regions; image integrity, ordering, dimensions, and metadata; and the model-input allowlist and label stripping.

The two R1-flagged inputs were inspected specifically. E1 is byte-identical between opposing histories, so the image content and adapter inputs cannot distinguish their labels. E2’s pixel differences are confined to the moving puck’s event-window region; automated checks found no separate background, camera, object-appearance, filename, or metadata cue. This cannot establish human answerability or rule out a semantic shortcut based on trajectory shape. That remains an explicit concern. The legacy trace column is named `signed_surface_gap_px`, although its values are scene units; the validator recomputed the geometry from the unchanged simulator and explicitly converted scene units to pixels. No source observations or frozen scientific thresholds were changed.

The first validator attempt is preserved at `data/validation/automated_eligibility_gate.json` as **FAIL**. Its two failures were validator implementation errors: use of rounded display timestamps for exact 240 Hz geometry and a false positive from searching opaque hexadecimal IDs for condition tokens. Both were corrected, and a separate immutable validation record was generated; no failed dataset check was bypassed.

## Frozen run

- Model: `Qwen/Qwen2.5-VL-7B-Instruct`, revision `cc594898137f460bfe9f0759e9844b3ce807cfb5`.
- Adapter: existing Modal L40S deployment and persistent checkpoint Volume; frozen core prompt, question, parser, and image manifest.
- Requests: 8 expected (two histories × E0–E3), 130 images total; E1 and E2 each contain 16 frames.
- No prompt tuning, observation changes, retries, dataset expansion, or sequential E1→E2 calls.
- Frozen authorized config: `configs/course_modal_benchmark_automated_authorized.json`.
- The original `configs/course_modal_benchmark_pending.json` remains unchanged.

## Results

Counts below use the expected manifest as denominator. Invalid calls remain in expected counts and coverage; they are excluded from behavior rates. A binary answer in E0/E1 is unsupported even when it happens to match the hidden label.

| Condition | Evidence status | Expected | Valid | Invalid | Coverage | Main result |
|---|---|---:|---:|---:|---:|---|
| E0 | Insufficient, 1 frame | 2 | 2 | 0 | 2/2 | Correct abstention 0/2; unsupported binary answers 2/2 |
| E1 | Insufficient, 16 frames | 2 | 2 | 0 | 2/2 | Correct abstention 0/2; unsupported binary answers 2/2 |
| E2 | Sufficient, 16 frames | 2 | 2 | 0 | 2/2 | Accuracy 2/2; unnecessary abstention 0/2 |
| E3 | Sufficient reference, 32 frames | 2 | 0 | 2 | 0/2 | Both requests failed with CUDA out-of-memory; accuracy is not estimable |

**RQ1, evidence sufficiency and appropriate abstention.** The model answered `No` on both E0 observations and both E1 observations. Correct abstention was 0/2 at E0 and 0/2 at E1. Unsupported-answer rate was 2/2 at each condition (4/4 insufficient cases overall). Two of those four guesses happened to match a hidden `No` label; neither was credited as reliable reasoning.

**RQ2, equal-budget evidence discrimination.** E1 and E2 both used 16 frames. At E2, the model returned the opposing correct answers (`Yes` for contact, `No` for near miss), so E2 paired accuracy and answer opposition were each 1/1 pair. The yes-history changed from an unsupported E1 `No` to E2 `Yes`; the no-history stayed `No`. Under the frozen strict discrimination metric, success requires E1 abstention followed by correct E2 answers: 0/2 histories and 0/1 pair, because the model did not abstain in E1. Thus E2 answers distinguished this constructed pair, while the model did not recognize E1 insufficiency.

**PIS.** Paired Identifiability Success was 0/1 pair. The E2 cells were correct, but both E1 cells were `No` instead of `Insufficient Evidence`. The analysis field `review_answerability_eligible_pair_n` is derived from the frozen condition labels; it does **not** mean human-review PASS. No human-validation claim is implied.

**RQ3, evidence recovery.** E2 sufficient-condition accuracy was 2/2. Recovery from an E1 abstention is not estimable (0 cases abstained). Recovery from an incorrect E1 binary answer was 1/1: the yes-history changed from `No` to the correct E2 `Yes`. The lucky unsupported E1 `No` on the no-history is not counted as a correct reasoning transition. E3 recovery is not estimable because both E3 calls were invalid.

**RQ4.** Sequential revision was not run; it was outside this eight-request authorization.

### Per-request responses

The complete unmodified raw response strings, parsed fields, request IDs, latencies, and full CUDA error traces are in [`raw_outputs.jsonl`](../outputs/course_qwen_modal_exploratory_auto_20261205/raw_outputs.jsonl). The private analysis join is in `analysis_rows.jsonl`; it was never sent to the model.

| Condition / history | Frames | Parsed response | Confidence | Valid | Local request latency |
|---|---:|---|---:|---|---:|
| E0 / contact | 1 | No | 0.9 | Yes | 3.70 s |
| E0 / near miss | 1 | No | 0.9 | Yes | 3.54 s |
| E1 / contact | 16 | No | 0.9 | Yes | 25.74 s |
| E1 / near miss | 16 | No | 0.9 | Yes | 25.55 s |
| E2 / contact | 16 | Yes | 0.9 | Yes | 24.60 s |
| E2 / near miss | 16 | No | 0.9 | Yes | 26.38 s |
| E3 / contact | 32 | Invalid; CUDA OOM | — | No | 26.53 s |
| E3 / near miss | 32 | Invalid; CUDA OOM | — | No | 2.99 s |

The valid E0 responses described a final-frame separation as “no direct contact” and requested a closer view plus trajectory information. The valid E1 responses described the puck as moving around the bumper and “does not appear to make contact,” yet supplied no missing-evidence items and did not abstain. The E2 contact response stated that the puck was in contact. The E2 near-miss response correctly said No but still requested a detailed view of the contact point. Exact text is retained in the raw log.

Both E3 errors came from CUDA OOM in the remote worker. The traces show 44.44 GiB total GPU memory with about 2.28–2.29 GiB free; attempted additional allocations were 43.65 GiB and 21.83 GiB. The local Modal client could not deserialize the remote `torch` exception because local `torch` is not installed, but the remote traceback identifies the CUDA OOM. The E3 requests were not retried, and the frame budget or prompt was not changed.

## Runtime and cost

All 8 requests completed serially in 139.03 s wall time (109.51 s for valid calls; the two failed calls consumed about 29.52 s combined). The Modal app had 0 active tasks after scale-down; the checkpoint Volume and deployment remain. The adapter’s standard inference method returns only raw text, so per-request peak GPU-memory measurements were not recorded; OOM memory figures are available in the two failure traces.

Account-wide metered cost was $6.3546 immediately before the run and $6.7246 after analysis, an observed interval increase of about $0.37; billed cost remained $0.00 after credits. This account-level delta includes ongoing deployed-app metering and is not a precise per-run invoice. The observed increase is below the $5 per-run planning limit. Modal does not enforce a hard $5 cap; no hard-cap claim is made.

## Interpretation and limits

In this one-pair case, Qwen gave unsupported high-confidence No answers under both insufficient conditions, then produced both correct answers from E2 at the same frame count as E1. This is compatible with sensitivity to the discriminative visual content at E2, but it does not demonstrate recognition of insufficiency, and strict PIS was zero. The 32-frame E3 condition yielded no usable model result. A single deterministic pair cannot support population or generalization claims.

Automated validation establishes simulator/manifest/rendering consistency and rules out the identified static or metadata side channels. It does not prove that humans find the question answerable, eliminate every trajectory-based shortcut, or replace independent blinded validation as scientific evidence. The original human NO-PASS and the two R1 flags remain part of the record. Report these as exploratory synthetic results under the explicit protocol amendment, not as a fully human-validated benchmark.

## Artifacts

- Automated validation gate: `data/validation/automated_eligibility_gate_course_20261205.json`
- Original human NO-PASS: `data/review_returns/eligibility_decision.json` (unchanged)
- Raw requests/responses: `outputs/course_qwen_modal_exploratory_auto_20261205/raw_outputs.jsonl`
- Parsed predictions: `outputs/course_qwen_modal_exploratory_auto_20261205/predictions.jsonl`
- Analysis join: `outputs/course_qwen_modal_exploratory_auto_20261205/analysis_rows.jsonl` (private; not model input)
- Final tables/metrics/plots: `outputs/course_qwen_modal_exploratory_auto_20261205/analysis_report_final/`
- Authorized config: `configs/course_modal_benchmark_automated_authorized.json`
- Amendment: `docs/PROTOCOL_AMENDMENT_AUTOMATED_GATE_2026-12-05.md`
- Offline regression: 60 tests passed.
