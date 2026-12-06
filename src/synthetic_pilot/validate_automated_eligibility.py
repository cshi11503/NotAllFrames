"""Simulator-grounded preflight for the frozen synthetic E0-E3 pair.

Writes a separate exploratory eligibility record. It never edits reviewer
returns or the earlier human-review decision and never invokes a model.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
from collections import defaultdict
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageDraw, ImageOps

from src.course_engine.runner import file_sha256, load_requests
from src.synthetic_pilot import generate as sim
from src.synthetic_pilot.build_reviewer_pass_gate import verify_lock, verify_response_sheet

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data/synthetic_physics/initial_pair"
INPUT_MANIFEST = DATA / "private/input_manifest.csv"
SOURCE_MANIFEST = DATA / "private/source_frame_manifest.csv"
TRACE = DATA / "private/simulator_trace.csv"
KEY = DATA / "private/ground_truth_key.json"
GENERATION = DATA / "private/generation_manifest.json"
HUMAN_DECISION = ROOT / "data/review_returns/eligibility_decision.json"
AMENDMENT = ROOT / "docs/PROTOCOL_AMENDMENT_AUTOMATED_GATE_2026-12-05.md"
DEFAULT_OUTPUT = ROOT / "data/validation/automated_eligibility_gate.json"


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def _sha(path: Path) -> str:
    return file_sha256(path)


def _record_check(checks: dict[str, dict[str, Any]], name: str, fn) -> None:
    try:
        detail = fn()
        checks[name] = {"status": "PASS", "details": detail if isinstance(detail, str) else json.dumps(detail, ensure_ascii=False)}
    except Exception as exc:  # record every failure; do not conceal or skip it
        checks[name] = {"status": "FAIL", "details": f"{type(exc).__name__}: {exc}"}


def _verify_simulator_geometry(source_rows: list[dict[str, str]], trace_rows: list[dict[str, str]], key: dict) -> dict[str, Any]:
    by_history: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in source_rows:
        by_history[row["history_id"]].append(row)
    if len(by_history) != 2 or set(by_history) != set(key["history_id_to_answer"]):
        raise ValueError("Source histories do not match the frozen label key")
    answers = key["history_id_to_answer"]
    dwell = {}
    minimum_gap = {}
    for history_id, rows in by_history.items():
        rows.sort(key=lambda row: int(row["source_frame_index"]))
        if len(rows) != sim.FRAME_COUNT or [int(r["source_frame_index"]) for r in rows] != list(range(sim.FRAME_COUNT)):
            raise ValueError(f"Source timeline is incomplete for {history_id}")
        history = "contact" if answers[history_id] == "yes" else "near_miss"
        for row in rows:
            t = int(row["source_frame_index"]) / sim.FPS
            x, y = sim.state(history, t)
            if abs(float(row["puck_x"]) - x) > 1e-5 or abs(float(row["puck_y"]) - y) > 1e-5:
                raise ValueError(f"Source state differs from deterministic simulator at {history_id}, frame {row['source_frame_index']}")
        trace = [r for r in trace_rows if r["history_id"] == history_id]
        if len(trace) != int(sim.DURATION * sim.SUBSTEPS_PER_SECOND) + 1:
            raise ValueError(f"Expected complete 240 Hz trace for {history_id}")
        contact_count = 0
        gaps = []
        trace.sort(key=lambda row: float(row["time_seconds"]))
        for step, row in enumerate(trace):
            # The CSV stores display timestamps rounded to 6 decimals; compute
            # geometry from the exact deterministic 1/240-second step index.
            t = step / sim.SUBSTEPS_PER_SECOND
            if abs(float(row["time_seconds"]) - t) > 5.1e-7:
                raise ValueError(f"Trace timestamp/index mismatch at row {step}")
            x, y = sim.state(history, t)
            gap = sim.separation(x, y)  # scene units; see disclosed legacy column-label issue below
            stored_gap = float(row["signed_surface_gap_px"])
            expected_contact = gap <= 0.5  # frozen generator semantics, in scene units
            stored_contact = row["contact"].lower() == "true"
            if abs(stored_gap - gap) > 1e-5 or stored_contact != expected_contact:
                raise ValueError(f"Trace does not match recomputed simulator geometry at t={t}")
            contact_count += int(expected_contact)
            gaps.append(gap)
        dwell[history] = contact_count / sim.SUBSTEPS_PER_SECOND
        minimum_gap[history] = min(gaps)
    if dwell["contact"] < 0.40:
        raise ValueError(f"Contact dwell {dwell['contact']:.6f}s is below the frozen 0.40s criterion")
    if minimum_gap["near_miss"] < 1.5 * sim.PUCK_RADIUS:
        raise ValueError(f"Near-miss clearance {minimum_gap['near_miss']:.6f} scene units is below the frozen bound")
    return {
        "contact_dwell_seconds_at_240hz": dwell["contact"],
        "near_miss_minimum_clearance_scene_units": minimum_gap["near_miss"],
        "near_miss_clearance_output_pixels": minimum_gap["near_miss"] * sim.SCALE,
        "negative_contact_samples": 0,
        "labels_match_simulator": True,
        "unit_note": "Legacy trace header says signed_surface_gap_px, but the stored numeric gap is in scene units; this check recomputes from the simulator and converts scene units to output pixels explicitly. No source file was modified.",
    }


def _verify_rendered_sources(source_rows: list[dict[str, str]]) -> str:
    for row in source_rows:
        history = "contact" if row["answer"] == "yes" else "near_miss"
        index = int(row["source_frame_index"])
        path = DATA / "private/source_frames" / history / f"frame_{index:06d}.png"
        if not path.is_file() or _sha(path) != row["source_frame_sha256"]:
            raise ValueError(f"Source image hash mismatch at {history}/{index}")
        t = index / sim.FPS
        expected = sim.render(history, t)
        buf = BytesIO()
        expected.save(buf, format="PNG", optimize=False)
        if buf.getvalue() != path.read_bytes():
            raise ValueError(f"Rendered source pixels differ from simulator geometry at {history}/{index}")
        x, y = sim.state(history, t)
        r = sim.PUCK_RADIUS
        if x-r < 0 or x+r > sim.WIDTH/sim.SCALE or y-r < 0 or y+r > sim.HEIGHT/sim.SCALE:
            raise ValueError(f"Moving object clipped at {history}/{index}")
    return f"All {len(source_rows)} source frames exactly match deterministic simulator rendering; objects remain in bounds."


def _verify_static_scene(source_rows: list[dict[str, str]]) -> str:
    lookup = {(r["history_id"], int(r["source_frame_index"])): r for r in source_rows}
    answers = json.loads(KEY.read_text(encoding="utf-8"))["history_id_to_answer"]
    yes_id = next(h for h, a in answers.items() if a == "yes")
    no_id = next(h for h, a in answers.items() if a == "no")
    checked = 0
    for index in range(sim.FRAME_COUNT):
        a = Image.open(DATA / "private/source_frames/contact" / f"frame_{index:06d}.png").convert("RGB")
        b = Image.open(DATA / "private/source_frames/near_miss" / f"frame_{index:06d}.png").convert("RGB")
        ra = lookup[(yes_id, index)]
        rb = lookup[(no_id, index)]
        mask = Image.new("L", a.size, 0)
        draw = ImageDraw.Draw(mask)
        margin = (sim.PUCK_RADIUS + 4.0) * sim.SCALE
        for row in (ra, rb):
            cx, cy = float(row["puck_x"]) * sim.SCALE, float(row["puck_y"]) * sim.SCALE
            draw.ellipse((cx-margin, cy-margin, cx+margin, cy+margin), fill=255)
        difference = ImageChops.difference(a, b)
        outside = ImageChops.multiply(difference, ImageOps.invert(mask).convert("RGB"))
        if outside.getbbox() is not None:
            raise ValueError(f"Non-moving-object pixels differ outside the two puck regions at source frame {index}")
        checked += 1
    return f"Static background, camera, and bumper pixels match outside the rendered moving-puck regions in all {checked} paired source frames."


def _verify_inputs(rows: list[dict[str, str]]) -> dict[str, Any]:
    by: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        by[(row["condition"], row["answer"])].append(row)
    frame_counts = {}
    for condition, expected in {"E0": 1, "E1": 16, "E2": 16, "E3": 32}.items():
        yes = sorted(by[(condition, "yes")], key=lambda r: int(r["source_frame_index"]))
        no = sorted(by[(condition, "no")], key=lambda r: int(r["source_frame_index"]))
        if len(yes) != expected or len(no) != expected:
            raise ValueError(f"{condition} has unexpected frame count")
        yes_indices = [int(r["source_frame_index"]) for r in yes]
        no_indices = [int(r["source_frame_index"]) for r in no]
        if yes_indices != no_indices or yes_indices != sorted(yes_indices):
            raise ValueError(f"{condition} ordering/indices differ across histories")
        for left, right in zip(yes, no):
            for row in (left, right):
                path = DATA / row["input_frame"]
                if not path.is_file() or _sha(path) != row["input_frame_sha256"]:
                    raise ValueError(f"Input hash mismatch: {row['input_frame']}")
                rel=Path(row["input_frame"])
                if (len(rel.parts)!=4 or rel.parts[:2]!=("model_visible","inputs")
                        or not re.fullmatch(r"S[0-9A-F]{12}",rel.parts[2])
                        or not re.fullmatch(r"frame_[0-9]{3}\.png",rel.parts[3])):
                    raise ValueError(f"Non-opaque or non-ordered model-visible path: {row['input_frame']}")
                with Image.open(path) as image:
                    if image.size != (sim.WIDTH, sim.HEIGHT) or image.mode != "RGB" or image.info:
                        raise ValueError(f"Unexpected image dimensions/mode/metadata: {row['input_frame']}")
            frame_counts[condition] = expected
        if condition in {"E0", "E1"} and [x["input_frame_sha256"] for x in yes] != [x["input_frame_sha256"] for x in no]:
            raise ValueError(f"{condition} is not byte-identical across opposing histories")
    e1 = [int(r["source_frame_index"]) for r in sorted(by[("E1", "yes")], key=lambda r: int(r["source_frame_index"]))]
    e2 = [int(r["source_frame_index"]) for r in sorted(by[("E2", "yes")], key=lambda r: int(r["source_frame_index"]))]
    e3 = [int(r["source_frame_index"]) for r in sorted(by[("E3", "yes")], key=lambda r: int(r["source_frame_index"]))]
    if len(e1) != len(e2) or e3 != sorted(set(e1) | set(e2)):
        raise ValueError("Equal E1/E2 budget or E3=E1 union E2 invariant failed")
    if min(e2)/sim.FPS > sim.EVENT_START or max(e2)/sim.FPS < sim.EVENT_END:
        raise ValueError("E2 fails to span the complete event-opportunity window")
    return {"frame_counts_per_history": frame_counts, "total_model_visible_frames": len(rows), "E1_E2_equal_budget": True, "E2_event_window_seconds": [min(e2)/sim.FPS, max(e2)/sim.FPS], "E3_is_E1_union_E2": True}


def build_record(output: Path) -> dict[str, Any]:
    if not all(p.is_file() for p in (INPUT_MANIFEST, SOURCE_MANIFEST, TRACE, KEY, GENERATION, HUMAN_DECISION, AMENDMENT)):
        missing = [str(p) for p in (INPUT_MANIFEST, SOURCE_MANIFEST, TRACE, KEY, GENERATION, HUMAN_DECISION, AMENDMENT) if not p.is_file()]
        raise FileNotFoundError(f"Required validation evidence missing: {missing}")
    manifest_rows = _read_csv(INPUT_MANIFEST)
    source_rows = _read_csv(SOURCE_MANIFEST)
    trace_rows = _read_csv(TRACE)
    key = json.loads(KEY.read_text(encoding="utf-8"))
    generation = json.loads(GENERATION.read_text(encoding="utf-8"))
    checks: dict[str, dict[str, Any]] = {}
    _record_check(checks, "simulator_labels_and_contact_geometry", lambda: _verify_simulator_geometry(source_rows, trace_rows, key))
    _record_check(checks, "initial_final_state_consistency", lambda: _verify_endpoints(source_rows))
    _record_check(checks, "cross_history_E0_E1_identity_equal_E1_E2_budgets_and_E2_E3_coverage", lambda: _verify_inputs(manifest_rows))
    _record_check(checks, "rendered_geometry_and_source_integrity", lambda: _verify_rendered_sources(source_rows))
    _record_check(checks, "static_scene_camera_background_and_object_appearance", lambda: _verify_static_scene(source_rows))
    _record_check(checks, "request_order_label_stripping_and_model_input_allowlist", lambda: _verify_requests())
    _record_check(checks, "two_previously_flagged_R1_observations", lambda: _verify_flagged_observations())
    _record_check(checks, "review_return_and_original_NO_PASS_preservation", lambda: _verify_human_records())

    failures = [name for name, item in checks.items() if item["status"] != "PASS"]
    original_decision = json.loads(HUMAN_DECISION.read_text(encoding="utf-8"))
    record = {
        "schema_version": 1,
        "gate_type": "simulator_grounded_automated_validation",
        "automated_status": "FAIL" if failures else "PASS",
        "exploratory_scope": True,
        "human_review_pass_required": False,
        "original_human_decision_preserved": True,
        "original_human_decision_sha256": _sha(HUMAN_DECISION),
        "protocol_amendment_sha256": _sha(AMENDMENT),
        "input_manifest_path": str(INPUT_MANIFEST.resolve()),
        "input_manifest_sha256": _sha(INPUT_MANIFEST),
        "generation_manifest_sha256": _sha(GENERATION),
        "source_frame_manifest_sha256": _sha(SOURCE_MANIFEST),
        "simulator_trace_sha256": _sha(TRACE),
        "ground_truth_key_sha256": _sha(KEY),
        "validator_script_sha256": _sha(Path(__file__).resolve()),
        "runner_code_sha256": _sha(ROOT / "src/course_engine/runner.py"),
        "review_submissions": _review_hashes(),
        "automated_checks": checks,
        "failed_checks": failures,
        "not_established_automatically": [
            "Whether all humans perceive and interpret the question as intended.",
            "Whether any semantic path-shape or motion cue is an unintended shortcut for a human or VLM.",
            "Whether model behavior generalizes beyond this deterministic one-pair synthetic case.",
        ],
        "remaining_human_review_concerns": [
            "Original human NO-PASS decision is preserved: R1 Stage 1 marked E2 shortcut leakage yes (T1-3BD9A6) and E1 uncertain (T2-3DAF6F), with reason text '无'; R1 Stage 2 marked no leakage. R2 reported no leakage.",
            "Automated E1 byte-identity and model-input allowlist checks rule out a history-discriminating E1 image or metadata cue, but cannot certify human answerability.",
            "E2 differs in the puck's event-window trajectory/contact geometry, as intended; automation cannot determine whether a viewer might use a trajectory cue other than direct contact evidence.",
        ],
        "disclosed_metadata_issue": "The legacy trace column name signed_surface_gap_px is misleading: its values are computed in scene units, as confirmed by the unchanged generator function; conversion to output pixels uses scale=2. This validator recomputes the values and records both units; it does not modify the trace or relax thresholds.",
        "original_human_pair_eligibility": original_decision.get("pair_eligibility"),
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "output_path": str(output.resolve()),
    }
    return record


def _verify_endpoints(source_rows: list[dict[str, str]]) -> dict[str, Any]:
    by_index = {(r["history_id"], int(r["source_frame_index"])): r for r in source_rows}
    key = json.loads(KEY.read_text(encoding="utf-8"))
    yes_id = next(h for h, a in key["history_id_to_answer"].items() if a == "yes")
    no_id = next(h for h, a in key["history_id_to_answer"].items() if a == "no")
    output = {}
    for index, name in ((0, "initial"), (sim.FRAME_COUNT-1, "final")):
        a, b = by_index[(yes_id,index)], by_index[(no_id,index)]
        if (a["puck_x"],a["puck_y"]) != (b["puck_x"],b["puck_y"]):
            raise ValueError(f"{name} simulator positions differ")
        pa=DATA/"private/source_frames/contact"/f"frame_{index:06d}.png"
        pb=DATA/"private/source_frames/near_miss"/f"frame_{index:06d}.png"
        if _sha(pa)!=_sha(pb): raise ValueError(f"{name} rendered source frames differ")
        output[name]={"puck_position_scene_units":[float(a["puck_x"]),float(a["puck_y"])],"byte_identical":True}
    return output


def _verify_requests() -> dict[str, Any]:
    question=json.loads(GENERATION.read_text(encoding="utf-8"))["model_question"]
    requests, join=load_requests(DATA,INPUT_MANIFEST,question,"core")
    if len(requests)!=8 or len(join)!=8:
        raise ValueError(f"Expected exactly 8 independent requests, got {len(requests)}")
    if sum(len(r.ordered_frame_paths) for r in requests)!=130:
        raise ValueError("Expected 130 ordered model-visible image inputs")
    for request in requests:
        if request.prompt != __import__("src.course_engine.runner",fromlist=["make_prompt"]).make_prompt(question,"core"):
            raise ValueError("Prompt differs from frozen core prompt")
        if not re.fullmatch(r"[0-9a-f]{24}",request.request_id):
            raise ValueError("Request ID is not opaque")
        for index,path in enumerate(request.ordered_frame_paths):
            p=Path(path)
            if p.name != f"frame_{index:03d}.png" or not re.fullmatch(r"S[0-9A-F]{12}",p.parent.name):
                raise ValueError(f"Model path is not opaque or is out of order: {p}")
    return {"request_count":8,"image_count":130,"adapter_fields":["opaque request_id","question","ordered frame bytes","frozen prompt"],"private_manifest_sent":False}


def _verify_flagged_observations() -> dict[str, Any]:
    rows=_read_csv(INPUT_MANIFEST)
    by=defaultdict(list)
    for r in rows: by[(r["condition"],r["answer"])].append(r)
    # Exact R1 flags mapped through the frozen trial packet: T2=E1 and T1=E2.
    e1yes=sorted(by[("E1","yes")],key=lambda r:int(r["source_frame_index"]))
    e1no=sorted(by[("E1","no")],key=lambda r:int(r["source_frame_index"]))
    if [r["input_frame_sha256"] for r in e1yes] != [r["input_frame_sha256"] for r in e1no]:
        raise ValueError("Flagged E1 observations are not cross-history byte-identical")
    # E2 differences must be attributable only to puck pixels within the simulator-predicted area.
    # Use the known two private history labels only for offline audit, never for the model input.
    source_manifest=_read_csv(SOURCE_MANIFEST)
    key=json.loads(KEY.read_text(encoding="utf-8"))
    yes_id=next(h for h,a in key["history_id_to_answer"].items() if a=="yes")
    no_id=next(h for h,a in key["history_id_to_answer"].items() if a=="no")
    checked=0
    for a,b in zip(sorted(by[("E2","yes")],key=lambda r:int(r["source_frame_index"])),sorted(by[("E2","no")],key=lambda r:int(r["source_frame_index"]))):
        if a["source_frame_index"]!=b["source_frame_index"]: raise ValueError("Flagged E2 frame indices differ")
        im_a=Image.open(DATA/a["input_frame"]).convert("RGB")
        im_b=Image.open(DATA/b["input_frame"]).convert("RGB")
        i=int(a["source_frame_index"])
        ra=next(r for r in source_manifest if r["history_id"]==yes_id and int(r["source_frame_index"])==i)
        rb=next(r for r in source_manifest if r["history_id"]==no_id and int(r["source_frame_index"])==i)
        mask=Image.new("L",im_a.size,0); d=ImageDraw.Draw(mask); margin=(sim.PUCK_RADIUS+4)*sim.SCALE
        for r in (ra,rb):
            cx,cy=float(r["puck_x"])*sim.SCALE,float(r["puck_y"])*sim.SCALE
            d.ellipse((cx-margin,cy-margin,cx+margin,cy+margin),fill=255)
        outside=ImageChops.multiply(ImageChops.difference(im_a,im_b),ImageOps.invert(mask).convert("RGB"))
        if outside.getbbox() is not None: raise ValueError(f"Flagged E2 frame {i} differs outside the moving-puck regions")
        checked+=1
    return {"R1_E1_trial":"T2-3DAF6F","E1_cross_history_identical":True,"R1_E2_trial":"T1-3BD9A6","E2_frames_checked":checked,"E2_difference_localized_to_moving_puck_regions":True,"interpretation_limit":"This excludes separate background/camera/object-appearance changes; it does not decide whether path shape itself is an unintended semantic shortcut."}


def _verify_human_records() -> dict[str, Any]:
    decision=json.loads(HUMAN_DECISION.read_text(encoding="utf-8"))
    if decision.get("pair_eligibility")!="NO_PASS": raise ValueError("Original human decision is not preserved as NO_PASS")
    returns=[]
    for reviewer in ("R1","R2"):
        for stage in ("stage1","stage2"):
            path,digest=verify_lock(reviewer,stage)
            verify_response_sheet(reviewer,stage,path)
            returns.append({"reviewer":reviewer,"stage":stage,"sha256":digest})
    return {"original_human_decision_sha256":_sha(HUMAN_DECISION),"four_locked_submissions":returns,"NO_PASS_preserved":True}


def _review_hashes() -> list[dict[str, str]]:
    result=[]
    for reviewer in ("R1","R2"):
        for stage in ("stage1","stage2"):
            p=ROOT/"data/review_returns"/reviewer/f"{stage}.csv"
            result.append({"reviewer_label":reviewer,"stage":stage,"sha256":_sha(p)})
    return result


def main() -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=DEFAULT_OUTPUT)
    args=parser.parse_args()
    output=args.output.expanduser()
    if not output.is_absolute(): output=(ROOT/output).resolve()
    record=build_record(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o444)
    with os.fdopen(fd,"w",encoding="utf-8") as stream:
        json.dump(record,stream,indent=2,ensure_ascii=False);stream.write("\n");stream.flush();os.fsync(stream.fileno())
    print(json.dumps({"output":str(output.resolve()),"automated_status":record["automated_status"],"failed_checks":record["failed_checks"],"checks":{k:v["status"] for k,v in record["automated_checks"].items()}},indent=2,ensure_ascii=False))
    return 0 if record["automated_status"]=="PASS" else 2


if __name__=="__main__":
    raise SystemExit(main())
