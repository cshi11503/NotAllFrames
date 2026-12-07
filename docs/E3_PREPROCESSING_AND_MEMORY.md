# E3-source / E3-model preprocessing and memory plan

## Separate artifacts

- **E3-source** is the immutable original continuous video. Preserve source bytes, SHA-256, native frame rate, frame count, dimensions, and audio status. It is used only by the researcher and two external reviewers to establish the event label, decisive interval, and sufficiency of derived observations. It is never included in a model request.
- **E3-model** is a derived, chronological sequence of exactly 8, 16, 32, or 64 selected frames. For each budget create a uniform candidate and a separately flagged evidence-preserving candidate. The latter uses the human event annotation and is an oracle diagnostic, not an active-selection result. Neither candidate enters inference until two blinded external reviewers approve sufficiency and clear shortcut leakage.

## Offline preprocessing

1. Preserve E3-source read-only and validate hash, decode count, timestamps, monotonic frame order, and consistent fps. Do not fabricate replacement footage or infer missing frames.
2. Run `prepare_e3_candidates.py` to produce frame-index manifests. This is CPU-only manifest generation and preserves source frame indices and timestamps; it does not decode or create video data.
3. Decode only listed frames from E0/E1/E2/E3-model using `render_conditions.py`. Default preprocessing caps the long image side at 448 px, preserves aspect ratio, and writes JPEG quality 95. Save the exact source hash, index, timestamp, output dimensions, and derived image hash in the private rendered index. The reviewer sees opaque filenames only.
4. Confirm E1 and E2 have equal frame count per video, equal rendered dimensions, identical encoding settings, chronological order, and that E1 has no frame in the critical interval while E2 includes event and contextual anchors.
5. Prepare blinded reviewer packets from E3-source and every E3-model policy/budget. Reviewer labels and private side mappings are kept outside model-input JSONL. Only approved E3-model rows are eligible for a model request.
6. After user approval for inference, profile batch size one separately at 8/16/32/64 frames on the selected approved backend. Record peak allocated/reserved memory, latency, actual visual-token count, precision, software versions, and OOM behavior. Do not extrapolate these measurements to other resolutions or implementations.

## Storage arithmetic (not a model-memory estimate)

At 448×448 RGB, one uint8 image is about 0.574 MiB and one BF16 pixel tensor about 1.148 MiB before patching/tokenization. Tensor-only totals per request are therefore about 9.19, 18.38, 36.75, and 73.50 MiB for 8/16/32/64 frames. Actual resized dimensions may be smaller because aspect ratio is retained. These numbers exclude encoded files, vision patches, activations, attention/KV cache, allocator overhead, and model weights; they must not be treated as VRAM requirements.

The selected candidate, Qwen2.5-VL-7B-Instruct, is listed as a 16.6 GB repository artifact, but storage size does not determine peak inference memory. Hardware fit cannot be responsibly stated without an approved, measured run. No weights, GPUs, APIs, or inference have been used in this preparation.

## Pilot upper-bound request count

For four videos, independent evaluation would comprise E0/E1/E2 plus up to eight E3-model candidate conditions (four budgets × two policies): 44 requests if every candidate passes review. The optional sequential E1→E2 design adds 8 turns in four per-video sessions. E3-source adds zero model requests. These are planning ceilings, not scheduled runs.
