# Validation and Shortcut Audit

## Automated validation

The frozen read-only validation record is `outputs/dataset_validation/expanded_contact_study_v1_readonly_audit_20261205.json`. It reports automated PASS for all 19 pairs and zero automated failures. Checks cover simulator-derived opposing labels, analytic contact dwell and near-miss clearance, complete traces and initial/final matching, source integrity/resolution, byte-identical E0 final frames, byte-identical E1 non-event frames across histories, equal E1/E2 frame counts, E2/E3 event coverage, frame order, image dimensions/hashes, label stripping, fixed camera/background/style, and fixed renderer configuration.

The audit deliberately leaves `unintended_shortcut_absence` and `human_answerability` null. Automated validation cannot establish either property.

## Human-review record

- Legacy one-pair blinded human review: **NO-PASS**. Preserve the two unresolved shortcut flags and all submissions/hashes.
- A later transparent amendment allowed an exploratory automated-validation gate. That amendment did not rewrite or reverse NO-PASS.
- The 19-pair expanded study had no independent blinded human validation.
- No reviewer judgments were generated for this audit. HOT3D clip-001853 remains STOP for a real-video study and qualitative-only.

## Remaining shortcut risks

Automated checks support matching of initial/final states, visual rendering settings, background and camera, and exact E0/E1 cross-history identity. They do not rule out trajectory-level correlates elsewhere in the visible sequence, temporal artifacts, or cues that humans would use to infer hidden labels without seeing the event itself. The 8 px RGB threshold was not independently calibrated and its errors are not bounded sufficiently to certify contact. The 300 px/s verifier bound is invalid on all 38 histories, yielding zero certificates. No verifier uncertainty is evidence of physical ambiguity.

## Claim boundary

Permitted: the data passed the recorded automated construction/integrity gate; unresolved human properties remain. Not permitted: that every pair is human-unanswerable under E0/E1, human-answerable under E2/E3, shortcut-free, independently validated, or a benchmark that passed the original human gate.
