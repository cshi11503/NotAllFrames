# Public-dataset feasibility: limited MVP pilot

**Historical status: metadata-only feasibility stage.** The exact four MVP-PT clips were later acquired under bounded approval; no inference has run. This earlier report remains as the source-feasibility record. For current pair eligibility see [`SCIENTIFIC_ELIGIBILITY_REVIEW.md`](SCIENTIFIC_ELIGIBILITY_REVIEW.md), and for updated replacement screening see [`CONTINGENCY_DATASET_SCREEN.md`](CONTINGENCY_DATASET_SCREEN.md). It makes no novelty claim.

## Primary candidate: Minimal Video Pairs (MVP)

MVP is a benchmark built from minimally different video pairs, released as annotations because its maintainers say they cannot host source videos for legal reasons. Its annotation table has six string fields: `video_id`, `video_path`, `question`, `answer`, `candidates`, and `source`. The four configurations are human-object interactions, robot-object interactions, intuitive physics, and temporal reasoning. The mini/full row counts and annotation payload sizes published on the dataset card are:

| Config | Mini examples (nominal pair rows) | Full examples (nominal pair rows) | Annotation download size |
|---|---:|---:|---:|
| Human-object | 5,724 (2,862) | 14,046 (7,023) | 594,056 bytes |
| Robot-object | 2,000 (1,000) | 25,796 (12,898) | 1,547,348 bytes |
| Intuitive physics | 8,680 (4,340) | 12,220 (6,110) | 805,372 bytes |
| Temporal reasoning | 2,012 (1,006) | 2,766 (1,383) | 254,438 bytes |

The row counts and six-column schema are published in the [MVP dataset card](https://huggingface.co/datasets/facebook/minimal_video_pairs/blob/main/README.md). The dataset card says human-object rows come from Perception Test and Something-Something V2, robot-object rows from Language Table, intuitive-physics/collision rows from IntPhys, InfLevel, GRASP, and CLEVRER, and temporal rows from STAR and Vinoground.

There is no explicit `pair_id`, event category, critical interval, timestamp, sufficiency judgment, or frame data field. Pair membership appears encoded in `video_id` and the complementary video paths. An adapter must derive a provisional group key from the ID and independently verify identical question/candidate set, reciprocal membership, source, and opposing answer. Never trust an `_1`/`_2` suffix alone. `answer` is free text; some examples are numeric or sentence-form. The model interface expects yes/no/insufficient-evidence, so any conversion must be fixed before review and documented as a task normalization. The original annotation, answer ordering, candidate strings, and IDs must be kept private from model and reviewer packets.

### Public annotation candidates (not visually validated)

The human-object mini viewer exposes Perception Test (`pt`) pairs with paths and labels. These are metadata leads only; no source clip is locally available and no pair has passed the scientific gates.

| Temporary candidate key | Source paths | Original question | Original answers | Preliminary relevance / concern |
|---|---|---|---|---|
| `MVP-PT-A` | `pt/video_7186.mp4`; `pt/video_7958.mp4` | “How many times did the person launch the object on the slanted plane?” | `4` / `3` | A temporally localized repeated event, but evidence may be distributed over several launches. E0/E1 ambiguity, a one-interval E2, and binary normalization are unverified. |
| `MVP-PT-B` | `pt/video_3569.mp4`; `pt/video_10431.mp4` | “Does the object placed on the slanted plane fall off the table at least once?” | verbose yes / `no` | Direct physical-event question and opposing labels; endpoint may reveal the answer. The verbose answer must be mapped to yes under a frozen rule. |

The IDs, paths, questions, and answers above are transcribed from the [MVP human-object mini viewer](https://huggingface.co/datasets/facebook/minimal_video_pairs/viewer/human_object_interactions/mini). These candidates are not yet approved data. A narrow permitted metadata query after plan approval should recheck the rows and their pair structure against the versioned annotation files, before any video access.

The robot-object subset is a priority for later candidate screening, but this review did not retrieve a specific robot pair with exact opposing-answer metadata. The public documentation confirms the Language Table source and row counts, not that any particular row supports our question. No robot pair is therefore listed as a candidate or assumed eligible.

### Source video access and licensing

The MVP card says videos are not hosted on Hugging Face. Its [`download_videos` Makefile target](https://github.com/facebookresearch/minimal_video_pairs/blob/main/Makefile) downloads the full Perception Test validation archive and filters afterward. In the metadata-only audit, verified HTTP byte-range requests exposed the ZIP central directory: the official 214.9 MiB sample has none of the four frozen candidate files; the official 70.2 GiB validation archive lists all four exact files with sizes and offsets. This establishes technical selective-retrieval feasibility from the official source archive, but no local-header or video-member range has been requested. Acquisition remains unauthorized pending the user’s separate approval. See [`CANDIDATE_VALIDATION.md`](CANDIDATE_VALIDATION.md) for response headers and exact member metadata.

MVP’s instructions for [Something-Something V2](https://www.qualcomm.com/developer/software/something-something-v-2-dataset/downloads) ask users to download all package files; Qualcomm describes a 19.4 GB total video archive and research-use data agreement. Do not use it for this pilot absent an allowed clip-level access method and accepted terms.

For Language Table, MVP’s [downloader](https://github.com/facebookresearch/minimal_video_pairs/blob/main/setup/download_lt.py) invokes TFDS `download_and_prepare()` before selecting annotation-referenced examples. This appears to prepare the dataset before filtering; a clip-level low-volume route and total transfer size were not established. The robot subset should remain a later candidate scan, not a reason to download all Language Table.

There is a license-scope discrepancy to resolve before redistribution: the Hugging Face dataset metadata tags the annotation repository Apache-2.0, while the [MVP GitHub repository](https://github.com/facebookresearch/minimal_video_pairs) marks its repository CC BY-NC 4.0. Independently, every source-video dataset has its own terms. The MVP paper’s source-license summary is useful for triage, but not a substitute for checking the terms currently governing the source files. Perception Test is publicly documented with downloads; Something-Something V2 is research-use; Language Table is listed as Apache-2.0 by the MVP paper. Record the exact accepted terms and version before processing, and do not publish source clips or derived frames unless permitted.

## Secondary source comparison

| Dataset | Fit to question | Access/cost constraint | Pilot disposition |
|---|---|---|---|
| **Perception Test** | Real human-object actions and QA; MVP supplies paired question/answer metadata. It does not supply our E0–E3 judgments. | The official validation ZIP supports byte ranges and its directory lists the four exact members; the 214.9 MiB sample does not include them. No member payload was requested. | Current scope remains exactly these two candidates; selective access is technically feasible, but source-video acquisition awaits separate approval. |
| **Something-Something V2** | Human-object events include putting, turning, moving, contact, and placement, but captions/class labels do not themselves give matched opposite-answer histories. | Official total is 19.4 GB; instructions request all files and research-use terms. | Not a compliant initial route without a permitted selective-access mechanism. |
| **Language Table** | Robot-object interactions can represent displacement, containment, contact, and placement; MVP has paired QA annotations. | MVP downloader prepares TFDS data before filtering; per-video access and transfer estimate unverified. | Keep as secondary candidate; prioritize only after route and exact candidate metadata are verified. |
| **HanDyVQA** | Fine-grained hand-object dynamics, short clips, human-verified QA; potentially useful for event-localized evidence. It does not provide the current opposite-history pair structure. | Built from Ego4D. Access is governed by Ego4D registration/license; HanDyVQA’s published download workflow requires source access. Rights on derived clips need checking. | Not a first pilot source; substantial access work and pair construction required. |
| **Physion** | Synthetic physical prediction tasks include collision, support, containment, rolling, sliding, and falling. Potentially useful for controlled physical outcomes. | Public scenario data exists, but exact download sizes and a pair schema matching our question were not verified in the official pages. | Could support a later controlled alternative after pair mining and independent evidence annotation. |
| **IntPhys 2** | Synthetic possible/impossible physical events with controlled scenes and splits; not manipulation histories with same-question paired histories by default. | Public release is 1,416 videos; CC BY-NC 4.0 and repo states use is limited to evaluation/tagging visual content, excluding generative AI applications. This use-scope limitation may conflict with our VLM QA study; get clarification before use. | Do not use unless the license holder confirms this evaluation is permitted. |

References: [Perception Test](https://github.com/google-deepmind/perception_test), [Something-Something V2](https://www.qualcomm.com/developer/software/something-something-v-2-dataset), [Language Table](https://github.com/google-research/language-table), [HanDyVQA paper](https://openaccess.thecvf.com/content/CVPR2026/papers/Tateno_HanDyVQA_A_Video_QA_Benchmark_for_Fine-Grained_Hand-Object_Interaction_Dynamics_CVPR_2026_paper.pdf), [Ego4D access](https://ego4d-data.org/docs/), [Physion](https://physion-benchmark.github.io/), [IntPhys 2](https://github.com/facebookresearch/IntPhys2).

## Scientific eligibility matrix

| Required property | MVP metadata alone? | Pilot validation needed |
|---|---|---|
| Identical question, opposing ground truth | Often yes by intended pair construction; verify actual rows and normalize answer format. | Check pair identity and label against both full source videos. |
| Distinct physical histories | Likely for selected event QA; not guaranteed by labels alone. | Two independent reviewers inspect full histories and annotate event. |
| Ambiguous E0 final frame | No. | Both reviewers independently judge final-frame-only observations without labels. |
| Non-discriminative E1 | No interval annotations or sufficiency labels. | Freeze equal-count E1 frames and require both reviewers to judge pair unresolved. |
| Discriminative E2 | No. | Annotate the evidence window; reviewers must independently identify the correct history from E2. |
| Sufficient E3 | Full source video exists only at the original source. | Two reviewers validate event and answer on E3-source; separate feasible E3-model candidates at 8/16/32/64 frames are reviewed. |
| Equal-budget E1/E2 | Not supplied. | Same number of frames, image transform, ordering convention, and prompt; differing content is the planned independent variable. |
| Minimal visual/temporal shortcuts | MVP is curated as minimally different pairs, but not necessarily matched final states or nuisance variables for this experiment. | Review appearance, camera, duration, scene, endpoint, audio, filenames/metadata, action timing and framing. Reject labels inferable from nuisance cues. |

An MVP pair being “minimal” does not establish final-state matching, E0 ambiguity, an insufficient E1, or an annotated decisive interval. Existing benchmark quality is not a substitute for our evidence-condition validation.

## Cost and blocker summary

- **Metadata inspection:** public web pages and annotation metadata are small (the four MVP mini annotation payloads total about 3.2 MB compressed as reported in the card). No annotation bundle or video content was downloaded in this review.
- **Video acquisition:** estimated transfer is 70.2 GB for the documented Perception Test valid archive or 19.4 GB for all Something-Something V2 videos. These are full-source routes and presently disallowed. Candidate-specific clip sizes are unknown because no clip was acquired.
- **Compute / paid cost:** none incurred; none required for the proposed offline validation beyond local decode/frame extraction. No weights, GPU, hosted APIs, or model inference.
- **Remaining blockers:** compliant per-clip access for the exact two Perception Test IDs; resolve MVP/source license terms for research and any derived images; verify current annotation rows and pair keys; visually validate history, ambiguity, E1/E2, endpoints, shortcuts; obtain two independent external reviewers.

## References on MVP design and scope

- [MVP paper (TMLR/OpenReview)](https://openreview.net/forum?id=f01dd06430bcd7b2aba068243d47011dcc96be6e): benchmark construction and source dataset discussion.
- [MVP GitHub](https://github.com/facebookresearch/minimal_video_pairs) and [download Makefile](https://github.com/facebookresearch/minimal_video_pairs/blob/main/Makefile).
- [MVP Hugging Face dataset card](https://huggingface.co/datasets/facebook/minimal_video_pairs/blob/main/README.md) and [human-object mini viewer](https://huggingface.co/datasets/facebook/minimal_video_pairs/viewer/human_object_interactions/mini).
