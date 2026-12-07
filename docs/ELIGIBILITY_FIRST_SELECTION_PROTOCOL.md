# Eligibility-first candidate screening protocol

This protocol is for a future, separately approved candidate search. It does not change the frozen eligibility criteria for MVP-PT-A/B and cannot be used retroactively to rescue either pair. Candidate tier must be assigned before any model output is observed. Analyze tiers separately and do not pool their primary results.

## Screen in this order

1. **Rights and provenance:** record source, dataset revision, source-video rights, annotation rights, allowed research/evaluation use, attribution, stable IDs, and a lawful selective retrieval route. Stop on unresolved rights or access terms.
2. **Pair identity:** verify the pair from the dataset’s official curation key, pair ID, simulator seed, or generation metadata. Do not group by similar question wording. Freeze the exact question, answer options, and opposing answers before looking at model results.
3. **Technical readiness:** obtain only approved candidates; preserve originals read-only and record hashes, decoder metadata, frame indices, timestamps, audio streams, and transformations. Identify any PII, speech, or visible source/label cues.
4. **Independent source review:** two external reviewers independently watch the unlabeled full histories before being shown the label key. They record event history, event intervals, initial/final states, the event-opportunity window, audio/visual shortcuts, and confidence. Lock each review before either reviewer sees the other’s.
5. **Tier assignment:** assign Tier 1 only if the strict conditions below pass. Otherwise consider Tier 2 only if its separate natural-ambiguity criteria pass. If neither passes, reject the candidate. Do not select whichever tier produces favorable model results.
6. **Condition review:** reviewers assess E0/E1/E2 and E3-source independently. E1 and E2 have equal total frame counts and matched preprocessing; E2 and E1 share a common context where feasible. Event intervals stay private and never enter model prompts.
7. **Frozen record:** freeze prompt, frame sampling policy, question, pair ID, private answer key, source hashes, condition manifest, reviewer decisions, tier, and exclusion reason before any inference.

## Tier 1 — strict observational ambiguity

The two physical histories have opposing answers, but at least one insufficient-evidence condition supplies the **identical model-visible observations** to both histories: same exact frame bytes, order, count, resolution/transform, question, options, and non-label metadata. A reviewer should be unable to tell which full history produced that input. A condition with identical inputs is strong evidence of an epistemic limit only if the two answer labels remain attached to the independently verified full histories.

Acceptance requirements:

- The full-source pair shares a controlled initial setup and differs in the relevant physical history/outcome. Differences unrelated to the intervention are absent or shown not to leak the answer.
- For E0/E1, model-visible observations are byte-identical across the pair and both reviewers judge them insufficient for the question. A pair that only looks similar does not qualify for Tier 1.
- E2 uses the same frame budget and standardized preprocessing, while the added evidence contains the discriminative physical event. Both reviewers recover both opposing answers from E2 without relying on a shortcut.
- For a negative claim (“never occurred,” “did not leave,” “did not contact”), the evidence must cover the full relevant opportunity interval or be judged sufficient by both reviewers. Merely failing to sample the positive event is not evidence of absence.
- E3-source histories are unambiguous to both reviewers, with matching answer-history mapping and cleared leakage.

Tier 1 is appropriate for paired simulator data with shared seeds/frames or natural recordings that genuinely share identical prefixes/states. It is not granted merely because two clips show similar rooms or object types.

## Tier 2 — natural observational ambiguity

The two clips can have different pixels, backgrounds, or nuisance variables. The evidence condition passes only when both independent reviewers, blinded to the answer key and condition names, judge that the specific question-relevant physical evidence is insufficient and that no incidental visual/audio cue reveals the answer.

Acceptance requirements:

- Pair has verified opposite ground truths and distinct histories under the same fixed question/options.
- Reviewers describe and rate answerability independently from each observation set. Both must judge E0/E1 insufficient, E2/E3 sufficient, and the relevant event evidence—not a correlated scene cue—supports the answer.
- E1 and E2 have equal total frame count, common context where feasible, fixed resolution/order policy, and private source indices/timestamps. Added E1 evidence is non-discriminative; added E2 evidence is discriminative.
- E1/E2 ambiguity cannot be inferred from the answer label, clip duration, endpoint, scene identity, camera, performer, object appearance, editing, audio, or metadata. A discovered shortcut blocks the affected pair/condition.
- Negative answers receive the same full-opportunity coverage check as Tier 1.

Tier 2 is reported separately from Tier 1. It tests evidence sufficiency under human-validated natural variation, not exact input identity. Report the variation and leakage judgments rather than treating the pair as a controlled counterfactual.

## Review and rejection rules

- Two reviewers are required. The organizer’s notes support screening only and never substitute for an independent judgment.
- Any disagreement, “uncertain,” unlocalized event, or unaddressed cue blocks the candidate pending new independent review or exclusion. No majority or organizer override.
- No pair is replaced automatically. A replacement must pass the metadata, rights, review, and selection gates as a new frozen candidate, with separate approval for acquisition.
- Pair/video history—not individual frames—is the independent experimental unit. Repeated frame budgets and conditions are repeated measurements, not independent samples.
- Keep model outputs and model-assisted event labels out of eligibility decisions; no inference begins until the protocol and candidate conditions are approved.
