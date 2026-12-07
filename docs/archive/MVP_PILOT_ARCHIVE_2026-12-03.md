# MVP pilot archive record — 2026-12-03

**Status:** archived at the project lead’s direction. Further MVP investigation is stopped. The existing offline screen is accepted as the final **researcher-level feasibility assessment**. This archive does not claim independent scientific rejection, reviewer agreement, or a completed blinded validation.

No MVP source data, protocol, manifest, report, annotation, or reviewer packet was deleted or rewritten as part of archiving. Existing artifacts remain at their project paths. Key records:

- [Frozen scientific eligibility assessment and amendment addendum](../SCIENTIFIC_ELIGIBILITY_REVIEW.md)
- [Accepted offline visual screening report](../MVP_OFFLINE_VISUAL_SCREEN_2026-12-03.md)
- [Active single-researcher amendment](../amendments/AMENDMENT-001_SOLO_RESEARCHER_REVIEW.md)
- [Pilot protocol and current gates](../EXPERIMENT_PROTOCOL.md), [PILOT_GATES.md](../PILOT_GATES.md)
- [Researcher response copy](../../data/annotations/private/researcher_review_response_2026-12-03.csv)
- [Pre-amendment handoff](MVP_RESEARCHER_HANDOFF_PRE_AMENDMENT.md), [pre-amendment gates](PILOT_GATES_PRE_AMENDMENT.md)
- Reviewer packets remain in `data/reviewer_packets/`; no reviewers were contacted and no independent reviews were completed.
- Acquisition, preprocessing, annotation, and evidence manifests remain in `data/annotations/private/` and `data/manifests/`.

## Missing original video record

The frozen project mapping identifies `v_6c204b.mp4` (source clip `video_7958.mp4`, MVP-PT-A) as one of the acquired originals. Its expected SHA-256 in the frozen evidence manifest is `bf6f7c42fff7bbe61beb26f1ba8d3c0c38e5b4f49dfbc1ee086ab0f81e48910e` (uncompressed size 35,273,201 bytes).

The canonical path `data/raw_videos/v_6c204b.mp4` is absent. A desktop copy at `/Users/nancywu/Desktop/v_6c204b.mp4` was previously observed at 35,273,201 bytes and its SHA-256 was verified against the frozen manifest. A later path check found that desktop copy absent as well. Neither path was modified, moved, recreated, or downloaded during this archive step. Record current availability as unresolved; the earlier hash verification is historical evidence, not a claim that a copy remains present.

No model inference, GPU execution, hosted API call, or dataset expansion was performed. Any future MVP restart requires a new explicit project decision.
