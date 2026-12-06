#!/usr/bin/env python3
"""Build neutral, offline reviewer packets; never emit the answer key."""
from __future__ import annotations

import argparse
import csv
import hashlib
import html
import json
import random
import secrets
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data/synthetic_physics/initial_pair"
OUT = ROOT / "data/synthetic_physics/reviewer_packets"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()[:12].upper()


def write_stage1(reviewer: int, rows: list[dict[str, str]], dest: Path) -> list[dict[str, str]]:
    rng = random.Random(88001 + reviewer)
    grouped: dict[str, dict[str, list[dict[str, str]]]] = {}
    for row in rows:
        grouped.setdefault(row["condition"], {}).setdefault(row["history_id"], []).append(row)
    conditions = list(grouped)
    rng.shuffle(conditions)
    blocks: list[str] = []
    mapping: list[dict[str, str]] = []
    response_rows: list[dict[str, str]] = []
    for slot, condition in enumerate(conditions, 1):
        histories = list(grouped[condition])
        rng.shuffle(histories)
        trial = f"T{slot}-{secrets.token_hex(3).upper()}"
        mapping.append({"trial_id": trial, "history_X": histories[0], "history_Y": histories[1]})
        response_rows.append({
            "trial_id": trial, "answer_X_yes_no_insufficient": "",
            "sufficiency_X_sufficient_insufficient_uncertain": "", "confidence_X_1_to_5": "",
            "observed_evidence_X": "", "answer_Y_yes_no_insufficient": "",
            "sufficiency_Y_sufficient_insufficient_uncertain": "", "confidence_Y_1_to_5": "",
            "observed_evidence_Y": "", "pair_distinguishable_yes_no_uncertain": "",
            "shortcut_leakage_yes_no_uncertain": "", "shortcut_reason": "",
            "initial_state_appears_matched_yes_no_uncertain": "",
            "final_state_appears_matched_yes_no_uncertain": "", "rationale": "",
        })
        columns = []
        for side, history_id in zip(("X", "Y"), histories):
            seq = sorted(grouped[condition][history_id], key=lambda r: int(r["source_frame_index"]))
            sid = f"R{reviewer}-{secrets.token_hex(4).upper()}"
            asset_dir = dest / "assets" / sid
            asset_dir.mkdir(parents=True, exist_ok=True)
            imgs = []
            for i, row in enumerate(seq, 1):
                source = DATA / row["input_frame"]
                name = f"observation_{i:03d}.png"
                shutil.copyfile(source, asset_dir / name)
                imgs.append(f'<img loading="lazy" src="assets/{sid}/{name}" alt="Observation {i}">')
            columns.append(f'<section><h3>Side {side}</h3><div class="frames">{"".join(imgs)}</div></section>')
        blocks.append(f'<article><h2>Comparison {slot}</h2><p>Trial code: {trial}</p><div class="pair">{"".join(columns)}</div></article>')
    page = """<!doctype html><html><head><meta charset="utf-8"><title>Independent observation review</title>
<style>body{font:16px system-ui;max-width:1300px;margin:2rem auto;padding:0 1rem;color:#222}article{border:1px solid #bbb;padding:1rem;margin:2rem 0}.pair{display:grid;grid-template-columns:1fr 1fr;gap:1rem}.frames{display:grid;grid-template-columns:repeat(4,minmax(120px,1fr));gap:4px}.frames img{width:100%;height:auto;border:1px solid #ddd}h1{font-size:1.6rem}</style></head><body>
<h1>Independent observation review</h1><p>Review the two sides independently using only visible evidence. Answer the fixed question: “During its pass around the blue bumper, does the red puck touch it?” A still set may be insufficient. Do not guess from color or assume an event occurred.</p>
<p>For each side, record yes, no, or insufficient evidence; sufficiency; confidence; and the physical evidence actually visible. For the comparison, record distinguishability, suspected shortcut cues, and whether initial/final states appear matched. “Uncertain” is an acceptable response. Do not search for labels or infer hidden condition names. Save the response sheet and do not revise it after receiving the full-source packet.</p>
""" + "\n".join(blocks) + "</body></html>"
    (dest / "observations.html").write_text(page, encoding="utf-8")
    fields = list(response_rows[0])
    with (dest / "response_sheet.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(response_rows)
    (dest / "LOCK_FIRST.txt").write_text(
        "Complete response_sheet.csv independently. Save an unchanged copy and record its SHA-256 before opening any stage-2 source material. Do not share judgments with the other reviewer. No key or condition map is included in this packet.\n",
        encoding="utf-8",
    )
    return mapping


def write_stage2(reviewer: int, source_rows: list[dict[str, str]], input_rows: list[dict[str, str]],
                 mapping: list[dict[str, str]], dest: Path) -> None:
    # The post-lock view maps each trial side back to the complete source, without
    # revealing condition names, labels, event intervals, or simulator annotations.
    blocks = []
    forms = []
    seq_ids: dict[str, str] = {}
    for item in mapping:
        trial = item["trial_id"]
        for side in ("X", "Y"):
            history_id = item[f"history_{side}"]
            if history_id not in seq_ids:
                seq_ids[history_id] = f"S-{secrets.token_hex(5).upper()}"
                seq = sorted((r for r in source_rows if r["history_id"] == history_id), key=lambda r: int(r["source_frame_index"]))
                asset_dir = dest / "assets" / seq_ids[history_id]
                asset_dir.mkdir(parents=True, exist_ok=True)
                names = []
                private_dir = DATA / "private/source_frames" / ("contact" if seq[0]["answer"] == "yes" else "near_miss")
                for j, row in enumerate(seq):
                    source = private_dir / f"frame_{int(row['source_frame_index']):06d}.png"
                    name = f"frame_{j:03d}.png"
                    shutil.copyfile(source, asset_dir / name)
                    names.append(f'"assets/{seq_ids[history_id]}/{name}"')
                (dest / f"{seq_ids[history_id]}.json").write_text("[" + ",".join(names) + "]", encoding="utf-8")
        x_id = seq_ids[item["history_X"]]
        y_id = seq_ids[item["history_Y"]]
        x_var, y_var = f"sx_{len(blocks)}", f"sy_{len(blocks)}"
        blocks.append(
            f'<article><h2>Comparison {len(blocks)+1} — trial {html.escape(trial)}</h2>'
            f'<div class="pair">{_player("X", x_var, x_id)}{_player("Y", y_var, y_id)}</div>'
            f'<script>const {x_var}= { (dest / f"{x_id}.json").read_text(encoding="utf-8")};'
            f'const {y_var}= { (dest / f"{y_id}.json").read_text(encoding="utf-8")};</script></article>')
        forms.append({"trial_id": trial, "event_start_guess_X_seconds": "", "event_end_guess_X_seconds": "",
                      "answer_X_yes_no_insufficient": "", "sufficiency_X_sufficient_insufficient_uncertain": "",
                      "event_start_guess_Y_seconds": "", "event_end_guess_Y_seconds": "",
                      "answer_Y_yes_no_insufficient": "", "sufficiency_Y_sufficient_insufficient_uncertain": "",
                      "initial_states_match_yes_no_uncertain": "", "final_states_match_yes_no_uncertain": "",
                      "E1_excludes_event_evidence_yes_no_uncertain": "", "E2_covers_event_yes_no_uncertain": "",
                      "E2_supports_both_answers_yes_no_uncertain": "", "shortcut_leakage_yes_no_uncertain": "",
                      "shortcut_reason": "", "rationale": ""})
    (dest / "stage2_response_sheet.csv").parent.mkdir(parents=True, exist_ok=True)
    with (dest / "stage2_response_sheet.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(forms[0]))
        w.writeheader()
        w.writerows(forms)
    page = """<!doctype html><html><head><meta charset="utf-8"><title>Full source review</title><style>body{font:16px system-ui;max-width:1100px;margin:2rem auto}.player{width:100%;height:auto}section{margin:3rem 0}</style></head><body>
<h1>Stage 2 — Full source review</h1><p>Open only after the stage-1 response sheet has been completed, saved, and locked. The fixed question is: “During its pass around the blue bumper, does the red puck touch it?” Identify the event interval from the source, assess whether the answer is supported for each side, and report any shortcut or state mismatch. Use the slider to inspect individual frames or Play/Pause to watch at the nominal 30 fps. Frame index divided by 30 gives approximate seconds. Do not change stage-1 judgments; use the separate stage-2 form.</p>
""" + "\n".join(blocks) + """<script>const timers={};function seek(seq,n,imgId,counterId){document.getElementById(imgId).src=seq[Number(n)];document.getElementById(counterId).textContent=n+' / '+(seq.length-1)}function toggle(i,seq,imgId,counterId){if(timers[i]){clearInterval(timers[i]);timers[i]=null;return}let n=0,img=document.getElementById(imgId),c=document.getElementById(counterId);timers[i]=setInterval(()=>{img.src=seq[n];c.textContent=n+' / '+(seq.length-1);n=(n+1)%seq.length},1000/30)}</script></body></html>"""
    # replace placeholder player markup helper output with playback IDs
    page = page.replace("onclick=\"toggle(", "onclick=\"toggle(")
    (dest / "full_source.html").write_text(page, encoding="utf-8")


def _player(side: str, var: str, seq_id: str) -> str:
    return (f'<section><h3>Side {side}</h3><img id="img_{var}" class="player" '
            f'src="assets/{seq_id}/frame_000.png"><p><button onclick="toggle(\'{var}\',{var},\'img_{var}\',\'count_{var}\')">Play / pause</button> '
            f'<span id="count_{var}">0 / 179</span><br>'
            f'<input type="range" min="0" max="179" value="0" oninput="seek({var},this.value,\'img_{var}\',\'count_{var}\')"></p></section>')


def build(out: Path = OUT, force: bool = False) -> None:
    if out.exists():
        if not force:
            raise FileExistsError(out)
        shutil.rmtree(out)
    rows = read_csv(DATA / "private/input_manifest.csv")
    # Each reviewer gets a separate shuffled first-stage packet; source materials
    # are held in a distinct folder and must not be distributed until lock.
    mappings = {}
    for reviewer in (1, 2):
        d = out / f"reviewer_{reviewer}_stage1"
        d.mkdir(parents=True)
        mappings[reviewer] = write_stage1(reviewer, rows, d)
    full = read_csv(DATA / "private/source_frame_manifest.csv")
    for reviewer in (1, 2):
        s2 = out / f"reviewer_{reviewer}_stage2_hold_until_lock"
        s2.mkdir()
        write_stage2(reviewer, full, rows, mappings[reviewer], s2)
    (out / "DISTRIBUTION.txt").write_text(
        "Send each reviewer only their own reviewer_N_stage1 folder. Do not send either stage2_hold_until_lock folder until BOTH reviewers have independently completed and locked their stage-1 sheets. No ground-truth key is included in reviewer-facing folders. Keep reviewers' folders separate.\n",
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUT)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    build(args.output, args.force)
    print(f"Created two blinded stage-1 packets and one held stage-2 source packet at {args.output}")


if __name__ == "__main__":
    main()
