# Dense32 Follow-up: Is the E3 Regression Caused by Off-Event Frames or by Input Size?

**Date:** 2026-12-07
**Status:** Exploratory follow-up study, included in the course package [`final_submission_v4`](../course_final_2026-12-06/final_submission_v4/): report Section VI-C, slide 8, and the experiment summary. Its results are reported separately from, and not pooled with, the 152-request primary study. This document is the detailed record.

## Question

In the primary study, the model answered all 38 E2 histories correctly (16 event-focused frames). It answered 0/19 contact histories correctly under E3: the same 16 frames plus 16 off-event frames, 32 in total. The report left the cause open. The obvious hypothesis was that the off-event frames distract the model. The 48-request diagnostic hinted otherwise: every 32-frame variant, including E2 repeated twice, got 0/4 contact histories right.

Dense32 separates frame *content* from frame *count*. It has the same frame count as E3, but every added frame lies between two E2 frames, inside the event.

## Design

| Condition | Frames | Content | Input tokens | Source |
|---|---:|---|---:|---|
| E2 | 16 | event-focused | 19,309 | original primary run |
| E3 | 32 | E2 + 16 off-event | ~38,477 | original primary run |
| **Dense32** | 32 | E2 + 16 new **in-event** frames | 38,477 | **new, 38 requests** |
| E2 control | 16 | identical to E2 | 19,309 | new, 4 requests (P001, P002) |

- **Dense32 frames.** All 16 original E2 frames (the same PNG files the model saw in the primary run), plus one new frame at the midpoint of each gap between consecutive E2 frames. The central gap gets two frames, at 1/3 and 2/3. Frames are in temporal order.
  - New frames are rendered with `render_frame_at_time()`, the same renderer evaluated between 30 fps samples.
  - Re-rendering all 608 E2 frames with it reproduced the stored images pixel-for-pixel.
- **Contact evidence in the frames.** Using the simulator geometry (signed gap ≤ 0), contact E2 inputs show contact in 8–10 of 16 frames. Dense32 contact inputs show contact in 18–20 of 32 frames. So Dense32 strictly contains the E2 evidence, plus about 10 more contact frames.
- **Model and inference.** Unchanged from the frozen primary run:
  - Qwen2.5-VL-7B-Instruct, revision `cc594898137f460bfe9f0759e9844b3ce807cfb5`, BF16, SDPA;
  - core prompt and the same question;
  - `max_new_tokens=128`, one H200 on Modal, one attempt per request;
  - scoring with the frozen `parse_response(..., "core")` parser.
- **Pre-check of the frame inputs.** All 2,470 model-input frames regenerated from code were compared against the frozen package. They are pixel-identical; only PNG compression bytes differ (Pillow 11.1.0 with zlib-ng). The run sent the frozen package's original files for the E2 frames.
- **E2 control.** Run on 2 pairs only, as a reproduction check of the setup. It was stopped once it matched the original E2 4/4, so the comparison uses the original E2 results.

## Results

Full denominator (unparseable outputs count as not correct):

| Condition | Contact correct | Near-miss correct | Unparseable |
|---|---:|---:|---:|
| E2 (original) | 19/19 | 19/19 | 0/38 |
| E3 (original) | 0/19 | 13/19 | 9/38 |
| **Dense32** | **0/19** | 15/19 | 12/38 |
| E2 control | 2/2 | 2/2 | 0/4 |

- **E2 → Dense32 on contact histories.** 19 correct-to-not-correct, 0 the other way: 11 valid "No" and 8 unparseable. Exact McNemar two-sided p ≈ 4 × 10⁻⁶ (2 × 0.5¹⁹).
  - Contact and near-miss histories within a pair are not independent.
  - Contact histories come from 19 different pairs, so the contact-only test treats pairs as the unit.
- **Valid answers.** All 26 parseable Dense32 outputs were "No", each with confidence exactly 0.9.
- **RGB rule on the same inputs.** The 8 px RGB distance rule, applied unchanged to the exact Dense32 inputs, answered all 38 histories correctly (19/19 contact, 19/19 near-miss, no invalid): contact minimum gaps were at most 0 px and the nearest near-miss gap was 44.2 px. The evidence for every label was in the frames the model failed on. Run with `python scripts/dense32_rgb_rule.py` (offline, free); rows in [`dense32_rgb_rule_results.csv`](../course_final_2026-12-06/final_submission_v4/dense32_rgb_rule_results.csv).
- **Unparseable outputs.** All 12 begin with an answer of "No" but break the required JSON:
  - trailing commas or unquoted keys;
  - in 5 cases, a repeated phrase (`"blue bumper, red puck[...]"`) until the 128-token limit.

  They stay invalid under the frozen parser and were not recoded.
- **Self-contradicting output.** In P012 (near-miss), the model listed `red_puck_touched_blue_bumper` as observed evidence and still answered "No" (this output was unparseable).
- **Resources.** Dense32 averaged 64.1 s per request with 85.3 GiB peak allocated memory, matching original E3. About 2,500 GPU-seconds were used in total, ≈ $4.6 at the observed H200 rate, plus container startup.

Per-request rows, including raw outputs and per-input contact-frame counts: [`dense32_request_results.csv`](../course_final_2026-12-06/final_submission_v4/dense32_request_results.csv).

## Interpretation

- **Off-event content is not needed for the regression.** Replacing the 16 off-event frames with 16 in-event frames reproduces the E3 failure exactly: 0/19 contact correct, an all-"No" response pattern, and frequent malformed output. The extra frames *added* contact evidence.
- **The trigger is the larger input itself.** Within this setup, the regression is associated with going from 16 to 32 frames (≈19k to ≈38k input tokens), not with what the added frames show. Above that size, the model's answers stop depending on the visual evidence: identical template, identical confidence, identical answer for matched contact and near-miss histories.
- **Combined with the fixed-budget results:**
  - frame *selection* matters within a 16-frame budget (Uniform 21/38, Random 21/38, Motion 29/38, event-focused 38/38);
  - at 32 frames, selection no longer helps, because the model falls back to a default "No".
- **What remains unresolved.** Dense32 cannot separate *number of images* from *total input length*, because both double together.
  - Dense32-small would separate them: the same 32 frames downscaled to 896×504, giving about E2's token count.
  - A 24-frame condition would help locate the threshold.

## Limitations

- One model, one synthetic event type, 19 pairs, one attempt per request. No claim about other VLMs or real video.
- The analysis identifies an input property associated with the failure. It does not establish an internal mechanism, for example attention dilution.
- The 19 expanded pairs still lack independent human validation (see the main README).
- The E2 control covered only 2 of 19 pairs.

## Reproduce

Data comes from the frozen package or from `python scripts/expanded_contact_dataset.py`. Modal must be set up with `modal setup`.

```bash
python scripts/dense32_experiment.py build       # local, free; renders frames, writes outputs/dense32_v1/requests.json
python scripts/dense32_experiment.py download    # one-time model download into a Modal Volume
python scripts/dense32_experiment.py run --conditions Dense32
python scripts/dense32_experiment.py results     # summary + per-history table
python scripts/dense32_experiment.py export      # regenerates final_submission_v4/dense32_request_results.csv
```

Running `run` creates new paid inference requests.

## Note on an existing table

In [`../course_final_2026-12-06/tables/e2_e3_transitions_by_history.csv`](../course_final_2026-12-06/tables/e2_e3_transitions_by_history.csv), `E2_correct` is `False` for the 9 histories whose **E3** output was invalid, although their E2 answers match the ground truth. The report's E2 count (38/38) is correct. The comparisons above recompute correctness from the answer columns. The table itself was left unchanged.
