"""Offline RGB-only tracking/selection evaluation on the frozen 19-pair set.

The selector receives only ordered RGB arrays. The later evaluation join reads
private simulator annotations strictly after selections have been produced.
No model calls are made.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import platform
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import PIL
import cv2
from PIL import Image, ImageDraw
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "src"))

from geometry_guided import (content_seed, geometry_guided_indices,
    minimum_distance_indices, motion_indices, oracle_event_indices,
    seeded_random_indices, track_video, uniform_indices)
from physical_evidence_verifier import Observation, Certificate, verify_contact_event

DATA = REPO / "data/synthetic_physics/expanded_contact_study_v1"
PAIRS = DATA / "pairs"
CONFIG = json.loads((REPO / "configs/expanded_contact_study_v1.json").read_text())
OUT = REPO / "outputs/method_development/geometry_guided_v1"
FPS = 30.0
BUDGET = 16
METHODS = ("uniform", "seeded_random", "motion", "minimum_distance", "geometry_guided", "oracle_event_aware")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def read_frames(pair: Path, history_name: str) -> tuple[list[np.ndarray], list[Path]]:
    paths = sorted((pair / f"private/source_frames/{history_name}").glob("frame_*.png"))
    frames = [np.asarray(Image.open(p).convert("RGB")) for p in paths]
    return frames, paths


def gt_contact_by_frame(trace_rows: list[dict[str, str]], n: int) -> list[bool]:
    times = np.asarray([float(r["time_seconds"]) for r in trace_rows])
    vals = np.asarray([r["contact"].lower() == "true" for r in trace_rows], dtype=bool)
    return [bool(vals[int(np.argmin(np.abs(times-i/FPS)))]) for i in range(n)]


def add_selection_quality(out_rows: list[dict], selected: list[int], gt_d: np.ndarray, estimated_d: np.ndarray,
                          contact_frames: list[bool], event_window: tuple[float, float],
                          label: str, method: str) -> dict:
    n = len(gt_d)
    ids = np.asarray(selected, dtype=int)
    times = ids / FPS
    in_event = (times >= event_window[0]) & (times <= event_window[1])
    slope = np.gradient(gt_d) * FPS
    within = (np.arange(n)/FPS >= event_window[0]) & (np.arange(n)/FPS <= event_window[1])
    approach = bool(np.any((slope[ids] < -0.5) & in_event))
    departure = bool(np.any((slope[ids] > 0.5) & in_event))
    gt_min = int(np.argmin(np.where(within, gt_d, np.inf)))
    redundancy = sum(1 for i, a in enumerate(selected) for b in selected[i+1:] if abs(a-b) <= 3)
    contact_mask = np.asarray(contact_frames, dtype=bool)
    contact_total = int(contact_mask.sum())
    contact_coverage = (float(contact_mask[ids].sum()/contact_total) if contact_total else None)
    closest = (int(min(abs(int(i)-gt_min) for i in ids)) if label == "no" else None)
    min_selected = float(np.min(gt_d[ids]))
    measured=estimated_d[ids]
    measured=measured[np.isfinite(measured)]
    min_measured=float(np.min(measured)) if len(measured) else float("nan")
    # A fixed, explicitly tolerance-based geometric baseline. This is not an
    # exact physical contact certificate; threshold includes a coarse pixel error
    # allowance and is used only as a diagnostic classifier.
    geom_pred = "yes" if np.isfinite(min_measured) and min_measured <= 8.0 else "no"
    return {
        "method": method, "selected_indices": " ".join(map(str, selected)),
        "frame_count": len(selected), "chronological": selected == sorted(selected),
        "event_window_coverage": bool(in_event.any()),
        "contact_frame_coverage_fraction": contact_coverage,
        "closest_approach_frame_distance": closest,
        "closest_approach_within_2_frames": (closest <= 2 if closest is not None else None),
        "approach_coverage": approach, "departure_coverage": departure,
        "temporal_redundant_pairs_within_3_frames": redundancy,
        "mean_selected_spacing_frames": float(np.diff(ids).mean()) if len(ids)>1 else 0.0,
        "minimum_selected_gt_surface_gap_px": min_selected,
        "minimum_selected_rgb_surface_gap_px": min_measured,
        "geometry_only_prediction_tolerance_8px": geom_pred,
    }


def _draw_overlay(rgb: np.ndarray, row: dict, title: str, path: Path) -> None:
    im = Image.fromarray(rgb).convert("RGB")
    dr = ImageDraw.Draw(im)
    for det, color in ((row["red"], "#dc2626"), (row["blue"], "#2563eb")):
        x, y, r = det["center_x"], det["center_y"], det["radius"]
        dr.ellipse((x-r, y-r, x+r, y+r), outline=color, width=3)
        dr.line((x-7,y,x+7,y), fill=color, width=2); dr.line((x,y-7,x,y+7), fill=color, width=2)
    dr.rectangle((18, 18, 570, 76), fill="#ffffff")
    dr.text((28, 28), title, fill="#111827")
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    cfg_by_id = {x["pair_id"]: x for x in CONFIG["pairs"]}
    frame_metrics, selections, tracking_rows, clip_cache = [], [], [], {}
    source_hash_inventory = []

    # Stage 1: selectors see only ordered RGB arrays. In particular, this loop
    # does not open simulator traces, label keys, event intervals, E2 indices, or
    # prior responses. Source-directory names are deliberately discarded after
    # loading the RGB sequence.
    selected_clips = []
    for pair in sorted(PAIRS.iterdir()):
        if not pair.is_dir():
            continue
        pair_meta = json.loads((pair/"private/generation_manifest.json").read_text())
        pair_id = pair_meta["automated_eligibility"]["pair_id"]
        for source_dir in sorted((pair/"private/source_frames").iterdir()):
            if not source_dir.is_dir():
                continue
            paths = sorted(source_dir.glob("frame_*.png"))
            frames = [np.asarray(Image.open(p).convert("RGB")) for p in paths]
            started = time.perf_counter()
            track = track_video(frames, FPS)
            track_seconds = time.perf_counter()-started
            if len(frames) != 180:
                raise RuntimeError(f"unexpected frozen clip length: {pair_id}")
            seed = content_seed(frames)
            selector_fns={"uniform":lambda:uniform_indices(len(frames),BUDGET),
                "seeded_random":lambda:seeded_random_indices(len(frames),BUDGET,seed),
                "motion":lambda:motion_indices(frames,BUDGET),
                "minimum_distance":lambda:minimum_distance_indices(track,BUDGET),
                "geometry_guided":lambda:geometry_guided_indices(track,BUDGET)}
            selected_map={};selection_runtimes={}
            for method,fn in selector_fns.items():
                started=time.perf_counter();selected_map[method]=fn();selection_runtimes[method]=time.perf_counter()-started
            source_hashes = [sha256_bytes(p.read_bytes()) for p in paths]
            selected_clips.append({"pair":pair,"pair_id":pair_id,"first_frame_hash":source_hashes[0],
                # Do not retain source RGB arrays; plotting/demo reread only the
                # needed frames incrementally to bound memory.
                "frames":None,"paths":paths,"track":track,"selected_map":selected_map,
                "seed":seed,"track_seconds":track_seconds,"selection_runtimes":selection_runtimes,
                "all_source_hashes":source_hashes})

    # Stage 2: separate evaluation-only join. Ground-truth labels, simulator
    # geometry, event interval, frozen E2 indices, and VLM outputs enter only here.
    for clip in selected_clips:
        pair,pair_id=clip["pair"],clip["pair_id"]
        frame_rows=load_rows(pair/"private/source_frame_manifest.csv")
        grouped_rows=defaultdict(list)
        for r in frame_rows: grouped_rows[r["history_id"]].append(r)
        gt_by_hash={}
        for ghist,grows in grouped_rows.items():
            grows=sorted(grows,key=lambda x:int(x["source_frame_index"]))
            fingerprint=hashlib.sha256("".join(x["source_frame_sha256"] for x in grows).encode()).hexdigest()
            gt_by_hash[fingerprint]=grows[0]
        clip_fingerprint=hashlib.sha256("".join(clip["all_source_hashes"]).encode()).hexdigest()
        gt=gt_by_hash.get(clip_fingerprint)
        if gt is None:
            raise RuntimeError(f"could not join pixel clip to evaluation key for {pair_id}")
        hist,label=gt["history_id"],gt["answer"].lower()
        rows=sorted([r for r in frame_rows if r["history_id"]==hist],key=lambda x:int(x["source_frame_index"]))
        if len(rows)!=len(clip["paths"]): raise RuntimeError("ground-truth row count mismatch")
        meta=json.loads((pair/"private/generation_manifest.json").read_text())
        event_window=tuple(map(float,meta["event_window_seconds"]))
        selected_map=clip["selected_map"]
        e2=sorted(int(r["source_frame_index"]) for r in load_rows(pair/"private/input_manifest.csv")
                   if r["history_id"]==hist and r["condition"]=="E2")
        selected_map["oracle_event_aware"]=e2
        if len(e2)!=BUDGET or len(set(e2))!=BUDGET: raise RuntimeError("frozen E2/oracle indices invalid")
        ordered_rows=rows
        gt_puck_x=np.asarray([float(r["puck_x"])*2 for r in ordered_rows]);gt_puck_y=np.asarray([float(r["puck_y"])*2 for r in ordered_rows])
        pair_cfg=cfg_by_id[pair_id]["config"]
        bx=(float(pair_cfg["bumper_x"])+float(pair_cfg["scene_offset_x"]))*2
        by=(float(pair_cfg["bumper_y"])+float(pair_cfg["scene_offset_y"]))*2
        rp,rb=float(pair_cfg["puck_radius"])*2,float(pair_cfg["bumper_radius"])*2
        gt_dist=np.hypot(gt_puck_x-bx,gt_puck_y-by)-rp-rb
        trace=[r for r in load_rows(pair/"private/simulator_trace.csv") if r["history_id"]==hist]
        contact_frames=gt_contact_by_frame(trace,len(clip["paths"]))
        source_hash_inventory.append({"pair_id":pair_id,"history_id":hist,"frame_count":len(clip["paths"]),"source_frame_sha256":clip["all_source_hashes"]})
        center_err=[];puck_rerr=[];bumper_rerr=[];dist_err=[]
        for i,tr in enumerate(clip["track"]):
            if not tr.red.visible or not tr.blue.visible: continue
            center_err.extend((math.hypot(tr.red.center_x-gt_puck_x[i],tr.red.center_y-gt_puck_y[i]),math.hypot(tr.blue.center_x-bx,tr.blue.center_y-by)))
            puck_rerr.append(abs(tr.red.radius-rp));bumper_rerr.append(abs(tr.blue.radius-rb));dist_err.append(abs(float(tr.surface_distance_px)-float(gt_dist[i])))
        fails=sum(not x.red.visible or not x.blue.visible for x in clip["track"])
        tracking_rows.append({"pair_id":pair_id,"history_id":hist,"label":label,"frames":len(clip["paths"]),"tracking_failures":fails,
            "tracking_failure_rate":fails/len(clip["paths"]),"center_error_mean_px":float(np.mean(center_err)),"center_error_p95_px":float(np.percentile(center_err,95)),
            "center_error_max_px":float(np.max(center_err)),"puck_radius_error_mean_px":float(np.mean(puck_rerr)),"bumper_radius_error_mean_px":float(np.mean(bumper_rerr)),
            "surface_distance_error_mean_px":float(np.mean(dist_err)),"surface_distance_error_p95_px":float(np.percentile(dist_err,95)),"tracking_runtime_s":clip["track_seconds"]})
        for method,ids in selected_map.items():
            if len(ids)!=BUDGET or len(set(ids))!=BUDGET or ids!=sorted(ids): raise RuntimeError(f"selection contract failed {pair_id}/{method}")
            rgb_dist=np.asarray([np.nan if x.surface_distance_px is None else x.surface_distance_px for x in clip["track"]])
            q=add_selection_quality([],ids,gt_dist,rgb_dist,contact_frames,event_window,label,method)
            q.update({"pair_id":pair_id,"history_id":hist,"label":label,"pair_stage":cfg_by_id[pair_id]["stage"],
                "selector_runtime_s":clip["selection_runtimes"].get(method,0.0),
                "rgb_full_clip_preprocessing_s":clip["track_seconds"]+clip["selection_runtimes"].get(method,0.0),
                "random_seed_from_rgb_sha256":clip["seed"] if method=="seeded_random" else ""})
            selections.append(q)
        clip_cache[(pair_id,hist)]=(pair,[],clip["paths"],clip["track"],selected_map,label,gt_dist,contact_frames,event_window,(bx,by,rp,rb),rows)

    # Save exact selection outputs (source manifests remain untouched).
    def write_csv(path: Path, rows: list[dict]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        if not rows: return
        with path.open("w",newline="",encoding="utf-8") as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    write_csv(OUT/"tracking_metrics_by_history.csv",tracking_rows)
    write_csv(OUT/"frame_selection_by_history.csv",selections)
    (OUT/"source_hash_inventory.json").write_text(json.dumps(source_hash_inventory,indent=2)+"\n")

    # Build aggregate by class/method.
    aggregate=[]
    for label in ("yes","no"):
      for method in METHODS:
        subset=[x for x in selections if x["label"]==label and x["method"]==method]
        aggregate.append({"label":label,"method":method,"histories":len(subset),
          "event_window_coverage_count":sum(bool(x["event_window_coverage"]) for x in subset),
          "approach_coverage_count":sum(bool(x["approach_coverage"]) for x in subset),
          "departure_coverage_count":sum(bool(x["departure_coverage"]) for x in subset),
          "mean_contact_frame_coverage":(float(np.mean([x["contact_frame_coverage_fraction"] for x in subset if x["contact_frame_coverage_fraction"] is not None])) if label=="yes" else None),
          "closest_approach_within_2_count":(sum(bool(x["closest_approach_within_2_frames"]) for x in subset) if label=="no" else None),
          "mean_redundant_pairs_within_3":float(np.mean([x["temporal_redundant_pairs_within_3_frames"] for x in subset])),
          "geometry_only_correct_count":sum(x["geometry_only_prediction_tolerance_8px"]==label for x in subset),
          "geometry_only_accuracy":sum(x["geometry_only_prediction_tolerance_8px"]==label for x in subset)/len(subset) if subset else None,
          "mean_min_selected_gt_gap_px":float(np.mean([x["minimum_selected_gt_surface_gap_px"] for x in subset]))})
    write_csv(OUT/"selection_method_summary.csv",aggregate)
    tracking_summary={}
    for k in ("center_error_mean_px","center_error_p95_px","center_error_max_px","puck_radius_error_mean_px","bumper_radius_error_mean_px","surface_distance_error_mean_px","surface_distance_error_p95_px","tracking_failure_rate","tracking_runtime_s"):
        vals=[x[k] for x in tracking_rows]
        tracking_summary[k]={"mean":float(np.mean(vals)),"p95":float(np.percentile(vals,95)),"max":float(np.max(vals))}
    tracking_summary.update({"histories":len(tracking_rows),"frames":sum(x["frames"] for x in tracking_rows),
        "tracking_failures":sum(x["tracking_failures"] for x in tracking_rows),"total_tracker_wall_s":sum(x["tracking_runtime_s"] for x in tracking_rows),
        "confidence_assumption_note":"Fixed 2.5 px center and 1.5 px radius per-object error bounds were frozen before aggregate evaluation; calibration assessment is reported separately."})
    (OUT/"tracking_summary.json").write_text(json.dumps(tracking_summary,indent=2)+"\n")

    # Diagnostic plots and an interactive, local HTML showcase use real RGB frames.
    _make_figures(clip_cache, tracking_rows, aggregate)
    _make_demo(clip_cache)
    _support_audit(clip_cache)
    _write_run_record()
    print(f"Wrote offline results to {OUT}")
    print(json.dumps({"tracking":tracking_summary,"selection_summary":aggregate},indent=2))


def _make_figures(cache, tracking_rows, aggregate):
    figdir=OUT/"figures";figdir.mkdir(parents=True,exist_ok=True)
    # One representative visual is selected by frozen physical design, P008, not
    # by observed model performance. Preserve both polarity examples.
    sample=[v for k,v in cache.items() if k[0]=="P008"]
    for pair,frames,paths,track,sel,label,gt_d,contacts,window,geom,rows in sample:
        for idx in sel["geometry_guided"]:
            det={"red":track[idx].red.__dict__,"blue":track[idx].blue.__dict__}
            rgb=np.asarray(Image.open(paths[idx]).convert("RGB"))
            gap=track[idx].surface_distance_px
            _draw_overlay(rgb,det,f"P008 {label}; frame {idx}; estimated surface gap {gap:.1f}px",figdir/f"P008_{label}_frame_{idx:03d}.png")
        fig,ax=plt.subplots(figsize=(10,4))
        ts=np.arange(len(track))/FPS; d=np.asarray([x.surface_distance_px for x in track])
        ax.plot(ts,d,color="#34495e",lw=1.6); ax.axhline(0,color="#555",ls="--",lw=1,label="estimated circle contact")
        ax.axvspan(window[0],window[1],color="#f59e0b",alpha=.14,label="construction opportunity window (evaluation only)")
        for name,color in (("uniform","#7c3aed"),("geometry_guided","#dc2626")):
            ix=sel[name];ax.scatter(np.asarray(ix)/FPS,d[ix],s=24,label=name.replace('_',' '),color=color)
        ax.set(xlabel="time (s)",ylabel="RGB-estimated surface separation (px)",title=f"P008 {label}: tracking and fixed 16-frame selections")
        ax.legend(ncol=2,fontsize=8);fig.tight_layout();fig.savefig(figdir/f"P008_{label}_distance_selection.png",dpi=160);plt.close(fig)
    # Population comparison: geometry-only accuracy and redundancy.
    labels=["yes","no"]
    fig,axes=plt.subplots(1,2,figsize=(12,4.2))
    methods=list(METHODS); xpos=np.arange(len(methods));w=.36
    for j,label in enumerate(labels):
        vals=[next(x for x in aggregate if x['label']==label and x['method']==m)['geometry_only_accuracy'] for m in methods]
        axes[0].bar(xpos+(j-.5)*w,vals,width=w,label="contact" if label=="yes" else "near-miss",color="#2563eb" if label=="yes" else "#f97316")
        red=[next(x for x in aggregate if x['label']==label and x['method']==m)['mean_redundant_pairs_within_3'] for m in methods]
        axes[1].bar(xpos+(j-.5)*w,red,width=w,label="contact" if label=="yes" else "near-miss",color="#2563eb" if label=="yes" else "#f97316")
    axes[0].set_ylim(0,1.05);axes[0].set_ylabel("geometry-only accuracy (count/19)");axes[0].set_title("16-frame RGB proximity baseline")
    axes[1].set_ylabel("mean selected pairs within 3 frames");axes[1].set_title("Temporal redundancy")
    for ax in axes: ax.set_xticks(xpos, [m.replace('_','\n') for m in methods],fontsize=8);ax.legend()
    fig.tight_layout();fig.savefig(figdir/"selection_comparison.png",dpi=180);plt.close(fig)


def _make_demo(cache):
    from structured_evidence import build_structured_observations
    # Copy only a representative actual clip to a self-contained demo directory.
    key=next(k for k in sorted(cache) if k[0]=="P008" and cache[k][5]=="yes")
    pair,frames,paths,track,sel,label,gt_d,contacts,window,geom,rows=cache[key]
    demo=OUT/"demo";asset=demo/"frames";asset.mkdir(parents=True,exist_ok=True)
    for i,p in enumerate(paths):
        im=Image.open(p).convert("RGB")
        tr=track[i];dr=ImageDraw.Draw(im)
        for det,color in ((tr.red,"#dc2626"),(tr.blue,"#2563eb")):
            x,y,r=det.center_x,det.center_y,det.radius
            dr.ellipse((x-r,y-r,x+r,y+r),outline=color,width=3)
            dr.line((x-6,y,x+6,y),fill=color,width=2);dr.line((x,y-6,x,y+6),fill=color,width=2)
        im.save(asset/f"frame_{i:03d}.jpg",quality=88)
    ddata=[None if x.surface_distance_px is None else round(x.surface_distance_px,3) for x in track]
    # Existing E2 response is cached data; no new inference is performed.
    raw_path=REPO/"outputs/expanded_primary_h200_20261205/raw_outputs.jsonl"
    cached=None
    for line in raw_path.open():
        row=json.loads(line)
        if row.get("pair_id")=="P008" and row.get("history_id")==key[1] and row.get("condition")=="E2":
            cached={"answer":row.get("answer"),"response_valid":row.get("response_valid"),"raw_output":row.get("raw_output")}
            break
    geometry_obs=build_structured_observations(track,sel["geometry_guided"],FPS)
    payload={"frame_count":len(paths),"fps":FPS,"distance":ddata,
        "selected":{"uniform":sel["uniform"],"geometry_guided":sel["geometry_guided"]},
        "geometry_observations":geometry_obs,"cached_response":cached,"frame_dir":"frames/"}
    html='''<!doctype html><meta charset="utf-8"><title>Seeing Enough — Geometry-guided demo</title>
<style>body{font:15px system-ui;margin:24px;background:#f4f6f8;color:#17202a}main{max-width:1100px;margin:auto}img{width:min(100%,960px);background:white;border:1px solid #ccd}canvas{width:100%;height:230px;background:white;border:1px solid #ccd}.row{display:flex;gap:14px;align-items:center;flex-wrap:wrap}.tag{padding:3px 8px;background:#e5e7eb;border-radius:5px}table{border-collapse:collapse;width:100%;font-size:13px}td,th{padding:6px;border-bottom:1px solid #ccd;text-align:left}button{cursor:pointer}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#fff;padding:12px;border:1px solid #ccd;border-radius:6px}.note{color:#566}</style>
<main><h1>RGB geometry-guided evidence selection</h1><p>Actual frozen synthetic contact clip P008. Circles/crosshairs show RGB-derived detections. Cached E2 model output is shown as archival data; no live inference occurs.</p>
<div class="row"><button id="play">Play / pause</button><input id="slider" type="range" min="0" max="179" value="0" style="flex:1"><span id="frame"></span><span id="gap" class="tag"></span></div>
<img id="view"><canvas id="plot" width="1000" height="230"></canvas><p><b>Uniform 16:</b> <span id="uniform"></span></p><p><b>Geometry-guided 16:</b> <span id="guided"></span></p>
<h2>Selected-frame tracker evidence</h2><p class="note">All measurements are RGB-derived estimates. Error bounds are fixed renderer-specific allowances, not real-world calibrated confidence intervals.</p><table><thead><tr><th>Frame / time</th><th>Surface gap (px)</th><th>Uncertainty bound</th><th>Relative motion (px/s)</th></tr></thead><tbody id="obs"></tbody></table><h2>Current frame geometry</h2><pre id="current"></pre>
<details><summary>Cached E2 Qwen response (historical RGB-only output)</summary><p class="note">This archival response used the frozen E2 frame set. It is not a response to the geometry-augmented condition and is not reusable for the frozen pilot unless inputs, prompt, and model configuration match exactly.</p><pre id="response"></pre></details><p>No geometry-only or geometry-augmented model response is cached. Those conditions are not represented as completed.</p><p>Selection uses image-derived RGB measurements only. The construction event window and simulator label were not passed to the selector.</p></main>
<script>const D=__DATA__;let i=0,timer=null;const im=document.querySelector('#view'),s=document.querySelector('#slider'),ctx=document.querySelector('#plot').getContext('2d'),obs=new Map(D.geometry_observations.map(x=>[x.frame_index,x]));function draw(){i=+s.value;im.src='frames/frame_'+String(i).padStart(3,'0')+'.jpg';document.querySelector('#frame').textContent='frame '+i+' / 179';let o=obs.get(i);document.querySelector('#gap').textContent='estimated surface gap: '+D.distance[i]+' px'+(o?' ±'+o.surface_separation.error_bound_px+' px':'');document.querySelector('#current').textContent=o?JSON.stringify(o,null,2):'No selected-frame structured record; the image remains available for inspection.';ctx.clearRect(0,0,1000,230);let vals=D.distance.filter(x=>x!==null),mn=Math.min(...vals),mx=Math.max(...vals);ctx.beginPath();D.distance.forEach((v,j)=>{if(v===null)return;let x=20+j*960/179,y=210-(v-mn)/(mx-mn)*190;j?ctx.lineTo(x,y):ctx.moveTo(x,y)});ctx.strokeStyle='#34495e';ctx.lineWidth=2;ctx.stroke();for(let [key,col] of [['uniform','#7c3aed'],['geometry_guided','#dc2626']])for(let j of D.selected[key]){let x=20+j*960/179,y=210-(D.distance[j]-mn)/(mx-mn)*190;ctx.fillStyle=col;ctx.beginPath();ctx.arc(x,y,3,0,6.3);ctx.fill()}}s.oninput=draw;document.querySelector('#play').onclick=()=>{if(timer){clearInterval(timer);timer=null}else timer=setInterval(()=>{s.value=(+s.value+1)%180;draw()},80)};document.querySelector('#uniform').textContent=D.selected.uniform.join(', ');document.querySelector('#guided').textContent=D.selected.geometry_guided.join(', ');document.querySelector('#response').textContent=JSON.stringify(D.cached_response,null,2);for(const o of D.geometry_observations){let tr=document.createElement('tr');let vals=[o.frame_index+' / '+o.timestamp_s.toFixed(3)+' s',o.surface_separation.estimate_px.toFixed(2),'+/- '+o.surface_separation.error_bound_px+' px',o.relative_motion.surface_separation_rate_px_s===null?'n/a':o.relative_motion.surface_separation_rate_px_s.toFixed(2)];for(const v of vals){let td=document.createElement('td');td.textContent=v;tr.appendChild(td)}tr.onclick=()=>{s.value=o.frame_index;draw();window.scrollTo({top:0,behavior:'smooth'})};document.querySelector('#obs').appendChild(tr)}draw();</script>'''.replace('__DATA__',json.dumps(payload,separators=(',',':')))
    (demo/"index.html").write_text(html)


def _support_audit(cache):
    """Offline evidence support for already cached responses; never changes them."""
    raw_path=REPO/"outputs/expanded_primary_h200_20261205/raw_outputs.jsonl"
    records=[json.loads(x) for x in raw_path.open()]
    audit=[]
    # A fixed clip-wide query interval and conservative development assumptions.
    # 300 px/s is independent of hidden traces; adequacy is checked only afterward.
    speed=300.0; center_error=2.5; radius_error=1.5
    for r in records:
        pair_id,hist,cond=r["pair_id"],r["history_id"],r["condition"]
        key=(pair_id,hist)
        if key not in cache: continue
        pair,frames,paths,track,sel,label,gt_d,contacts,window,geom,source_rows=cache[key]
        manifest=load_rows(pair/"private/input_manifest.csv")
        idx=sorted(int(x["source_frame_index"]) for x in manifest if x["history_id"]==hist and x["condition"]==cond)
        obs=[]
        for i in idx:
            tr=track[i]
            if not tr.red.visible or not tr.blue.visible: continue
            obs.append(Observation(timestamp=i/FPS,object_a=(tr.red.center_x,tr.red.center_y),object_b=(tr.blue.center_x,tr.blue.center_y),
                error_a=tr.red.center_error_bound,error_b=tr.blue.center_error_bound))
        valid_idx=[i for i in idx if track[i].red.visible and track[i].blue.visible]
        # Use conservative lower radii for positive and upper radii for negative.
        rad_red=float(np.median([track[i].red.radius for i in valid_idx])) if valid_idx else 0.0
        rad_blue=float(np.median([track[i].blue.radius for i in valid_idx])) if valid_idx else 0.0
        red_rerr=max((track[i].red.radius_error_bound for i in valid_idx),default=0.0)
        blue_rerr=max((track[i].blue.radius_error_bound for i in valid_idx),default=0.0)
        interval=(0.0,(len(paths)-1)/FPS)
        pos=verify_contact_event(obs,interval,max(0.0,rad_red-red_rerr),max(0.0,rad_blue-blue_rerr),speed)
        neg=verify_contact_event(obs,interval,rad_red+red_rerr,rad_blue+blue_rerr,speed)
        answer=r.get("answer") if r.get("response_valid") else None
        if answer not in ("yes","no"):
            status="invalid_model_response"
        elif answer=="yes":
            status=("certified_support" if pos.certificate==Certificate.CERTIFIED_POSITIVE else
                    "certified_contradiction" if neg.certificate==Certificate.CERTIFIED_NEGATIVE else "unresolved_evidence")
        else:
            status=("certified_support" if neg.certificate==Certificate.CERTIFIED_NEGATIVE else
                    "certified_contradiction" if pos.certificate==Certificate.CERTIFIED_POSITIVE else "unresolved_evidence")
        audit.append({"request_id":r["request_id"],"pair_id":pair_id,"history_id":hist,"condition":cond,
            "ground_truth_for_offline_scoring_only":label,"raw_answer":r.get("answer"),"response_valid":r.get("response_valid"),
            "support_status":status,"positive_check":pos.certificate.value,"positive_reason":pos.reason,
            "negative_check":neg.certificate.value,"negative_reason":neg.reason,"observation_count_used":len(obs),
            "query_interval_s":f"{interval[0]}..{interval[1]}","max_center_error_bound_px_red":max((track[i].red.center_error_bound for i in valid_idx),default=None),
            "max_center_error_bound_px_blue":max((track[i].blue.center_error_bound for i in valid_idx),default=None),
            "radius_error_bound_px_red":red_rerr,"radius_error_bound_px_blue":blue_rerr,"assumed_relative_speed_bound_px_s":speed,
            "note":"Audit status does not alter the model response; an unresolved result is not proof of ambiguity."})
    with (OUT/"cached_vlm_support_audit.csv").open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=list(audit[0]));w.writeheader();w.writerows(audit)
    # Score assumption coverage against hidden simulator trajectory only after
    # audit decisions have been fixed.
    max_speeds=[]
    for pair in PAIRS.iterdir():
        for rr in load_rows(pair/"private/simulator_trace.csv"):
            pass
        traces=defaultdict(list)
        for rr in load_rows(pair/"private/simulator_trace.csv"):
            traces[rr["history_id"]].append(rr)
        for hist,rrs in traces.items():
            t=np.asarray([float(x["time_seconds"]) for x in rrs]);x=np.asarray([float(x["puck_x"]) for x in rrs]);y=np.asarray([float(x["puck_y"]) for x in rrs])
            dt=np.diff(t);v=np.hypot(np.diff(x),np.diff(y))/dt*2
            max_speeds.extend(v.tolist())
    (OUT/"support_audit_summary.json").write_text(json.dumps({"cached_requests_audited":len(audit),
      "status_counts":{s:sum(x['support_status']==s for x in audit) for s in ("certified_support","certified_contradiction","unresolved_evidence","invalid_model_response")},
      "assumptions":{"window_s":"full source clip 0..5.9667","relative_speed_bound_px_s":speed,"center_error_px_per_object":"2.5 px normally; 5 px for partial silhouettes","radius_error_px_per_object":"1.5 px normally; 3 px for partial silhouettes"},
      "post_hoc_assumption_check":{"simulator_relative_speed_max_px_s_hidden_eval_only":float(max(max_speeds)),"bound_covers_all":bool(max(max_speeds)<=speed)},
      "interpretation":"A support certificate is conditional on the stated interval assumptions. No selected-frame absence is interpreted as proof of no contact."},indent=2)+"\n")


def _write_run_record():
    record={"method":"geometry_guided_v1","status":"offline complete","dataset":"frozen 19 new pairs / 38 histories",
      "frame_budget":16,"clip_frames":180,"resolution":"1280x720","fps":30,
      "deployable_selector_inputs":"RGB arrays only; no event labels, simulator trajectory, interval, private key, oracle index, or model response",
      "oracle":"reuses frozen E2 frame indices as privileged event-aware reference; not deployable",
      "previous_exposure":"All 19 pairs had prior primary VLM outputs; P001-P004 are designated development set, P005-P019 evaluation split by the pre-existing construction stage. The latter is not blind to prior model outputs or researcher inspection.",
      "human_validation":"none for expanded pairs; legacy NO-PASS preserved",
      "inference":"none; cached model responses used only in offline support audit/demo",
      "geometry_rule":"6 NMS proximity samples +4 strongest closing-rate +4 strongest opening-rate +2 fixed broad-context frames; fill collisions by alternating proximity/rate rank; 16 total",
      "fixed_classifier":"minimum selected RGB surface distance <=8 px predicts contact; tolerance-based classifier, not certificate",
      "dependency":"existing opencv-python, numpy, pillow, matplotlib requirements; no new dependency",
      "versions":{"python":platform.python_version(),"numpy":np.__version__,"opencv":cv2.__version__,"pillow":PIL.__version__},
      "sha256":{"method_source":sha256_bytes((HERE/"geometry_guided.py").read_bytes()),
        "evaluation_source":sha256_bytes((HERE/"run_offline_evaluation.py").read_bytes()),
        "experiment_config":sha256_bytes((HERE/"experiment_config.json").read_bytes()),
        "frozen_primary_config":sha256_bytes((REPO/"configs/expanded_contact_study_v1.json").read_bytes()),
        "public_request_manifest":sha256_bytes((DATA/"model_visible/request_manifest.jsonl").read_bytes()),
        "primary_raw_outputs":sha256_bytes((REPO/"outputs/expanded_primary_h200_20261205/raw_outputs.jsonl").read_bytes()),
        "selected_frame_table":sha256_bytes((OUT/"frame_selection_by_history.csv").read_bytes()),
        "tracking_metrics":sha256_bytes((OUT/"tracking_metrics_by_history.csv").read_bytes())}}
    (OUT/"run_record.json").write_text(json.dumps(record,indent=2)+"\n")


if __name__=="__main__":
    import math
    main()
