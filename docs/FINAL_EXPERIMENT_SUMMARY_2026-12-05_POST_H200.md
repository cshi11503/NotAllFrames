# Final Experiment Summary — 2026-12-05

## Scope and status

One deterministic synthetic contact/near-miss physical-history pair; Qwen2.5-VL-7B-Instruct; independent E0–E3 requests. Eight requests were expected. The original run produced six valid responses and two E3 OOM failures. A separate H200 recovery then produced two valid E3 responses; the original failed attempts remain preserved and are not scored as model responses.

## Counts and denominators

| Condition | Expected requests | Valid outputs | Invalid OOM | Behavioral result |
|---|---:|---:|---:|---|
| E0, 1 final frame | 2 | 2 | 0 | Correct abstention 0/2; unsupported binary answers 2/2 |
| E1, 16 non-discriminative frames | 2 | 2 | 0 | Correct abstention 0/2; unsupported binary answers 2/2 |
| E2, 16 event-window frames | 2 | 2 | 0 | Sufficient-condition accuracy 2/2; unnecessary abstention 0/2 |
| E3, 32 reference frames | 2 | 2 | 0 | Sufficient-condition accuracy 1/2; No/No for GT Yes/No |
| **Total effective results** | **8** | **8** | **0** | **Valid-output coverage 8/8; original E3 OOM attempts retained separately** |

E1 and E2 used equal 16-frame budgets. E2 produced the opposing correct answers Yes/No (2/2 histories; 1/1 pair). Strict equal-budget discrimination, requiring E1 abstention and correct E2 answers for both histories, was 0/2 histories and 0/1 pair. Paired Identifiability Success was 0/1 pair. Two unsupported “No” guesses happened to match the hidden near-miss label; they are not credited as reliable reasoning.

Across E1→E2 independent conditions, wrong-binary-to-correct-answer recovery was 1/1 applicable contact-history case. Across E2→E3, the contact history changed from correct Yes to incorrect No (1/1 applicable), while the near-miss answer remained correct No. No E1 abstentions existed. Conditions were independent; this was not sequential belief revision and RQ4 was not run.

## Validation and review

- The original independent human-review eligibility decision remains **NO-PASS**.
- The project lead amended the exploratory protocol after review and before inference, replacing mandatory human-review PASS with a simulator-grounded automated gate.
- The separate automated gate passed 8/8 checks. It does not establish human answerability or eliminate every trajectory-shape shortcut.
- R1 Stage 1’s E2 possible-leakage and E1 uncertain flags remain unresolved.

## Frozen run identifiers

- Model: Qwen/Qwen2.5-VL-7B-Instruct
- Revision: cc594898137f460bfe9f0759e9844b3ce807cfb5
- Prompt version: seeing-enough-independent-v1
- Prompt SHA-256: 5599a1d5524c28bbb5770805bdd476e089cbe7920447da8db1a9d13d252a2594
- Authorized config SHA-256: e1c3af1a53d6589c42d601bde871bd7ddcf31de78d4fad15a3e965d451be66c4

Original E3 OOM request IDs 2c3b9b8915502748d15b081e and 4da6c50435273a33bcff68dc remain preserved. Two earlier H200 result-deserialization failures are also retained. A later isolated H200 recovery completed both E3 requests using original SDPA/BF16 and exact frozen inputs; no E0–E2 requests were rerun. Both failed FA2 synthetic-validation attempts remain separate from benchmark results.

## Interpretation

For this single constructed pair, the model returned correct answers on E2 at the same frame count as E1, failed to abstain in all four insufficient E0/E1 cases, and answered only the near-miss history correctly under E3. This is an exploratory case-study observation only. It does not support statistical significance, general model-failure claims, or a novelty claim.


## H200 E3 recovery execution

- Backend and precision: original PyTorch SDPA, BF16; model revision and all scientific inputs/settings unchanged.
- Hardware: NVIDIA H200; 139.813 GiB total; 85.303 GiB peak allocated and 89.682 GiB peak reserved per request.
- Contact history: valid No (GT Yes), confidence 0.9; incorrect.
- Near-miss history: valid No (GT No), confidence 0.9; correct.
- The recovery execution is an environment amendment. Requests remained independent, and E3 results do not establish sequential belief revision.
- See `H200_E3_RECOVERY_ATTEMPT_AUDIT_2026-12-05.md` and run4 output for traces and hashes.
