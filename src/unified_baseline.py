"""Isolated cascaded reasoning/observation baseline for frozen diagnostic cases.

This development-only integration layer does not change the core verifier or
any selectors. It uses only saved observations, public physical assumptions,
and previously validated witnesses when deciding. Audit labels are read only
after decisions are produced, for post-hoc scoring.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import time
from fractions import Fraction
from pathlib import Path

from src.answer_identifiability_audit import no_contact_path_length_bound
from src.exact_representation_supplement import (
    F, as_observation, deserialize_witness, exact_verifier, path_at, validate_witness,
)
from src.physical_evidence_verifier import (
    Certificate, Observation, Witness, WitnessPair, _witness_status,
    verify_contact_event,
)
from src.reasoning_vs_observation_experiment import cone_envelope_margin

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "outputs/development/answer_identifiability_audit_v1/audit_results.json"
INTERVENTIONS = ROOT / "outputs/development/reasoning_vs_observation_v1/results.json"
EXACT_SUPPLEMENT = ROOT / "outputs/development/numerical_representation_supplement_v1/results.json"
OUT = ROOT / "outputs/development/unified_baseline_v1"
EXPECTED_INTERVENTION_PROTOCOL_SHA256 = "dd235c2d6703724be6a9af5f70c0080ea706214be1fc1b631812c3fead1e746d"


def _obs_from_row(row):
    return Observation(float(row["t"]), tuple(map(float, row["relative_position"])), (0.0, 0.0),
                       float(row["error_radius"]), 0.0)


def _float_witness(rows):
    return Witness(tuple((float(x["t"]), tuple(map(float, x["relative_position"]))) for x in rows)) if rows else None


def _exact_obs_from_dict(row):
    return as_observation(Fraction(row["timestamp_exact"]),
                          tuple(Fraction(x) for x in row["relative_position_exact"]),
                          Fraction(row["error_radius_exact"]))


def _pair_status(contact, noncontact, observations, assumptions):
    if not contact or not noncontact:
        return False, {"contact": None, "noncontact": None}
    checks = {}
    for name, w in (("contact", contact), ("noncontact", noncontact)):
        ok, event, reason = _witness_status(w, observations, assumptions["window"],
                                            assumptions["radii"][0], assumptions["radii"][1],
                                            assumptions["speed_bound"])
        checks[name] = {"valid": ok, "event": event if ok else None, "reason": reason}
    return all(v["valid"] for v in checks.values()), checks


def _reasoning(observations, assumptions, contact, noncontact):
    """Fixed stronger reasoning: sound certificates plus validated witnesses."""
    t0 = time.perf_counter()
    result = verify_contact_event(observations, assumptions["window"], *assumptions["radii"],
                                  assumptions["speed_bound"])
    verified_ms = (time.perf_counter() - t0) * 1000
    if result.certificate in (Certificate.CERTIFIED_POSITIVE, Certificate.CERTIFIED_NEGATIVE):
        return result.certificate.value, {"verifier_ms": verified_ms, "witness_validation_ms": 0.0,
                "joint_endpoint_min_margin": None, "path_length_no_contact": None,
                "justification": result.reason}

    t0 = time.perf_counter()
    pair_ok, pair_checks = _pair_status(contact, noncontact, observations, assumptions)
    witness_ms = (time.perf_counter() - t0) * 1000
    if pair_ok:
        return Certificate.PHYSICALLY_AMBIGUOUS.value, {
            "verifier_ms": verified_ms, "witness_validation_ms": witness_ms,
            "joint_endpoint_min_margin": None, "path_length_no_contact": None,
            "witness_checks": pair_checks,
            "justification": "Both opposing piecewise-linear histories validate against the same observations and constraints."}

    joint, _ = cone_envelope_margin(observations, assumptions)
    t0 = time.perf_counter()
    no_contact, path_margin, _ = no_contact_path_length_bound(observations, assumptions)
    path_ms = (time.perf_counter() - t0) * 1000
    if no_contact:
        status = Certificate.CERTIFIED_NEGATIVE.value
        why = "Independent continuous-time path-length bound excludes contact over the query window."
    else:
        status = Certificate.UNRESOLVED.value
        why = "Available stronger checks did not establish a unique answer; unresolved is not physical ambiguity."
    return status, {"verifier_ms": verified_ms, "witness_validation_ms": witness_ms,
                    "joint_endpoint_min_margin": joint, "path_length_no_contact": no_contact,
                    "path_length_margin": path_margin, "path_length_ms": path_ms,
                    "justification": why}


def _status_label(status):
    if status == Certificate.CERTIFIED_POSITIVE.value:
        return "YES"
    if status == Certificate.CERTIFIED_NEGATIVE.value:
        return "NO"
    if status == Certificate.PHYSICALLY_AMBIGUOUS.value:
        return "ABSTAIN_AMBIGUOUS"
    return "ABSTAIN_UNRESOLVED"


def _posthoc_classify(status, objective):
    """Scoring only; never called by a decision function."""
    predicted = {Certificate.CERTIFIED_POSITIVE.value: "yes_only",
                 Certificate.CERTIFIED_NEGATIVE.value: "no_only"}.get(status)
    if predicted:
        return "correct_certification" if predicted == objective else "incorrect_certification"
    if status == Certificate.PHYSICALLY_AMBIGUOUS.value and objective == "ambiguous_yes_and_no":
        return "validated_physical_ambiguity"
    return "abstention_or_unresolved"


def _evidence_record_for_intervention(cid, condition, branch, intervention, supplement, source_case):
    exact_rows = [x for x in supplement["results"] if x["case_id"] == cid and x["condition"] == condition]
    if exact_rows:
        return _exact_obs_from_dict(exact_rows[0]["measurement"])
    entry = intervention["conditions"]["C3" if condition.startswith("C3") else condition]
    time_value = F(entry["observation_time"])
    # The saved validated witnesses are exact rationalizations of original floats.
    witness_rows = source_case["contact_witness"] if branch == "contact" else source_case["noncontact_witness"]
    w = deserialize_witness(witness_rows)
    return as_observation(time_value, path_at(w, time_value), F(source_case["observations"][0]["error_radius"]))


def run():
    audit = json.loads(AUDIT.read_text())
    frozen = {x["case"]["case_id"]: x for x in audit["cases"]}
    intervention_results = json.loads(INTERVENTIONS.read_text())
    if intervention_results["protocol_sha256"] != EXPECTED_INTERVENTION_PROTOCOL_SHA256:
        raise RuntimeError("Frozen observation intervention protocol hash mismatch; refusing to run integration baseline.")
    intervention = {x["case_id"]: x for x in intervention_results["cases"]}
    intervention_protocol = json.loads((ROOT / "outputs/development/reasoning_vs_observation_v1/intervention_protocol.json").read_text())
    exact_supplement = json.loads(EXACT_SUPPLEMENT.read_text())
    supplement_hash = __import__("hashlib").sha256(EXACT_SUPPLEMENT.read_bytes()).hexdigest()
    records = []

    for cid in [x["case_id"] for x in json.loads((ROOT / "outputs/development/answer_identifiability_audit_v1/frozen_cases.json").read_text())["cases"]]:
        rec = frozen[cid]
        assumptions = rec["assumptions"]
        observations = tuple(_obs_from_row(x) for x in rec["observations"])
        contact = _float_witness(rec["contact_witness"])
        noncontact = _float_witness(rec["noncontact_witness"])
        t0 = time.perf_counter()
        base = verify_contact_event(observations, assumptions["window"], *assumptions["radii"], assumptions["speed_bound"])
        base_ms = (time.perf_counter() - t0) * 1000
        c0 = {"status": base.certificate.value, "action": _status_label(base.certificate.value),
              "observations": len(observations), "verification_calls": 1,
              "reasoning_runtime_ms": 0.0, "witness_search_runtime_ms": 0.0,
              "total_compute_ms": base_ms, "justification": base.reason,
              "decision_inputs_used": ["observations", "timestamps", "error bounds", "circle radii", "relative-speed bound", "public query window"],
              "remaining_observation_budget": 1, "remaining_compute_budget_ms": 1500.0}

        if base.certificate in (Certificate.CERTIFIED_POSITIVE, Certificate.CERTIFIED_NEGATIVE):
            rstatus, rdetail = base.certificate.value, {"verifier_ms": 0.0, "witness_validation_ms": 0.0,
                "joint_endpoint_min_margin": None, "path_length_no_contact": None,
                "justification": "Fast verifier certified; reasoning-only cascade stops without stronger work."}
            reasoning_calls = 1
        else:
            rstatus, rdetail = _reasoning(observations, assumptions, contact, noncontact)
            reasoning_calls = 2
        reasoning = {"status": rstatus, "action": _status_label(rstatus), "observations": len(observations),
                     "verification_calls": reasoning_calls, "reasoning_runtime_ms": max(0.0, sum(v for k, v in rdetail.items() if k.endswith("_ms") and isinstance(v, (float, int))) - rdetail.get("witness_validation_ms", 0.0)),
                     "witness_search_runtime_ms": 0.0,
                     "witness_validation_runtime_ms": rdetail.get("witness_validation_ms", 0.0),
                     "total_compute_ms": base_ms + sum(v for k, v in rdetail.items() if k.endswith("_ms") and isinstance(v, (float, int))),
                     "decision_inputs_used": ["original observations", "public physical assumptions", "validated witness candidates", "current sound certificates"],
                     "remaining_observation_budget": 1, "remaining_compute_budget_ms": max(0.0, 1500.0 - sum(v for k, v in rdetail.items() if k.endswith("_ms") and isinstance(v, (float, int)))),
                     "details": rdetail}

        methods = {"original_verifier": c0, "reasoning_only": reasoning}
        condition_data = intervention[cid]["conditions"]
        # Observation-only uses one already-frozen C3 observation when a validated
        # opposing pair exists, otherwise the frozen C2 redundant observation.
        use = "C3" if condition_data["C3"].get("branches") else "C2"
        obs_entry = condition_data[use]
        branches = []
        if base.certificate in (Certificate.CERTIFIED_POSITIVE, Certificate.CERTIFIED_NEGATIVE):
            branches.append({"history_branch": "fast_certificate_stop", "status": base.certificate.value,
                             "action": _status_label(base.certificate.value), "added_observations": 0,
                             "remaining_observation_budget": 1,
                             "justification": "The original verifier already supplied a sound certificate; observation acquisition is unnecessary."})
        elif use == "C3" and "branches" in obs_entry:
            for branch_name, branch in obs_entry["branches"].items():
                supp_condition = "C3_noncontact" if branch_name == "noncontact_history" else "C3_contact"
                exact_branch_exists = any(x["case_id"] == cid and x["condition"] == supp_condition for x in exact_supplement["results"])
                if not branch.get("keep_witness_valid") and not exact_branch_exists:
                    branches.append({"history_branch": branch_name, "status": "invalid_intervention",
                                     "action": "ABSTAIN_UNRESOLVED", "added_observations": 0,
                                     "justification": "Frozen diagnostic reports invalid encoding; preserved as failure."})
                    continue
                new_observation = _evidence_record_for_intervention(cid, supp_condition, "noncontact" if "noncontact" in branch_name else "contact",
                                                                      intervention[cid], exact_supplement, rec)
                # Exact representations are fed only to the separate exact evaluator.
                old = [as_observation(F(x.timestamp),
                                      (F(x.object_a[0])-F(x.object_b[0]), F(x.object_a[1])-F(x.object_b[1])),
                                      F(x.error_a)+F(x.error_b)) for x in observations]
                exact_all = sorted(old + [new_observation], key=lambda x: x["t"])
                verify_start = time.perf_counter()
                status = exact_verifier(exact_all, tuple(map(F, assumptions["window"])),
                                        sum((F(x) for x in assumptions["radii"]), Fraction(0)), F(assumptions["speed_bound"]))
                branch_compute_ms = (time.perf_counter() - verify_start) * 1000
                branches.append({"history_branch": branch_name, "status": status,
                                 "action": _status_label(status), "added_observations": 1,
                                 "observation_time_exact": str(new_observation["t"]),
                                 "verification_calls": 1, "total_compute_ms": branch_compute_ms,
                                 "witness_search_runtime_ms": 0.0,
                                 "decision_inputs_used": ["current observation set", "validated opposing witness pair", "public query window", "radii", "speed bound"],
                                 "remaining_observation_budget": 0,
                                 "justification": "Existing C3 witness-separating intervention; exact-rational reevaluation."})
        else:
            # Recreate the frozen C2 rule using exact witness interpolation, then
            # actually reevaluate with the exact-rational verifier. This avoids
            # both label access and binary64 quantization at zero error.
            c2time = F(obs_entry["observation_time"]) if obs_entry.get("observation_time") is not None else None
            cw = deserialize_witness(rec["contact_witness"]) if rec["contact_witness"] else None
            nw = deserialize_witness(rec["noncontact_witness"]) if rec["noncontact_witness"] else None
            if c2time is None or (cw is None and nw is None):
                branches.append({"history_branch": "none", "status": "no_applicable_observation",
                                 "action": "ABSTAIN_UNRESOLVED", "added_observations": 0,
                                 "justification": obs_entry.get("selection_note", "No valid C2 sample.")})
            else:
                if cw is not None and nw is not None:
                    pc, pn = path_at(cw, c2time), path_at(nw, c2time)
                    point = tuple((pc[k] + pn[k]) / 2 for k in range(2))
                else:
                    point = path_at(cw if cw is not None else nw, c2time)
                new_observation = as_observation(c2time, point, F(rec["observations"][0]["error_radius"]))
                old = [as_observation(F(x.timestamp),
                                      (F(x.object_a[0])-F(x.object_b[0]), F(x.object_a[1])-F(x.object_b[1])),
                                      F(x.error_a)+F(x.error_b)) for x in observations]
                exact_all = sorted(old + [new_observation], key=lambda x: x["t"])
                verify_start = time.perf_counter()
                status = exact_verifier(exact_all, tuple(map(F, assumptions["window"])),
                                        sum((F(x) for x in assumptions["radii"]), Fraction(0)), F(assumptions["speed_bound"]))
                branch_compute_ms = (time.perf_counter() - verify_start) * 1000
                branches.append({"history_branch": "shared_or_singleton", "status": status,
                                 "action": _status_label(status), "added_observations": 1,
                                 "observation_time_exact": str(new_observation["t"]),
                                 "verification_calls": 1, "total_compute_ms": branch_compute_ms,
                                 "witness_search_runtime_ms": 0.0,
                                 "decision_inputs_used": ["current observation set", "validated witness candidate", "public query window", "radii", "speed bound"],
                                 "remaining_observation_budget": 0,
                                 "justification": "Frozen C2 rule, reconstructed from validated histories with exact rationals and reevaluated."})
        methods["observation_only"] = {"branches": branches, "observations": len(observations) + (1 if branches and any(b.get("added_observations") for b in branches) else 0),
                                       "verification_calls": 1 + (1 if branches and any(b.get("added_observations") for b in branches) else 0),
                                       "verification_calls_scope": "per realized branch; mutually exclusive counterfactual branches are not summed",
                                       "reasoning_runtime_ms": 0.0, "witness_search_runtime_ms": 0.0,
                                       "total_compute_ms": base_ms + max((b.get("total_compute_ms", 0.0) for b in branches), default=0.0),
                                       "decision_inputs_used": ["current observations", "validated witness candidates", "frozen C2/C3 selection rule", "public physical assumptions"],
                                       "remaining_observation_budget": 0 if any(b.get("added_observations") for b in branches) else 1,
                                       "remaining_compute_budget_ms": 1500.0}

        # Cascaded order: C0 -> C1 if unresolved -> one discriminative observation
        # only after a validated opposing pair -> exact reevaluation -> abstain.
        cstatus = base.certificate.value
        trace = [{"step": "fast_verification", "status": cstatus, "used_observations": 0,
                  "verification_calls": 1, "reason": base.reason}]
        cascade_branches = []
        total_compute = 0.0
        if cstatus in (Certificate.CERTIFIED_POSITIVE.value, Certificate.CERTIFIED_NEGATIVE.value):
            final_status = cstatus
            total_compute = base_ms
            trace.append({"step": "stop_certified", "status": final_status, "reason": "Fast sound certificate; stronger computation and observation unnecessary."})
        else:
            trace.append({"step": "strong_reasoning", "status": rstatus, "details": rdetail,
                          "reason": "Fast verifier unresolved; spend remaining compute allowance on fixed stronger checks."})
            total_compute += reasoning["total_compute_ms"] or 0.0
            final_status = rstatus
            if rstatus == Certificate.PHYSICALLY_AMBIGUOUS.value and use == "C3" and "branches" in obs_entry:
                trace.append({"step": "acquire_discriminative_observation", "status": "branched_on_observed_measurement",
                              "reason": "A validated opposing pair exists and frozen C3 rule supplies a time; branch outcomes are post-hoc witness-consistent measurements."})
                cascade_branches = branches
                for b in cascade_branches:
                    # Re-evaluate with exact verifier; unresolved means abstain.
                    b["cascade_final_action"] = b["action"] if b["status"] in (Certificate.CERTIFIED_POSITIVE.value, Certificate.CERTIFIED_NEGATIVE.value) else "ABSTAIN_UNRESOLVED"
                total_compute += max((b.get("total_compute_ms", 0.0) for b in cascade_branches), default=0.0)
                trace.append({"step": "reevaluate_and_fallback", "status": "branch_results_recorded",
                              "reason": "Certificate accepted if sound; otherwise abstain. Pair elimination alone is not global identifiability."})
                final_status = "branch_dependent"
            elif rstatus == Certificate.PHYSICALLY_AMBIGUOUS.value:
                trace.append({"step": "fallback", "status": "ABSTAIN_AMBIGUOUS", "reason": "No qualifying frozen discriminative observation under the C3 eligibility rule."})
            elif rstatus == Certificate.UNRESOLVED.value:
                final_status = Certificate.UNRESOLVED.value
                trace.append({"step": "fallback", "status": "ABSTAIN_UNRESOLVED", "reason": "No validated ambiguity proof or unique-answer certificate; do not infer ambiguity from unresolved."})
            else:
                trace.append({"step": "stop_certified", "status": rstatus, "reason": "Stronger reasoning certified an answer."})
        cascade = {"status": final_status, "action": "BRANCH_OUTCOMES_RECORDED" if final_status == "branch_dependent" else _status_label(final_status),
                   "branches_after_observation": cascade_branches,
                   "trace": trace, "observations": len(observations) + (1 if cascade_branches and any(x.get("added_observations") for x in cascade_branches) else 0),
                   "verification_calls": 1 + (1 if cstatus == Certificate.UNRESOLVED.value else 0) + (1 if cascade_branches and any(x.get("added_observations") for x in cascade_branches) else 0),
                   "verification_calls_scope": "per realized branch; mutually exclusive counterfactual branches are not summed",
                   "reasoning_runtime_ms": reasoning["reasoning_runtime_ms"] if cstatus == Certificate.UNRESOLVED.value else 0.0,
                   "witness_search_runtime_ms": reasoning["witness_search_runtime_ms"] if cstatus == Certificate.UNRESOLVED.value else 0.0,
                   "total_compute_ms": total_compute,
                   "decision_inputs_used": ["current observations", "public physical assumptions", "current certificate", "validated witnesses", "frozen C3 rule"],
                   "remaining_observation_budget": 0 if cascade_branches and any(x.get("added_observations") for x in cascade_branches) else 1,
                   "remaining_compute_budget_ms": max(0.0, 1500.0-total_compute)}
        methods["cascaded"] = cascade

        objective = rec["objective_identifiability_audit"]  # opened only for post-hoc scoring
        objective_key = {"yes_identifiable_by_sound_positive_certificate": "yes_only",
                         "no_identifiable_by_sound_negative_certificate": "no_only",
                         "no_identifiable_by_pairwise_path_length_bound": "no_only",
                         "both_answers_feasible_proven": "ambiguous_yes_and_no"}.get(objective, "unknown")
        for item in methods.values():
            if "status" in item:
                item["posthoc_scoring"] = ("branch_results_scored_individually" if item["status"] == "branch_dependent"
                                            else _posthoc_classify(item["status"], objective_key))
        records.append({"case_id": cid, "baseline_observation_count": len(observations),
                        "posthoc_objective_class": objective_key, "methods": methods})

    payload = {"experiment_id": "unified-reasoning-observation-baseline-v1",
               "status": "development_integration_test_only",
               "decision_inputs": "saved observations, timestamps, error bounds, radii, speed bound, public query window, current certificates, validated witnesses; objective labels excluded until post-hoc scoring",
               "resources": {"added_observation_budget": 1, "per_case_computation_budget_ms": 1500.0,
                             "computation_budget_is_hard_wall_limit": False,
                             "note": "Reported runtimes are observational; Python execution is not preempted at the budget boundary."},
               "frozen_intervention_protocol_sha256": intervention_results["protocol_sha256"],
               "exact_rational_supplement_sha256": supplement_hash,
               "cases": records}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.json").write_text(json.dumps(payload, indent=2) + "\n")
    with (OUT / "case_comparison.csv").open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["case_id", "posthoc_objective_class", "original_status", "reasoning_only_status",
                         "observation_only_branch_statuses", "cascaded_status", "cascaded_action",
                         "baseline_observations", "cascaded_observations", "cascaded_verification_calls",
                         "cascaded_reasoning_ms", "cascaded_witness_search_ms", "cascaded_total_compute_ms"])
        for case in records:
            methods = case["methods"]
            obs_branches = methods["observation_only"]["branches"]
            writer.writerow([case["case_id"], case["posthoc_objective_class"],
                             methods["original_verifier"]["status"], methods["reasoning_only"]["status"],
                             ";".join(f"{b['history_branch']}={b['status']}" for b in obs_branches),
                             methods["cascaded"]["status"], methods["cascaded"]["action"],
                             case["baseline_observation_count"], methods["cascaded"]["observations"],
                             methods["cascaded"]["verification_calls"], methods["cascaded"]["reasoning_runtime_ms"],
                             methods["cascaded"]["witness_search_runtime_ms"], methods["cascaded"]["total_compute_ms"]])
    print(json.dumps({"output": str(OUT / "results.json"), "cases": len(records),
                      "summary": [{"case_id": x["case_id"], "original": x["methods"]["original_verifier"]["status"],
                                  "reasoning": x["methods"]["reasoning_only"]["status"],
                                  "cascade": x["methods"]["cascaded"]["status"],
                                  "cascade_observations": x["methods"]["cascaded"]["observations"]} for x in records]}, indent=2))


if __name__ == "__main__":
    run()
