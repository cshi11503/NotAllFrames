# Structured Geometric Evidence Pilot — Preflight

**Status: HOLD — do not execute the 24-request pilot under manifest v1.**  
Audit date: 2026-12-06. This is an offline qualification record; no model requests, GPU allocations, Modal submissions, or paid operations were made.

## Frozen scope and manifest

The requested pilot manifest is `outputs/method_development/geometry_guided_v1/pilot_v1/pilot_manifest.json`. Its current SHA-256 was independently recomputed as:

`22dc4be8d9b49544ecb64241345f685e1237e00d722fdfbbc905d84ce046b9cf`

It contains 24 requests: four previously exposed pairs (P005–P008), eight histories, three conditions, and eight requests per condition. It freezes the question, answer schema, selected 16-frame indices, Qwen2.5-VL-7B-Instruct revision `cc594898137f460bfe9f0759e9844b3ce807cfb`, BF16, SDPA, H200 target, and maximum 128 generated tokens. The private scoring key is separate. No compatible cached response is claimed.

The manifest and key remain unchanged. The SHA record is at [GEOMETRY_PILOT_MANIFEST_VERIFICATION.json](GEOMETRY_PILOT_MANIFEST_VERIFICATION.json). Detailed checks appear in [the payload/leakage audit](GEOMETRY_PILOT_PAYLOAD_LEAKAGE_AUDIT.md), [endpoint audit](GEOMETRY_PILOT_ENDPOINT_COMPATIBILITY.md), [scoring protocol](GEOMETRY_PILOT_SCORING_PROTOCOL.md), and [resource envelope](GEOMETRY_PILOT_RESOURCE_ENVELOPE.md).

## Decision basis

Three issues block execution under the frozen v1 payloads:

1. **Observation-budget leakage:** the structured motion estimates use RGB detections from adjacent source frames outside the selected 16-frame set. They therefore are not computed solely from the selected observations.
2. **Endpoint mismatch:** the existing Modal H200 functions reject empty image inputs. Geometry-only requires a text-only path. The pinned Transformers/Qwen processor API supports optional images in principle, but the deployed endpoint has not been adapted or mock-tested for this modality.
3. **Scoring gap:** full-history labels do not establish condition-specific answerability. Correct abstention and unsupported-answer rates cannot be scored without a separate, predeclared answerability assessment; they must not be inferred from condition names.

The existing manifest is **not execution-ready**. Any change to structured fields or adapter behavior must be made as a separately versioned manifest/protocol revision with a new hash. Do not edit v1 in place. A dollar estimate is not an enforceable per-run cap; a workspace-level Modal spend limit can provide a hard monthly cap, but its current setting and remaining headroom have not been checked or changed.

## Compatibility, tests, and controls

The source audit indicates that the pinned Qwen2.5-VL processor accepts text while `images=None`, and the model path has optional image tensors. This establishes library-level plausibility, not end-to-end endpoint compatibility. No dummy image should be added. Eight existing offline geometry-pilot tests pass; they validate selector/payload contracts but do not exercise the deployed Modal endpoint or pinned processor environment.

Payload checks found matching question/schema and, for Visual-only and Geometry-augmented, matching selected frame indices and hashes. Geometry-only has no image bytes. Model inputs inspected contain no labels, hidden simulator trajectories, private event windows, simulator state, or explicit contact classification. Runtime serialization must strictly allowlist `model_input` and its associated RGB bytes; outer local metadata includes label-revealing `contact`/`near_miss` paths and IDs and must never be sent.

## Required before reconsidering GO

- Prepare a new versioned payload that computes every structured field exclusively from the selected RGB frames, or explicitly redesign and rebudget the observation context. The conservative option is to omit temporal derivatives requiring unselected neighbors.
- Build a dedicated three-modality endpoint path and mocked/static integration tests for image+text, text-only, processor outputs, attention masks, generation kwargs, parsing, strict request allowlist, and leakage-safe serialization.
- Freeze the answerability/scoring protocol. Until condition-specific support labels exist, report answer distributions, validity, label accuracy, and matched transitions only; mark support-aware rates not scorable.
- Obtain actual tokenizer counts in the already mounted checkpoint environment before inference; do not download weights just to count tokens.
- Before any later execution, verify a workspace spend limit/headroom and establish a cost stop rule. Do not claim a task-level hard dollar cap unless provider enforcement is confirmed for the selected configuration.
- Seek separate execution authorization after the revised manifest, runner, and cost-control state are reviewed.

No historical 60-request study or other experiments were run. Prior exposed-case results, including the 8px rule, remain descriptive and separate from this proposed VLM pilot.

## Agent record

Native subagents were requested for the four audit roles:

- Endpoint compatibility: `/root/endpoint_compat` — library API supports optional image inputs in source; existing deployed H200 functions are image-only; endpoint-level text-only behavior remains untested.
- Evidence/leakage: `/root/payload_audit` — found the adjacent-frame derivative issue and outer-metadata risk.
- Resources: `/root/resource_protocol` — request/token caps are structurally enforceable in a future runner; cost and deployed runner remain unresolved.
- Scoring: `/root/scientific_scoring` — confirmed that support-aware rates are not scorable from the current key; recommended preserving invalid outputs and separating pairwise correctness from PIS.

There was no substantive disagreement. The main distinction is that optional text-only processing appears supported by the pinned library, while the current deployed endpoint explicitly rejects it. All agents reported no edits, inference, GPU allocation, or cloud submission.

## Readiness verdict

**HOLD for execution.** The pilot can proceed only after the listed revisions are versioned and the execution gate is separately approved. The current v1 manifest remains preserved as the frozen qualification target and was not modified.
