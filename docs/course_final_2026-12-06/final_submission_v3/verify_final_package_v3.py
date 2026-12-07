from __future__ import annotations

import csv
import hashlib
import json
import re
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
RUN = ROOT / "outputs/sampling_baselines_h200_20261206/recovery_01"
ANALYSIS = RUN / "analysis_v1"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def jsonl(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()]


audit = json.loads((ANALYSIS / "run_audit.json").read_text())
assert audit["recovery_status"]["status"] == "COMPLETE"
assert audit["new_effective_generation_requests"] == 114
assert audit["oracle_e2_rows_reused"] == 38
assert audit["provider_enforced_per_run_hard_cap"] is False

raw_path = RUN / "raw_outputs.jsonl"
evaluation_path = RUN / "evaluation_rows.jsonl"
raw = jsonl(raw_path)
evaluation = jsonl(evaluation_path)
assert len(raw) == len(evaluation) == 114
assert len({r["request_id"] for r in raw}) == 114
assert len({r["request_id"] for r in evaluation}) == 114
assert sha256(raw_path) == audit["raw_output_sha256"]
assert sha256(evaluation_path) == audit["evaluation_rows_sha256"]
assert all(r.get("response_valid") is True for r in evaluation)
assert all(r.get("frame_count") == 16 for r in evaluation)

counts: dict[str, int] = {}
for row in evaluation:
    key = row["strategy"]
    counts[key] = counts.get(key, 0) + 1
assert counts == {"uniform": 38, "random": 38, "motion_based": 38}, counts

with (ANALYSIS / "strategy_summary.csv").open(newline="") as f:
    summaries = {r["strategy_key"]: r for r in csv.DictReader(f)}
assert int(summaries["uniform"]["correct"]) == 21
assert int(summaries["random"]["correct"]) == 21
assert int(summaries["motion_based"]["correct"]) == 29
assert int(summaries["oracle_event_aware"]["correct"]) == 38
assert int(summaries["uniform"]["valid"]) == 38
assert int(summaries["random"]["valid"]) == 38
assert int(summaries["motion_based"]["valid"]) == 38

manifest = ROOT / "outputs/expanded_primary_h200_20261205/sampling_baselines_v1/sampling_request_manifest_public.jsonl"
assert sha256(manifest) == audit["manifest_sha256"]
oracle_path = RUN / "oracle_reused_e2.jsonl"
assert len(jsonl(oracle_path)) == 38
assert sha256(oracle_path) == "b22d46071a76b68c7b621e7a8a8721a941f213806e70304c311b4e32275ac677"

paper = OUT / "Seeing_Enough_Final_Report_v3.tex"
paper_text = paper.read_text()
for phrase in ["21/38", "29/38", "38/38", "remain pending", "NO-PASS", "non-increase"]:
    assert phrase.lower() in paper_text.lower(), phrase
pdf = pymupdf.open(OUT / "Seeing_Enough_Final_Report_v3.pdf")
assert 5 <= len(pdf) <= 7, len(pdf)
pdf_text = "\n".join(p.get_text() for p in pdf)
for phrase in ["21/38", "29/38", "38/38", "NO-PASS", "Motion-based"]:
    assert phrase in pdf_text, phrase
assert "114 sampling calls" not in pdf_text

deck = OUT / "Seeing_Enough_Final_Presentation_v3.html"
html = deck.read_text()
slides = re.findall(r'<section class="slide(?: active)?">.*?</section>', html, re.S)
assert len(slides) == 12
assert "21 / 38" in slides[7] and "29 / 38" in slides[7]
assets = [u for u in re.findall(r'(?:src|href)="([^\"]+)"', html)
          if not u.startswith(("http://", "https://", "#"))]
missing = [u for u in assets if not (OUT / u).exists()]
assert not missing, missing

print("PASS: 114 unique valid new generations; 38 per non-oracle strategy")
print("PASS: Oracle E2 reused; result counts and frozen raw/evaluation hashes match")
print(f"PASS: {len(pdf)}-page PDF contains the updated numerical claims")
print(f"PASS: 12-slide HTML deck; all {len(assets)} local resources exist")
print("RAW_SHA256", sha256(raw_path))
print("PDF_SHA256", sha256(OUT / "Seeing_Enough_Final_Report_v3.pdf"))
