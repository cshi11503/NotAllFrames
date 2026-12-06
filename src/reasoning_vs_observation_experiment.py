"""Run the frozen post-hoc reasoning-versus-observation diagnostic.

Only saved observations, physical assumptions, and already validated witness
paths are used. Added C2/C3 observations are counterfactual measurements on
those witness paths; no simulator labels or hidden trajectories are loaded.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import time
from pathlib import Path

from src.answer_identifiability_audit import (
    AUDIT_DIR, interp_witness,
    no_contact_path_length_bound,
)
from src.physical_evidence_verifier import (
    Certificate, Observation, Witness, WitnessPair, _witness_status,
    verify_contact_event,
)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/development/reasoning_vs_observation_v1"
PROTOCOL = OUT / "intervention_protocol.json"
EXPECTED_PROTOCOL_SHA256 = "dd235c2d6703724be6a9af5f70c0080ea706214be1fc1b631812c3fead1e746d"


def load_witness(rows):
    return Witness(tuple((float(row["t"]), tuple(map(float, row["relative_position"]))) for row in rows))


def witness_separation(a: Witness, b: Witness, t: float) -> float:
    pa, pb = witness_position(a, t), witness_position(b, t)
    return math.dist(pa, pb)


def witness_position(witness: Witness, t: float):
    """Return stored knot coordinates exactly when sampling at a witness knot."""
    for tk, p in witness.knots:
        if t == tk:
            return p
    return interp_witness(witness,t)


def observation_at(t: float, p: tuple[float, float], template: Observation) -> Observation:
    return Observation(t, p, (0.0, 0.0), template.error_a, template.error_b)


def cone_envelope_margin(observations, assumptions):
    """Minimum of max(c_i-Vx, c_j-V(dt-x)) over each sample interval."""
    V = assumptions["speed_bound"]
    R = sum(assumptions["radii"])
    margins = []
    per_interval = []
    for i, (left, right) in enumerate(zip(observations, observations[1:])):
        dt = right.timestamp - left.timestamp
        c0 = math.dist(left.object_a, left.object_b) - R - left.error_a - left.error_b
        c1 = math.dist(right.object_a, right.object_b) - R - right.error_a - right.error_b
        if V == 0:
            value = min(c0, c1)
        else:
            cross = (c0 - c1 + V * dt) / (2 * V)
            candidates = [0.0, dt]
            if 0 <= cross <= dt:
                candidates.append(cross)
            value = min(max(c0 - V*x, c1 - V*(dt-x)) for x in candidates)
        margins.append(value)
        per_interval.append({"index": i, "margin": value, "c_left": c0, "c_right": c1, "dt": dt})
    # One-sided Lipschitz bounds for unobserved window boundaries.
    t0, t1 = assumptions["window"]
    if observations[0].timestamp > t0:
        o = observations[0]
        c = math.dist(o.object_a, o.object_b) - R - o.error_a - o.error_b
        gap = o.timestamp - t0
        val = c - V * gap
        margins.append(val); per_interval.append({"kind": "leading_boundary", "margin": val, "gap": gap})
    if observations[-1].timestamp < t1:
        o = observations[-1]
        c = math.dist(o.object_a, o.object_b) - R - o.error_a - o.error_b
        gap = t1 - o.timestamp
        val = c - V * gap
        margins.append(val); per_interval.append({"kind": "trailing_boundary", "margin": val, "gap": gap})
    return min(margins) if margins else None, per_interval


def select_c2(case, observations, contact, noncontact):
    times = [o.timestamp for o in observations]
    epsilon = observations[0].error_a + observations[0].error_b
    if contact is not None and noncontact is not None:
        knots = sorted({t for t, _ in contact.knots} | {t for t, _ in noncontact.knots})
        candidates = [(a+b)/2 for a,b in zip(knots,knots[1:]) if not any(abs((a+b)/2-t)<1e-12 for t in times)]
        if not candidates:
            return None, "no interior candidate midpoint"
        ranked = sorted((witness_separation(contact,noncontact,t),t) for t in candidates)
        separation,t = ranked[0]
        if separation > 2*epsilon + 1e-12:
            return None, f"minimum candidate separation {separation:.9g} exceeds 2epsilon"
        pc,pn=witness_position(contact,t),witness_position(noncontact,t)
        y=((pc[0]+pn[0])/2,(pc[1]+pn[1])/2)
        return {"time":t,"separation":separation,"observation":observation_at(t,y,observations[0]),
                "kind":"shared_midpoint_measurement"}, "selected earliest-minimum-overlap candidate"
    # Singleton answer cases: add one sample along the validated witness at the
    # midpoint of the longest original observation gap, tie-breaking earliest.
    witness=contact if contact is not None else noncontact
    if witness is None:
        return None,"no validated witness for redundant observation"
    gaps=[(b.timestamp-a.timestamp,a.timestamp,b.timestamp) for a,b in zip(observations,observations[1:])]
    _,a,b=sorted(gaps,key=lambda x:(-x[0],x[1]))[0]
    t=(a+b)/2; p=witness_position(witness,t)
    return {"time":t,"separation":None,"observation":observation_at(t,p,observations[0]),
            "kind":"singleton_witness_refinement"}, "selected longest-gap midpoint"


def select_c3(observations, contact, noncontact):
    if contact is None or noncontact is None:
        return None,"no validated opposing witness pair"
    sample_times={o.timestamp for o in observations}
    candidates=sorted(({t for t,_ in contact.knots}|{t for t,_ in noncontact.knots})-sample_times)
    epsilon=observations[0].error_a+observations[0].error_b
    if not candidates:return None,"no non-original witness knot"
    ranked=sorted(((witness_separation(contact,noncontact,t),t) for t in candidates),key=lambda x:(-x[0],x[1]))
    separation,t=ranked[0]
    if separation <= 2*epsilon:
        return None,f"maximum witness separation {separation:.9g} does not exceed 2epsilon"
    return {"time":t,"separation":separation,
            "contact_observation":observation_at(t,witness_position(contact,t),observations[0]),
            "noncontact_observation":observation_at(t,witness_position(noncontact,t),observations[0])},"selected maximum-separation witness knot"


def verifier_call(observations, assumptions):
    start=time.perf_counter()
    result=verify_contact_event(observations,assumptions["window"],*assumptions["radii"],assumptions["speed_bound"])
    return result,(time.perf_counter()-start)*1000


def validate_witness(witness, observations, assumptions):
    return _witness_status(witness,observations,assumptions["window"],
                           assumptions["radii"][0],assumptions["radii"][1],assumptions["speed_bound"])


def main():
    raw=PROTOCOL.read_bytes()
    protocol_sha=hashlib.sha256(raw).hexdigest()
    if protocol_sha != EXPECTED_PROTOCOL_SHA256:
        raise RuntimeError(f"intervention protocol changed after freeze: {protocol_sha}")
    protocol=json.loads(raw)
    frozen=json.loads((AUDIT_DIR/"frozen_cases.json").read_text())
    audit=json.loads((AUDIT_DIR/"audit_results.json").read_text())
    audit_rows={r["case"]["case_id"]:r for r in audit["cases"]}
    frozen_cases={c["case_id"]:c for c in frozen["cases"]}
    records=[]
    for cid in protocol["case_ids_in_frozen_order"]:
        rec=audit_rows[cid];case=frozen_cases[cid]
        # Reuse only the frozen relative observations from the audit record.
        # Do not regenerate observations from the fixture scenario/label fields.
        observations=tuple(Observation(float(o["t"]),tuple(o["relative_position"]),(0.0,0.0),
                                       float(o["error_radius"]),0.0) for o in rec["observations"])
        assumptions=rec["assumptions"]
        contact=load_witness(rec["contact_witness"]) if rec["contact_witness"] else None
        noncontact=load_witness(rec["noncontact_witness"]) if rec["noncontact_witness"] else None
        pair=WitnessPair(contact,noncontact) if contact and noncontact else None
        baseline,baseline_ms=verifier_call(observations,assumptions)

        start=time.perf_counter()
        joint_margin,joint_details=cone_envelope_margin(observations,assumptions)
        no_contact,path_margin,path_details=no_contact_path_length_bound(observations,assumptions)
        pair_valid=False
        if pair:
            stronger=verify_contact_event(observations,assumptions["window"],*assumptions["radii"],assumptions["speed_bound"],pair)
            pair_valid=(stronger.certificate==Certificate.PHYSICALLY_AMBIGUOUS)
            c1_status=stronger.certificate.value
            objective="ambiguous_yes_and_no" if pair_valid else "not_established"
            pair_contact_valid=validate_witness(contact,observations,assumptions)[0]
            pair_noncontact_valid=validate_witness(noncontact,observations,assumptions)[0]
        elif rec["objective_identifiability_audit"]=="yes_identifiable_by_sound_positive_certificate":
            c1_status=baseline.certificate.value;objective="yes_only"
            pair_contact_valid=validate_witness(contact,observations,assumptions)[0] if contact else False
            pair_noncontact_valid=False
        elif rec["objective_identifiability_audit"] in ("no_identifiable_by_sound_negative_certificate","no_identifiable_by_pairwise_path_length_bound"):
            c1_status=Certificate.CERTIFIED_NEGATIVE.value if no_contact else baseline.certificate.value
            objective="no_only" if no_contact else "not_established"
            pair_contact_valid=False
            pair_noncontact_valid=validate_witness(noncontact,observations,assumptions)[0] if noncontact else False
        else:
            c1_status="unresolved";objective="unknown"
            pair_contact_valid=pair_noncontact_valid=False
        c1_ms=(time.perf_counter()-start)*1000

        rows={"C0":{"status":baseline.certificate.value,"objective_answer_set":rec["objective_identifiability_audit"],
                     "observations":len(observations),"reasoning_ms":baseline_ms,
                     "complete_answer_set_proven_identifiable":rec["objective_identifiability_audit"] in ("yes_identifiable_by_sound_positive_certificate","no_identifiable_by_sound_negative_certificate","no_identifiable_by_pairwise_path_length_bound")},
              "C1":{"status":c1_status,"objective_answer_set":objective,"observations":len(observations),
                     "reasoning_ms":c1_ms,"joint_endpoint_lipschitz_min_margin":joint_margin,
                     "joint_endpoint_lipschitz_intervals":joint_details,
                     "path_length_no_contact_proof":no_contact,"path_length_min_margin":path_margin,
                     "path_length_checks":path_details,"contact_witness_valid":pair_contact_valid,
                     "noncontact_witness_valid":pair_noncontact_valid,
                     "complete_answer_set_proven_identifiable":objective in ("yes_only","no_only")}}

        # C2 is applicable to all frozen cases by the frozen rule.
        c2,c2_rule=select_c2(case,observations,contact,noncontact)
        if c2 is None:
            rows["C2"]={"status":"not_applicable","selection_note":c2_rule,"observations":len(observations),"additional_observations":0}
        else:
            obs2=tuple(sorted((*observations,c2["observation"]),key=lambda o:o.timestamp))
            if pair:
                valid_c=validate_witness(contact,obs2,assumptions)[0]
                valid_n=validate_witness(noncontact,obs2,assumptions)[0]
                c2_obj="ambiguous_yes_and_no" if valid_c and valid_n else "not_established"
                eliminated=False if valid_c and valid_n else None
                complete=False
            else:
                valid_c=validate_witness(contact,obs2,assumptions)[0] if contact else False
                valid_n=validate_witness(noncontact,obs2,assumptions)[0] if noncontact else False
                c2_obj=rows["C1"]["objective_answer_set"] if (valid_c or valid_n) else "unknown"
                eliminated=None
                complete=rows["C1"]["complete_answer_set_proven_identifiable"] and (valid_c or valid_n)
            if pair and not (valid_c and valid_n) or (not pair and not (valid_c or valid_n)):
                res2_status="invalid_observation_encoding";ms2=None;count2=len(observations);added2=0
            else:
                res2,ms2=verifier_call(obs2,assumptions);res2_status=res2.certificate.value;count2=len(obs2);added2=1
            rows["C2"]={"status":res2_status,"objective_answer_set":c2_obj,"observations":count2,
                         "additional_observations":added2,"observation_time":c2["time"],"selection_note":c2_rule,
                         "witness_separation":c2["separation"],"contact_witness_remains_valid":valid_c,
                         "noncontact_witness_remains_valid":valid_n,"selected_opposing_witness_eliminated":eliminated,
                         "complete_answer_set_proven_identifiable":complete,"reasoning_ms":ms2}

        # C3 is applicable only to cases with a certified opposing pair.
        c3,c3_rule=select_c3(observations,contact,noncontact)
        if c3 is None:
            rows["C3"]={"status":"not_applicable","selection_note":c3_rule,"observations":len(observations),"additional_observations":0}
        else:
            branches={}
            for name,obs_new,keep,exclude in (("contact_history",c3["contact_observation"],contact,noncontact),
                                               ("noncontact_history",c3["noncontact_observation"],noncontact,contact)):
                obs3=tuple(sorted((*observations,obs_new),key=lambda o:o.timestamp))
                keep_ok=validate_witness(keep,obs3,assumptions)[0]
                excluded_ok=validate_witness(exclude,obs3,assumptions)[0]
                if keep_ok:
                    result3,ms3=verifier_call(obs3,assumptions);status3=result3.certificate.value;count3=len(obs3);added3=1
                else:
                    ms3=None;status3="invalid_observation_encoding";count3=len(observations);added3=0
                if status3==Certificate.CERTIFIED_POSITIVE.value: obj="yes_only";global_identifiable=True
                elif status3==Certificate.CERTIFIED_NEGATIVE.value: obj="no_only";global_identifiable=True
                else: obj="selected_pair_separated_other_histories_unknown";global_identifiable=False
                branches[name]={"status":status3,"objective_answer_set":obj,
                                "observations":count3,"additional_observations":added3,"observation_time":c3["time"],
                                "keep_witness_valid":keep_ok,"opposing_witness_valid":excluded_ok,
                                "selected_opposing_witness_eliminated":keep_ok and not excluded_ok,
                                "complete_answer_set_proven_identifiable":global_identifiable,"reasoning_ms":ms3}
            rows["C3"]={"status":"branch_specific","objective_answer_set":"see branches","observations":len(observations)+1,
                         "additional_observations":1,"observation_time":c3["time"],"selected_witness_separation":c3["separation"],
                         "selection_note":c3_rule,"branches":branches}
        records.append({"case_id":cid,"scenario":case["scenario"],"saved_c0_status":rec["saved_certificate"],
                        "objective_identifiability":rec["objective_identifiability_audit"],
                        "baseline_observation_count":len(observations),"conditions":rows})

    result={"experiment_id":protocol["experiment_id"],"protocol_status":protocol["status"],
            "protocol_sha256":protocol_sha,"study_type":"post_hoc_diagnostic_not_held_out",
            "data_origin":"existing frozen observations and validated piecewise-linear witness paths only; C2/C3 values are counterfactual witness-consistent measurements",
            "cases":records}
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"results.json").write_text(json.dumps(result,indent=2)+"\n")
    with (OUT/"case_condition_results.csv").open("w",newline="") as f:
        w=csv.writer(f);w.writerow(["case_id","condition","branch","verifier_status","objective_answer_set","observation_count","additional_observations","reasoning_ms","selected_pair_eliminated","complete_answer_set_proven_identifiable"])
        for r in records:
            for condition,entry in r["conditions"].items():
                if condition=="C3" and "branches" in entry:
                    for branch,b in entry["branches"].items():
                        w.writerow([r["case_id"],condition,branch,b["status"],b["objective_answer_set"],b["observations"],b["additional_observations"],b["reasoning_ms"],b["selected_opposing_witness_eliminated"],b["complete_answer_set_proven_identifiable"]])
                else:
                    w.writerow([r["case_id"],condition,"both_or_single",entry.get("status"),entry.get("objective_answer_set"),entry.get("observations"),entry.get("additional_observations",0),entry.get("reasoning_ms"),entry.get("selected_opposing_witness_eliminated"),entry.get("complete_answer_set_proven_identifiable")])
    print(json.dumps({"protocol_sha256":protocol_sha,"summary":[{"case":r["case_id"],"C0":r["conditions"]["C0"]["status"],"C1":r["conditions"]["C1"]["status"],"C2":r["conditions"]["C2"]["status"],"C3":r["conditions"]["C3"]["status"]} for r in records]},indent=2))


if __name__=="__main__":
    main()
