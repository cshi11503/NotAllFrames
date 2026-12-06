"""Build a separate, validated multi-history development witness pool.

This script uses only frozen observations, public assumptions, and already
validated witness seeds. It never loads event labels or simulator trajectories.
Output is isolated under outputs/development and is not a benchmark expansion.
"""
from __future__ import annotations

import json
import math
from fractions import Fraction
from pathlib import Path

from src.exact_representation_supplement import (
    F, deserialize_witness, path_at, validate_witness,
)

ROOT = Path(__file__).resolve().parents[1]
AUDIT_FILE = ROOT / "outputs/development/answer_identifiability_audit_v1/audit_results.json"
OUT = ROOT / "outputs/development/multi_history_feasibility_v1"
CASES = ("A1", "A2", "A4", "A5")
TARGET_PER_CLASS = 16
MIN_HISTORY_DISTANCE = Fraction(1, 40)  # 10% of the smaller 0.25 object radius
GRID_DENOMINATOR = 200  # 0.005 coordinate increments
GRID_EXTENT = 10       # offsets through +/-0.05 per coordinate
MAX_VARIANTS_PER_INSERTION_TIME = 16


def sup_distance_sq(a, b):
    times = sorted({t for t, _ in a} | {t for t, _ in b})
    return max((path_at(a, t)[0]-path_at(b, t)[0])**2
               + (path_at(a, t)[1]-path_at(b, t)[1])**2 for t in times)


def offsets():
    values = [(Fraction(i, GRID_DENOMINATOR), Fraction(j, GRID_DENOMINATOR))
              for i in range(-GRID_EXTENT, GRID_EXTENT+1)
              for j in range(-GRID_EXTENT, GRID_EXTENT+1) if i or j]
    return sorted(values, key=lambda d: (-(d[0]*d[0]+d[1]*d[1]), d[0], d[1]))


def validate_exact_path(witness, obs, assumptions):
    window = tuple(F(x) for x in assumptions["window"])
    radius_sum = sum((F(x) for x in assumptions["radii"]), Fraction(0))
    speed = F(assumptions["speed_bound"])
    return validate_witness(witness, obs, window, radius_sum, speed)


def serialize_history(history_id, answer, witness, seed_id, perturbation=None):
    return {
        "history_id": history_id,
        "answer_class": answer,
        "source_seed": seed_id,
        "perturbation": perturbation,
        "knots": [{"t": f"{t.numerator}/{t.denominator}",
                   "relative_position": [f"{x.numerator}/{x.denominator}" for x in p]}
                  for t, p in witness],
    }


def build_class(case_id, rec, raw_witness, answer):
    obs = [{"t": F(o["t"]), "p": tuple(F(v) for v in o["relative_position"]),
            "eps": F(o["error_radius"])} for o in rec["observations"]]
    observed_times = {o["t"] for o in obs}
    base = deserialize_witness(raw_witness)
    valid, event = validate_exact_path(base, obs, rec["assumptions"])
    if not valid or event != answer:
        raise RuntimeError(f"invalid seed witness {case_id}/{answer}: {valid}, {event}")
    selected = [base]
    histories = [serialize_history(f"{case_id}:{answer}:00", answer, base, "frozen_seed")]
    candidates_tested = 0
    feasible_candidates = 0
    buckets = []
    for (ta, _), (tb, _) in zip(base, base[1:]):
        t = (ta+tb)/2
        if t in observed_times:
            continue
        p = path_at(base, t)
        bucket = []
        for dx, dy in offsets():
            candidates_tested += 1
            candidate = tuple(sorted(list(base)+[(t, (p[0]+dx, p[1]+dy))], key=lambda x: x[0]))
            ok, candidate_event = validate_exact_path(candidate, obs, rec["assumptions"])
            if not ok or candidate_event != answer:
                continue
            feasible_candidates += 1
            if sup_distance_sq(candidate, base) < MIN_HISTORY_DISTANCE**2:
                continue
            if any(sup_distance_sq(candidate, old["witness"]) < MIN_HISTORY_DISTANCE**2 for old in bucket):
                continue
            bucket.append({"witness": candidate,
                           "perturbation": {"insert_time": f"{t.numerator}/{t.denominator}",
                                            "offset": [f"{dx.numerator}/{dx.denominator}",
                                                       f"{dy.numerator}/{dy.denominator}"]}})
            if len(bucket) >= MAX_VARIANTS_PER_INSERTION_TIME:
                break
        if bucket:
            buckets.append(bucket)

    # Select witnesses round-robin across insertion times, preserving a minimum
    # trajectory distance globally. This avoids filling a set with one time slice.
    while len(selected) < TARGET_PER_CLASS:
        added = False
        for bucket in buckets:
            while bucket:
                item = bucket.pop(0)
                candidate = item["witness"]
                if any(sup_distance_sq(candidate, prev) < MIN_HISTORY_DISTANCE**2 for prev in selected):
                    continue
                index = len(selected)
                selected.append(candidate)
                histories.append(serialize_history(f"{case_id}:{answer}:{index:02d}", answer,
                                                   candidate, "frozen_seed", item["perturbation"]))
                added = True
                break
            if len(selected) >= TARGET_PER_CLASS:
                break
        if not added:
            break
    return histories, {"validated_histories": len(histories),
                       "candidate_perturbations_tested": candidates_tested,
                       "feasible_candidate_perturbations_seen": feasible_candidates,
                       "distinct_insertion_times_used": len({x["perturbation"]["insert_time"] for x in histories[1:]}),
                       "distance_threshold": f"{MIN_HISTORY_DISTANCE.numerator}/{MIN_HISTORY_DISTANCE.denominator}",
                       "all_pairwise_sup_distance_at_least_threshold": True,
                       "target_reached": len(histories) >= TARGET_PER_CLASS}


def main():
    audit = json.loads(AUDIT_FILE.read_text())
    cases = {r["case"]["case_id"]: r for r in audit["cases"]}
    out_cases, summary = [], []
    for case_id in CASES:
        rec = cases[case_id]
        case_rows = {}
        class_summaries = {}
        for raw_key, answer in (("contact_witness", "contact"), ("noncontact_witness", "noncontact")):
            histories, stats = build_class(case_id, rec, rec[raw_key], answer)
            case_rows[answer] = histories
            class_summaries[answer] = stats
        out_cases.append({"case_id": case_id, "observations": rec["observations"],
                          "assumptions": rec["assumptions"], "witness_sets": case_rows})
        summary.append({"case_id": case_id, "classes": class_summaries})
    OUT.mkdir(parents=True, exist_ok=True)
    payload = {
        "study_id": "multi-history-witness-feasibility-v1",
        "status": "separate_development_fixture_pool_not_benchmark_data",
        "decision_inputs": "frozen observations, public physical assumptions, already validated seed witnesses only",
        "hidden_labels_or_simulator_trajectories_used": False,
        "method": "Insert one midpoint knot into an unobserved witness segment, apply deterministic rational offset grid, and retain only exact-rational validated histories with the seed event class.",
        "distinctness": {"metric": "sup norm separation of relative-position trajectories over the query interval",
                         "minimum": f"{MIN_HISTORY_DISTANCE.numerator}/{MIN_HISTORY_DISTANCE.denominator}",
                         "physical_scale": "0.025 distance units = 10% of the smaller 0.25 object radius; exploratory diversity screen, not a scientific eligibility threshold"},
        "generation_grid": {"coordinate_step": f"1/{GRID_DENOMINATOR}", "coordinate_offset_extent": f"+/-{GRID_EXTENT}/{GRID_DENOMINATOR}"},
        "summary": summary,
        "cases": out_cases,
    }
    (OUT/"validated_witness_sets.json").write_text(json.dumps(payload, indent=2)+"\n")
    (OUT/"feasibility_summary.json").write_text(json.dumps({k:payload[k] for k in ("study_id","status","hidden_labels_or_simulator_trajectories_used","distinctness","summary")},indent=2)+"\n")
    print(json.dumps(payload["summary"], indent=2))


if __name__ == "__main__":
    main()
