# Seeing Enough: researcher handoff for the frozen MVP pilot

**Scope:** the original two-pair MVP pilot only. The dataset investigation is frozen. Do not add or replace candidates, change the research question or criteria, acquire more video, or begin inference. The IntPhys2 draft is archived as a potential secondary track in [`archive/INTPHYS2_EVIDENCE_SUFFICIENCY_PREREGISTRATION.md`](archive/INTPHYS2_EVIDENCE_SUFFICIENCY_PREREGISTRATION.md); its metadata findings and unresolved licensing questions remain in [`INTPHYS2_METADATA_FEASIBILITY.md`](INTPHYS2_METADATA_FEASIBILITY.md).

## Current eligibility status

Neither MVP pair is scientifically approved. No independent reviewer responses have been received. Organizer observations are preliminary screening notes only and do not count as blinded validation.

- **Pair A — 4-versus-3 launches:** unresolved event localization and count coverage; initial/final state matching and endpoint/setup leakage are concerns. A negative/lower count requires sufficient coverage of the complete sequence.
- **Pair B — ball leaves table at least once:** high risk from different scenes, camera views, lighting, and object layouts. The negative answer needs complete coverage of the full opportunity period; sparse frames alone cannot support “no.”

See the complete frozen analysis in [`SCIENTIFIC_ELIGIBILITY_REVIEW.md`](SCIENTIFIC_ELIGIBILITY_REVIEW.md). The criteria remain those in [`PILOT_GATES.md`](PILOT_GATES.md).

## Reviewer packet locations

- Reviewer 1 observation-only packet: [`data/reviewer_packets/reviewer_01/`](../data/reviewer_packets/reviewer_01/)
- Reviewer 2 observation-only packet: [`data/reviewer_packets/reviewer_02/`](../data/reviewer_packets/reviewer_02/)
- Reviewer 1 full-source follow-up: [`data/reviewer_packets/full_source_followup/reviewer_01/`](../data/reviewer_packets/full_source_followup/reviewer_01/)
- Reviewer 2 full-source follow-up: [`data/reviewer_packets/full_source_followup/reviewer_02/`](../data/reviewer_packets/full_source_followup/reviewer_02/)
- Neutral guide: [`REVIEWER_INSTRUCTIONS_NEUTRAL.md`](REVIEWER_INSTRUCTIONS_NEUTRAL.md)

The observation-only packets have ten blank response rows and currently screen E0 and E3-model frame candidates at 8, 16, 32, and 64 frames. They do not contain E1/E2. Each later full-source packet has the four clips under opaque filenames. Do not send the private key, ground-truth annotations, source mapping, or follow-up packets during the first stage. Packet readiness does not establish that visual leakage has been ruled out.

## Independent review and response locking

1. Arrange two external reviewers independently. Do not count the researcher/organizer as a reviewer. No reviewer contact is authorized by this handoff.
2. Provide each reviewer only their own observation-only folder and neutral instructions. Ask them to complete all rows alone, without discussion, source searching, or access to the other reviewer’s materials. They may use the question’s answer options and should mark uncertainty where appropriate.
3. Receive each response separately. Preserve the returned file unchanged; record reviewer code, receipt timestamp, and SHA-256 in access-controlled private storage. Mark the locked copy read-only. Do not show either response to the other reviewer or reconcile responses.
4. Only after both observation-only sheets are locked, provide each reviewer their corresponding full-source follow-up folder and the neutral guide. Ask them to complete the source review independently, record event start/end times, initial/final state matching, shortcuts, and whether the full opportunity period is visible for any negative answer.
5. Lock each full-source response the same way. Keep all reviewer materials and the private answer key separate. Do not reveal source labels or the other reviewer’s judgment until both responses are locked.

## Acceptance and rejection criteria

A pair/condition is eligible only when **both** independent reviewers agree that all applicable criteria pass:

- Full-source videos support distinct physical histories and the frozen opposing answers; relevant event intervals are localized.
- E0 is insufficient and has no answer-predictive shortcut.
- E1 is insufficient, and E2 supports both correct answers with the same frame budget and preprocessing.
- Negative answers have complete, adequate coverage of the full event-opportunity interval; merely not seeing an event is insufficient.
- E3-source is clear. Each E3-model budget (8/16/32/64 frames) is judged separately for sufficiency and shortcuts.
- No unresolved scene, camera, endpoint, trajectory, appearance, timing, audio, metadata, filename, ordering, or rendering cue predicts the answer independently of the queried physical evidence.

Any disagreement, “uncertain,” missed event, unlocalized interval, incomplete negative coverage, unresolved leakage, or failed equal-budget comparison blocks the affected pair/condition. There is no majority vote, researcher tie-break, retroactive relaxation, or automatic replacement. Apply the criteria in [`PILOT_GATES.md`](PILOT_GATES.md) without changing them.

## Remaining requirements before inference could be considered

1. Complete and lock both reviewers’ observation-only and full-source reviews; resolve every applicable gate for each pair and condition. Researcher annotations remain screening notes only.
2. If a pair passes its current screens, prepare E1/E2 conditions under the frozen protocol and have both reviewers independently validate their sufficiency, ambiguity, and equal frame budget. The current packets do not cover E1/E2.
3. Complete offline label-stripping, evidence-generation, and equal-budget technical checks; freeze the approved pair/condition manifest, prompt, model/version, decoding settings, and analysis plan before any evaluation.
4. Record the review decisions and exclusions without modifying the frozen criteria.
5. Obtain separate explicit authorization for model evaluation. Reviewer approval or passing technical gates alone does not authorize inference, model-weight downloads, GPU use, or hosted calls.

Until these steps are complete and separately authorized, both pairs remain blocked for inference.
