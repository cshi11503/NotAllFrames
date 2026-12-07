# Geometry-Grounded Reasoning Pilot v2 — Offline Preflight

**Decision: REVISE before execution.**  
Prepared 2026-12-06. Offline-only: no Modal deployment/submission, GPU allocation, model request, weight download, or paid operation.

## Preserved scope

The v1 manifest, hash, reviewer/audit records, prior studies, and final course submission were not modified. The new v2 manifest preserves the four exposed pairs P005–P008, eight histories, the same 16 selected RGB frames per history, original question, three conditions, Qwen2.5-VL-7B-Instruct revision, BF16, SDPA, and 128-token output cap. It remains a diagnostic pilot, not held-out validation.

- v1 manifest SHA-256 remains `22dc4be8d9b49544ecb64241345f685e1237e00d722fdfbbc905d84ce046b9cf`.
- v2 manifest: `outputs/method_development/geometry_guided_v2/pilot_v2/pilot_manifest_v2.json`
- v2 SHA-256: `a55503d81c734a91c555e64d58a7b39eb6c6ad798a8fb7ed93cb1c5f547da976`
- Request count: 24, unique IDs; eight per condition.
- Private full-history scoring key is separate. Condition answerability remains `UNASSESSED_NOT_SCORABLE`.

## 1. Observation budget and provenance

`prepare_pilot_v2.py` obtains the frozen selected frame paths from v1 and opens only those 16 paths for each history. It does not glob or track full videos. `SelectedFrameAccess` refuses indices outside the exact selected set. The per-frame RGB detector is called independently for each selected frame; it emits centers, estimated radii, surface separation and an interval from the frozen synthetic tracker allowances. V2 omits velocity and separation-rate features, so no adjacent-frame access is needed.

Every local geometric feature record carries its source frame index, timestamp, original PNG SHA-256, RGB-array SHA-256 and `single selected RGB frame` scope. These hashes/provenance are kept out of model-visible geometry text. The model sees selected timestamps and measurements, not paths, identifiers, hashes, labels, contact decisions, simulator state, hidden trajectories, or event windows. The tracker allowances are assumptions validated only in the synthetic renderer; they are not calibrated statistical confidence intervals or certified physical bounds.

The offline validator checked 256 selected-frame file occurrences and 256 geometry records, found zero unselected accesses, confirmed eight history access logs and 24 unique request IDs, and checked the remote allowlist binding. It compared complete serialized model inputs across opposing histories: none of the 12 pair-by-condition inputs were identical. Thus there is no pair-level identical-input witness supporting an Insufficient Evidence label in this v2 sample. Different inputs still do not establish answerability; condition-specific support remains unassessed.

Audit artifacts:

- `outputs/method_development/geometry_guided_v2/pilot_v2/observation_access_audit_v2.json`
- `outputs/method_development/geometry_guided_v2/pilot_v2/preflight_validation_v2.json`
- `outputs/method_development/geometry_guided_v2/pilot_v2/endpoint_allowlist_v2.json`

## 2. Matched representation conditions

All conditions refer to the same ordered 16 RGB frames and timestamps. Visual-only receives the images and question; Geometry-only receives estimates extracted from those exact images, with no image bytes; Geometry-augmented receives both. The question wording, model revision, answer schema and generation call are kept the same. Each prompt has a short condition-specific instruction explaining which supplied representation to use. The model does not receive the condition name, label, event interval, or precomputed contact decision.

Prompt sizes (characters, not tokens): Visual-only 543; Geometry-only 11,696–11,815 (mean 11,771); Geometry-augmented 11,680–11,799 (mean 11,755). Exact tokenizer and visual-token counts are unavailable offline because the pinned checkpoint/tokenizer is not locally mounted. No weights were downloaded for token counting. At any separately authorized run, the endpoint will log actual input token count, image grid, visual-token count, tensor shapes and preprocessing time. RGB image input uses the same ordered frames for Visual-only and Augmented. The extra geometry text increases text-processing/context and potentially latency; equivalence of computational cost is not claimed.

## 3. Endpoint compatibility

New isolated endpoint: `src/course_engine/modal_app_geometry_v2.py`. It supports actual text-only Geometry-only requests with `images=None, videos=None`; it does not inject dummy images. Image-text conditions pass the 16 verified image bytes and prompt. The endpoint uses the existing checkpoint Volume, pinned revision, explicit BF16 and SDPA checks, frozen `generate(max_new_tokens=128)` call, one container, zero retries, per-call timeout 60 s, startup timeout 300 s and 120 s scale-down. It accepts only a prompt hash and frame hashes in a 24-ID endpoint allowlist; condition/pair/history labels and the private scoring key are not passed to the model. Atomic durable claims prevent duplicate generation; raw success/error JSON is persisted separately per request.

Pure-Python mock contract helpers in `method_dev/geometry_guided_v2/endpoint_contract.py` cover text-only and image-text preprocessing, allowlisted request construction, the exact generation kwargs, duplicate claims and response parsing. **This is offline mock compatibility only.** The real Modal endpoint, pinned processor, remote image, mounted checkpoint and H200 have not been deployed or exercised. Static Python compilation passed; `.venv-modal` reports Modal 1.7.0 and has the `Image.env` API used to bind the allowlist hash. No authentication or billing query was made.

## 4. Scoring protocol

The separate v2 scorer reports full-history event-label performance only: expected/received/valid/invalid/missing counts, response distribution, full-denominator and valid-only label accuracy, positive/negative accuracy, ordinary pairwise both-histories-correct, answer coverage, abstention response frequency and matched per-history transitions. Invalid responses and missing records remain distinct from abstentions. The 8px rule is retained as a descriptive offline baseline; it is not a contact certificate.

The full-history key has no condition-specific support judgments. The failed historical physical verifier supplies no valid support labels, and the pair input audit established no exact opposing-input identity. Therefore v2 will not report unsupported-answer rate, correct-abstention rate, PIS, or physical certification. `UNRESOLVED`/unassessed evidence is not converted into ambiguity. No labels are given to the endpoint.

## 5. Offline tests

Command: `python3 -m unittest discover -s method_dev/geometry_guided_v2/tests -v`  
Result: **11 passed**. Covers exact selected-index access guard, per-frame provenance, omitted temporal derivatives, prompt/schema matching, text-only and image-text mock preprocessing, generation kwargs, frozen parser behavior, prompt/frame byte-hash validation, request-field allowlisting, in-memory and durable duplicate refusal, and descriptive scoring without support metrics. All responses in the scorer unit test are clearly synthetic test fixtures, not empirical outputs.

Command: `python3 -m py_compile method_dev/geometry_guided_v2/*.py src/course_engine/modal_app_geometry_v2.py`  
Result: passed. This is syntax validation only. No live/deployed endpoint compatibility claim follows.

## 6. Runtime and spending envelope

Pinned container package versions: torch 2.6.0, torchvision 0.21.0, Transformers 4.51.3, Accelerate 1.6.0, qwen-vl-utils 0.0.10, Pillow 11.1.0, Hugging Face Hub 0.36.2. Checkpoint revision is the frozen Qwen revision; existing persistent Volume is referenced, not changed.

At the official Modal rate checked 2026-12-06, H200 SXM is $0.001386/GPU-second; 4 vCPU (2 physical cores) plus 32 GiB requested memory gives an estimated combined base rate of $0.00148324/s. The bounded configuration allows up to 300 s startup + 24 × 60 s requests + 120 s scale-down = 1,860 s (31 minutes), approximately **$2.76 base** or **$4.83 at a 1.75× region multiplier**, excluding any non-compute charges. The request cap and per-request output cap mathematically limit generated tokens to 3,072. Historical extrapolation from the prior H200 run gives about $1.16 request-proportional cost before startup/region overhead; actual cost is unknown. Pricing can change, and exact token lengths/latencies are not available offline. [Modal pricing](https://modal.com/pricing).

Modal has workspace-level monthly usage budgets and net-spend limits; these are shared billing-cycle controls, not a pilot-specific job cap. The workspace’s current setting/headroom was not inspected, changed, or verified. Before a later paid run, verify/set a sufficiently conservative workspace limit in the account and confirm it will not disrupt other workloads. Without that, do not claim an enforceable dollar cap. [Modal budget docs](https://modal.com/docs/guide/budgets).

## Readiness verdict

**REVISE — v2 artifact integrity and offline mocks pass; paid execution remains on HOLD.** The original v1 payload budget leak is removed and the v2 manifest hash is fixed. Remaining prerequisites are actual mounted-tokenizer counts and a separately authorized endpoint preflight/deployment, plus a verified workspace spend limit/headroom. The endpoint has not been live-validated, and the pilot can support descriptive label/representation comparisons only, not evidence sufficiency claims.
