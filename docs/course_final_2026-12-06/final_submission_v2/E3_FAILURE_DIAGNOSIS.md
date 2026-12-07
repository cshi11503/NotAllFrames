# E3 Failure Diagnosis — Offline Audit

## Frozen result

In the 19-pair primary study, E2 and E3 were independent requests, not a video dialogue or sequential belief update. E2 had 38/38 correct outputs. E3 had 13/38 correct on the expected denominator, 16 valid errors, and nine parser-invalid outputs. Of 29 valid E3 answers, all were No: 13 near-miss histories were correct and 16 contact histories were wrong.

The separate 48-request diagnostic study used four parameter-selected pairs and reused 16 E2/E3 reference outputs. It did not rerun the primary inputs or alter primary parsing. Its table is in `outputs/expanded_primary_h200_20261205/analysis_e3_failure_mechanism/MECHANISM_DIAGNOSTIC_RESULTS.md`.

## What was audited

- Primary raw output and manifest contain 152 unique IDs, condition/frame counts 38 each, and 2,470 source image rows. Original frame ordering and per-frame source hashes are recorded; automated validation also verified E2 inclusion in E3.
- The post-hoc RGB input audit independently checked all 2,470 exact PNGs: no hash/count mismatches, no E0/E1 paired identity failures, and no E2 frame omission from E3.
- The primary runner used frozen 1280x720 inputs, Qwen2.5-VL revision `cc594898137f460bfe9f0759e9844b3ce807cfb5`, BF16, original SDPA, frozen prompt and generation settings. The primary raw rows preserve prompt hashes, frame hashes, requested model/revision, raw strings, parser output, request latency and per-request GPU diagnostics.
- The original 152 calls did not preserve complete processor pixel-tensor hashes, processor output tensors, or attention-mask dimensions for every request. Therefore source-level E2 preservation is verified, but byte-identical processed E2 tensors across E2 and E3 cannot be asserted retrospectively.
- The 48 diagnostic calls recorded pixel tensor shape/hash, grid metadata, attention mask/input shapes, visual tokens derived from image grids, output length/termination, latency, and GPU memory. In those later calls, 16-frame inputs had 19,136 derived merged visual tokens and 32-frame inputs 38,272; both used 1280x720 source frames and grid [1,52,92]. These measurements belong to the diagnostic run, not the uninstrumented original primary run.

## Diagnostic conditions (4 pairs; 8 expected histories each)

| Condition | Valid / 8 | Invalid | Parsed answer distribution | Correct / 8 | Mean input tokens | Mean latency |
|---|---:|---:|---|---:|---:|---:|
| Repeat32 | 4 | 4 | 4 No | 2 | 38,477 | 64.09 s |
| Endpoint32 | 8 | 0 | 8 No | 4 | 38,477 | 66.29 s |
| Event First | 6 | 2 | 6 No | 4 | 38,477 | 63.25 s |
| Event Last | 8 | 0 | 8 No | 4 | 38,477 | 64.08 s |
| Reverse Question E2 | 8 | 0 | 8 No | 4 | 19,314 | 17.61 s |
| Reverse Question E3 | 1 | 7 | 1 No; 7 no answer parsed | 0 | 38,482 | 64.66 s |

Across the 48 new requests, 35 were valid; all 35 answers were No. Full-denominator correctness was 18/48; valid-only was 18/35. Five parser-invalid raw strings contained an explicit No but did not pass the frozen parser; eight had no extractable answer. Original parser decisions remain unchanged.

## Mechanism assessment

- **Input length alone:** not sufficient. The 32-frame Repeat32 condition had 4/8 invalid, while the same-sized Endpoint32 condition had 8/8 valid. Both had 38,477 input tokens. Additional length raised latency and memory, but does not by itself explain response validity or answer direction.
- **Additional non-event content:** Endpoint32 remained 4/8 correct, all No; it did not recover positive histories. Its endpoint additions are not identical to original E3's full E1 content, so causal attribution to non-event frames is not possible.
- **Evidence position:** Event First and Event Last used the same frames in different order. Both scored 4/8; validity was 6/8 versus 8/8. Small N and changed temporal coherence prevent a stable positional claim.
- **Answer polarity:** all valid outputs in both logical-negation conditions remained No. This supports a descriptive No-direction tendency under these prompts/cases, but the reversed phrasing itself may affect semantics; it is not a clean causal test of bias.
- **Formatting versus semantics:** some invalid outputs contained a recoverable-looking No token, but eight had no extractable answer. No alternate parse is promoted to valid; frozen invalid responses remain invalid.
- **Visual preprocessing:** no evidence supports attention dilution, recency bias, or physical-reasoning-specific failure. Exact processed-tensor parity for the original primary requests is unrecorded; this is a provenance limit, not evidence that preprocessing differed.

## Conclusion

The diagnostic reproduces No-dominant behavior and condition-dependent parser validity on four selected pairs. It weakens a simple “longer input alone” explanation. It does not identify a physical reasoning mechanism or establish a causal effect. No further diagnostic inference should be launched without a separately reviewed plan and cost approval.
