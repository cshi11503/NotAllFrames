# Revised pilot plan: two public-dataset pairs

**Historical plan:** the two MVP-PT clips have since been acquired under separate bounded approval. This plan is preserved as the pre-acquisition proposal; current scientific eligibility is in [`SCIENTIFIC_ELIGIBILITY_REVIEW.md`](SCIENTIFIC_ELIGIBILITY_REVIEW.md), and future-source screening is in [`ELIGIBILITY_FIRST_SELECTION_PROTOCOL.md`](ELIGIBILITY_FIRST_SELECTION_PROTOCOL.md). The two frozen MVP pairs remain unapproved for inference. No inference, model downloads, GPU allocation, or hosted calls have occurred.

## Research question and scope

Test whether a vision-language model responds to the *discriminative value* of newly available physical evidence rather than merely to the number of observations. The initial pilot asks whether the model can abstain when observations do not distinguish two candidate physical histories and answer when equal-budget observations include the distinguishing event. The original planned 10-pair/five-category manual protocol remains available as an archived alternative; the active proposal is two pairs from an existing dataset.

## Proposed pair candidates

| Pair key (private) | Source annotation identities | Frozen question for initial screening | Labels to normalize | Event focus | Status |
|---|---|---|---|---|---|
| `MVP-PT-A` | `pt/video_7186.mp4`, `pt/video_7958.mp4` | “How many times did the person launch the object on the slanted plane?” | `4` / `3`; binary normalization, if used: “Was the object launched exactly four times?” yes/no | Repeated launches; whether evidence is distributed across repetitions makes a single localized E2 uncertain. | Candidate; not reviewed |
| `MVP-PT-B` | `pt/video_3569.mp4`, `pt/video_10431.mp4` | “Does the object placed on the slanted plane fall off the table at least once?” | verbose affirmative / `no` → yes/no using a written deterministic rule | Fall-off event, likely temporally localized; endpoint leakage is a concern. | Candidate; not reviewed |

The source rows are metadata leads from the MVP human-object mini viewer. Before acquisition, confirm the annotation release/version, pair relationship, exact answer text, source path, and source license. Do not replace the original question/answer fields. If binary normalization would change the task or answer, reject the pair rather than paraphrase after seeing the video.

## E0–E3 definitions

Conditions are built separately for each video; pair comparisons use identical prompts and frame budgets. All frame records retain source video identity in a private manifest, source frame index, timestamp, transformation hash, and annotation provenance.

- **E0 — final frame only:** one decoded frame at the end of the original source clip (last valid presentation timestamp). No title, audio, filename, source metadata, or ground-truth annotation. This tests endpoint sufficiency; both reviewers must judge the *pair* unresolved from E0 for it to be an insufficient-evidence condition.
- **E1 — observations excluding decisive evidence:** a preregistered chronological selection of *k* frames from outside the annotated discriminative event interval(s). It must be judged insufficient by both independent reviewers. If event counts require multiple intervals, all intervals needed to answer are excluded. E1 is not defined merely as “frames before the event.”
- **E2 — observations containing decisive evidence:** exactly *k* frames, matched to E1 in count and image processing, with a sufficient sample of the annotated interval(s). Both reviewers must independently recover the correct answer from E2. Their packet will not identify it as E2. If the same budget cannot cover the distributed launch-count evidence, pair A fails this E1/E2 design.
- **E3-source — original full source video:** unchanged source video for human validation only. Reviewers may inspect it to confirm the full history, label, event interval, and whether E2 contains enough evidence. It is never a model input.
- **E3-model — candidate model representation:** offline frame samples derived from E3-source at 8, 16, 32, and 64 frames. These are distinct from E3-source and must pass reviewer validation for answer sufficiency and technical constraints. No sampling algorithm is selected or sent to a model in this phase.

E1/E2 condition order and condition names stay private. Where possible, select the same *k* in both conditions; record exactly which source frames/timestamps appear. If no fair equal-budget pairing is possible, mark the comparison ineligible instead of changing budgets silently. E0 remains one frame and is not mixed into the E1/E2 count comparison.

## Access gate before any video acquisition

1. Recheck the two annotation rows and pair structure from the approved MVP annotation version using metadata only.
2. Find a source-authorized individual-file route for the exact two Perception Test clips. The documented MVP route requires the 70.2 GB valid archive and is not acceptable under this plan. Do not use it. The 214.9 MB sample archive can be considered only if the two exact IDs are confirmed present and the source license allows this use.
3. Read and record the applicable MVP annotation license and Perception Test media terms. Do not redistribute source videos or derived frames without permission. The MVP GitHub/Hub license indication differs; do not assume one resolves the other.
4. Stop if individual retrieval is unavailable or rights are unclear. Return with a different small-source plan for approval; do not silently switch to another dataset or bulk download.

## Dataset adapter proposal

After approval, implement a small adapter that imports only selected MVP annotation rows and maps them into the existing private pair/evidence manifest. It should:

1. verify exact question, paired source, source path, normalized answers, and complementary membership;
2. assign opaque random local video/pair keys and preserve the original IDs only in a private key file;
3. reject labels from all output filenames, prompts, metadata, reviewer sheets, and frame order;
4. hand off source files to the existing evidence generation, label-stripping, reviewer-gating, and evaluation code without altering their scientific definitions;
5. write provenance (source release/checksum, input checksum, frame index, timestamp, condition annotation and reviewer decisions) in restricted manifests.

This is an adapter proposal, not authorization to download, infer, or expand the dataset.

## Independent blinded review and gates

Two external reviewers independently annotate each candidate. The researcher is curator and may resolve file/metadata issues, but their judgment does not count as one of the two blinded reviews. Reviewers receive opaque randomized video/pair IDs and no ground-truth answer, event category, source path/ID, condition name, sampling policy, or frame budget. They see neutral prompts with fixed question wording. E3-source may be used for full-history validation; separate randomized packets show E0/E1/E2/E3-model observations. The annotation interface/sheet collects answer choice, confidence, visible events, whether evidence is sufficient, guessed alternative history, and shortcut/leakage notes.

Pair-level gates, both reviewers required:

1. **Source/identity:** exact source rows and labels are verified; no pair-key mismatch.
2. **Full history:** both histories and opposite labels are correct on E3-source.
3. **E0 ambiguity:** neither final frame allows answer recovery; no endpoint shortcut.
4. **E1 insufficiency:** each reviewer reports insufficient evidence for the contrast.
5. **E2 sufficiency:** both reviewers identify each video’s correct answer using the same *k* as E1.
6. **Leakage:** no label/source/name/metadata/order cue; no material camera, scene, object, duration, or editing shortcut that predicts answer. If endpoint or other nuisance cues are diagnostic, exclude the pair.
7. **Technical:** frame sampling and provenance pass offline integrity checks.

Disagreement or any failed gate blocks that pair/condition. No majority override by the researcher. Do not expand beyond the two initial pairs until both pairs pass scientific and technical validation and the user separately approves expansion.

## Evaluation separation

The core evaluation is **independent-condition**: E0, E1, E2, and (if validated) E3-model are separate model requests, with no answer history carried between requests. This isolates evidence sufficiency and the discriminative value of observations.

The optional extension is **sequential answer revision**: the same model first answers E1, then receives E2 plus the prior answer and must respond again. It remains out of scope until the core pilot succeeds and is separately approved. Report correct revision, false revision (a correct prior answer changed to wrong), abstention-to-answer transition rate and accuracy, and error persistence (wrong E1 answer still wrong after E2). Keep this analysis paired by source-history pair; repeated frames are not independent observations.

## Data flow and limits

After approval and only if clip-level access is cleared, place unmodified originals in `data/raw_videos/` under random names and keep source mapping in a private key. Offline preprocessing creates E0/E1/E2, retains E3-source for reviewers, and builds E3-model candidates at 8/16/32/64 frames. Two reviewers validate before any manifest is frozen. The model prompt never contains the critical interval, source video ID, or ground-truth labels. No model call is authorized by this plan.

The previous L01/C01 guide and full manual event protocol are preserved in [`archive/`](archive/); they remain a fallback only if the user later redirects collection.
