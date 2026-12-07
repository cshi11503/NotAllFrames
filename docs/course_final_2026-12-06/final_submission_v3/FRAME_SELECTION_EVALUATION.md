# Frame Selection Evaluation — Final Results

## Frozen VLM comparison

The frozen 19-pair / 38-history sampling comparison is complete. Uniform, seeded Random, and Motion-based sampling each used 16 ordered frames/history and required 114 new generations total. The privileged Oracle E2 condition reuses 38 primary E2 outputs exactly; no Oracle requests were repeated. Each selected source frame was 1280×720. All 114 new outputs were parser-valid, and none was an abstention.

| Strategy | Correct / 38 | Positive / 19 | Negative / 19 | Yes / No / Abstain / Invalid | Both histories correct / 19 | Event window any / 38 | Positive histories with exact contact frame | Negative closest-approach frame / 19 |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| Uniform | 21 (55.3%) | 2 (10.5%) | 19 (100%) | 2 / 36 / 0 / 0 | 2 | 38 | 19/19 (38/425 frames) | 4 |
| Seeded Random | 21 (55.3%) | 2 (10.5%) | 19 (100%) | 2 / 36 / 0 / 0 | 2 | 36 | 14/19 (31/425 frames) | 3 |
| Motion-based | 29 (76.3%) | 10 (52.6%) | 19 (100%) | 10 / 28 / 0 / 0 | 10 | 38 | 13/19 (65/425 frames) | 13 |
| Oracle E2 (reused) | 38 (100%) | 19 (100%) | 19 (100%) | 19 / 19 / 0 / 0 | 19 | 38 | 19/19 (184/425 frames) | 2 |

Always-No has 19/38 (50%) accuracy on these balanced labels. Uniform and Random predictions matched on 36/38 histories despite different frame sets (mean Jaccard 0.053). The pair-macro Motion-minus-Uniform accuracy difference is +0.211, with descriptive pair-cluster bootstrap interval [+0.105, +0.316]; Motion was better in 8 pairs, tied in 11, and worse in none. Motion-minus-Random is also +0.211, interval [+0.079, +0.342]. These are descriptive comparisons over 19 pairs, not claims of statistical significance or causal effect.

Motion selected an average of 16 event-window frames per history and had event-window inclusion in 38/38 histories. Yet exact contact frames appeared in 13/19 positive histories under Motion and 19/19 under Uniform. A high event-window coverage score therefore did not imply the highest actual contact-frame inclusion. Neither measure alone establishes answerability. Motion computes frame differences from the full 180-frame video; the equal budget applies only to model input, not source access or total computation. The Oracle condition is a privileged reference, not deployable.

## Runtime and cost

The frozen model revision was `cc594898137f460bfe9f0759e9844b3ce807cfb5`, BF16, original SDPA, H200, with the original prompts, preprocessing, and generation settings. Each request processed 19,136 visual tokens and 19,309 total input tokens. Mean latency was 16.73 s Uniform, 16.77 s Random, and 17.03 s Motion. End-to-end duration was 2,422.1 s; peak allocated/reserved memory was 34.02/36.20 GiB. The workspace meter increased $4.32 and final billed cost was $0 after credits. This is delayed workspace-level metering, not precise per-job attribution; the provider did not enforce a per-run hard cap.

One separate pre-generation attempt stopped before model generation because the processor-length assertion had used a reference from a different prompt. Its log is retained and it produced no model response; the recovery namespace then produced the 114 effective generations. No request was automatically retried after a model generation failure.

## Separate offline 30-history study

The earlier offline study uses 15 different pairs (30 histories; P005–P019) and must not be pooled with the 19-pair VLM comparison. Positive contact-frame coverage was Uniform 8.9%, Random 9.6%, Motion 37.7%, minimum-distance 72.9%, geometry-guided 31.0%, and privileged Oracle 45.2%. Negative closest approach within ±2 frames was captured in 8/15 Uniform, 8/15 Random, and 15/15 for Motion, minimum-distance, geometry-guided, and Oracle. This establishes a coverage trade-off only; no VLM outputs were collected for these offline strategies.

The 8 px RGB classifier achieved 30/30 on the geometry-guided 30-history slice, but it has no abstention state, its threshold is not independently calibrated, and it is not a physical contact certificate. It does not establish an advantage in VLM reasoning.

## Conclusion and remaining work

On this synthetic cohort, Motion-based sampling outscored Uniform and Random accuracy, while remaining below the reused event-aware Oracle reference. The comparison is consistent with a benefit from the selected motion-derived frames, but does not identify a causal mechanism: the selected inputs differ in correlated visual content, and Motion scans the full source clip. The model remains No-biased under non-oracle methods. The 60-request geometry-guided VLM comparison and 72-request geometry-grounded reasoning study remain pending and were not run.

Detailed rows, frozen hashes, strategy summaries, pair transitions, analysis script, and figure are in `outputs/sampling_baselines_h200_20261206/recovery_01/analysis_v1/`; raw records are in the corresponding `recovery_01/` directory.
