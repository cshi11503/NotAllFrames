# Geometry Pilot v2 — Endpoint Audit

## Implemented

`src/course_engine/modal_app_geometry_v2.py` is an isolated H200/SDPA endpoint variant. It supports image-text and true text-only requests, verifies BF16/H200/SDPA and the mounted checkpoint revision, loads a staged 24-ID allowlist bound to the v2 manifest SHA, checks prompt and ordered image hashes, enforces a 128-token output cap, zero retries, single-container scaling, persistent atomic request claims, separate raw-result files, and structured JSON errors.

The Visual-only and Augmented conditions send 16 source images each. Geometry-only sends an empty image list; the helper passes `images=None, videos=None` to the pinned Qwen processor and emits a text-only chat message. The inference prompt receives no condition name, request ID, pair/history metadata, source path, image hash, simulator state, or label. The remote endpoint receives only opaque request ID, prompt, source image bytes if applicable, and expected hashes.

Raw response parsing uses the existing frozen `parse_response(..., "core")` implementation in the offline v2 scorer. Invalid responses remain invalid.

## Mock qualification

The `endpoint_contract.py` helpers were tested with fake processor/model objects for:

- text-only template and processor call, with no dummy image;
- image-text processing and vision preprocessing;
- attention mask/tensor presence at the mocked boundary;
- exact generation args (`max_new_tokens=128` only);
- raw response parsing;
- prompt and source-byte hash validation against the frozen allowlist;
- model-call payload allowlist;
- in-memory and durable duplicate rejection.

Test suite result: 11 passed. Static compile passed. Modal 1.7.0 in `.venv-modal` exposes `Image.env`; the endpoint source compiles.

## Not verified

No live Modal deployment or endpoint call occurred. No pinned `transformers==4.51.3` processor was instantiated, no text-only tensor shapes were observed, and no mounted cache/GPU checks were run. This is an honest offline mock result, not actual deployed compatibility. Separate authorization is required for any cloud deployment, even a compatibility call.
