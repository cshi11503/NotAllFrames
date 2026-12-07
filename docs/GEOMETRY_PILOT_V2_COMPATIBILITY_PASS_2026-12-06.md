# Geometry Pilot v2 — Live Compatibility Passed

**Decision: PASS for the frozen 24-request v2 pilot**, subject to the separate $8 planning budget gate. This record covers only the two synthetic compatibility requests and their live H200 validation. No evaluation output is included here.

## Compatibility requests

Exactly two synthetic requests were completed under separate IDs:

| Input path | Frames | Model input / output | Elapsed | Peak GPU memory |
|---|---:|---|---:|---:|
| Text-only | 0 images; 16 synthetic geometry rows | `input_ids` and attention mask `[1, 2978]`; 114 generated tokens; parser-valid `Insufficient Evidence` | 29.50 s | 16.52 GiB allocated; 17.02 GiB reserved |
| Image-text | 16 synthetic RGB images, each 1280×720 | `input_ids` and attention mask `[1, 19284]`; `pixel_values` `[76544, 1176]`; `image_grid_thw` `[16, 3]`; 19,136 visual tokens; 104 generated tokens; parser-valid `No` | 44.16 s | 34.02 GiB allocated; 36.20 GiB reserved |

Outputs are compatibility evidence only. The synthetic responses are not evaluation results and are not scored for correctness.

## Runtime verification

Both requests reported:

- Model: Qwen2.5-VL-7B-Instruct, revision `cc594898137f460bfe9f0759e9844b3ce807cfb5`.
- GPU: NVIDIA H200, 139.81 GiB reported device memory; CUDA available.
- Model parameters: `torch.bfloat16`.
- Text attention: SDPA; visual attention source check: SDPA.
- Transformers `4.51.3`; `qwen-vl-utils 0.0.10`; PyTorch runtime `2.6.0+cu124`, matching the frozen `torch==2.6.0` release with its CUDA build suffix.
- Frozen generation call retained `max_new_tokens=128`; both outputs were below the cap and valid under the existing response parser.
- Text-only passed `images=None` and `videos=None`, with no dummy image. Image-text processed all 16 synthetic images in order.

The first post-fix text-only response initially triggered a false-negative local gate because the checker required the string `2.6.0` exactly and rejected the CUDA build suffix. The raw response was preserved unchanged. A separately version-normalized assessment treats `2.6.0+cu124` as the pinned `2.6.0` package release; no package, checkpoint, prompt, or generation setting was changed.

## Billing gate

Read-only Modal billing after compatibility reported metered `$23.24361144`, billed `$0.00`, and credits adjustment `−$21.31`. Relative to the pre-compatibility metered baseline `$23.13361144`, the observed metered increase is approximately **$0.11**. The account screenshot showed a `$42.50` usage limit and `$21.20` usage before the check; using the updated `$21.31` credit counter gives approximately `$21.19` usage headroom and `$8.69` of the monthly `$30` included credits, subject to the dashboard/CLI presentation difference.

The formal 24-call worker has a configured maximum of 1,860 seconds. At the base H200/CPU/RAM rate, multiplied by the published 1.75 regional upper bound and 20% overhead, the formal-run planning estimate is **$5.79**. Including the measured `$0.11` phase increase gives **$5.90** against the approved `$8` planning budget. Modal does not enforce this as a per-run hard cap. The runner checks the projected total before starting and has zero automatic retries.

Budget details are machine-readable in `outputs/method_development/geometry_guided_v2/pilot_v2/formal_budget_gate_v2.json`.

## Preserved records

- Initial startup/import failure: retained in `GEOMETRY_PILOT_V2_COMPATIBILITY_FAILURE_2026-12-06.md` and the first local response file.
- Retry attempt raw outputs: `outputs/method_development/geometry_guided_v2/pilot_v2/live_compatibility_retry_01_2026-12-06/responses.jsonl`.
- Compatibility input manifest and hashes: `outputs/method_development/geometry_guided_v2/pilot_v2/live_compatibility_2026-12-06/`.
- Frozen v2 manifest remains unchanged at SHA-256 `a55503d81c734a91c555e64d58a7b39eb6c6ad798a8fb7ed93cb1c5f547da976`.
- No finalized course files were modified.
