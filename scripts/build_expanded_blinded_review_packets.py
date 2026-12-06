#!/usr/bin/env python3
"""Build offline, ground-truth-blind Stage 1 review ZIPs for the 19 new pairs.

Only E0/E1 visible frames are included. No pair IDs, history IDs, condition
labels, answers, simulator traces, or crosswalk appear in either ZIP. The private
crosswalk is written outside the packages and must remain with the researcher.
Stage 2 is intentionally not generated until both Stage 1 returns are locked.
"""
from __future__ import annotations

import csv
import hashlib
import html
import json
import random
import shutil
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXP = ROOT / "data/synthetic_physics/expanded_contact_study_v1"
OUT = EXP / "reviewer_packets_stage1_expanded_v3"
KEY = EXP / "private/analysis_key.json"
PUBLIC = EXP / "model_visible/request_manifest.jsonl"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def build_package(reviewer: str, seed: int, private_map: list[dict]) -> dict:
    temp = OUT / f"{reviewer}_stage1_work"
    if temp.exists():
        shutil.rmtree(temp)
    assets = temp / "assets"
    assets.mkdir(parents=True)
    rng = random.Random(seed)
    all_rows = json.loads(KEY.read_text())
    rows = [r for r in all_rows if r["condition"] in ("E0", "E1")]
    rng.shuffle(rows)
    cards = []
    response_rows = []
    for n, row in enumerate(rows, start=1):
        case_code = f"V{n:03d}-{rng.randrange(0x10000, 0x100000):05X}"
        pair_dir = ROOT / row["pair_directory"]
        frame_cards = []
        for j, rel in enumerate(row["relative_frames"]):
            src = pair_dir / rel
            name = f"img_{n:03d}_{j:03d}.png"
            shutil.copyfile(src, assets / name)
            frame_cards.append(f'<img loading="lazy" src="assets/{name}" alt="Observation {j+1}">')
        cards.append(
            f'<section class="case" data-code="{case_code}">'
            f'<h2>Observation set {case_code}</h2>'
            '<p class="question">During the red puck’s pass around the blue bumper, did the puck touch the bumper?</p>'
            '<p class="hint">Frames are shown in chronological order. Review only what is visible here.</p>'
            '<div class="frames">' + ''.join(frame_cards) + '</div>'
            '<fieldset><legend>Your judgment</legend>'
            f'<label>Answer <select data-field="answer"><option value="">Choose…</option><option>Yes — contact occurred</option><option>No — contact did not occur</option><option>Insufficient evidence</option></select></label>'
            f'<label>Is the evidence sufficient to answer? <select data-field="sufficiency"><option value="">Choose…</option><option>Sufficient</option><option>Insufficient</option><option>Uncertain</option></select></label>'
            f'<label>Confidence (1–5) <select data-field="confidence"><option value="">Choose…</option>' + ''.join(f'<option>{i}</option>' for i in range(1,6)) + '</select></label>'
            f'<label>Could an unrelated visual cue reveal the answer? <select data-field="shortcut"><option value="">Choose…</option><option>No apparent cue</option><option>Possible cue</option><option>Uncertain</option></select></label>'
            f'<label>Evidence observed / possible cue <textarea data-field="notes" rows="2"></textarea></label>'
            '</fieldset></section>'
        )
        response_rows.append({
            "case_code": case_code, "answer": "", "sufficiency": "", "confidence_1_to_5": "",
            "unrelated_cue": "", "observed_evidence_and_notes": "",
        })
        private_map.append({
            "reviewer": reviewer, "case_code": case_code,
            "private_request_id": row["request_id"], "private_pair_id": row["pair_id"],
            "private_history_id": row["history_id"], "private_condition": row["condition"],
            "private_ground_truth_answer": row["answer"],
            "ordered_frame_sha256": [sha256(pair_dir / rel) for rel in row["relative_frames"]],
        })
        page = '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Seeing Enough — Stage 1 Review</title>
<style>body{font:16px/1.45 system-ui,sans-serif;max-width:1100px;margin:2rem auto;padding:0 1rem;color:#18202b}h1{font-size:1.8rem}.case{border:1px solid #ccd4df;border-radius:12px;padding:1rem;margin:1.2rem 0;break-inside:avoid}.question{font-weight:650}.hint{color:#526171}.frames{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:7px}.frames img{width:100%;height:auto;border:1px solid #d4dae2;border-radius:5px}fieldset{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:.6rem;margin-top:1rem;border:0;padding:0}label{display:grid;gap:4px}select,textarea,button{font:inherit;padding:.5rem}textarea{width:95%}.toolbar{position:sticky;top:0;background:white;padding:.7rem;border-bottom:1px solid #ddd;z-index:2}button{border:0;border-radius:7px;background:#1457a6;color:white;cursor:pointer;margin-right:.5rem}.notice{background:#f1f5fa;padding:.8rem;border-radius:8px}</style>
<body><h1>Seeing Enough — Independent Stage 1 Review</h1><p class="notice"><b>Blind review:</b> These are unlabeled observation sets. Do not search for dataset IDs or infer hidden labels. Judge each set independently from the displayed frames. Do not discuss judgments with another reviewer. Stage 2 must remain unopened until both Stage 1 response files have been submitted and locked.</p><div class="toolbar"><button onclick="downloadCsv()">Download completed review CSV</button><span id="progress"></span></div><div id="cases">__CASES__</div>
<script>function downloadCsv(){const sections=[...document.querySelectorAll('.case')];const cols=['case_code','answer','sufficiency','confidence_1_to_5','unrelated_cue','observed_evidence_and_notes'];const q=x=>'"'+String(x??'').replaceAll('"','""')+'"';const lines=[cols.join(',')];for(const s of sections){const r={case_code:s.dataset.code};for(const e of s.querySelectorAll('[data-field]'))r[e.dataset.field]=e.value;lines.push([r.case_code,r.answer,r.sufficiency,r.confidence,r.shortcut,r.notes].map(q).join(','));}const b=new Blob([lines.join('\\n')+'\\n'],{type:'text/csv'});const a=document.createElement('a');a.href=URL.createObjectURL(b);a.download='stage1_blinded_review.csv';a.click();URL.revokeObjectURL(a.href);}function progress(){const done=[...document.querySelectorAll('.case')].filter(s=>[...s.querySelectorAll('select')].every(e=>e.value)).length;document.querySelector('#progress').textContent=done+' / '+document.querySelectorAll('.case').length+' cases complete';}document.addEventListener('change',progress);</script></body></html>'''.replace("__CASES__", "".join(cards))
    (temp / "index.html").write_text(page, encoding="utf-8")
    instructions = (
        "Seeing Enough expanded study — Stage 1 blind review\n\n"
        "Open index.html in a browser while offline. Review all observation sets independently. "
        "Frames within a set are chronological. For each set, record your best answer, whether the "
        "visible evidence is sufficient, confidence (1–5), any unrelated cue that could reveal an "
        "answer, and brief visual evidence. Do not coordinate with the other reviewer.\n\n"
        "When every case is complete, click ‘Download completed review CSV’. Return the CSV without "
        "editing case codes. The researcher will hash and lock both Stage 1 returns before any Stage 2 "
        "materials are released. Do not open, request, or infer Stage 2 information before then.\n"
    )
    (temp / "README.txt").write_text(instructions, encoding="utf-8")
    csv_path = temp / "response_template.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(response_rows[0]))
        w.writeheader(); w.writerows(response_rows)
    zip_path = OUT / f"{reviewer}_stage1_blinded.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for path in sorted(temp.rglob("*")):
            if path.is_file(): z.write(path, path.relative_to(temp))
    shutil.rmtree(temp)
    return {"reviewer": reviewer, "zip": str(zip_path), "zip_sha256": sha256(zip_path),
            "zip_bytes": zip_path.stat().st_size, "case_count": len(response_rows),
            "included_conditions_private": ["E0", "E1"], "contains_ground_truth": False}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    if list(OUT.glob("*_stage1_blinded.zip")) or (OUT / "private_review_crosswalk.json").exists():
        raise FileExistsError("Reviewer packages already exist; refusing to overwrite")
    private_map: list[dict] = []
    results = [build_package("Reviewer_1", 9137, private_map),
               build_package("Reviewer_2", 40493, private_map)]
    crosswalk = OUT / "private_review_crosswalk.json"
    crosswalk.write_text(json.dumps({
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "warning": "PRIVATE: never distribute to reviewers before both Stage 1 returns are locked.",
        "entries": private_map,
    }, indent=2) + "\n")
    (OUT / "package_inventory.json").write_text(json.dumps({
        "status": "stage1_only_prepared_stage2_withheld",
        "reviewer_packages": results,
        "crosswalk_sha256": sha256(crosswalk),
        "reviewer_contacted": False,
        "human_reviews_fabricated": False,
        "ground_truth_files_in_zip": False,
        "private_trajectories_in_zip": False,
        "stage2_generated": False,
        "legacy_human_review_no_pass_changed": False,
    }, indent=2) + "\n")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
