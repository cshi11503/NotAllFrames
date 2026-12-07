# MVP reviewer invitation and handoff

## Ready-to-send invitation

Hello,

Would you be willing to independently review a short set of visual observations for a research pilot on how people judge whether physical events are supported by video evidence? You will receive a private packet with questions, answer options, and anonymous X/Y observations. Please complete the first packet without discussing it with anyone or searching for the source videos. After I receive and lock both reviewers’ first responses, I will send a separate packet with the complete clips for a second review.

The first stage should take about 20–30 minutes; the full-source follow-up may take another 15–20 minutes. Please return only the completed response sheet for each stage. You may mark uncertain whenever the evidence does not support a confident judgment. Please do not share the packet or your answers with the other reviewer before both reviews are complete.

If you agree, I’ll send your individual observation-only packet and instructions.

Thank you.

## Organizer steps

1. Invite two external reviewers separately. The organizer is not a reviewer. Do not tell either reviewer the source dataset, ground-truth answer, pair mapping, or condition construction.
2. Send Reviewer 1 only `data/synthetic_physics/review_packages/R1_stage1.zip`; send Reviewer 2 only `R2_stage1.zip`. Each package includes its neutral instructions, observation materials, and a blank response sheet. Do not send a Stage 2 package or any private annotations/key files yet.
3. Ask each reviewer to complete all four comparison rows independently. They should record their answer and evidence-sufficiency judgment for X and Y, confidence, whether the observations distinguish the histories, visible physical evidence, possible shortcuts, and their rationale. No answer key or E0–E3 labels are provided.
4. Receive responses separately. Preserve each returned file unchanged, record receipt time and SHA-256, and lock it in access-controlled storage. Do not compare, reconcile, or show one response to the other reviewer before both Stage 1 responses are locked.
5. Only after both Stage 1 response sheets are locked, send Reviewer 1 only `R1_stage2_hold_until_stage1_locked.zip` and Reviewer 2 only `R2_stage2_hold_until_stage1_locked.zip`. These matching packages contain the full-source follow-up and its response sheet. Keep the reviewer-to-packet mapping unchanged.
6. Lock each Stage 2 response separately with receipt time and SHA-256. Apply the frozen gates in `docs/PILOT_GATES.md` and `docs/CONTROLLED_SYNTHETIC_PHYSICS_PILOT.md`. Disagreement, uncertainty, an unlocalized event, or unresolved leakage leaves the relevant pair/condition blocked. Do not use organizer judgment as a tie-breaker.
7. Keep the pair blocked for model inference until both reviewers complete both stages and every existing gate passes. Reviewer completion alone does not authorize inference.

## Packet audit status

The current Stage 1 ZIPs contain four blank comparison rows each and passed `unzip -t` integrity checks. They use neutral packet IDs and do not include a ground-truth key or E0–E3 condition labels. The matching Stage 2 ZIPs remain on hold until both Stage 1 sheets are locked. No reviewers have been contacted and no responses exist.
