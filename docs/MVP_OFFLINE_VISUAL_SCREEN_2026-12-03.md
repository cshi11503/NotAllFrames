# Frozen MVP pairs: offline visual screen

**Purpose:** organizer-level offline screen after the project lead authorized local visual inspection. This is not independent or blinded validation. It does not alter the frozen acceptance criteria and does not authorize model inference.

## Method and integrity

Inspected CPU-decoded contact sheets sampled at approximately 5 frames/second (0.2-second spacing) across each clip, plus exact first and last frames. The 64-frame E3-model candidates were also previously reviewed through the researcher response sheet. SHA-256 hashes of all four files used for this screen matched the frozen preprocessing manifest. No network, hosted model, model weights, or GPU were used.

Three source files were present under `data/raw_videos/`. The exact `v_6c204b.mp4` source was absent from that folder but present at `/Users/nancywu/Desktop/v_6c204b.mp4`; its SHA-256 matched the frozen manifest. No bytes were acquired or altered.

The 5-fps sheets are a coarse visual screen. They do not establish frame-exact event boundaries or prove that every brief event is captured. No event intervals are frozen by this screen.

## Pair A — launch count (4 vs. 3)

The two clips share a general room and camera view, but their object/book arrangements differ at the start and end. The book orientations and ball placements are visibly distinguishable. The action involves repeated repositioning and object handling across much of the middle of the clips, so the exact count depends on temporally distributed evidence rather than one isolated moment. This screen does not establish a defensible E2 interval or prove the lower count from a sparse sample.

The researcher sheet marks E0 and the 8-frame set insufficient, with leakage uncertain; it marks leakage yes at 16, 32, and 64 frames. It marks 64 frames sufficient, but that condition still fails the no-unresolved-shortcut gate. **Disposition: blocked; do not construct or represent E1/E2 as eligible for this pair.**

## Pair B — whether the ball leaves the table

The clips have substantially different table surfaces, backgrounds, camera orientations, object layouts, and visible participant framing. Those cues distinguish the histories without observing the queried event. The researcher sheet marks leakage yes for the 8-, 16-, 32-, and 64-frame sets, and uncertain for E0. The negative side is marked insufficient or uncertain from sparse observations; the full opportunity period cannot be established from these samples.

**Disposition: blocked; do not construct or represent E1/E2 as eligible for this pair.** Selecting equal frame counts cannot remove the existing scene/camera confound. A transformation that masks it would be a protocol change and is not authorized here.

## Current outcome

Under the active single-researcher amendment, the response sheet and this screen are recorded as non-independent researcher/operator assessments. No pair/condition is cleared: Pair A has unresolved endpoint/object-layout leakage and count coverage; Pair B has strong scene/camera leakage and unsupported negative evidence. E1/E2 were not generated because both pairs already fail the unchanged shortcut/sufficiency gates. No inference, GPU allocation, weights, hosted calls, or candidate expansion occurred.
