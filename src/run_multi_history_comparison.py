"""Execute the frozen one-observation multi-history development comparison.

No selectors receive the identity of the history used for evaluation outcomes.
This script does not alter the accepted selectors or graph objective.
"""
from __future__ import annotations

import csv
import hashlib
import json
import random
import time
from fractions import Fraction as F
from pathlib import Path

from src.exact_representation_supplement import (
    exact_verifier, path_at, validate_witness,
)
from src.igro_conflict_policy import (
    History, _arrangement_candidates, _position_at, _select_graph_time,
    graph_at_time,
)

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "outputs/development/multi_history_feasibility_v1"
POOL_FILE = BASE / "validated_witness_sets.json"
PROTOCOL_FILE = BASE / "comparison_protocol.json"
OUT = ROOT / "outputs/development/multi_history_comparison_one_observation_v1"
SIZES = (1, 2, 4, 8, 16)
METHODS = ("uniform", "seeded_random", "pairwise", "conflict_graph")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_history(row, answer):
    knots = tuple((F(k["t"]), tuple(F(v) for v in k["relative_position"]))
                  for k in row["knots"])
    return History(row["history_id"], answer, knots)


def exact_distance_sq(a, b):
    return sum((a[i] - b[i]) ** 2 for i in range(2))


def select_timestamp(method, contacts, noncontacts, times, eps, case_index):
    start = time.perf_counter()
    if method == "uniform":
        # For a one-frame budget, the grid point nearest its temporal midpoint;
        # deterministic earlier-time tie break.
        chosen = min(times, key=lambda t: (abs(t - F(1, 2)), t))
        detail = {"rule": "nearest midpoint, earlier tie"}
    elif method == "seeded_random":
        rng = random.Random(20261204 + case_index)
        chosen = rng.choice(list(times))
        detail = {"rule": "uniform without replacement, one draw",
                  "seed": 20261204 + case_index}
    elif method == "pairwise":
        # Frozen protocol: designated seed pair (history index 00 in each class),
        # no outcome-source information. Max exact center separation; earliest tie.
        c, n = contacts[0], noncontacts[0]
        ranked = [(exact_distance_sq(_position_at(c, t), _position_at(n, t)), t)
                  for t in times]
        best_sq = max(x[0] for x in ranked)
        eligible = [(d, t) for d, t in ranked
                    if d > (2 * eps) ** 2 and d == best_sq]
        chosen = min((t for _, t in eligible), default=None)
        detail = {"rule": "seed pair maximum exact separation; require separation > 2 epsilon; earliest tie",
                  "seed_contact": c.history_id, "seed_noncontact": n.history_id,
                  "best_squared_separation": str(best_sq)}
    else:
        chosen_row, candidates, note = _select_graph_time(contacts, noncontacts, times, eps)
        chosen = F(chosen_row["time_exact"]) if chosen_row else None
        detail = {"rule": "frozen finite conflict-graph objective",
                  "selector_note": note, "candidate_diagnostics": candidates}
    elapsed = (time.perf_counter() - start) * 1000
    return chosen, detail, elapsed


def validate_all(paths, observations, assumptions):
    window = tuple(F(x) for x in assumptions["window"])
    radius_sum = sum((F(x) for x in assumptions["radii"]), F(0))
    speed = F(assumptions["speed_bound"])
    out = {}
    for answer, histories in paths.items():
        for h in histories:
            ok, event = validate_witness(h.witness, observations, window, radius_sum, speed)
            if ok and event != answer:
                raise RuntimeError(f"post-observation witness check failed: {h.history_id} {event}")
            if not ok and event != "observation_consistency":
                raise RuntimeError(f"physical witness validity changed for {h.history_id}: {event}")
            out[(answer, h.history_id)] = ok
    return out


def center_outcome_metrics(source, t, eps, exposed, heldout):
    m = _position_at(source, t) if t is not None else None
    def survivors(rows):
        if t is None:
            return list(rows)
        return [h for h in rows if exact_distance_sq(_position_at(h, t), m) <= eps ** 2]
    ec = survivors(exposed["contact"])
    en = survivors(exposed["noncontact"])
    hc = survivors(heldout["contact"])
    hn = survivors(heldout["noncontact"])
    init_e = len(exposed["contact"]) * len(exposed["noncontact"])
    remain_e = len(ec) * len(en)
    init_h = len(heldout["contact"]) * len(heldout["noncontact"])
    remain_h = len(hc) * len(hn)
    return {
        "measurement_exact": [str(m[0]), str(m[1])] if m is not None else None,
        "exposed_contact_survivors": len(ec), "exposed_noncontact_survivors": len(en),
        "exposed_initial_conflict_edges": init_e, "exposed_remaining_edges_exact_center": remain_e,
        "exposed_edges_eliminated_exact_center": init_e - remain_e,
        "heldout_contact_survivors": len(hc), "heldout_noncontact_survivors": len(hn),
        "heldout_initial_conflict_edges": init_h, "heldout_remaining_edges_exact_center": remain_h,
        "heldout_edges_eliminated_exact_center": init_h - remain_h,
        "all_pool_contact_survivors": len(ec) + len(hc),
        "all_pool_noncontact_survivors": len(en) + len(hn),
    }


def classify_outcome(original_obs, t, measurement, eps, source_answer, all_histories,
                     assumptions):
    obs = list(original_obs)
    if t is not None:
        obs.append({"t": t, "p": measurement, "eps": eps})
    obs.sort(key=lambda x: x["t"])
    verify_start = time.perf_counter()
    status = exact_verifier(obs, tuple(F(x) for x in assumptions["window"]),
                            sum((F(x) for x in assumptions["radii"]), F(0)),
                            F(assumptions["speed_bound"]))
    verifier_ms = (time.perf_counter() - verify_start) * 1000
    witness_start = time.perf_counter()
    checked = validate_all(all_histories, obs, assumptions)
    witness_ms = (time.perf_counter() - witness_start) * 1000
    surviving = {ans: any(checked[(ans, h.history_id)] for h in hs)
                 for ans, hs in all_histories.items()}
    if surviving["contact"] and surviving["noncontact"]:
        category = "proven_ambiguity"
    elif status == "certified_positive":
        category = "correct_certificate" if source_answer == "contact" else "incorrect_certificate"
    elif status == "certified_negative":
        category = "correct_certificate" if source_answer == "noncontact" else "incorrect_certificate"
    else:
        category = "computationally_unresolved"
    return status, category, surviving, verifier_ms, witness_ms


def main():
    protocol = json.loads(PROTOCOL_FILE.read_text())
    pool = json.loads(POOL_FILE.read_text())
    out_cases = []
    summary_rows = []
    for case_index, c in enumerate(pool["cases"]):
        cid = c["case_id"]
        assumptions = c["assumptions"]
        original_obs = [{"t": F(o["t"]), "p": tuple(F(v) for v in o["relative_position"]),
                         "eps": F(o["error_radius"])} for o in c["observations"]]
        times = [F(j, 17) for j in range(1, 17)
                 if F(j, 17) not in {o["t"] for o in original_obs}]
        eps = max(o["eps"] for o in original_obs)
        full = {ans: [read_history(h, ans) for h in c["witness_sets"][ans]]
                for ans in ("contact", "noncontact")}
        # Independently revalidate the complete serialized frozen pool before any selection.
        for ans, histories in full.items():
            validate_all({ans: histories}, original_obs, assumptions)
        case_records = []
        for size in SIZES:
            exposed = {ans: full[ans][:size] for ans in full}
            heldout = {ans: full[ans][size:] for ans in full}
            for method in METHODS:
                chosen, select_detail, selection_ms = select_timestamp(
                    method, exposed["contact"], exposed["noncontact"], times, eps, case_index)
                if chosen is None:
                    init_edges = len(exposed["contact"]) * len(exposed["noncontact"])
                    graph_diag = {"guaranteed_pairwise_separated_edges": 0,
                                  "worst_case_remaining_conflict_edges": init_edges,
                                  "sound_upper_bound_remaining_conflict_edges": init_edges,
                                  "uses_float_geometry_for_worst_case_arrangement": False}
                else:
                    graph_diag = graph_at_time(exposed["contact"], exposed["noncontact"], chosen, eps)
                # All 32 validated source histories are evaluated under the same exact-center
                # outcome rule. The source identity is used only after selection, for scoring.
                scored = []
                downstream_verifier_ms = 0.0
                witness_check_ms = 0.0
                outcome_scoring_ms = 0.0
                for source_answer in ("contact", "noncontact"):
                    for source in full[source_answer]:
                        score_start = time.perf_counter()
                        exact_metrics = center_outcome_metrics(source, chosen, eps, exposed, heldout)
                        outcome_scoring_ms += (time.perf_counter() - score_start) * 1000
                        status, category, surviving, verifier_ms, checked_ms = classify_outcome(
                            original_obs, chosen,
                            tuple(F(x) for x in exact_metrics["measurement_exact"]) if chosen is not None else None,
                            eps, source_answer, full, assumptions)
                        downstream_verifier_ms += verifier_ms
                        witness_check_ms += checked_ms
                        scored.append({"source_answer_for_evaluation_only": source_answer,
                                       "source_history_id_for_evaluation_only": source.history_id,
                                       **exact_metrics,
                                       "verifier_status": status, "outcome_class": category,
                                       "full_pool_answer_classes_surviving": surviving})
                exact_elims = [x["exposed_edges_eliminated_exact_center"] for x in scored]
                heldout_elims = [x["heldout_edges_eliminated_exact_center"] for x in scored]
                cert_correct = sum(x["outcome_class"] == "correct_certificate" for x in scored)
                cert_incorrect = sum(x["outcome_class"] == "incorrect_certificate" for x in scored)
                ambiguous = sum(x["outcome_class"] == "proven_ambiguity" for x in scored)
                unresolved = sum(x["outcome_class"] == "computationally_unresolved" for x in scored)
                record = {
                    "case_id": cid, "witnesses_per_class": size, "method": method,
                    "exposed_history_ids": {a: [h.history_id for h in exposed[a]] for a in exposed},
                    "heldout_history_counts": {a: len(heldout[a]) for a in heldout},
                    "heldout_status": ("none at full 16-per-class condition" if size == 16
                                       else "same-case withheld witnesses; not scenario generalization"),
                    "selected_timestamp": str(chosen) if chosen is not None else None,
                    "selection_rule": select_detail,
                    "observations_consumed": 1 if chosen is not None else 0,
                    "guaranteed_pairwise_conflict_separation": graph_diag["guaranteed_pairwise_separated_edges"],
                    "diagnostic_worst_case_remaining_conflict_edges": graph_diag["worst_case_remaining_conflict_edges"],
                    "sound_overlap_edge_upper_bound": graph_diag["sound_upper_bound_remaining_conflict_edges"],
                    "arrangement_uses_float_geometry": graph_diag["uses_float_geometry_for_worst_case_arrangement"],
                    "outcome_metrics_exact_center": {
                        "n_source_histories": len(scored),
                        "mean_exposed_conflict_edges_eliminated": sum(exact_elims) / len(exact_elims),
                        "min_exposed_conflict_edges_eliminated": min(exact_elims),
                        "max_exposed_conflict_edges_eliminated": max(exact_elims),
                        "mean_heldout_conflict_edges_eliminated": sum(heldout_elims) / len(heldout_elims),
                        "min_heldout_conflict_edges_eliminated": min(heldout_elims),
                        "max_heldout_conflict_edges_eliminated": max(heldout_elims),
                        "correct_certificates": cert_correct, "incorrect_certificates": cert_incorrect,
                        "proven_ambiguity": ambiguous, "computationally_unresolved": unresolved,
                        "global_answer_identifiability_established": False,
                        "by_source_answer": {
                            ans: {
                                "n": sum(x["source_answer_for_evaluation_only"] == ans for x in scored),
                                "mean_exposed_edges_eliminated": sum(x["exposed_edges_eliminated_exact_center"] for x in scored if x["source_answer_for_evaluation_only"] == ans) / 16,
                                "mean_heldout_edges_eliminated": sum(x["heldout_edges_eliminated_exact_center"] for x in scored if x["source_answer_for_evaluation_only"] == ans) / 16,
                                "correct_certificates": sum(x["outcome_class"] == "correct_certificate" and x["source_answer_for_evaluation_only"] == ans for x in scored),
                                "incorrect_certificates": sum(x["outcome_class"] == "incorrect_certificate" and x["source_answer_for_evaluation_only"] == ans for x in scored),
                                "proven_ambiguity": sum(x["outcome_class"] == "proven_ambiguity" and x["source_answer_for_evaluation_only"] == ans for x in scored),
                                "computationally_unresolved": sum(x["outcome_class"] == "computationally_unresolved" and x["source_answer_for_evaluation_only"] == ans for x in scored)
                            } for ans in ("contact", "noncontact")
                        }
                    },
                    "runtime_ms": {"selection": selection_ms,
                                   "downstream_verification": downstream_verifier_ms,
                                   "witness_validation": witness_check_ms,
                                   "outcome_scoring": outcome_scoring_ms,
                                   "total_selector_plus_downstream": selection_ms + downstream_verifier_ms + witness_check_ms + outcome_scoring_ms},
                    "outcome_rows": scored,
                }
                case_records.append(record)
                summary_rows.append(record)
        out_cases.append({"case_id": cid, "candidate_timestamps": [str(t) for t in times],
                          "observation_epsilon": str(eps), "records": case_records})
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = {
        "study_id": "multi-history-one-observation-comparison-v1",
        "status": "executed_development_comparison_not_course_benchmark",
        "protocol_sha256": sha256(PROTOCOL_FILE), "witness_pool_sha256": sha256(POOL_FILE),
        "frozen_selector_sha256": sha256(ROOT / "src/igro_conflict_policy.py"),
        "frozen_verifier_sha256": sha256(ROOT / "src/exact_representation_supplement.py"),
        "cases": [c["case_id"] for c in pool["cases"]],
        "methods": list(METHODS), "witness_sizes_per_class": list(SIZES),
        "observation_budget": 1,
        "evaluation_outcomes": "all 16 validated histories in each answer class; exact rational center measurements with original epsilon retained for witness compatibility and downstream verification",
        "selectors_receive_outcome_source_identity": False,
        "heldout": "nested suffix after exposed prefix for sizes 1,2,4,8; no heldout witness at size16",
        "bounded_error_evaluation": "exact center outcomes are paired across methods; pairwise disk separation and existing graph diagnostic summarize bounded-error distinguishability. Arrangement is floating point and non-certified.",
        "witness_generation_shared_cost_seconds_recorded_prior_run": 36.0,
        "witness_generation_candidate_checks_shared": 60888,
        "hidden_labels_or_simulator_trajectories_used_for_selection": False,
        "global_identifiability_claim": False,
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (OUT / "results.json").write_text(json.dumps({"manifest": manifest, "cases": out_cases}, indent=2) + "\n")
    fields = ["case_id", "witnesses_per_class", "method", "selected_timestamp",
              "guaranteed_pairwise_conflict_separation", "diagnostic_worst_case_remaining_conflict_edges",
              "sound_overlap_edge_upper_bound", "mean_exposed_conflict_edges_eliminated",
              "mean_heldout_conflict_edges_eliminated", "correct_certificates", "incorrect_certificates",
              "proven_ambiguity", "computationally_unresolved", "selection_ms",
              "downstream_verification_ms", "witness_validation_ms", "outcome_scoring_ms", "total_ms"]
    with (OUT / "summary.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader()
        for r in summary_rows:
            m = r["outcome_metrics_exact_center"]; rt = r["runtime_ms"]
            w.writerow({"case_id": r["case_id"], "witnesses_per_class": r["witnesses_per_class"],
                        "method": r["method"], "selected_timestamp": r["selected_timestamp"],
                        "guaranteed_pairwise_conflict_separation": r["guaranteed_pairwise_conflict_separation"],
                        "diagnostic_worst_case_remaining_conflict_edges": r["diagnostic_worst_case_remaining_conflict_edges"],
                        "sound_overlap_edge_upper_bound": r["sound_overlap_edge_upper_bound"],
                        "mean_exposed_conflict_edges_eliminated": m["mean_exposed_conflict_edges_eliminated"],
                        "mean_heldout_conflict_edges_eliminated": m["mean_heldout_conflict_edges_eliminated"],
                        "correct_certificates": m["correct_certificates"], "incorrect_certificates": m["incorrect_certificates"],
                        "proven_ambiguity": m["proven_ambiguity"], "computationally_unresolved": m["computationally_unresolved"],
                        "selection_ms": rt["selection"],
                        "downstream_verification_ms": rt["downstream_verification"],
                        "witness_validation_ms": rt["witness_validation"],
                        "outcome_scoring_ms": rt["outcome_scoring"],
                        "total_ms": rt["total_selector_plus_downstream"]})
    print(json.dumps({"output": str(OUT), "records": len(summary_rows),
                      "outcome_rows": sum(len(r["outcome_rows"]) for r in summary_rows),
                      "protocol_sha256": manifest["protocol_sha256"],
                      "pool_sha256": manifest["witness_pool_sha256"]}, indent=2))


if __name__ == "__main__":
    main()
