"""Minimal development IGRO policy with a finite opposing-history conflict graph.

This is an isolated prototype. It reuses the frozen verifier, path-length
reasoning helper, exact-rational witness validation, and frozen candidate times.
Finite witness coverage is never treated as complete feasible-history coverage.
"""
from __future__ import annotations

import csv
import json
import math
import time
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Iterable

from src.exact_representation_supplement import (
    F, as_observation, deserialize_witness, exact_verifier, path_at,
    validate_witness as validate_exact_witness,
)
from src.physical_evidence_verifier import (
    Certificate, Observation, Witness, WitnessPair, _witness_status,
    verify_contact_event,
)
from src.unified_baseline import _float_witness, _reasoning

ROOT = Path(__file__).resolve().parents[1]
AUDIT_FILE = ROOT / "outputs/development/answer_identifiability_audit_v1/audit_results.json"
FROZEN_CASES_FILE = ROOT / "outputs/development/answer_identifiability_audit_v1/frozen_cases.json"
CASCADE_FILE = ROOT / "outputs/development/unified_baseline_v1/results.json"
INTERVENTION_FILE = ROOT / "outputs/development/reasoning_vs_observation_v1/results.json"
SUPPLEMENT_FILE = ROOT / "outputs/development/numerical_representation_supplement_v1/results.json"
OUT = ROOT / "outputs/development/igro_conflict_policy_v1"
PROTOCOL_SHA256 = "dd235c2d6703724be6a9af5f70c0080ea706214be1fc1b631812c3fead1e746d"
DEFAULT_COMPUTE_BUDGET_MS = 1500.0  # development soft allowance; not preemptive


@dataclass(frozen=True)
class History:
    history_id: str
    answer: str
    witness: tuple[tuple[Fraction, tuple[Fraction, Fraction]], ...]


def _as_history(history_id: str, answer: str, rows) -> History:
    return History(history_id, answer, tuple((F(r["t"]), tuple(F(v) for v in r["relative_position"])) for r in rows))


def _position_at(history: History, t: Fraction) -> tuple[Fraction, Fraction]:
    return path_at(history.witness, t)


def _circle_intersections(c1, r1, c2, r2, tol=1e-12):
    """Floating-point arrangement vertices; near-degenerate cases flagged by caller."""
    x1, y1 = c1; x2, y2 = c2
    dx, dy = x2-x1, y2-y1
    d = math.hypot(dx, dy)
    if d <= tol or d > r1+r2+tol or d < abs(r1-r2)-tol:
        return []
    a = (r1*r1-r2*r2+d*d)/(2*d)
    h2 = r1*r1-a*a
    if h2 < -tol:
        return []
    h = math.sqrt(max(0.0, h2))
    xm, ym = x1+a*dx/d, y1+a*dy/d
    rx, ry = -dy*h/d, dx*h/d
    pts = [(xm+rx, ym+ry)]
    if h > tol:
        pts.append((xm-rx, ym-ry))
    return pts


def _arrangement_candidates(disks):
    """Finite candidate outcomes for maximum disk-membership graph weight.

    For a finite family of closed disks, the active-node subset is constant in
    each arrangement face. A maximum of the nonnegative edge count is attained
    at an arrangement vertex, or in a nested/no-vertex component represented by
    a disk center. A tiny numeric tolerance is used conservatively (extra active
    disks may increase, never decrease, the returned worst-case edge bound).
    """
    candidates = [d["center"] for d in disks]
    for i, a in enumerate(disks):
        for b in disks[i+1:]:
            candidates.extend(_circle_intersections(a["center"], a["radius"],
                                                    b["center"], b["radius"]))
    if not candidates:
        candidates = [(0.0, 0.0)]
    return candidates


def graph_at_time(contact_histories: Iterable[History], noncontact_histories: Iterable[History],
                  t: Fraction, relative_error: Fraction) -> dict:
    """Build the witness conflict graph for one candidate observation time."""
    left, right = tuple(contact_histories), tuple(noncontact_histories)
    disks = []
    for h in (*left, *right):
        p = _position_at(h, t)
        disks.append({"id": h.history_id, "answer": h.answer,
                      "center_exact": [f"{x.numerator}/{x.denominator}" for x in p],
                      "center": (float(p[0]), float(p[1])), "radius": float(relative_error)})
    edges = [(a.history_id, b.history_id) for a in left for b in right]
    id_to_ix = {d["id"]: i for i, d in enumerate(disks)}
    separated = []
    for a in left:
        pa = _position_at(a, t)
        for b in right:
            pb = _position_at(b, t)
            dx, dy = pa[0]-pb[0], pa[1]-pb[1]
            if dx*dx+dy*dy > (2*relative_error)**2:
                separated.append((a.history_id, b.history_id))
    sound_overlap_edge_upper_bound = len(edges) - len(separated)

    worst = -1
    worst_active = []
    candidate_count = 0
    for y in _arrangement_candidates(disks):
        candidate_count += 1
        active = {d["id"] for d in disks
                  if math.dist(y, d["center"]) <= d["radius"] + 1e-10}
        score = sum(1 for a, b in edges if a in active and b in active)
        if score > worst:
            worst, worst_active = score, sorted(active)
    return {
        "time_exact": f"{t.numerator}/{t.denominator}",
        "contact_history_count": len(left), "noncontact_history_count": len(right),
        "initial_conflict_edges": len(edges),
        "guaranteed_pairwise_separated_edges": len(separated),
        "separated_edges": [list(e) for e in separated],
        "worst_case_remaining_conflict_edges": max(0, worst),
        "sound_upper_bound_remaining_conflict_edges": sound_overlap_edge_upper_bound,
        "worst_case_active_histories": worst_active,
        "outcome_arrangement_candidate_count": candidate_count,
        "coverage_scope": "validated finite witness set only; not full feasible-history coverage",
        "uses_float_geometry_for_worst_case_arrangement": True,
        "pairwise_separation_uses_exact_rational_squared_distance": True,
    }


def _load_observations(rows):
    return tuple(Observation(float(r["t"]), tuple(map(float, r["relative_position"])), (0.0, 0.0),
                             float(r["error_radius"]), 0.0) for r in rows)


def _valid_history(rows, answer, history_id, obs, assumptions):
    if not rows:
        return None, {"valid": False, "reason": "no candidate history supplied"}
    w_float = _float_witness(rows)
    ok, event, reason = _witness_status(w_float, obs, assumptions["window"],
                                         assumptions["radii"][0], assumptions["radii"][1],
                                         assumptions["speed_bound"])
    return (_as_history(history_id, answer, rows) if ok else None,
            {"valid": ok, "event": event if ok else None, "reason": reason})


def _candidate_times(histories, original_observations):
    existing = {F(o.timestamp) for o in original_observations}
    knots = sorted({t for h in histories for t, _ in h.witness})
    return [t for t in knots if t not in existing]


def _select_graph_time(contact_histories, noncontact_histories, times, eps):
    initial_edges = len(contact_histories) * len(noncontact_histories)
    summaries = [graph_at_time(contact_histories, noncontact_histories, t, eps) for t in times]
    improving = [x for x in summaries if x["worst_case_remaining_conflict_edges"] < initial_edges]
    if not improving:
        return None, summaries, "no candidate time guarantees any conflict-edge reduction in the finite graph"
    # Transparent engineering rule: minimize worst-case residual edges, then
    # maximize guaranteed separated edges, then choose earliest time.
    chosen = min(improving, key=lambda x: (x["worst_case_remaining_conflict_edges"],
                                           -x["guaranteed_pairwise_separated_edges"],
                                           Fraction(x["time_exact"])))
    one_pair_reduces_to_existing_selector = initial_edges == 1
    return chosen, summaries, ("one opposing pair: graph rule reduces to the existing pairwise selector"
                               if one_pair_reduces_to_existing_selector else "multi-history conflict-graph selection")


def _exact_observations(obs):
    return [as_observation(F(o.timestamp),
                           (F(o.object_a[0])-F(o.object_b[0]), F(o.object_a[1])-F(o.object_b[1])),
                           F(o.error_a)+F(o.error_b)) for o in obs]


def _branch_measurement(history: History, t: Fraction, eps: Fraction):
    return as_observation(t, _position_at(history, t), eps)


def run(compute_budget_ms=DEFAULT_COMPUTE_BUDGET_MS):
    audit = json.loads(AUDIT_FILE.read_text())
    audit_rows = {r["case"]["case_id"]: r for r in audit["cases"]}
    frozen = json.loads(FROZEN_CASES_FILE.read_text())
    cascade = json.loads(CASCADE_FILE.read_text())
    intervention = json.loads(INTERVENTION_FILE.read_text())
    supplement = json.loads(SUPPLEMENT_FILE.read_text())
    if intervention["protocol_sha256"] != PROTOCOL_SHA256:
        raise RuntimeError("Frozen intervention protocol hash mismatch")
    frozen_order = [r["case_id"] for r in frozen["cases"]]
    cascade_rows = {r["case_id"]: r for r in cascade["cases"]}
    interventions = {r["case_id"]: r for r in intervention["cases"]}
    supplement_rows = {(r["case_id"], r["condition"]): r for r in supplement["results"]}
    results = []

    for cid in frozen_order:
        rec = audit_rows[cid]
        assumptions = rec["assumptions"]
        obs = _load_observations(rec["observations"])
        witness_validation_start = time.perf_counter()
        contact, contact_check = _valid_history(rec["contact_witness"], "contact", f"{cid}:C0", obs, assumptions)
        noncontact, noncontact_check = _valid_history(rec["noncontact_witness"], "non_contact", f"{cid}:N0", obs, assumptions)
        witness_validation_ms = (time.perf_counter()-witness_validation_start)*1000
        c0_start = time.perf_counter()
        c0 = verify_contact_event(obs, assumptions["window"], *assumptions["radii"], assumptions["speed_bound"])
        c0_ms = (time.perf_counter()-c0_start)*1000
        feasible_exists = contact is not None or noncontact is not None
        trace = [{"step": "fast_verification", "status": c0.certificate.value,
                  "available_information": ["observations", "timestamps", "error bounds", "radii", "relative-speed bound", "public query interval"],
                  "feasibility_witnesses": {"contact": contact_check, "noncontact": noncontact_check},
                  "justification": c0.reason}]
        record = {"case_id": cid, "observations_before": len(obs), "observation_budget": 1,
                  "compute_budget_ms_soft": compute_budget_ms,
                  "initial_certificate": c0.certificate.value,
                  "nonempty_feasibility_established": feasible_exists,
                  "validated_witnesses": {"contact": contact_check, "noncontact": noncontact_check},
                  "resource_usage": {"verification_calls": 1, "reasoning_runtime_ms": 0.0,
                                     "witness_search_runtime_ms": 0.0, "witness_validation_runtime_ms": witness_validation_ms,
                                     "total_compute_ms": c0_ms+witness_validation_ms, "observations_acquired": 0,
                                     "remaining_observation_budget": 1,
                                     "remaining_compute_budget_ms": max(0.0, compute_budget_ms-c0_ms-witness_validation_ms)},
                  "trace": trace}

        cert_conflict = ((c0.certificate == Certificate.CERTIFIED_POSITIVE and noncontact is not None)
                         or (c0.certificate == Certificate.CERTIFIED_NEGATIVE and contact is not None)
                         or (contact is not None and contact_check.get("event") is not True)
                         or (noncontact is not None and noncontact_check.get("event") is not False))
        if cert_conflict:
            record["status"] = "inconsistent_observations_or_assumptions"
            record["decision"] = "STOP_INCONSISTENT"
            record["trace"].append({"step": "consistency_guard", "status": record["status"],
                                    "justification": "A sound certificate conflicts with a validated feasible witness; do not report an answer or ambiguity."})
            results.append(record)
            continue

        if c0.certificate in (Certificate.CERTIFIED_POSITIVE, Certificate.CERTIFIED_NEGATIVE) and feasible_exists:
            record["status"] = c0.certificate.value
            record["decision"] = "CERTIFIED_ANSWER"
            record["trace"].append({"step": "stop", "status": record["status"],
                                    "justification": "Sound certificate and at least one independently validated feasible history."})
            results.append(record)
            continue

        if contact is not None and noncontact is not None:
            record["status"] = Certificate.PHYSICALLY_AMBIGUOUS.value
            record["decision"] = "PROVEN_CURRENT_EVIDENCE_AMBIGUITY"
            record["trace"].append({"step": "ambiguity_witnesses", "status": record["status"],
                                    "available_information": ["two opposing histories validated against the same observations and constraints"],
                                    "justification": "Both answer classes have a feasible witness; do not spend same-evidence reasoning to prove uniqueness."})
            all_histories = (contact, noncontact)
            graph_start = time.perf_counter()
            times = _candidate_times(all_histories, obs)
            eps = max(F(r["error_radius"]) for r in rec["observations"])
            chosen, graph_summaries, selector_note = _select_graph_time([contact], [noncontact], times, eps)
            graph_ms = (time.perf_counter()-graph_start)*1000
            record["resource_usage"]["conflict_graph_runtime_ms"] = graph_ms
            record["resource_usage"]["total_compute_ms"] += graph_ms
            record["resource_usage"]["remaining_compute_budget_ms"] = max(0.0, compute_budget_ms-record["resource_usage"]["total_compute_ms"])
            record["conflict_graph"] = {"candidate_times": graph_summaries,
                                        "selected_time": chosen,
                                        "selector_note": selector_note,
                                        "coverage_scope": "finite validated witness set only"}
            if (chosen is None or record["resource_usage"]["remaining_observation_budget"] < 1
                    or record["resource_usage"]["remaining_compute_budget_ms"] <= 0):
                record["trace"].append({"step": "no_observation", "status": record["status"],
                                        "justification": (selector_note if chosen is None else
                                                          "Remaining computation budget is exhausted; preserve the proven ambiguity and do not begin an observation whose result cannot be reevaluated.")})
                results.append(record)
                continue

            query_time = Fraction(chosen["time_exact"])
            record["trace"].append({"step": "acquire_candidate_observation", "status": "candidate_level_progress",
                                    "time_exact": chosen["time_exact"],
                                    "available_information": ["validated finite witness graph", "bounded relative measurement error", "frozen candidate timestamps"],
                                    "guaranteed_pairwise_separated_edges": chosen["guaranteed_pairwise_separated_edges"],
                                    "worst_case_remaining_conflict_edges": chosen["worst_case_remaining_conflict_edges"],
                                    "justification": "Observation selected for guaranteed contraction of the finite witness conflict graph; not a global identifiability claim."})
            record["resource_usage"]["observations_acquired"] = 1
            record["resource_usage"]["remaining_observation_budget"] = 0
            branch_results = []
            old_exact = _exact_observations(obs)
            for h in (contact, noncontact):
                new_obs = _branch_measurement(h, query_time, eps)
                updated = sorted(old_exact+[new_obs], key=lambda x: x["t"])
                t0 = time.perf_counter()
                status = exact_verifier(updated, tuple(map(F, assumptions["window"])),
                                        sum((F(x) for x in assumptions["radii"]), Fraction(0)), F(assumptions["speed_bound"]))
                ms = (time.perf_counter()-t0)*1000
                witness_start = time.perf_counter()
                new_contact = validate_exact_witness(contact.witness, updated, tuple(map(F, assumptions["window"])),
                                                     sum((F(x) for x in assumptions["radii"]), Fraction(0)), F(assumptions["speed_bound"]))[0]
                new_noncontact = validate_exact_witness(noncontact.witness, updated, tuple(map(F, assumptions["window"])),
                                                        sum((F(x) for x in assumptions["radii"]), Fraction(0)), F(assumptions["speed_bound"]))[0]
                branch_witness_ms = (time.perf_counter()-witness_start)*1000
                remaining_edges = int(new_contact and new_noncontact)
                inconsistent = ((status == Certificate.CERTIFIED_POSITIVE.value and new_noncontact)
                                or (status == Certificate.CERTIFIED_NEGATIVE.value and new_contact))
                matching_feasibility = ((status == Certificate.CERTIFIED_POSITIVE.value and new_contact)
                                        or (status == Certificate.CERTIFIED_NEGATIVE.value and new_noncontact))
                if inconsistent:
                    branch_status, branch_decision = "inconsistent_observations_or_assumptions", "INCONSISTENT_OBSERVATIONS_OR_ASSUMPTIONS"
                elif status in (Certificate.CERTIFIED_POSITIVE.value, Certificate.CERTIFIED_NEGATIVE.value) and not matching_feasibility:
                    branch_status, branch_decision = Certificate.UNRESOLVED.value, "COMPUTATIONALLY_UNRESOLVED"
                elif matching_feasibility:
                    branch_status, branch_decision = status, "CERTIFIED_ANSWER"
                elif remaining_edges:
                    branch_status, branch_decision = Certificate.PHYSICALLY_AMBIGUOUS.value, "PROVEN_CURRENT_EVIDENCE_AMBIGUITY"
                else:
                    branch_status, branch_decision = Certificate.UNRESOLVED.value, "COMPUTATIONALLY_UNRESOLVED"
                branch_results.append({"realized_candidate_history": h.history_id,
                                       "status": branch_status,
                                       "decision": branch_decision,
                                       "remaining_validated_contact_witness": new_contact,
                                       "remaining_validated_noncontact_witness": new_noncontact,
                                       "remaining_conflict_edges": remaining_edges,
                                       "global_answer_identification_proven": branch_decision == "CERTIFIED_ANSWER",
                                       "verification_ms": ms, "witness_validation_ms": branch_witness_ms,
                                       "computation_ms": ms+branch_witness_ms})
                record["resource_usage"]["verification_calls"] += 1
                record["resource_usage"]["witness_validation_runtime_ms"] += branch_witness_ms
                record["resource_usage"]["total_compute_ms"] += ms+branch_witness_ms
            record["branch_results"] = branch_results
            record["trace"].append({"step": "reevaluate_after_observation", "status": "branch_specific_results",
                                    "justification": "Outcomes are counterfactual measurements on validated histories; unresolved branches remain unresolved, and candidate-pair elimination is not complete-set proof."})
            record["status"] = "branch_specific_after_observation"
            record["decision"] = "POST_OBSERVATION_BRANCH_ANALYSIS"
            results.append(record)
            continue

        # No opposing witness pair: stronger existing reasoning is eligible.
        before = record["status"] if record.get("status") else Certificate.UNRESOLVED.value
        if record["resource_usage"]["remaining_compute_budget_ms"] <= 0:
            record["status"] = before
            record["decision"] = "RESOURCE_EXHAUSTED_PRESERVE_LAST_SOUND_STATUS"
            results.append(record)
            continue
        reason_start = time.perf_counter()
        cstatus, details = _reasoning(obs, assumptions, _float_witness(rec["contact_witness"]),
                                      _float_witness(rec["noncontact_witness"]))
        reasoning_ms = (time.perf_counter()-reason_start)*1000
        record["resource_usage"]["verification_calls"] += 1
        record["resource_usage"]["reasoning_runtime_ms"] = max(0.0, sum(v for k,v in details.items() if k.endswith("_ms") and isinstance(v,(float,int))) - details.get("witness_validation_ms",0.0))
        record["resource_usage"]["witness_validation_runtime_ms"] = details.get("witness_validation_ms",0.0)
        record["resource_usage"]["total_compute_ms"] += reasoning_ms
        record["resource_usage"]["remaining_compute_budget_ms"] = max(0.0, compute_budget_ms-record["resource_usage"]["total_compute_ms"])
        record["stronger_reasoning"] = {"status": cstatus, "details": details}
        record["trace"].append({"step": "stronger_reasoning", "status": cstatus,
                                "available_information": ["original observations", "public physical assumptions", "validated witness candidates", "current sound certificate"],
                                "justification": details["justification"]})
        if record["resource_usage"]["total_compute_ms"] > compute_budget_ms:
            record["trace"].append({"step": "budget_notice", "status": "SOFT_BUDGET_EXCEEDED_AFTER_STAGE",
                                    "justification": "The prototype measures but cannot preempt this legacy synchronous computation."})
        record["status"] = cstatus
        if cstatus == Certificate.PHYSICALLY_AMBIGUOUS.value:
            record["decision"] = "PROVEN_CURRENT_EVIDENCE_AMBIGUITY"
        elif cstatus in (Certificate.CERTIFIED_POSITIVE.value, Certificate.CERTIFIED_NEGATIVE.value) and feasible_exists:
            record["decision"] = "CERTIFIED_ANSWER"
        else:
            if cstatus in (Certificate.CERTIFIED_POSITIVE.value, Certificate.CERTIFIED_NEGATIVE.value):
                record["status"] = Certificate.UNRESOLVED.value
                record["trace"].append({"step": "feasibility_gate", "status": "computationally_unresolved",
                                        "justification": "Certificate exists but no nonempty feasible-history witness was established."})
            record["decision"] = "COMPUTATIONALLY_UNRESOLVED"
        results.append(record)

    baseline_by_id = {x["case_id"]: x for x in cascade["cases"]}
    for row in results:
        row["frozen_cascade"] = baseline_by_id[row["case_id"]]["methods"]["cascaded"]
        row["frozen_cascade_status"] = row["frozen_cascade"]["status"]
        # Ground-truth identifiability is attached only after decisions for scoring.
        row["posthoc_objective_class"] = audit_rows[row["case_id"]]["objective_identifiability_audit"]

    OUT.mkdir(parents=True, exist_ok=True)
    payload = {"experiment_id": "igro-finite-conflict-graph-policy-v1",
               "status": "development_comparison_only",
               "resource_preference": "engineering ordering, not mathematically optimal: fast certified answer; validated opposing witnesses; candidate-level conflict reduction; otherwise existing stronger reasoning; abstain/preserve last sound status on resource exhaustion",
               "compute_budget_ms": compute_budget_ms, "compute_budget_enforced": False,
               "observation_budget": 1,
               "candidate_observations": "union of validated witness knots not already observed; exact rational times and positions",
               "frozen_protocol_sha256": intervention["protocol_sha256"],
               "scope_warning": "finite witness-set results are not complete feasible-history results",
               "cases": results}
    (OUT/"results.json").write_text(json.dumps(payload, indent=2)+"\n")
    with (OUT/"case_comparison.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["case_id","prototype_status","decision","cascade_status","posthoc_objective_class","observations_acquired","verification_calls","reasoning_ms","witness_validation_ms","total_compute_ms","conflict_edges_initial","selected_guaranteed_separated_edges","selected_worst_remaining_edges","global_identifiability_proven_after_observation"])
        for x in results:
            selected=x.get("conflict_graph",{}).get("selected_time")
            branch_identified=any(b["global_answer_identification_proven"] for b in x.get("branch_results",[]))
            w.writerow([x["case_id"],x["status"],x["decision"],x["frozen_cascade_status"],x["posthoc_objective_class"],
                        x["resource_usage"]["observations_acquired"],x["resource_usage"]["verification_calls"],
                        x["resource_usage"]["reasoning_runtime_ms"],x["resource_usage"]["witness_validation_runtime_ms"],
                        x["resource_usage"]["total_compute_ms"],selected["initial_conflict_edges"] if selected else 0,
                        selected["guaranteed_pairwise_separated_edges"] if selected else 0,
                        selected["worst_case_remaining_conflict_edges"] if selected else 0,branch_identified])
    print(json.dumps({"output": str(OUT/"results.json"),
                      "summary": [{"case_id":x["case_id"],"prototype":x["status"],"cascade":x["frozen_cascade_status"],
                                   "observation":(x.get("conflict_graph",{}).get("selected_time") or {}).get("time_exact"),
                                   "conflict_reduction":(x.get("conflict_graph",{}).get("selected_time") or {}).get("guaranteed_pairwise_separated_edges",0)} for x in results]},indent=2))


if __name__ == "__main__":
    run()
