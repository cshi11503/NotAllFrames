# Physical Identifiability and Evidence Verification — Audit and CPU Pilot Design

**Date:** 2026-12-06  
**Status:** offline audit and design only; no experiment batch was run.  
**Scope:** preserve all frozen studies, raw outputs, decisions, and the finalized course submission. This is a separate research record.

## Executive decision

| Component | Decision | Reason |
|---|---|---|
| Existing development results and v2 audit | **GO — preserve and use descriptively** | Records support a useful distinction between answer ambiguity and verifier limitations. Four-pair v2 remains exposed and exploratory. |
| Existing circle verifier as a conservative component | **REVISE before reuse as a five-outcome verifier** | Its certificates are conditional on valid bounds, but it lacks an inconsistent-history outcome and checks positive contact before global feasibility. |
| Existing witness and conflict-graph selection | **STOP as evidence of selection benefit** | Finite witness separation is only candidate-level progress. Existing comparisons showed no global answer resolution or conflict-graph advantage. |
| Formal speed-only circle model | **GO for an analytic CPU pilot** | Small fixtures permit direct geometric checks without new dependencies. |
| Finite acceleration / visual-state verifier | **REVISE / HOLD** | No independent acceleration, pixel-error, or visual-state speed bounds are calibrated. Do not assert certificates until they are. |
| Proposed Reason-vs-Observe pilot | **GO for design; freeze cases and criteria before execution** | A small analytic pilot can separate objective answer status from proof-procedure status, but cannot establish generalization. |

No original experiment was rerun and no frozen course artifact was edited. The pending 60-, 72-, and 114-request studies remain untouched.

## 1. Geometry-Grounded Reasoning Pilot v2 audit

### Frozen records and scoring

The formal v2 run has 24 unique request IDs for four previously viewed pairs and eight histories. Frozen manifest SHA-256:  
`a55503d81c734a91c555e64d58a7b39eb6c6ad798a8fb7ed93cb1c5f547da976`.

| Condition | Frozen parser valid | Frozen answer distribution | Full-label accuracy |
|---|---:|---|---:|
| RGB / Visual-only | 8/8 | Yes 4, No 4 | 8/8 |
| Geometry-only | 2/8 | Insufficient Evidence 2, invalid 6 | 0/8 |
| RGB + Geometry | 6/8 | Yes 4, Insufficient Evidence 2, invalid 2 | 4/8 |

Across all 24 requests, eight were invalid under the frozen parser. Read-only inspection found that each of these eight raw outputs:

- reached exactly 128 generated tokens, the configured maximum;
- contains an explicit `"answer": "Insufficient Evidence"` field;
- ends with incomplete JSON (incomplete text or missing closing structure).

The adapter did not record a generation finish/termination reason. Thus token-cap-associated truncation is supported by token counts and raw endings, but the exact termination reason is **unavailable**. All eight remain invalid in the frozen scoring. A separate semantic-field sensitivity check can count their raw answer strings, but cannot repair JSON validity, change frozen scores, or establish correct abstention because condition-specific answerability was not assessed.

The other 16 records have complete parser-valid outputs: eight visual-only binary responses, two geometry-only Insufficient Evidence responses, and six augmented responses (four Yes and two Insufficient Evidence). Raw JSON includes confidence and model-written observed-evidence, missing-evidence, and requested-observation fields. These explanations are not independent labels or proof of answerability. No alternative parse was written back to the frozen records.

Image conditions recorded 16 ordered 1280×720 images per request, source frame hashes, image-grid metadata, processor tensor shapes, prompt hashes, and attention masks. The report gives 19,136 visual tokens per image request; mean text input was 19,296 tokens for RGB-only, 3,643 for Geometry-only, and 22,809 for RGB+Geometry. The frozen model was Qwen2.5-VL-7B-Instruct revision `cc594898137f460bfe9f0759e9844b3ce807cfb5`, BF16, SDPA, H200, with a 128-token output ceiling. This is useful provenance, but does not by itself establish equal model-visible semantics across representations.

The offline 8-pixel minimum-distance RGB rule scored 8/8 on these same exposed histories; constant-No scored 4/8. The 8-pixel threshold is uncalibrated, has no abstention, ignores uncertainty and temporal gaps, and is not a physical contact certificate. This pilot supports descriptive full-history label comparisons only. It cannot score correct abstention, unsupported answers, PIS, evidence sufficiency, or physical certification.

**Sources checked:** `docs/GEOMETRY_PILOT_V2_RESULTS_2026-12-06.md`, `docs/GEOMETRY_PILOT_V2_SCORING_PROTOCOL.md`, `method_dev/geometry_guided_v2/score_pilot_v2.py`, and the preserved raw response, frozen scoring, execution analysis, and completion JSON files under `outputs/method_development/geometry_guided_v2/pilot_v2/formal_resume_01_2026-12-06/`.

## 2. Existing physical reasoning implementations and results

| Component | What is established | Limits |
|---|---|---|
| Lipschitz circle verifier, `src/physical_evidence_verifier.py` | Uses observed centers, timestamps, radii, bounded position errors, a public query interval, and caller-supplied relative-speed bound. Exact rational comparisons are made over supplied binary64 values. Positive is robust observed contact; negative is a global clearance bound over a fully covered interval; ambiguity requires two validated opposing piecewise-linear witnesses. | Sound only if geometry/error/speed assumptions hold. Sparse observations and high speed make negative certification conservative. Four statuses only; no separate inconsistency status. Positive is checked before global trajectory consistency. |
| Density study, `outputs/development/physical_evidence_density_v1` | 18 analytic settings (9 contact, 9 near-miss), 180 density evaluations, 720 selector checkpoints, 2/4/8/16/32 observations. Fixed disk radii 0.25 each, query [0,1], construction-derived relative speed 5, error radii 0/0.01/0.05. Zero false certificates in reported cells. | At complete coverage, 0.05-clearance near misses remain unresolved even at 32 frames. Incomplete-window near misses remain unresolved under the original verifier. Physical-guided selection matched uniform/longest-unresolved certification rates. Not a visual or population study. |
| Answer-identifiability audit | Eight post-hoc cases. Valid opposing histories establish ambiguity for A1/A2/A4/A5. Path-length checks establish No for A3/A6/A7; positive certificate establishes Yes for A8. | A validated pair proves ambiguity, but witness search is incomplete. Failure to find a witness cannot prove uniqueness. Not held out. |
| Path-length certificate | Uses endpoint geometry and minimum path length through the circular contact region. It succeeds where the radial Lipschitz rule fails on A3; independent one-sided boundary terms resolve A6 under the same assumptions. Stored margins: +0.053932 and +0.188715. | Event-specific; saved rational mesh is a conservative lower bound, not a general reachability solver. |
| Reason-vs-Observe C0–C3 | C1 stronger reasoning resolved A3/A6 as No on existing observations; redundant C2 observation did not make the original verifier certify them. A1/A2/A4/A5 have validated opposing histories. C3 removed selected witness pairs in some branches without proving global identifiability. | Some zero-error float-encoding branches were invalid interventions and remain failures. Targeted diagnosis, not a general policy evaluation. |
| Unified cascade | Fast certificate, stronger geometric reasoning, validated ambiguity, one candidate observation, then budget-aware unresolved fallback. Reasoning mattered for A3/A6; initial certificates stopped A7/A8; A2 remained unresolved after selected-pair elimination. | Frozen development baseline. Its 1,500 ms compute allowance was soft and not preemptive. Action ordering is an engineering choice, not an optimized policy. |
| IGRO conflict graph / 128-witness study | Represents validated contact/non-contact histories as a bipartite graph and distinguishes pairwise from finite-pool separation. | In the four-case, one-observation comparison, the graph did not improve on the predeclared pairwise selector. No downstream certificates were produced. Floating-point arrangement results are diagnostic. No global set-contraction claim. |
| RGB rule and geometry-guided sampling | Supports controlled-domain frame coverage comparisons. | 8-pixel rule is uncalibrated and cannot represent insufficiency. Simple minimum-distance/motion baselines exceeded geometry-guided contact-frame coverage. No geometry-guided VLM comparison. |

The separate 300 px/s post-hoc bound was exceeded on all 38 expanded histories (reported maximum about 1,573 px/s). The support audit returned zero positive/negative certificates; 143 valid model responses remained unresolved and nine remained invalid. This is a failed assumption and zero certificate coverage, **not** evidence of physical ambiguity. Do not tune a replacement bound on those test histories.

## 3. Focused related-work comparison

| Method family | Relevant established idea | Applicability here |
|---|---|---|
| Set-membership estimation and identifiability | Characterizes all states/parameters/histories consistent with bounded errors and model constraints without assuming a noise distribution. | Direct foundation: map the feasible history set through the event query. A point estimate or small state error does not imply answer identifiability. |
| Reachability | Hamilton–Jacobi methods characterize states that can reach a target under continuous dynamics and bounded disturbances. | Appropriate if adding real acceleration/control constraints; unnecessary for the simple speed-only circle pilot. |
| Task-oriented active perception | Plans perception to improve task completion under a probabilistic belief over semantic propositions. | Supports answer-targeted rather than generic trajectory uncertainty. Probability guarantees cannot be imported without calibrated priors/likelihoods. |
| Controlled/active hypothesis testing | Chooses sensing actions to distinguish hypotheses under observation models; classical results depend on hypotheses/likelihoods and risk assumptions. | Relevant if hypotheses and predictive observation distributions are known. Our finite witness pool is incomplete and unweighted, so expected information gain is not justified. |
| Bounded-error value of information | Sequentially updates feasible sets and can identify redundant measurements under bounded-noise assumptions. | Adapt as conservative set contraction on analytically enumerable cases; never treat finite-witness contraction as global guarantee. |

Primary sources: [Milanese & Vicino, “Optimal estimation theory for dynamic systems with set membership uncertainty: an overview,” Automatica (1991)](https://doi.org/10.1016/0005-1098(91)90134-n); [Fogel & Huang, “On the value of information in system identification—Bounded noise case,” Automatica (1982)](https://doi.org/10.1016/0005-1098(82)90110-8); [Jauberthie, Verdière & Travé-Massuyès, “Set-membership identifiability: definitions and analysis,” IFAC World Congress (2011)](https://skoge.folk.ntnu.no/prost/proceedings/ifac11-proceedings/data/html/papers/1779.pdf); [Mitchell, Bayen & Tomlin, “A Time-Dependent Hamilton–Jacobi Formulation of Reachable Sets for Continuous Dynamic Games,” IEEE TAC (2005)](https://people.eecs.berkeley.edu/~tomlin/papers/journals/mbt05_tac.pdf); [Ghasemi, Bulgur & Topcu, “Task-Oriented Active Perception and Planning in Environments with Partially Known Semantics,” ICML/PMLR (2020)](https://proceedings.mlr.press/v119/ghasemi20a.html); [Nitinawarat, Atia & Veeravalli, “Controlled Sensing for Multihypothesis Testing,” IEEE TAC (2013)](https://doi.org/10.1109/TAC.2013.2261188).

This is not a novelty claim. Established mathematics supplies the components; the open project question is how to use them for answer-level physical identifiability with incomplete visual estimates and separately accounted observation/computation budgets.

## 4. Formal physical model

### State, geometry, observations, and event

Represent two objects as disks in a common calibrated 2D plane. Their centers are \(p_A(t),p_B(t)\in\mathbb R^2\), radii are \(r_A,r_B\ge0\), relative center is \(x(t)=p_A(t)-p_B(t)\), and \(R=r_A+r_B\). Surface separation:

\[
d(t)=\|x(t)\|_2-R.
\]

For public query interval \(W=[T_0,T_1]\), define Yes iff \(\exists t\in W:d(t)\le0\); No iff \(d(t)>0\) for every \(t\in W\). This is a 2D proxy and omits 3D depth, non-circular shape, rotation, deformability, force, and projection uncertainty.

At times \(t_i\), an estimator reports centers \(\hat p_{A,i},\hat p_{B,i}\) with independently justified error radii \(\epsilon_{A,i},\epsilon_{B,i}\). Then relative-position error is bounded by \(e_i=\epsilon_{A,i}+\epsilon_{B,i}\). If geometry is uncertain, use \(r_j\in[r_j^-,r_j^+]\), hence \(R\in[R^-,R^+]\), rather than treating estimated radii as exact.

The primary analytic model is speed-only:

\[
\|\dot p_A(t)-\dot p_B(t)\|_2\le V_{\rm rel}\quad\text{a.e.},
\]

so \(x(t)\) is \(V_{\rm rel}\)-Lipschitz. Existing analytic fixtures use \(V_{\rm rel}=5\) scene-units/time-unit, fixed from the construction and checked against it. **No finite acceleration constraint is imposed in this primary model**; this matches the existing Lipschitz model and permits corners. A separate smooth-motion extension can require \(x\in W^{2,\infty}\) and \(\|\ddot x(t)\|\le A_{\rm rel}\). Independently known object bounds imply \(V_{\rm rel}\le v_A^{\max}+v_B^{\max}\) and \(A_{\rm rel}\le a_A^{\max}+a_B^{\max}\). Piecewise-linear witnesses with corners may violate a finite acceleration bound, so that extension cannot reuse them without smoothing and revalidation. No finite \(A_{\rm rel}\) is established for current rendered videos.

Exact-state fixtures use numeric positions and public construction constraints; labels/trajectories are used only for offline scoring. Visual-state studies need error calibration on separate data. Existing mean tracker errors alone do not justify worst-case bounds.

### Feasible histories and status semantics

For observations \(O=\{(t_i,\hat p_{A,i},\hat p_{B,i},\epsilon_{A,i},\epsilon_{B,i})\}\) and public assumptions \(C=(W,R\text{ or radius intervals},V_{\rm rel},A_{\rm rel}\text{ if used})\), define

\[
\mathcal H(O,C)=\{h=(p_A,p_B): h\text{ satisfies }C\text{ and all measurement sets}\},
\quad
\mathcal A(O,C,Q)=\{Q(h):h\in\mathcal H(O,C)\}.
\]

If \(\mathcal H=\emptyset\), observations and assumptions are inconsistent. If \(\mathcal A\) is a singleton, the event answer is identifiable under this model. If both answers occur, it is demonstrably ambiguous. If an algorithm cannot characterize the sets, the result is computationally unresolved—not an objective physical state. A validated opposing pair proves ambiguity; failure to find one proves nothing.

## 5. Valid physical bounds and verifier correctness

### Positive

Let \(\hat x_i=\hat p_{A,i}-\hat p_{B,i}\). Every true relative center is within \(e_i\) of \(\hat x_i\). Thus

\[
\|\hat x_i\|+e_i\le R
\]

guarantees overlap at that observed time for every state allowed by that measurement. With uncertain radii, require \(\|\hat x_i\|+e_i\le R^-\). This establishes Yes only when the global feasible set is **nonempty**.

### Lipschitz negative

Because distance to the origin is 1-Lipschitz, \(d(t)=\|x(t)\|-R\) is \(V_{\rm rel}\)-Lipschitz. Define observed lower clearance \(c_i=\|\hat x_i\|-e_i-R^+\). Between two observations, use the nearer endpoint:

\[
d(t)\ge \min(c_i,c_{i+1})-V_{\rm rel}\min(t-t_i,t_{i+1}-t).
\]

If the maximum nearest-sample gap over the interval is \(\Delta_i/2\), then \(L_i=\min(c_i,c_{i+1})-V_{\rm rel}\Delta_i/2>0\) certifies no contact on that interval. All intervals and unobserved query boundaries must be covered. The joint-endpoint envelope

\[
\max\{c_i-V_{\rm rel}(t-t_i),\ c_{i+1}-V_{\rm rel}(t_{i+1}-t)\}
\]

may be tighter. The original verifier's simpler bound fails on A3; an independent path-length proof succeeds. A6 also exposes an implementation coverage guard even where one-sided boundary checks can be positive.

### Path-length test

If a trajectory contacts at some \(q\), then for endpoint relative positions \(a,b\) over duration \(\Delta t\),

\[
\operatorname{len}(x)\ge \|a-q\|+\|b-q\|,\quad \|q\|\le R.
\]

Therefore, if a rigorous lower bound on \(\min_{\|q\|\le R}(\|a-q\|+\|b-q\|)\), minus both endpoint error radii, exceeds \(V_{\rm rel}\Delta t\), contact is impossible on that interval. Use \(R^+\) when radii are uncertain and include uncovered boundaries. Stored A3/A6 margins are +0.053932 and +0.188715 under their frozen assumptions. These are existing diagnostic values, not new test results.

For fixed endpoints, contact feasibility in the speed-only model is exactly whether some \(q\) in the disk can be reached through a path of length \(\|a-q\|+\|b-q\|\le V_{\rm rel}\Delta t\). With uncertain observations, latent endpoint positions must jointly satisfy their error balls and all interval constraints. This is a finite union of second-order-cone feasibility problems over possible contact intervals. Solver failure or timeout is not infeasibility.

For fixed endpoints outside the disk, a no-contact path must remain in the **open exterior**. If the straight segment stays strictly outside, the straight-line length is minimal. If it crosses the disk, a shortest closed-exterior detour uses tangents and a boundary arc, but that path touches the boundary and therefore counts as contact here. Exact equality to the detour length does not permit strict no-contact; the budget must be greater to route just outside. Uncertain endpoints make the global obstacle-avoidance feasibility problem nonconvex. A local optimizer's failure is not proof that no such history exists.

### Bound provenance and failure

The density-study speed bound 5 is valid for its analytic fixtures because their trajectories are constructed and checked against that bound. By contrast, the expanded visual verifier's 300 px/s bound was exceeded in all 38 histories (maximum reported about 1,573 px/s), producing zero positive/negative certificates. This establishes failed assumptions and zero certificate coverage, not ambiguity. Do not replace it with the observed test-set maximum. A valid visual bound needs public simulator kinematics plus calibrated camera mapping, or an independent calibration set with a defensible worst-case envelope.

### Required five-outcome wrapper

The current implementation exposes four outcomes: certified positive, certified negative, physically ambiguous, unresolved. A five-outcome API should add inconsistent, but only after proven infeasibility. It should first solve/check nonempty joint consistency over latent observed positions and speed constraints; pairwise checks alone should not be assumed sufficient for a sequence. Required semantics:

1. **Certified positive:** nonempty feasible set, and all feasible histories contact.
2. **Certified negative:** nonempty feasible set, and a sound whole-window bound excludes contact.
3. **Demonstrated ambiguity:** two validated histories with opposite answers.
4. **Computationally unresolved:** consistent inputs, but current methods prove none of the above.
5. **Inconsistent:** joint observation/model infeasibility is established. Malformed inputs are input errors, not physical inconsistency.

The current positive branch runs before global consistency checking, so a wrapper must fix that ordering. This audit does not patch the frozen verifier.

## 6. Reason vs Observe experiment design

### Cases and information access

Freeze up to 12 analytic instances, three in each stratum:

1. positive-identifiable by a robust observed contact;
2. negative-identifiable, unresolved by the fast interval rule but resolvable by stronger geometry;
3. demonstrably ambiguous with exact-checked opposing histories;
4. computationally unresolved, where objective status remains unknown.

These are prospective fixtures, not generated here. Vary nuisance coordinates and event placement while matching initial conditions, endpoints where feasible, error sets and bounds. Do not choose by VLM output.

All methods receive the same initial observations, timestamps, measurement sets, geometry, query interval and independent motion assumptions. Compare: unchanged fast verifier; reasoning-only cascade; observation-only uniform and seeded-random candidate acquisition; existing pairwise witness separation only where validated opposing witnesses are supplied; and one resource-aware policy as a design target. A separate evaluator may use exact fixture histories only to score outcomes. No policy receives hidden trajectories, labels, private event windows or objective answer-set membership. Motion sampling, if included, may use only its declared visible-frame access; disclose if it scans more frames than it returns.

Give each method at most two additional observations. Report observation count and CPU time separately. Current routines are synchronous; a wall-clock limit is a reporting target, not a hard preemption guarantee. Where feasible, enumerate all bounded-error outcomes for an observation; otherwise freeze a small set of extremal outcomes and label that branch finite-diagnostic. Eliminating one supplied witness pair is not global answer-set contraction.

### Metrics and acceptance gates

Report false certificates, sound certificate coverage, validated-ambiguity precision, unresolved count, observations to first sound answer, verifier time, witness-validation time and total computation. Physical cases—not frames or repeated conditions—are units.

Software acceptance gates on tractable cases: zero false certificates against the analytic oracle; no ambiguity without a validated opposing pair; no singleton answer without nonempty feasibility; no solver timeout recoded as infeasibility; equal observation budgets and information access. Do not require the proposed policy to beat a baseline. A tie or failure is a valid result.

## 7. Small CPU-only pilot and resource estimate

**Plan:** at most 12 deterministic analytic fixtures, three per stratum. Begin with exact numeric states. Add bounded visual-state measurements only if a separate calibration source supports their error bounds; this prerequisite is not met. Freeze construction parameters, motion bounds, oracle scope, scoring and stop rules before running algorithms.

**Resources:** existing project Python and standard library; no new package, simulator installation, model, GPU, external API, or dataset transfer. Prior exact path-length reasoning took roughly 0.11–1.31 CPU seconds per case in one eight-case diagnostic. Budget at most 3 CPU-minutes for fixture generation, checks, comparisons and outputs on a similar machine; this is an estimate, not a measured guarantee. Store under a new versioned development path and preserve old hashes.

**Stop if** motion/geometry bounds cannot be derived from the public fixture construction; exact answer strata fail their predeclared construction test; certificate decisions depend on numerical tolerance; ambiguity and unresolved are conflated; or the work would alter the course benchmark. Solver timeout remains unresolved.

## 8. Open questions and next decision

- Can the answer-set oracle remain tractable with uncertain endpoints over many intervals? Contact existence is a union of convex feasibility problems; no-contact requires open-set obstacle avoidance.
- What independent calibration protocol justifies visual center, radius, timestamp and speed bounds?
- How can a real-time system enforce computation limits while current synchronous exact routines are not preemptible?
- Can robust worst-case observation outcomes identify useful acquisitions without a distribution over histories, and how should observation and computation costs be traded?
- What scale makes synthetic motion bounds meaningful beyond the renderer?

**Recommended next step:** review and freeze the 12-fixture CPU pilot, including construction-derived bounds and exact oracle scope. Then implement the nonempty-feasibility precheck in a separate wrapper and validate it on hand-derived analytical cases. Do not launch a larger batch or claim an IGRO contribution before that wrapper reliably distinguishes inconsistent, ambiguous, identifiable and computationally unresolved cases.

## References

1. M. Milanese and A. Vicino. “Optimal estimation theory for dynamic systems with set membership uncertainty: an overview.” *Automatica*, 27, 997–1009, 1991. [DOI](https://doi.org/10.1016/0005-1098(91)90134-n).
2. E. Fogel and Y.-F. Huang. “On the value of information in system identification—Bounded noise case.” *Automatica*, 18(2), 229–238, 1982. [DOI](https://doi.org/10.1016/0005-1098(82)90110-8).
3. C. Jauberthie, N. Verdière, and L. Travé-Massuyès. “Set-membership identifiability: definitions and analysis.” *18th IFAC World Congress*, 2011. [Paper](https://skoge.folk.ntnu.no/prost/proceedings/ifac11-proceedings/data/html/papers/1779.pdf).
4. I. Mitchell, A. M. Bayen, and C. J. Tomlin. “A Time-Dependent Hamilton–Jacobi Formulation of Reachable Sets for Continuous Dynamic Games.” *IEEE Transactions on Automatic Control*, 50(7), 947–957, 2005. [Author PDF](https://people.eecs.berkeley.edu/~tomlin/papers/journals/mbt05_tac.pdf).
5. M. Ghasemi, E. A. Bulgur, and U. Topcu. “Task-Oriented Active Perception and Planning in Environments with Partially Known Semantics.” *Proceedings of ICML / PMLR 119*, 3484–3493, 2020. [PMLR record](https://proceedings.mlr.press/v119/ghasemi20a.html).
6. S. Nitinawarat, G. K. Atia, and V. V. Veeravalli. “Controlled Sensing for Multihypothesis Testing.” *IEEE Transactions on Automatic Control*, 58(10), 2451–2464, 2013. [DOI](https://doi.org/10.1109/TAC.2013.2261188).

## Reproducibility note

This is a static audit. No project code, manifests, raw data or course-final artifact was modified. Geometry-v2 raw inspection was read-only; the frozen parser was applied to original raw strings solely to inspect parser status. No Modal app or new response run was invoked.
