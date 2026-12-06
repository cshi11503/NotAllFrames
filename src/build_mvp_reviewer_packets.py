#!/usr/bin/env python3
"""Build neutral observation-only packets for two independent external reviewers."""
from __future__ import annotations

import ast
import csv
import hashlib
import html
import json
import random
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / "data/annotations/private"
FRAME_MANIFEST = PRIVATE / "mvp_evidence_frame_manifest.csv"
CANDIDATES = PRIVATE / "mvp_candidate_pairs.csv"
KEY = PRIVATE / "video_key.csv"
OUT = ROOT / "data/reviewer_packets"
VISIBLE_CONDITIONS = ("E0", "E3-model-8", "E3-model-16", "E3-model-32", "E3-model-64")


def code(seed: str, prefix: str) -> str:
    return prefix + hashlib.sha256(seed.encode()).hexdigest()[:9].upper()


def main() -> None:
    frames: dict[tuple[str, str], list[dict[str, str]]] = {}
    with FRAME_MANIFEST.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["condition_candidate"] in VISIBLE_CONDITIONS:
                frames.setdefault((row["opaque_video_id"], row["condition_candidate"]), []).append(row)
    with CANDIDATES.open(newline="", encoding="utf-8") as f:
        candidates = list(csv.DictReader(f))
    with KEY.open(newline="", encoding="utf-8") as f:
        by_source_path = {r["original_filename"]: r for r in csv.DictReader(f)}
    groups: dict[str, list[dict[str, str]]] = {}
    for row in candidates:
        groups.setdefault(row["candidate_key"], []).append(row)
    OUT.mkdir(parents=True, exist_ok=True)
    private_map = []
    for reviewer_num in (1, 2):
        packet_dir = OUT / f"reviewer_{reviewer_num:02d}"
        assets = packet_dir / "observations"
        assets.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / "docs/REVIEWER_INSTRUCTIONS_NEUTRAL.md", packet_dir / "instructions.md")
        pages = []
        sheet_rows = []
        internal_views = []
        for group_key, rows in sorted(groups.items()):
            ordered = sorted(rows, key=lambda r: int(r["row_order"]))
            if len(ordered) != 2:
                raise ValueError(f"Expected frozen two-row pair: {group_key}")
            if reviewer_num == 2:
                ordered.reverse()
            public_pair = "Comparison 1" if group_key == "MVP-PT-A" else "Comparison 2"
            for cond in VISIBLE_CONDITIONS:
                page_id = code(f"r{reviewer_num}/{group_key}/{cond}", "O")
                side_html = []
                sides = {}
                for side, candidate in zip(("X", "Y"), ordered):
                    source_path = candidate["video_path"].replace("pt/", "videos/")
                    opaque_id = by_source_path[source_path]["opaque_video_id"]
                    selected = sorted(frames[(opaque_id, cond)], key=lambda x: int(x["sample_order"]))
                    image_tags = []
                    for k, item in enumerate(selected):
                        image_code = code(f"r{reviewer_num}/{page_id}/{side}/{k}", "IMG")
                        source_img = ROOT / item["frame_file"]
                        shutil.copyfile(source_img, assets / f"{image_code}.jpg")
                        image_tags.append(f'<img loading="lazy" src="observations/{image_code}.jpg" alt="Observation {k+1}">')
                    side_html.append(f'<section><h3>Side {side}</h3><div class="frames">{"".join(image_tags)}</div></section>')
                    sides[side] = candidate
                options = ast.literal_eval(ordered[0]["candidates"])
                question = html.escape(ordered[0]["question"])
                opts = "".join(f"<li>{html.escape(str(option))}</li>" for option in options)
                pages.append((f"{public_pair} · {page_id}", f"""
<article id="{page_id}"><h2>{public_pair}</h2><p><b>Packet ID:</b> {page_id}</p><p><b>Question:</b> {question}</p>
<p><b>Answer options:</b></p><ol>{opts}</ol><div class="sides">{''.join(side_html)}</div></article>"""))
                sheet_rows.append({"packet_id": page_id, "comparison": public_pair})
                internal_views.append({
                    "reviewer": reviewer_num, "packet_id": page_id,
                    "source_group": group_key, "condition": cond,
                    "X_source_video_id": Path(sides["X"]["video_path"]).name,
                    "Y_source_video_id": Path(sides["Y"]["video_path"]).name,
                    "X_answer": sides["X"]["answer"], "Y_answer": sides["Y"]["answer"],
                })
        random.Random(f"seeing-enough-reviewer-{reviewer_num}").shuffle(pages)
        page_html = "".join(item[1] for item in pages)
        (packet_dir / "index.html").write_text(f"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Visual observation review</title><style>
body{{font:16px system-ui,sans-serif;max-width:1200px;margin:2rem auto;padding:0 1rem;color:#202124}}article{{border-top:2px solid #bbb;padding:1rem 0 2rem;page-break-after:always}}.sides{{display:grid;grid-template-columns:1fr 1fr;gap:1rem}}section{{min-width:0}}.frames{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:4px}}img{{width:100%;height:auto;object-fit:contain;background:#eee}}@media(max-width:700px){{.sides{{grid-template-columns:1fr}}}}@media print{{body{{max-width:none}}article{{break-after:page}}}}
</style></head><body><h1>Independent visual observation review</h1><p>Work alone. For each comparison, assess what the supplied observations support. The frames within each side are chronological. Record your answers in the separate sheet using the packet ID and comparison label shown here. Do not search for source videos or discuss judgments with the other reviewer.</p>{page_html}</body></html>""", encoding="utf-8")
        with (packet_dir / "response_sheet.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=["packet_id", "comparison", "answer_X", "sufficiency_X", "confidence_X_1_to_5", "answer_Y", "sufficiency_Y", "confidence_Y_1_to_5", "pair_distinguishable", "physical_evidence", "shortcut_leakage", "shortcut_reason", "initial_state_match", "final_state_match", "rationale"])
            writer.writeheader(); writer.writerows(sheet_rows)
        # Full-source originals are staged separately so the lead can withhold
        # this second packet until the observation-only judgments are locked.
        follow = OUT / "full_source_followup" / f"reviewer_{reviewer_num:02d}"
        clips = follow / "clips"
        clips.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / "docs/REVIEWER_INSTRUCTIONS_NEUTRAL.md", follow / "instructions.md")
        full_pages = []
        full_rows = []
        for group_key, rows in sorted(groups.items()):
            ordered = sorted(rows, key=lambda r: int(r["row_order"]))
            if reviewer_num == 2:
                ordered.reverse()
            public_pair = "Comparison 1" if group_key == "MVP-PT-A" else "Comparison 2"
            sides = []
            for side, candidate in zip(("X", "Y"), ordered):
                source_path = candidate["video_path"].replace("pt/", "videos/")
                opaque_id = by_source_path[source_path]["opaque_video_id"]
                source = ROOT / "data/raw_videos" / opaque_id
                clip_name = code(f"full/r{reviewer_num}/{group_key}/{side}", "CLIP") + ".mp4"
                shutil.copyfile(source, clips / clip_name)
                sides.append((side, clip_name))
                private_map.append({"reviewer": reviewer_num, "followup_clip": clip_name, "source_video_id": Path(candidate["video_path"]).name, "source_group": group_key, "side": side, "answer": candidate["answer"]})
            page_id = code(f"full/r{reviewer_num}/{group_key}", "F")
            question = html.escape(ordered[0]["question"])
            options = ast.literal_eval(ordered[0]["candidates"])
            opts = "".join(f"<li>{html.escape(str(option))}</li>" for option in options)
            side_html = "".join(f'<section><h3>Side {side}</h3><video controls preload="metadata" src="clips/{clip}"></video></section>' for side, clip in sides)
            full_pages.append(f'<article id="{page_id}"><h2>{public_pair}</h2><p><b>Packet ID:</b> {page_id}</p><p><b>Question:</b> {question}</p><p><b>Answer options:</b></p><ol>{opts}</ol><div class="sides">{side_html}</div><p>Do the complete clips show matched initial and final arrangements? Mark each question-answer opportunity interval you can locate, using video timestamps in seconds. For a negative answer, say whether the full relevant opportunity period is visible. Record any answer-revealing visual or audio cue.</p></article>')
            full_rows.append({"packet_id": page_id, "comparison": public_pair})
        (follow / "index.html").write_text(f"""<!doctype html><html><head><meta charset="utf-8"><title>Independent full-clip review</title><style>body{{font:16px system-ui,sans-serif;max-width:1200px;margin:2rem auto;padding:0 1rem}}article{{border-top:2px solid #bbb;padding:1rem 0 2rem;break-after:page}}.sides{{display:grid;grid-template-columns:1fr 1fr;gap:1rem}}video{{width:100%}}</style></head><body><h1>Independent full-clip review</h1><p>Open only after submitting the observation-only response sheet. Work independently. Assess the complete histories and compare initial/final arrangements. Include sound or spoken cues in your leakage judgment. Do not search for dataset answers or discuss with the other reviewer.</p>{''.join(full_pages)}</body></html>""", encoding="utf-8")
        with (follow / "response_sheet.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=["packet_id", "comparison", "answer_X", "sufficiency_X", "confidence_X_1_to_5", "answer_Y", "sufficiency_Y", "confidence_Y_1_to_5", "initial_state_match", "final_state_match", "event_intervals_X_seconds", "event_intervals_Y_seconds", "answer_opportunity_covered_X", "answer_opportunity_covered_Y", "shortcut_leakage", "physical_event_evidence", "rationale"])
            writer.writeheader(); writer.writerows(full_rows)
        private_map.extend(internal_views)
    (PRIVATE / "mvp_reviewer_packet_key.json").write_text(json.dumps(private_map, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"reviewers": 2, "observation_only_views_per_reviewer": 10, "full_source_comparisons_per_reviewer": 2, "ground_truth_in_reviewer_files": False, "condition_names_in_reviewer_files": False}, indent=2))


if __name__ == "__main__":
    main()
