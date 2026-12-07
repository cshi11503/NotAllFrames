from pathlib import Path
import csv, json, re, hashlib
import pymupdf

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent

def rows(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))

primary = {r["condition"]: r for r in rows(ROOT / "docs/course_final_2026-12-06/tables/primary_condition_metrics.csv")}
assert sum(int(primary[c]["expected_n"]) for c in ["E0", "E1", "E2", "E3"]) == 152
assert [int(primary[c]["expected_n"]) for c in ["E0", "E1", "E2", "E3"]] == [38]*4
assert [int(primary[c]["valid_n"]) for c in ["E0", "E1", "E2", "E3"]] == [38,38,38,29]
assert [int(primary[c]["invalid_or_missing_n"]) for c in ["E0", "E1", "E2", "E3"]] == [0,0,0,9]
assert int(primary["E0"]["unsupported_binary_answer_n"]) == 38
assert int(primary["E1"]["unsupported_binary_answer_n"]) == 38
assert int(primary["E2"]["accuracy_correct_n"]) == 38
assert int(primary["E3"]["accuracy_correct_n"]) == 13

pair_rows = rows(ROOT / "docs/course_final_2026-12-06/tables/pair_results.csv")
assert len(pair_rows) == 19
assert sum(r["PIS_success"] == "True" for r in pair_rows) == 0
transitions = rows(ROOT / "docs/course_final_2026-12-06/tables/e2_e3_transitions_by_history.csv")
assert len(transitions) == 38
transition_counts = {}
for r in transitions: transition_counts[r["transition"]] = transition_counts.get(r["transition"],0)+1
assert transition_counts.get("persistent_correct") == 13
assert transition_counts.get("regression_correct_to_wrong") == 16
assert transition_counts.get("excluded_invalid_or_missing") == 9

rgb = json.loads((ROOT / "outputs/method_development/geometry_grounded_review_v1/rgb_classifier_condition_summary.json").read_text())
conditions = {r["condition"]: r for r in rgb["condition_results"]}
assert rgb["threshold_px"] == 8.0
assert [conditions[c]["binary_accuracy_expected_denominator"] for c in ["E0","E1","E2","E3"]] == [0.5,0.5,1.0,1.0]
assert all(conditions[c]["appropriate_abstention_count"] == 0 for c in conditions)
assert conditions["E0"]["unsupported_binary_answers"] == 38
assert conditions["E1"]["unsupported_binary_answers"] == 38

speed = json.loads((ROOT / "outputs/method_development/geometry_grounded_review_v1/relative_speed_assumption_summary.json").read_text())
assert speed["histories_exceeding_bound"] == 38
assert speed["histories_total"] == 38

paper = (OUT / "Seeing_Enough_Final_Report_v2.tex").read_text()
for phrase in ["NO-PASS", "300 px/s", "not independently calibrated", "not show that the videos are physically ambiguous", "38/38", "13/38"]:
    assert phrase.lower() in paper.lower(), phrase
pdf = pymupdf.open(OUT / "Seeing_Enough_Final_Report_v2.pdf")
assert 3 <= len(pdf) <= 6
pdf_text = "\n".join(p.get_text() for p in pdf)
for phrase in ["19/38", "13/38", "16 valid", "NO-PASS", "HOT3D"]:
    assert phrase in pdf_text, phrase
assert "Citation" not in (OUT / "Seeing_Enough_Final_Report_v2.log").read_text()

presentation = OUT / "Seeing_Enough_Final_Presentation_v2.html"
html = presentation.read_text()
slides = re.findall(r'<section class="slide(?: active)?">.*?</section>', html, re.S)
assert len(slides) == 12
assets = [x for x in re.findall(r'(?:src|href)="([^"]+)"', html) if not x.startswith(("http", "#"))]
missing = [x for x in assets if not (OUT / x).exists()]
assert not missing, missing

print("PASS: 152 primary requests; 38/38 per condition; E3 valid/invalid 29/9")
print("PASS: PIS 0/19; VLM transitions 13 persistent-correct, 16 regressions, 9 invalid")
print("PASS: RGB classifier condition metrics and 8 px threshold match frozen audit")
print("PASS: 300 px/s bound exceeded in all 38 histories")
print(f"PASS: PDF {len(pdf)} pages; HTML deck {len(slides)} slides; {len(assets)} local resources present")
print("PDF_SHA256",hashlib.sha256((OUT / "Seeing_Enough_Final_Report_v2.pdf").read_bytes()).hexdigest())
