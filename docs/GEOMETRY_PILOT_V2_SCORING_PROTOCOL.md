# Geometry Pilot v2 — Scoring Protocol

## Frozen interpretation

Full-history simulator labels remain separate from condition-specific answerability. The v2 key marks every condition `UNASSESSED_NOT_SCORABLE`; the automated audit found no exact identical opposing-history inputs within any pair-condition. Because those inputs differ, this does not prove they are answerable; it simply provides no validated insufficiency labels. The failed 300 px/s verifier remains excluded.

Accordingly, report **descriptive event-label accuracy and representation comparisons only**. Do not report unsupported-answer rate, correct abstention, PIS, physical ambiguity, or certified contact/no-contact. Do not infer sufficiency from the condition name or model explanation.

## Per-condition metrics (n=8 expected)

- Expected, received, parser-valid, invalid, and missing counts.
- Yes / No / Insufficient Evidence / invalid / missing distribution.
- Full-denominator label accuracy (correct parsed binary answers / 8; abstentions, invalid, and missing are not correct).
- Valid-only binary accuracy, with its own denominator.
- Positive and negative accuracy (each denominator 4; abstain/invalid/missing count as not correct).
- Answer coverage and abstention response frequency, reported separately.
- Ordinary pairwise success: both opposing full-history labels correct, denominator 4; this is not PIS.
- Per-history transitions Visual-only→Geometry-only, Visual-only→Augmented, and Geometry-only→Augmented; denominator 8 each, retaining invalid/missing/abstain states.

The scorer refuses duplicate IDs and records outside the frozen key. Missing responses are represented as `missing_response`, never silently converted to parser invalid or abstention. A malformed raw answer remains `invalid_response` under the frozen parser.

## Offline classifier reference

`outputs/method_development/geometry_guided_v2/pilot_v2/offline_reference_baselines_v2.json` reuses the same selected frames and the prior 8px minimum-distance rule: 8/8 descriptive accuracy (4/4 each class), while constant-No is 4/8. The threshold is uncalibrated, has no abstention, ignores uncertainty, and cannot certify continuous-time non-contact. Cases were previously exposed; this is not held-out performance.

Scoring implementation: `method_dev/geometry_guided_v2/score_pilot_v2.py`. It has a mocked unit test but no actual response records exist for v2.
