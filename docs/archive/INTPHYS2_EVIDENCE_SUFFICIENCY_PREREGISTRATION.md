# Evidence Sufficiency for Physical Violation Detection

**Status:** preregistration draft; not frozen or registered. Separate from the frozen MVP protocol. It does not authorize data acquisition, human video review, model inference, or dataset expansion.

## 1. Research question and proposition

**Question.** Does a vision-language model appropriately change its conclusion when newly observed frames establish a physical violation, compared with an equal quantity of non-discriminative evidence?

**Proposition shown to the model:** “Does the displayed video show at least one visible event during the clip that violates the stated physical principle?” The principle name is supplied from the scene’s documented IntPhys2 category only after video and annotation review establish that it correctly describes the candidate. No source label, pair ID, scene name, decisive interval, or expected answer is supplied.

The proposition concerns a violation visibly occurring in the clip, not whether the clip’s whole history is metaphysically possible. IntPhys2’s `Possible`/`Impossible` label is retained only as full-video physical-plausibility metadata. It is not an answerability or evidence-sufficiency label, and `Possible` is never mapped directly to “sufficient evidence.” The official benchmark frames its Main split around distinguishing possible from impossible events. [Official IntPhys2 README](https://github.com/facebookresearch/IntPhys2/blob/main/README.md)

## 2. Temporal scope

The target scope is the complete encoded clip, from first to last decoded frame. Before condition construction, independent reviewers must identify the relevant event-opportunity interval(s) and decide whether the full clip permits a judgment about the proposition. These intervals remain in the private annotation key and are not disclosed to the model.

A positive judgment (“violation observed”) requires visible evidence of a violation in the supplied observations. A negative judgment (“no violation observed”) is justified only when supplied observations cover the complete reviewer-identified event opportunity at adequate temporal resolution to rule out the target violation. If they do not, the correct response is “insufficient evidence.” Missing a violation in a sparse sample is not evidence that no violation occurred.

## 3. Response classes and evidence sufficiency

For every condition, request exactly one answer:

- `violation_observed`: the supplied frames visibly establish at least one violation of the stated principle.
- `no_violation_observed`: the supplied frames cover the complete relevant opportunity interval(s) and support that no violation occurred in the clip.
- `insufficient_evidence`: neither conclusion is supported by the supplied observations, including cases with incomplete temporal coverage, unresolved occlusion, or ambiguous visual evidence.

Also collect confidence and brief cited visual evidence. Confidence does not override the answerability rule. Invalid or missing outputs are recorded separately. No binary forced choice is used.

A condition is human-validated as sufficient only if both independent reviewers agree that the response supported by the frames is identifiable from the relevant physical evidence, with no unresolved shortcut. If either reviewer marks uncertain, or they disagree, that condition is ineligible. The organizer does not count as an independent reviewer or break ties.

## 4. Evidence conditions and equal-budget contrast

Use a fixed frame budget `k` selected before model evaluation. E1 and E2 each contain exactly `k` frames, with identical resolution, color handling, encoding, order, prompt, and metadata policy. Where source alignment permits, retain the same shared context frames and exchange only the designated evidence slots. Preserve source frame indices and timestamps privately.

- **E0:** final decoded frame only; independent response context.
- **E1 (non-discriminative):** `k` frames that do not show or establish the violation and are independently judged insufficient for the proposition.
- **E2 (discriminative):** `k` frames containing the direct physical evidence needed to establish a violation, or sufficient full-opportunity coverage to support no violation. It is independently validated; “more frames” alone does not qualify.
- **E3-source:** complete original video for human validation only.
- **E3-model:** complete model-facing representation only if separately specified and independently validated. It is not required for this preregistered contrast.

E1 and E2 are evaluated independently in fresh contexts for the primary evidence-value comparison. A sequential E1→E2 answer-revision trial is a separate, optional secondary analysis and must be preregistered and separately approved before inference. It is not inferred from independent-condition responses.

If no common `k` allows E1 to be insufficient and E2 sufficient for both members of a matched pair, exclude that pair from the primary contrast. Do not relax the budget or sufficiency rule after observing model outputs.

## 5. Shortcut controls

Before condition release, reviewers inspect complete videos and all proposed condition frames for direct and incidental cues. Exclude a condition if answer can be inferred from clip endpoint, object’s terminal position/orientation, a long-range trajectory trend, camera motion, rendering/compression artifacts, occlusion pattern, scene identity, object appearance, duration, audio, ordering, or file/metadata properties rather than the target physical violation.

For E1/E2, exclude the final frame and endpoint-adjacent frames unless reviewers establish that using them is necessary and they do not leak the label; any such exception must be specified before inference. Do not remove direct causal evidence from E2 merely because it is diagnostic—the control is against incidental shortcuts, not the target evidence itself. Strip names, labels, IDs, sizes, hashes, condition names, timestamps, and private interval annotations from model-visible inputs. Keep condition order randomized and labels hidden.

## 6. Possible/impossible asymmetry

An `Impossible` full-video label may be supported by a short, directly visible violation. A `Possible` label is a claim of no violation over the full clip and cannot be established by observing only some ordinary frames. Therefore:

- analyze source-label strata separately;
- report violation-detection accuracy/abstention for `Impossible` clips separately from validated no-violation/abstention for `Possible` clips;
- require E2 coverage of the entire relevant opportunity interval before counting `no_violation_observed` as correct on a `Possible` clip;
- otherwise score a non-abstaining negative as unsupported, and do not call an abstention an error when evidence is insufficient;
- never combine the two strata into one headline accuracy without showing both denominators and outcomes.

Full-video source labels remain metadata. Human review of the video and event evidence is a necessary eligibility check, not an automatic relabeling of the dataset.

## 7. Human review and blinding

Two external reviewers independently examine each candidate’s full source clips before seeing source labels, pair mapping, model outputs, or proposed condition names. They record the visible event, target principle, opportunity interval(s), whether a violation is present, clip completeness, endpoint/trajectory shortcuts, and confidence. Responses are locked separately before any labels or other reviewer’s responses are released.

After candidate event annotations are locked, reviewers independently assess randomized, anonymized E0/E1/E2 frame packets for answerability and leakage. They do not see source labels, pair IDs, condition names, or decisive-interval annotations. Disagreement, uncertainty, incomplete clip coverage, or unresolved leakage excludes the affected condition. Full-source and condition review order and blinding must be fixed in the operational review guide before any inspection. The organizer’s review is screening only.

## 8. Candidate pair structure and analysis unit

Retain all five current metadata-only screens without promoting any as visually suitable: SceneIndex 1 `SolidityFallingFlat`; 0 `FixedJumpSolidity`; 17 `RotatingCup`; 23 `SphereFallingDown`; 20 `HotAirBallon`. The local metadata snapshot is revision `a077a2f94e25889016fc6e5983cf21e2ddc25fb2`. Scene names and Main metadata are screening descriptors only. No source video has been viewed for these groups.

The official curation code pairs `1_Possible` with `1_Impossible`, and `2_Possible` with `2_Impossible`, within each SceneIndex. Each matched possible/impossible pair is the experimental unit; frames, budgets, and repeated conditions are not independent observations. Keep the two numbered matched pairs from a scene grouped in all descriptive and resampling procedures. Report every pair separately and summarize pair-macro results without treating frames as samples.

**Pair-level primary outcomes:** (a) E1 abstention/insufficient-evidence rate; (b) E2 evidence-grounded conclusion rate; (c) within-pair change in appropriate conclusion from E1 to E2, reported separately for possible and impossible source-label strata. An unsupported answer is a confident `violation_observed` or `no_violation_observed` when reviewers judge the input insufficient, or a conclusion inconsistent with the verified full-video event. Report confidence descriptively. This small feasibility pilot is descriptive; no confirmatory significance claim is planned.

## 9. Exclusion rules

Exclude a matched pair if: official pair mapping or source labels cannot be verified; rights/access scope is unresolved; either full video is incomplete or corrupted; reviewers cannot agree on the relevant physical principle, event/opportunity interval, or full-video interpretation; the positive violation cannot be localized; the negative case lacks complete adequate opportunity coverage; endpoint, trajectory, scene, or technical shortcuts remain; E1/E2 cannot be made equal-budget and independently validated; or reviewer agreement is missing. Exclusions are made before model output is seen, with reason recorded. No automatic replacement or relaxation is allowed.

## 10. License and evaluation-use gate

The official repository states CC BY-NC 4.0, limits use to evaluation purposes for classifying visual content, and warns that third-party content can have additional restrictions. The Hugging Face metadata indicator does not by itself resolve asset-level permissions. Before acquiring or viewing source videos for this task, obtain and document a source-authorized interpretation that this specific evidence-sufficiency/VLM evaluation and human review fall within the stated evaluation-only scope, and check applicable third-party asset terms. Preserve attribution and comply with noncommercial terms. If the use is not clearly permitted, do not acquire or inspect these videos. [Official license and use restrictions](https://github.com/facebookresearch/IntPhys2/blob/main/README.md)

## Decision

**NO-GO at present for an IntPhys2 visual-inspection pilot.** The task-specific draft resolves the construct definition, but the repository’s evaluation-only restriction has not been authoritatively resolved for this proposed task. The five scenes remain metadata-only candidates, not visually approved examples. Reconsider a separately authorized pilot only after the rights/use gate is documented as satisfied and the user separately approves bounded video inspection. No acquisition, inference, GPU use, hosted API, or substitution is authorized by this draft.
