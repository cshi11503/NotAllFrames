# Expanded Contact Study — Phase 1 Audit and Phase 2 Budget

**Status date:** 2026-12-05  
**Scope:** The 19 new contact/near-miss pairs only. The archived single-pair pilot and its human-review NO-PASS remain unchanged.

## Phase 1 — dataset audit

A new read-only audit reran the frozen construction checks for all 19 new pairs and checked the public and private manifests against the exact frame files. It passed: **19/19 pairs, 0 failures**. The audit found exactly P001–P019 and 152 requests; the public request manifest contains no labels, condition names, pair IDs, or history IDs; all public/private request IDs agree; all 2,470 frame paths exist and match their frozen SHA-256 values. The dataset, private key, manifests, and earlier validation reports were not modified.

The independent rerun is [expanded_contact_study_v1_readonly_audit_20261205.json](../outputs/dataset_validation/expanded_contact_study_v1_readonly_audit_20261205.json). The frozen design and hashes are in [expanded_contact_study_v1](../data/synthetic_physics/expanded_contact_study_v1/).

| Automatically checked property | Result |
|---|---:|
| Simulator-derived opposing contact / near-miss labels | 19/19 pass |
| Continuous analytic contact dwell / miss clearance | 19/19 pass |
| Complete trajectory trace and matched initial/final rendered frames | 19/19 pass |
| Source and model-visible file integrity; dimensions; ordering | 19/19 pass |
| E0 and E1 cross-history byte identity | 19/19 pass |
| Equal 16-frame E1/E2 budgets | 19/19 pass |
| E2/E3 coverage of contact event | 19/19 pass |
| Background/camera/style equality outside moving-object regions | 19/19 pass |
| Model-visible labels and private sidecars stripped | 19/19 pass |
| Every selected frame checked against deterministic renderer | 19/19 pass |

The contact dwell spans 0.48–0.96 seconds. The analytic near-miss clearance is 22, 32, or 42 scene units (44, 64, or 84 output pixels at 2 px/unit). The simulator-derived sampled event-speed summaries range from 141.0–331.4 scene units/s mean and 299.7–786.7 scene units/s maximum for contact histories; near-miss histories range from 163.1–384.3 mean and 209.7–490.5 maximum. These are construction descriptors, not model-result explanations.

For each contact history, E2 includes 8–10 selected timestamps in the analytic contact interval; all 19 cases have at least 8. This verifies that E2 samples the constructed contact window. It does not establish that a human or VLM perceives contact at those frames.

### Not established by automation

The validator deliberately leaves two properties unresolved for each pair: human answerability and absence of every unintended semantic/trajectory shortcut. E2/E3 differ in the puck's event-period motion as intended, so motion shape may itself be predictive. Static background, camera, bumper appearance, and label metadata checks do not rule out every such cue. No human review of the expanded set has occurred. The two legacy reviewer concerns, legacy NO-PASS decision, all four original reviewer submissions, and their hashes remain intact; this expansion does not retroactively clear them.

Two Stage 1 review ZIPs are prepared. Each contains 76 shuffled, opaque-coded E0/E1 observation sets, a neutral question, a response form, and the frame files needed to review offline. They contain no ground-truth answer, pair/history identifier, condition label, private simulator trace, or crosswalk. The two reviewers receive different random case codes and order. Stage 2 has not been generated or released; it must wait until both Stage 1 CSVs are returned, hashed, and locked. No reviewer was contacted and no judgments were fabricated.

- [Reviewer 1 Stage 1 ZIP](../data/synthetic_physics/expanded_contact_study_v1/reviewer_packets_stage1_expanded_v3/Reviewer_1_stage1_blinded.zip)
- [Reviewer 2 Stage 1 ZIP](../data/synthetic_physics/expanded_contact_study_v1/reviewer_packets_stage1_expanded_v3/Reviewer_2_stage1_blinded.zip)
- Private case crosswalk (researcher only; never distribute): `data/synthetic_physics/expanded_contact_study_v1/reviewer_packets_stage1_expanded_v3/private_review_crosswalk.json`
- Intake instructions and empty return folders: [review_returns_expanded](../data/synthetic_physics/expanded_contact_study_v1/review_returns_expanded/README.md); save only the exact returned CSVs as `R1/stage1.csv` and `R2/stage1.csv`.

Package hashes: Reviewer 1 `4d54d2371d44b126e6ea3c44a90b680b384499e325aae4dc955f9eeed1696c24`; Reviewer 2 `24815c279a38514ca8a6d12ac0e73084e8201b5405b793bf9d91de7b579ec282`. Both ZIPs were inspected: 649 entries each, including 646 observation PNGs; no labels, private trajectories, or crosswalk are included. The HTML download control uses actual CSV line breaks. Stage 2 remains withheld. Superseded v1/v2 files remain archived and explicitly marked do-not-distribute.

Reviewers should open `index.html` offline, review each set independently, record the best answer, evidence sufficiency, confidence, and possible unrelated cues, then use **Download completed review CSV**. Return the unedited CSV. Hash and lock each return before generating Stage 2. Do not share the private crosswalk or the other reviewer's response. These reviews are supplemental to the current exploratory automated gate; their absence does not change the protocol amendment, and their future results cannot overwrite the legacy NO-PASS.

## Phase 2 — 152-request estimate

The new primary evaluation has 19 pairs × 2 histories × 4 independent conditions = **152 requests**. It contains 38 E0 requests (1 frame each), 38 E1 (16 each), 38 E2 (16 each), and 38 E3 (32 each): **2,470 image inputs, 15,284,982 image bytes (~14.6 MiB)**. The eight historical effective responses remain a separate legacy result and are not rerun or pooled into the primary denominator.

Frozen runtime target: Qwen2.5-VL-7B-Instruct at revision `cc594898137f460bfe9f0759e9844b3ce807cfb5`, BF16, original SDPA, existing prompt/parser/generation settings, original frame bytes/order, and the simulator-grounded automated gate. The successful H200 E3 recovery used this revision and environment, with 32 frames, an 8.96–9.41 second model load, and 65.70–65.81 seconds inference per E3 request. The four successful 16-frame pilot requests took 24.60–26.38 seconds and the two E0 requests 3.54–3.70 seconds on L40S. Since those short-condition timings are not H200 measurements, they are used as a conservative planning proxy rather than a compatibility claim.

| Condition | Count | Planning latency/request | Estimated inference time |
|---|---:|---:|---:|
| E0, 1 frame | 38 | 3.62 s (L40S observed) | 2.3 min |
| E1, 16 frames | 38 | 25.65 s (L40S observed) | 16.2 min |
| E2, 16 frames | 38 | 25.49 s (L40S observed) | 16.1 min |
| E3, 32 frames | 38 | 65.75 s (H200 observed) | 41.6 min |
| **Total** | **152** | — | **76.3 min** |

The proposed plan is one sequential H200 container, one model load, maximum one container, no retries, no concurrency, and checkpointing after each response; enforce a 120-second scaledown and stop on any request/configuration/hash mismatch. Add 20–30% runtime headroom for H200 condition variance, input processing, remote call overhead, and cold start. Planning duration is **about 99–107 minutes including the maximum two-minute scale-down**. This is an estimate, not a runtime guarantee.

Modal's current published list rate for H200 SXM is $0.001386/GPU-second; its standard CPU and memory list rates are $0.0000131/core-second and $0.00000222/GiB-second. Under the existing H200 worker shape (4 cores, 32 GiB host memory), the 20%-headroom case is approximately **$8.95** including 120 seconds of scaledown; a 30%-headroom case is approximately **$9.65**. These are gross list-rate estimates before any account credits, based on currently published rates; actual H200 wall time, active memory billing, cold starts, and Modal metering can change the total. Modal bills app load, processing, and configured post-request container lifetime. The **recommended approval planning amount is $10**. This is not an enforced spend cap. [Modal pricing](https://modal.com/pricing) documents per-second GPU/CPU/memory pricing and billable load/processing/scale-down time.

### Read-only infrastructure preflight

- Modal CLI 1.7.0 selected profile: `nancywu2004`; `modal volume list` successfully authenticated and showed the existing `seeing-enough-qwen-cache` Volume. No resources were created.
- The pinned checkpoint had already been verified and loaded successfully in the two H200 SDPA E3 recovery requests. No weights were downloaded in this audit.
- Prior H200 E3 logs demonstrate past H200 availability, BF16 support, the pinned model revision, SDPA, and sufficient memory. Current H200 capacity was not queried by allocating a GPU; availability at a future launch is not guaranteed.
- No deployment, GPU allocation, inference, or paid request was made here.

### Execution-preflight blockers

The existing deployment is **not yet a ready 152-request path**. The general Modal class is configured for L40S and `torch_dtype="auto"`; the H200 app is a two-ID E3-only recovery tool that reloads the model per request. The frozen expanded manifest is label-free JSONL, while the current local runner accepts a private CSV manifest. Its current automated-gate validator is bound to the legacy one-pair files and must not be pointed at the new set. A separate H200 SDPA/BF16 class/config, safe expanded-manifest adapter, and expanded validation-gate binding must be prepared and CPU-preflighted before execution approval is requested. This work must preserve the prompts, parser, settings, image bytes, order, and all legacy records.

Therefore Phase 1 passes **automated construction/integrity validation**, with human-answerability and all-shortcut claims unresolved. Phase 2 has a **$10 planning estimate**, but the execution path is not yet preflight-complete. No paid-inference approval is being requested until these specific integration checks are completed.

## Phase 3 note — oracle reuse

The expanded primary E2 condition already selects 16 frames across the known event opportunity window, with 8–10 contact-interval frames in every contact history. If the frozen oracle event-aware baseline is defined identically (same event-window indices, frame ordering, prompt, and generation settings), then E2 responses from the 152-request run can be reused for the oracle baseline. No expanded E2 responses exist yet, so there is nothing to reuse now. Uniform, seeded-random, and motion-based alternatives would add 3 × 38 = **114 requests**. Using the observed 25.57-second mean for a 16-frame request as the proxy, that is about 48.6 minutes of inference; with 20–30% overhead, one model startup, sequential call overhead, and 120-second scale-down, the preliminary all-in estimate is **about $5.8–$6.3**. This is not approved or executed. Freeze the sampling indices/rules and seeds before any primary or baseline model output is inspected; obtain separate spending authorization for the 114 calls.
