# Frozen MVP-PT clip acquisition and technical audit

**Scope:** exactly four clips in frozen MVP pairs A and B. Acquisition used the official Perception Test validation ZIP. No other videos were requested. No model inference, weights, GPU, or hosted service was used.

## Transfer audit

Archive: `https://storage.googleapis.com/dm-perception-test/zip_data/valid_videos.zip`  
Pinned ETag: `"-CO3u6PLynf8CEAE="`  
Archive length: 75,375,143,328 bytes. `HEAD` returned 200, `Accept-Ranges: bytes`, exact length, and the pinned ETag. Each of the four member requests returned 206 with an exact `Content-Range`, expected `Content-Length`, same final URL, and same ETag. The acquisition code reads no response body until all response checks pass, has no retry loop, and writes files only after all four members validate.

The four compressed member bodies total **69,345,803 bytes**. ZIP end records, directory, and local-header metadata read during the earlier metadata-only preflight totaled **465,299 bytes**. The hard cap for those response bodies together was **69,811,102 bytes**; actual response-body total was exactly that cap. HTTP headers/TLS framing are not included in this body-byte accounting. No request returned the full archive.

| Frozen candidate | Official ZIP member | Compressed bytes | Uncompressed bytes | Local header offset | Member data offset | ZIP method / flags | ZIP CRC32 | SHA-256 of extracted original | Opaque preserved file |
|---|---|---:|---:|---:|---:|---|---|---|---|
| A1 | `videos/video_7186.mp4` | 22,720,865 | 22,645,772 | 45,654,352,249 | 45,654,352,300 | BZIP2 / `0` (unencrypted) | `f9f2a90e` | `2c770f4b8550d991c6a86a07f2ed8d5fde00c0a9dd292f0d3f3536d26e6d8b83` | `data/raw_videos/v_a17d93.mp4` |
| A2 | `videos/video_7958.mp4` | 35,407,845 | 35,273,201 | 46,090,663,378 | 46,090,663,429 | BZIP2 / `0` (unencrypted) | `3185ffbb` | `bf6f7c42fff7bbe61beb26f1ba8d3c0c38e5b4f49dfbc1ee086ab0f81e48910e` | `data/raw_videos/v_6c204b.mp4` |
| B1 | `videos/video_3569.mp4` | 5,763,813 | 5,764,841 | 45,909,083,820 | 45,909,083,871 | BZIP2 / `0` (unencrypted) | `f2cbfb17` | `996f2f7926737bf0347594f08a6b7507d494d14d86dfdc14a32eebed409bcddc` | `data/raw_videos/v_f0281c.mp4` |
| B2 | `videos/video_10431.mp4` | 5,453,280 | 5,456,495 | 45,990,574,414 | 45,990,574,466 | BZIP2 / `0` (unencrypted) | `cea82eef` | `351cae1c94a421bc3c714dae8cd884a7bfeb3f188875385deebda171796b331e` | `data/raw_videos/v_95b6d2.mp4` |

The exact HTTP ranges and per-request status, Content-Range, length, final URL, ETag, bytes read, CRC, and hashes are in the private machine-readable [acquisition audit](../data/annotations/private/acquisition_audit.json). Originals are read-only. Their source filename mapping is private in `data/annotations/private/video_key.csv`.

## Rights and attribution

The [official Perception Test README](https://github.com/google-deepmind/perception_test/blob/main/README.md) separates Apache-2.0 software from “all other materials” under CC BY 4.0. These source videos are attributed to Perception Test (Patraucean et al., 2023), with the official Google DeepMind archive identified in the acquisition log. Keep the attribution and license notice with any permitted reuse. The [MVP GitHub root license](https://github.com/facebookresearch/minimal_video_pairs/blob/main/LICENSE) is CC BY-NC 4.0, while the [MVP Hugging Face dataset metadata](https://huggingface.co/datasets/facebook/minimal_video_pairs) indicates Apache-2.0. The annotation-license scope discrepancy remains unresolved; the annotations remain private and are not redistributed. Frozen Hub revision: `335f313b2b1c42c955d5c53f4ca7e66ce70b96eb`.

## Offline decode and candidate preprocessing

OpenCV CPU decoding read every frame in every clip without a decode error. No transcoding or changes were made to preserved originals.

| Opaque source | Frames | FPS | Duration (s) | Dimensions | Fully decoded |
|---|---:|---:|---:|---:|---|
| `v_a17d93` | 789 | 30.001 | 26.299 | 1920×1080 | yes |
| `v_6c204b` | 744 | 30.018 | 24.785 | 1920×1080 | yes |
| `v_f0281c` | 426 | 29.879 | 14.258 | 1280×720 | yes |
| `v_95b6d2` | 430 | 29.880 | 14.391 | 1280×720 | yes |

Container inspection also found an AAC audio stream in all four source clips (stereo in pair A, mono in pair B). E0 and E3-model candidates contain sampled video frames only, so audio is excluded from the model-observable input. E3-source reviewer copies preserve original audio; the reviewer guide asks reviewers to flag spoken or sound cues. Audio content has not been independently transcribed or judged, so audio leakage remains an open review item.

`src/preprocess_mvp_candidates.py` created CPU-only observation candidates under the ignored `data/extracted_frames/mvp_pt/` directory. E0 is the final decoded frame. E3-source is the unchanged original. E3-model candidates use midpoint-stratified frame indices at 8, 16, 32, and 64 frames; all frames are normalized to 1280×720 without cropping, with source index and timestamp retained in the private manifest. SHA-256 values are recorded for each frame. The manifest contains 492 rows: per video, one E0, 120 E3-model frames across the four budgets, one E3-source pointer, and an explicit E1/E2 deferred marker. The first external-review packet set is in `data/reviewer_packets/reviewer_01/` and `reviewer_02/`; it contains 10 observation-only comparison pages per reviewer, randomized X/Y order, opaque image filenames, questions and answer options, and blank response sheets. Separate full-source follow-up packets are staged under `data/reviewer_packets/full_source_followup/` and must only be given to reviewers after their observation-only responses are locked. The private packet key is not for reviewers.

E1 (withheld/non-discriminative observations) and E2 (relevant observations) have **not** been generated. Choosing their intervals before the two blinded reviewers inspect the complete source videos would make author judgment stand in for independent validation and risk post-hoc selection. Once both reviewers independently annotate event intervals and condition answerability, E1 and E2 can be generated with equal total frame counts, shared context frames, preserved source indices/timestamps, and no labels in model-visible files.

## Preliminary visual risks and pair gate

These are the researcher's observations for issue spotting only; they are not blinded validation.

- **Pair A, launch count:** same general indoor setup, but source durations differ by about 1.5 seconds and the final book/plane arrangement differs visibly. E0 ambiguity and matched endpoint criteria are unconfirmed and at risk. The question counts repeated events across the clip, so evidence may be distributed across multiple launches rather than one short interval.
- **Pair B, fall-off:** the clips visibly differ in room/background, camera orientation, table covering, object layout, and lighting. These scene-level variables could identify which side of the frozen pair is being viewed. The apparent endpoint/object arrangements also differ. This is a serious matched-state and shortcut-leakage concern; do not call it eligible before independent reviewers assess it.

The candidate pair mapping and ground truth remain in private annotations. Reviewers must not receive them. Neither pair has passed the protocol. In particular, no E0/E1 ambiguity, E2/E3 sufficiency, matched-final-state, or independent-review gate is passed by this audit. E3-model budgets are technical candidates, not validated sufficient evidence.

## Current decision

**Acquisition: completed within authorization. Technical decode: pass. Scientific eligibility: pending two independent blinded reviews; both pairs have material concerns.** The pilot remains capped at these two pairs. No automatic replacement is authorized. Model evaluation remains stopped pending separate approval.
