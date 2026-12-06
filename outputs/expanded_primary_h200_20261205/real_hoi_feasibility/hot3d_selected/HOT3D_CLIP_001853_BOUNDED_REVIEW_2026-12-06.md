# HOT3D clip-001853 bounded feasibility review — 2026-12-06

## Decision

**STOP for the proposed real-video VLM experiment in its current form.** Preserve clip-001853 as qualitative motivation or future work. The RGB shows a plausible, temporally localized hand–eraser interaction, but this review cannot establish a validated geometric contact label or independent answerability for the proposed E0/E1 conditions. No model inference was run and no new data were downloaded.

This is a feasibility stop, not a rejection of HOT3D generally. The five previously acquired clip archives and all synthetic/diagnostic artifacts remain unchanged. The 114 sampling-baseline requests remain pending.

## What is present in the acquired clip

The archive contains 150 RGB frames at 30 fps, per-frame camera calibration, object poses and masks, hand MANO/UmeTrack poses, visibility fields, and `__hand_shapes.json__`. The UmeTrack profile includes a hand mesh template (`mesh_vertices`, `mesh_triangles`) and articulation/weight data. The target object record identifies `whiteboard_eraser` (BOP object ID 29), with per-frame world pose and image masks.

The clip does **not** contain the target object’s 3D mesh. HOT3D’s own clip documentation lists the object-model library as a separate dataset folder and requires an `object_models_dir` to visualize object and hand geometry. The local project contains no corresponding object mesh. No external model assets, toolkit, or MANO package was fetched during this bounded review. Consequently, exact hand–object surface separation cannot be computed from the local artifacts alone. The hand shape and pose data are useful geometry inputs, but a hand-only mesh is not a hand–object distance.

The official metadata also says that modeled visibility reflects occlusion by modeled scene elements, while predicted visibility includes unmodeled occluders. Visibility values are not contact labels. The archive has no direct force/touch sensor annotation or explicit contact-onset/release label.

### Four quantities kept separate

1. **Wrist-center proximity:** computed from the aligned wrist and object-center translations. For the left wrist and whiteboard eraser, the minimum is 0.1265 m at frame 34 over frames 0–49; the minimum over proposed E1 frames 90–149 is 0.3722 m at frame 91. These center-to-center distances are not surface gaps.
2. **Estimated mesh separation:** **not available in this review.** A UmeTrack hand mesh template and poses are present, but no eraser mesh or reconstructed/validated hand mesh was used. No numeric surface separation is reported.
3. **Visible contact evidence:** RGB frames 0–45 show the hand holding and lowering the whiteboard eraser; the object is visibly at rest on the desk by the late 40s/early 50s. This is direct visual evidence of grasp-like contact, but remains an observer interpretation under occlusion and fisheye perspective.
4. **Verified contact label:** **not available.** No contact-specific ground-truth annotation or validated geometry-based contact label was found. The pose annotations alone do not establish contact.

## Early event and release interval

The actual frame montage is [`clip-001853_early_release_frames_review.jpg`](clip-001853_early_release_frames_review.jpg); the finer interval is [`clip-001853_release_interval_frames_38-56.jpg`](clip-001853_release_interval_frames_38-56.jpg).

- At frame 0 (0.000 s), the hand is already visibly holding the eraser. The onset therefore predates or coincides with the clip boundary; its onset time inside the recording is not observed.
- Frames 5–45 (0.167–1.500 s) show the hand carrying/lowering the eraser and handling it at the desk. This supports an approximate visible interaction interval, not an exact geometric contact interval.
- The eraser world-center pose moves about 0.759 m from frame 0 to frame 30. It moves only about 0.0091 m from frame 30 to 40, 0.00032 m from frame 40 to 50, and is nearly stationary afterward. These values are pose-derived displacement, not a contact measure.
- The detailed RGB around frames 38–56 shows the hand still at the eraser through roughly frame 45, with the target visibly at rest and the hand withdrawn by frame 53. Treat frames 45–53 (1.50–1.77 s) as an approximate visual release interval, not a precise physical contact label; fingers occlude part of the object and no object surface mesh is available.

The interaction is visually salient enough to motivate a candidate question. It is not a validated geometric contact segment.

## Are E0 and E1 answerable?

Proposed query: “During this five-second clip, did either hand physically touch the whiteboard eraser at any time?”

- **E0 (frame 149 only):** the eraser rests on the desk and hands are interacting with a different object. This supports “not touching at the final instant.” It does not show whether contact occurred earlier in the five-second interval. It does not support a reliable Yes or No to the “at any time” proposition. A careful response would likely be *Insufficient Evidence*, but this is an organizer judgment, not independent answerability validation.
- **E1 (frames 90–149):** the eraser remains on the desk; visible hand contact is with the black holder/cup, not the target eraser. Its stationary configuration does not reveal whether it was previously picked up or placed there, because E1 omits its earlier state. This content does not directly answer the historical query. However, the held holder is a possible object-identity/contact shortcut, and the late scene could carry contextual correlations. Therefore E1 is **plausibly insufficient, not validated as insufficient**.
- **E2 (frames 0–45, 16 sampled images):** clearly includes the target being held/moved, so it is likely sufficient for a positive *visual interaction* judgment. Precise physical contact semantics and timing remain unverified geometrically.
- **E3 (E1+E2, 32 frames):** retains E2’s visible interaction and adds later holder interaction. It is likely sufficient for a positive visual judgment; the second interaction, camera orientation, and multiple objects create potential distraction/identity-confusion risks. It is a sampled reference, not the full video.

E1 and E2 also differ in temporal position (late versus early). The intervention therefore confounds evidence presence with event timing and scene context. The late sequence contains no persistent visible contact with the eraser, but does contain persistent contact with another object. The final eraser placement can indicate its current state, not prove its interaction history.

## Why this pilot stops

The following evidence is insufficient for the current proposed experiment:

- No target object mesh is present locally, preventing a defensible 3D hand–object surface-distance trace.
- Hand/object pose values and visibility are estimates/annotations, not verified contact labels or calibrated uncertainty bounds.
- The apparent interaction begins before or at the clip start, and release can only be visually bracketed coarsely.
- E0/E1 appear insufficient for the “ever in five seconds” query, but that answerability assessment has no independent reviewer validation.
- This is one positive within-video event, not a matched positive/negative pair or an independent scenario sample.
- E1 late frames contain another hand–object interaction and a temporal-context confound.

Do not assign ground-truth labels to E0/E1 based solely on excluded event frames, and do not run model inference on this proposal. The clip may be used as a qualitative motivation image in the course materials with explicit “candidate visual interaction; not verified contact label” language.

## Source and license notes

HOT3D-Clips documentation states that training clips contain 150-frame sequences with annotated hand/object poses, describes the per-frame RGB/pose/mask fields, and notes that `object_models` and `object_models_eval` are separate folders. Its viewer requires the clip folder plus an object-model directory. [Official clip format and viewer instructions](https://github.com/facebookresearch/hot3d/blob/main/hot3d/clips/README.md).

The HOT3D agreement separately governs sequence data, hand annotations, and object models; hand annotations are non-commercial share-alike, and object models have an additional no-sale/product restriction. [Official license agreement](https://huggingface.co/api/resolve-cache/datasets/bop-benchmark/hot3d/30fe9674782f32e1e5edba98476b6ff4300132c5/hot3d_dataset_license_agreement.pdf?download=true&etag=%22013c60a49e3e246e885e3a25f466d813ab73b894%22).

## Preserved artifacts

- [`clip-001853.tar`](clip-001853.tar): acquired original archive, unchanged.
- [`clip-001853_pose_proximity_trace.csv`](clip-001853_pose_proximity_trace.csv): center-to-center descriptor only.
- [`clip-001853_event_screening_montage.jpg`](clip-001853_event_screening_montage.jpg): ten actual frames across the clip.
- [`clip-001853_late_sequence_16frame_review.jpg`](clip-001853_late_sequence_16frame_review.jpg): all proposed late E1 frames.
- [`clip-001853_early_release_frames_review.jpg`](clip-001853_early_release_frames_review.jpg): early interaction and placement interval.
- [`clip-001853_release_interval_frames_38-56.jpg`](clip-001853_release_interval_frames_38-56.jpg): consecutive RGB frames around the visually inferred release.
- [`bounded_single_clip_manifest_proposal.json`](bounded_single_clip_manifest_proposal.json): proposal remains unvalidated and `inference_authorized=false`.
