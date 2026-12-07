# MVP candidate validation and acquisition gate

**Status: bounded four-clip acquisition and CPU technical decode complete; scientific review pending.** See [ACQUISITION_AND_TECHNICAL_AUDIT.md](ACQUISITION_AND_TECHNICAL_AUDIT.md) for exact ranges, integrity results, and preliminary visual risks. Scope remains exactly two candidates / four source clips. The [Hugging Face metadata API](https://huggingface.co/api/datasets/facebook/minimal_video_pairs) returned revision `335f313b2b1c42c955d5c53f4ca7e66ce70b96eb`, last modified `2025-06-11T12:04:26Z`, with Apache-2.0 in `cardData`. Frozen rows remain unchanged. No other source clips were acquired and no inference was run.

The sections below preserve the earlier metadata-only audit as a record of how the candidates and retrieval route were established. Any statements there that the payload remained unrequested describe that earlier stage; the later bounded acquisition is recorded in the linked audit above.

## Exact annotation rows

All four rows below appear in the official `human_object_interactions / mini` viewer. `source=pt`; `video_path` is an MVP-relative path. The original row IDs, question strings, answer strings, and ordered candidate arrays are transcribed verbatim, including the source typo “lauched.” The row list in the private CSV is the acquisition key and must never go to reviewers or model prompts.

| Candidate | Row | video_id | video_path | Exact question | Exact answer | Exact ordered candidates | Source / split / revision |
|---|---:|---|---|---|---|---|---|
| MVP-PT-A | 1 | `pt_video_7186_video_7958_How_many_times_did_the_person_launch_the_object_on_the_slanted_plane?_1` | `pt/video_7186.mp4` | How many times did the person launch the object on the slanted plane? | `4` | `['4', '3']` | `pt`; human_object_interactions / mini; `335f313` |
| MVP-PT-A | 2 | `pt_video_7186_video_7958_How_many_times_did_the_person_launch_the_object_on_the_slanted_plane?_2` | `pt/video_7958.mp4` | How many times did the person launch the object on the slanted plane? | `3` | `['4', '3']` | `pt`; human_object_interactions / mini; `335f313` |
| MVP-PT-B | 1 | `pt_video_3569_video_10431_Does_the_object_placed_on_the_slanted_plane_fall_off_the_table_at_least_once?_1` | `pt/video_3569.mp4` | Does the object placed on the slanted plane fall off the table at least once? | `Yes, at least once the object leaves the surface of the table after being lauched and the person catches it.` | `['Yes, at least once the object leaves the surface of the table after being lauched and the person catches it.', 'no']` | `pt`; human_object_interactions / mini; `335f313` |
| MVP-PT-B | 2 | `pt_video_3569_video_10431_Does_the_object_placed_on_the_slanted_plane_fall_off_the_table_at_least_once?_2` | `pt/video_10431.mp4` | Does the object placed on the slanted plane fall off the table at least once? | `no` | `['Yes, at least once the object leaves the surface of the table after being lauched and the person catches it.', 'no']` | `pt`; human_object_interactions / mini; `335f313` |

Sources: [official MVP viewer and rows](https://huggingface.co/datasets/facebook/minimal_video_pairs), [Hub commit display](https://huggingface.co/datasets/facebook/minimal_video_pairs/tree/main), [MVP mini human-object evaluator](https://github.com/facebookresearch/minimal_video_pairs/blob/main/tasks/mvp/mvp_mini_human_object_interactions.yaml).

## Pair identity verification

The pair link is not being inferred from question similarity. The two rows in each candidate share the exact composite `video_id` prefix containing both source video numbers and differ in `_1` / `_2`; both rows have the same ordered choices and different correct answers. The MVP README defines one evaluation example as two QA rows with the same question and answer options, different videos, and opposite correct choices. The official evaluation utility independently groups results by removing the final underscore-delimited suffix from `video_id`, then counts a pair correct only if both rows are correct. This confirms the curation/evaluation pair key for both candidates. ([MVP README](https://github.com/facebookresearch/minimal_video_pairs/blob/main/README.md), [pair utility](https://github.com/facebookresearch/minimal_video_pairs/blob/main/tasks/mvp/utils.py))

## Source rights and acquisition route

| Layer | Evidence | What it supports | Unresolved point |
|---|---|---|---|
| MVP code/benchmark repository | Root [GitHub LICENSE](https://github.com/facebookresearch/minimal_video_pairs/blob/main/LICENSE) is CC BY-NC 4.0; repository README says to accept each source dataset’s terms. | Treat MVP repository material under its stated noncommercial attribution terms. | Does not override original video terms or establish that the HF annotation rows carry this license. |
| MVP Hugging Face annotation repo | Hub metadata/card declares `apache-2.0`; dataset card says videos are omitted for legal reasons. ([HF card](https://huggingface.co/datasets/facebook/minimal_video_pairs/blob/main/README.md)) | A license indicator for the hosted annotation repository. | Conflicts with GitHub root license; scope/authoritative annotation license is not clarified. Do not assume it licenses source videos. |
| Perception Test source media | Official [Perception Test README](https://github.com/google-deepmind/perception_test/blob/main/README.md) licenses software as Apache 2.0 and “all other materials” CC BY 4.0; the paper says public fine-tuning and validation splits are CC-BY. | Source-level basis for attributed use of PT validation videos under CC BY 4.0. | Attribute Perception Test and retain license notices. This does not settle the MVP annotation license discrepancy or permit redistribution beyond the CC terms. |
| Official selective route | Official PT page links directly to `sample_videos.zip` and `valid_videos.zip`. Both URLs advertise byte ranges and returned verified 206 responses for metadata-only ranges. ([PT download table](https://github.com/google-deepmind/perception_test/blob/main/README.md), [MVP Makefile](https://github.com/facebookresearch/minimal_video_pairs/blob/main/Makefile)) | The official validation ZIP’s central directory contains all four exact members. Their exact selective retrieval is documented in the current acquisition audit. | The sample ZIP contains none of the four target filenames. |

**Historical acquisition feasibility:** selective retrieval was found technically feasible from the official validation ZIP. The official sample archive does not include any of the four candidates. The later acquisition was separately approved and is recorded in the current audit.

## HTTP range and ZIP central-directory evidence

The official Google Storage URLs returned `HEAD 200` with `Accept-Ranges: bytes`; content lengths were 225,370,639 bytes (sample) and 75,375,143,328 bytes (validation). Each ranged `GET` response was checked before reading any body: status had to be 206; `Content-Range` had to match the exact requested interval and total object size; and `Content-Length` had to match the interval. The inspector closes without reading the body if those checks fail. No request returned 200 to a Range request. All archive bytes read below are ZIP end-record or central-directory bytes, not video payload.

| Archive / request | Status | Content-Range | Bytes read |
|---|---:|---|---:|
| Sample, tail EOCD `bytes=-22` | 206 | `bytes 225370617-225370638/225370639` | 22 |
| Sample, central directory `bytes=225370081-225370616` | 206 | `bytes 225370081-225370616/225370639` | 536 |
| Validation, tail EOCD `bytes=-22` | 206 | `bytes 75375143306-75375143327/75375143328` | 22 |
| Validation, ZIP64 locator `bytes=75375143286-75375143305` | 206 | `bytes 75375143286-75375143305/75375143328` | 20 |
| Validation, ZIP64 end record `bytes=75375143230-75375143285` | 206 | `bytes 75375143230-75375143285/75375143328` | 56 |
| Validation, central directory `bytes=75374678234-75375143229` | 206 | `bytes 75374678234-75375143229/75375143328` | 464,996 |

`Accept-Ranges: bytes` was present on both objects. Sample object size was 225,370,639 bytes (214.9 MiB per source page); validation object size was 75,375,143,328 bytes (70.2 GiB). Sample central directory has 8 entries and none of the four frozen basenames. The validation central directory has 5,900 entries and contains:

| Central-directory entry path | Compressed size (bytes) | Uncompressed size (bytes) | Local-header offset (bytes) |
|---|---:|---:|---:|
| `videos/video_7186.mp4` | 22,720,865 | 22,645,772 | 45,654,352,249 |
| `videos/video_7958.mp4` | 35,407,845 | 35,273,201 | 46,090,663,378 |
| `videos/video_3569.mp4` | 5,763,813 | 5,764,841 | 45,909,083,820 |
| `videos/video_10431.mp4` | 5,453,280 | 5,456,495 | 45,990,574,414 |

The full validation central-directory index was 464,996 bytes. Including its EOCD, ZIP64 locator, and ZIP64 end record, the inspector read 465,094 metadata bytes. Sample archive inspection read 558 metadata bytes. The inspector reports 0 video payload bytes read. Reusable guarded script: [`src/inspect_zip_metadata_ranges.py`](../src/inspect_zip_metadata_ranges.py).

## Scientific status before video inspection

Neither candidate can yet be called matched-final-state, ambiguous at E0, insufficient at the withheld condition, or sufficient with relevant evidence. MVP pair construction enforces matched questions/options and opposite answers, not matched endpoints. The exact clip content, duration, camera, start/end poses, event timing, object arrangement, and audio/visual side cues remain unknown. Both pairs therefore remain **unreviewed; no scientific pass**.

Specific design risks:

- **MVP-PT-A:** the numeric count question may require evidence across several launches. A small relevant frame budget might miss part of the count. The source prompt/options must be preserved in any review. The current internal response contract is yes/no/insufficient-evidence; adapting `4` vs `3` into a binary proposition would alter question form and needs a preregistered decision before inference. Do not invent a paraphrase after seeing the clip.
- **MVP-PT-B:** the long affirmative candidate text can reveal label polarity if exposed in filenames, metadata, or reviewer sheets. The short source question is binary and the options are common across both rows, but endpoint/final-object state could disclose fall-off. Strip original row IDs, answer strings, candidates, source paths, source labels, and ordering from blind packets; retain the original annotations privately.

## Matched-count evidence design for later review/inference

Let `n` be a fixed shared context count and `q` the number of added observations, selected only after reviewers define evidence intervals from E3-source. Use the same `n` and `q` for all four clips within a pair where technically possible. Match transforms/resolution, ordering convention, and total final frame count. Preserve original source-frame indices/timestamps privately.

| Stage / packet | Model-observable input | Evidence relation | Count |
|---|---|---|---:|
| **W — withheld baseline** | Question and answer options (if required), plus `n` shared context frames that omit the event intervals capable of distinguishing the histories. | Discriminative evidence withheld. | `n` |
| **I — non-discriminative addition** | Same question/options and same `n` shared frames, plus `q` additional frames from non-discriminative portions (must not reveal the answer by endpoint, consequences, or nuisance cues). | More observations, but added frames do not discriminate the histories. | `n+q` |
| **R — relevant addition** | Same question/options and same `n` shared frames, plus `q` frames sampling the event interval(s) that carry the answer-discriminating physical evidence. | Same added observation quantity as I; added content is discriminative. | `n+q` |

Primary comparison is **independent requests** for W, I, and R, no prior model response or cross-request state. I and R must have equal total frame count, same shared context and matched visual preprocessing. W establishes behavior with evidence withheld. Reviewer validation must confirm W is unresolved, I remains unresolved despite the extra `q` frames, and R supports the correct answer. If no equal-budget I/R selections can satisfy those judgments, that pair is ineligible. The event intervals are private annotation only; never enter the prompt or packet labels. E3-source remains reviewer-only. The optional sequential design is separate: obtain a W response, then provide I or R plus the prior response in independent branches; this is not part of the core validation or current approval.

## Blinded two-reviewer packet

Neutral instructions and two randomized reviewer packet sets are prepared under `data/reviewer_packets/`. They omit source IDs, correct-answer mappings, predictions, and condition names. Reviewers first judge the observation-only candidates and lock those responses; the separately staged full-source clips are provided only afterward for history, audio, and event verification. The researcher is not an independent reviewer. Event intervals and condition sufficiency remain unvalidated.

## Gate outcome

- Metadata rows and pair links: verified at full Hub revision `335f313b2b1c42c955d5c53f4ca7e66ce70b96eb`.
- Source-license evidence: Perception Test CC BY 4.0 supports attributed use, but the MVP annotation license mismatch remains unresolved.
- Selective retrieval feasibility: **completed** under the later bounded approval; see the current acquisition audit.
- Matched endpoints, E0 ambiguity, withheld/non-discriminative insufficiency, relevant-evidence sufficiency, and shortcut leakage: **unknown until video inspection and two independent reviews**.
- Dataset scope: exactly these two candidates only. A failed pair is excluded; no automatic replacement.

The historical metadata-only gate was superseded by conditional approval for these exact four members. Those four have now been acquired within the byte cap and verified. No replacements or additional pairs were proposed. The scientific and independent-review gates remain open as detailed in the current acquisition audit.
