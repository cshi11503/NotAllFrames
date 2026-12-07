# Seeing Enough — Diagnostic and Real HOI Feasibility Update

**Date:** 2026-12-06  
**Scope:** offline analysis of the frozen 48-request diagnostic; official-source feasibility audit of HOT3D, ARCTIC, HOI4D, and EPIC-Contact; feasibility review of observable-contact verification.  
**Restrictions observed:** no new inference, no paid requests, no dataset/video payload downloads, no change to the pending 114-request sampling study, and no edits to frozen raw responses or the legacy human-review decision.

## 1. Diagnostic audit

The request-level audit was rebuilt from the frozen 48 diagnostic rows and the 16 reused E2/E3 reference responses. The original parser result is primary. Invalid outputs remain invalid; the separate raw-text extraction is a sensitivity-only view.

| Condition | Expected | Valid / invalid | Parsed answers | Invalid raw answer evidence | Full-denominator success | Valid-only accuracy | Contact | Near miss |
|---|---:|---:|---|---|---:|---:|---:|---:|
| Repeat32 | 8 | 4 / 4 | 4 No | 4 invalid outputs contain raw No | 2/8 | 2/4 | 0/4 | 2/4 |
| Endpoint32 | 8 | 8 / 0 | 8 No | — | 4/8 | 4/8 | 0/4 | 4/4 |
| Event First | 8 | 6 / 2 | 6 No | 1 raw No; 1 no extractable answer | 4/8 | 4/6 | 0/4 | 4/4 |
| Event Last | 8 | 8 / 0 | 8 No | — | 4/8 | 4/8 | 0/4 | 4/4 |
| Reverse Question E2 | 8 | 8 / 0 | 8 No | — | 4/8 | 4/8 | 4/4 | 0/4 |
| Reverse Question E3 | 8 | 1 / 7 | 1 No | 7 with no extractable answer | 0/8 | 0/1 | 0/4 | 0/4 |

Across the 48 requests, all 35 parser-valid outputs were No; five of the 13 invalid outputs had a raw No token under the separate sensitivity extractor, while eight had no extractable answer. No output was recoded. The full-denominator metric treats every parser-invalid response as task failure; it does not treat it as a semantic No.

### Recorded input and runtime metadata

- Every row records an ordered frame-hash match to its frozen manifest, 1280×720 source resolution, aggregate processed-pixel tensor SHA-256, generation termination, runtime, peak allocated/reserved memory, model revision, and H200 identity.
- The 16-frame reversed-E2 condition had 19,314 input tokens, attention mask [1, 19314], pixel_values [76544,1176], and 19,136 architecture-derived visual tokens. Mean generated tokens/runtime were 108.125 / 17.609 s. Max request peak allocated was 34.020 GiB.
- All 32-frame conditions had pixel_values [153088,1176] and 38,272 architecture-derived visual tokens. Input/mask shape was [1,38477], except reverse-question E3 [1,38482]. Mean generated-token/runtime pairs were: Repeat32 70.625 / 64.093 s; Endpoint32 101.500 / 66.286 s; Event First 59.125 / 63.252 s; Event Last 71.750 / 64.079 s; reverse E3 78.750 / 64.656 s. Four conditions terminated all 8 calls at EOS; Repeat32 had 7 EOS and 1 max-new-tokens termination.
- For the 32-frame calls, max request peak allocation was 85.303 GiB and reserved-memory telemetry was 89.682 GiB. The worker reset CUDA peak statistics per call, but recorded reserved peak was exactly 89.682 GiB for every request. Treat it as an allocator/run high-water value, not a condition-specific reserved-memory contrast.

Exact rows and transition tables are in the [condition-level audit](../outputs/expanded_primary_h200_20261205/diagnostic_condition_audit_2026-12-06/CONDITION_LEVEL_DIAGNOSTIC_AUDIT.md), [condition CSV](../outputs/expanded_primary_h200_20261205/diagnostic_condition_audit_2026-12-06/condition_level_results.csv), and [same-history transition CSV](../outputs/expanded_primary_h200_20261205/diagnostic_condition_audit_2026-12-06/matched_transition_counts.csv). The raw records remain under outputs/expanded_primary_h200_20261205/analysis_e3_failure_mechanism/diagnostic_run/.

### Matched transitions and interpretation

The transition file joins each diagnostic response to the same history's original E2 and E3 responses and splits contact from near miss. For the same-question conditions, Endpoint32 and Event Last changed all four contact histories from E2 Yes to No, while the four near-miss No answers stayed No. Event First changed two contact Yes outputs to No, two to invalid, and retained No on the four near misses. Repeat32 changed two contact answers Yes→No, two Yes→invalid, and near-miss answers No→No twice and No→invalid twice. Against original E3, Endpoint32 and Event Last yield five No→No and three invalid→No; Event First yields three No→No, three invalid→No, two No→invalid; Repeat32 yields three No→No, one invalid→No, two No→invalid, and two invalid→invalid.

Reverse Question E2 and Reverse Question E3 alter the proposition, so their raw-answer transitions are not directly comparable treatment effects. Under the reversed proposition, E2 remained all-No (4/4 correct for contact histories, 0/4 for near misses); reversed E3 produced 1 valid No and 7 invalids, with 0/8 task success.

| Hypothesis | Status | Evidence and limit |
|---|---|---|
| Input length alone explains response invalidity | Weakened | Repeat32 and Endpoint32 match on frame count, prompt, token length (38,477), tensor shape and visual tokens; parser validity is 4/8 vs 8/8. |
| Adding non-event/endpoint content improves answer accuracy | Not supported | Endpoint32 is 4/8 full-denominator success, same as Event First/Last; every parsed output remains No. Endpoint addition is also not an isolated irrelevant-content treatment. |
| Evidence order explains accuracy | Weakened | Event First and Event Last both score 4/8, but parser validity is 6/8 vs 8/8. n=8 per condition and ordering changes sequence context. |
| Logical polarity explains No-only behavior | Unresolved | Negated E2 stays No-only; negated E3 is mostly invalid. Negation wording and validity differ. |
| Failure is only a formatting problem | Weakened | 5 invalid raw texts contain an extractable No; 8 contain no extractable answer. Frozen invalid status remains. |
| Attention dilution, recency, or physical-reasoning-specific failure | Unresolved | The interventions do not isolate these causal mechanisms. No mechanism claim is warranted. |
| Longer inputs increase cost | Supported for this run only | 32-frame runtime is about 63–66 s versus 17.6 s for reverse E2, and peak allocated memory is higher. This is resource evidence, not an explanation of answer regression. |

The results support input-dependent parser validity and a stable No-only response pattern within these small conditions. They do not establish a physical-reasoning mechanism. The frozen 114-request sampling comparison remains pending, and its manifests are preserved.

## 2. Real hand-object contact feasibility

### Findings

The four datasets provide different useful supervision, but none currently establishes five visually verified matched contact/near-miss pairs. A within-video intervention is more defensible than comparing unrelated contact-positive clips with clips lacking observed contact. No contact frame in this sample cannot be used as a physical negative or a proof of insufficient evidence.

| Dataset | Exact sequence/sample leads supported by official metadata | Relevant labels and access | Eligibility for this question |
|---|---|---|---|
| **HOT3D / HOT3D-Clips** | Public HF file catalog lists individual train_aria/clip-001849.tar (104 MB), 001850.tar (104 MB), 001851.tar (103 MB), 001852.tar (69.7 MB), and 001853.tar (102 MB). Full-source tutorial sequence P0003_c701bd11 is named in the official toolkit. These are screening leads only; their actual interaction events were not inspected. | Aria clips are 150 frames / 5 s and contain RGB plus per-frame hand/object poses, object masks and visibility fields. Training clips retain GT annotations; test annotations are partly removed. No official binary contact-onset/release labels were found. Derive contact timing from hand/object surface geometry and independently validate against RGB; this is not force/tactile ground truth. Individual tar clips are listed, enabling selective retrieval, but each is roughly 70–105 MB. Five listed clips total about 483 MB. Sequence, hand-annotation, and object-model data have distinct licenses: sequence/object models CC BY-SA with a no-sale/model-product condition; hand tracks CC BY-NC-SA. Full-source access requires email registration and acceptance; toolkit itself is Apache-2.0. | **Best selective clip route** for a few RGB videos plus aligned 3D annotation, but no candidate has yet been visually checked for approach/contact/withdrawal or a true near miss. The listed examples are not positive/negative labels. |
| **ARCTIC** | Official docs name s01/capsulemachine_use_01, s01/espressomachine_use_01, s01/box_grab_01, and s05/box_use_01 in visualization/file-format examples. These are sequence IDs, not event-eligibility decisions. | 2.1M RGB frames, 339 sequences; calibrated multi-view video and MoCap-derived MANO/SMPL-X/object pose. Dataset describes detailed dynamic contact/interaction fields and dense relative hand-object distances. These are geometry-derived contact annotations, not force sensing. Access requires registration for ARCTIC and body models. Official docs list 649 GB full-resolution images and 116 GB crops; current scripts do not establish a per-sequence RGB route. Dataset/software are noncommercial. | **Best contact-state geometry** for a within-video study after access and visual screening, but acquisition is much less selective than HOT3D. Four sequence IDs are suitable screening leads; none is confirmed here to meet the required sequence pattern. |
| **HOI4D** | The official material provides RGB, depth, camera, hand pose, object pose, action and segmentation archives but no verified specific clip IDs with contact onset/release from the reviewed public pages. | 2.4M RGB-D frames over 4,000 sequences; annotated 3D hand pose, object pose, segmentation and actions. CC BY-NC 4.0. The site lists modality-specific archive links, but per-sequence selective download was not confirmed. The task documentation does not define a validated binary contact event label. | Promising if RGB-D and synchronized pose help reconstruct a within-video contact interval, but hand-object contact thresholds and genuine negatives remain to validate. |
| **EPIC-Contact** | Official dataset materials include the stable-grasp sample identifier pattern; the project explorer showed no entries when queried through this audit, so no sample ID is asserted as an inspected candidate. | Dataset card documents 2,272 stable-grasp clips and two annotation tiers: manually verified true-GT center frame per clip, plus propagated per-frame pseudo-GT with confidence scores. The RGB images are an external 7.9 GB source bundle; the OneDrive bundle is ~22 GB. Gated CC BY-NC 4.0 and MANO terms apply. It is built from stable-grasp clips, so it does not directly provide event onset/release sequences; propagated labels are not independent per-frame event annotations. | High-quality contact geometry in a stable grasp, but **poor temporal-transition and negative-example fit** for E2/E3 recovery. Selective RGB retrieval is not documented. |

Official sources: [HOT3D project](https://facebookresearch.github.io/hot3d/), [HOT3D per-clip format and metadata](https://github.com/facebookresearch/hot3d/blob/main/hot3d/clips/README.md), [HOT3D license](https://huggingface.co/datasets/bop-benchmark/hot3d/blob/main/hot3d_dataset_license_agreement.pdf), [ARCTIC data download guide](https://github.com/zc-alexfan/arctic/blob/master/docs/data/README.md), [ARCTIC data schema](https://github.com/zc-alexfan/arctic/blob/master/docs/data/data_doc.md), [HOI4D official project](https://hoi4d.github.io/), [EPIC-Contact dataset card](https://huggingface.co/datasets/Sid2697/epic-contact), [EPIC-Contact official project visualizer](https://sid2697.github.io/epic-contact/index.html).

### Candidate visuals and what was actually inspected

Official visual references are available without redistributing images: the HOT3D project page includes Aria/Quest clip demonstrations with GT hand/object contours; the ARCTIC paper/project page shows synchronized RGB and contact/pose visualizations and the repository gives an exact command to render named sequences; the EPIC-Contact project page provides a mesh/contact explorer. These are useful preview links, not our local inspection of the candidate clips.

No locally generated sample montage is included: candidate source clips require accepting/accessing dataset terms, and none of the five actual files was retrieved or visually inspected in this audit. Therefore I cannot claim any exact candidate has the approach → contact → withdrawal pattern, a visible near miss, or valid E1 insufficiency. This preserves the distinction between metadata leads and actual eligibility.

### Proposed real-video framing

Use one continuous hand-object clip with an observed approach, a contact interval, and withdrawal if a manual visual screen finds it. The question should state the complete clip interval (e.g. “Does the hand physically contact the identified object at any time in this clip?”). Create E0 final frame, E1 a fixed-budget partial set outside the independently annotated contact interval, E2 the same number of frames around contact, and E3 extra context while retaining all E2 frames. E1 is partial/limited observation, not a ground-truth insufficient label unless independent reviewers establish that the visible subset permits opposing contact histories. E3 likewise is a bigger reference subset, not “the complete original video” unless every original frame is included.

At this stage the scientifically supportable target is a small within-video evidence sensitivity case study, not matched-history identifiability. Avoid claims of real-world evidence regression until actual videos are screened, contact timing is defensibly annotated, and the VLM experiment is separately authorized. Existing human-review NO-PASS on the synthetic legacy pair and unresolved synthetic shortcut flags remain unchanged; it is neither repaired nor overridden by these dataset reviews.

**Bounded inference proposal (not authorized):** five screened clips × four independent conditions would be 20 requests: E0 one frame; E1/E2 sixteen frames each; E3 thirty-two frames retaining the E2 frames. The prior synthetic H200 latency/rate extrapolation is roughly 8–10 minutes of generation time and about $0.94–$1.15 including one scale-down interval. This estimate is only a planning placeholder: HOT3D Aria frames are square 1408×1408 rather than the 1280×720 synthetic inputs, so processed visual tokens, runtime, and cost may rise. Re-estimate from a lawful sample and actual preprocessor before asking for or launching paid inference.

## 3. Physical evidence verification feasibility

The frozen verifier consumes bounded structured positions and radii; it does not estimate them from pixels. The most relevant reusable inputs are:

| Source/method | What it provides | Suitable role | Bound limitation |
|---|---|---|---|
| HOT3D hand/object poses + object meshes | Synchronized GT pose tracks and camera calibration; Aria RGB frames | Oracle geometry-derived support audit; separate RGB-only estimator comparison | Hand/object tracks are not VLM inputs. Pose/mesh geometry is not tactile force; annotation/license quality and occlusion matter. |
| ARCTIC MANO/object meshes + dynamic contact/interaction annotations | MoCap-derived 3D hand/object motion and relative distances; camera calibration | Best oracle study of frame-level geometric proximity/contact changes | Motion-capture fitting and geometry thresholds induce label error; not sensor-measured contact force. Full RGB is large and selective retrieval unclear. |
| HOI4D RGB-D + per-frame hand/object poses | 3D sensor observations, depth, camera and pose metadata | Potential RGB-D estimator or oracle comparison | Depth edge holes, hand-object occlusion, synchronization, and geometry threshold need per-sample QA. |
| MediaPipe Hands, SAM 2, FoundationPose | RGB hand landmarks; video object masks; object 6-DoF pose if CAD/reference available | Candidate perception components, not certificates | Published model confidence is not a guaranteed metric bound. 2D RGB alone leaves depth ambiguity; segmentation masks do not establish contact. |

Official implementations/documentation: [MediaPipe hand tracking model card](https://storage.googleapis.com/mediapipe-assets/Model%20Card%20Hand%20Tracking%20%28Lite_Full%29%20with%20Fairness%20Oct%202021.pdf), [SAM 2 code and video segmentation](https://github.com/facebookresearch/sam2), and [FoundationPose 6D pose/tracking](https://github.com/NVlabs/FoundationPose). These were inspected as feasibility references only; no model was installed, run, or treated as producing bounded error.

For states estimated from video, a candidate pipeline is: RGB hand landmark/mesh estimation (e.g. MediaPipe or a hand-pose model), object segmentation (SAM 2), RGB-D or known-CAD object pose (FoundationPose where assumptions fit), camera calibration, then mesh-surface distance. Calibration and synchronization error must be included in a joint conservative uncertainty interval. A valid measurement error bound would need independent, representative calibration against reference tracks, including occlusion and motion. A percentile or model confidence score alone is not a worst-case bound.

**RGB only:** projected overlap may be consistent with contact or with separation along depth. RGB pixel boxes/keypoints alone cannot support a sound 3D contact or non-contact certificate without added depth/pose constraints.  
**RGB-D:** visible depth provides 3D surface estimates, but occluded surfaces, depth holes, segmentation errors, rolling shutter, and unknown object shape still block a certificate unless bounded.  
**Dataset ground truth:** use GT hand/object tracks solely as an explicitly labeled oracle support experiment. Do not pass those tracks, event intervals, or labels into the VLM. The deployable/ordinary perception path must use RGB or RGB-D estimates only, and if the error bounds cannot be established, return unresolved rather than certified.

The smallest useful study is one authorized, visually screened HOT3D Aria or ARCTIC clip: compare (i) a GT-track oracle distance timeline and (ii) the same calculation using independently estimated RGB/RGB-D tracks with calibrated uncertainty; evaluate event support only, not automatic acquisition. Do not run it until clip access terms and the candidate event structure are verified. This is a feasibility proposal, not a new method claim.

## 4. Course narrative update

For any update to the course report, use the following hierarchy:

1. **Primary finding:** in the frozen synthetic contact/near-miss pilot, model responses were not reliably evidence-aware under E0/E1; E2 correct answers and E3 regressions are reported with exact denominators.
2. **Diagnostic finding:** responses in the 48-request diagnostic remained No-only among parser-valid outputs; equal-length conditions had different validity, and event order did not change measured accuracy. Mechanism remains unidentified.
3. **Evidence relevance:** E1/E2 is a controlled sanity check under equal frame budgets, not itself the central contribution.
4. **Real-world relevance:** HOT3D/ARCTIC/HOI4D/EPIC-Contact have useful annotation resources but no verified matched contact/near-miss pair list from metadata. Real clips could support within-video contact-evidence interventions after lawful access and visual/event validation.
5. **Verification opportunity:** physical support checking is feasible only when 3D states and defensible error bounds exist; RGB-only overlap is insufficient. GT annotation use must be labeled oracle.

Do not change the legacy human-review NO-PASS, describe the synthetic expansion as independently human-validated, or call these dataset candidates eligible. Keep the course report as the current viable deliverable and this file as a dated supplemental update.

## 5. Pending items

1. Keep the 114-request sampling baseline experiment pending; do not modify or execute its frozen manifests.
2. For a real clip screen, accept dataset terms under the researcher account and authorize only a small set of named clips. HOT3D has the clearest individual-clip route; five preliminary training-Aria file leads are listed above (about 483 MB combined), but an official frame/track visualizer and required geometry assets add storage.
3. Map those clip IDs to source sequences/timestamps using official clip metadata and inspect the actual frames and GT tracks. The mapping file is large (the official HF listing reports 77.1 MB), so fetch only if needed after authorization.
4. For ARCTIC, confirm whether data owners can provide selected RGB sequences rather than downloading 649 GB full-resolution images / 116 GB cropped images.
5. Freeze visible-contact semantics, geometry threshold, timestamp coverage, occlusion policy, and uncertainty calibration before any VLM run.
6. Any real-video VLM evaluation or new paid inference needs separate approval. No request is authorized by this report.

