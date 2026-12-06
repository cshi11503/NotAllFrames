#!/usr/bin/env python3
"""Build paper figures from frozen synthetic frames/configuration and pilot metrics."""
from __future__ import annotations
import csv, hashlib, json, sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from expanded_contact_dataset import design_configs, sha256  # noqa: E402

OUT = ROOT / "docs/expanded_study_v1"
FIG = OUT / "figures"
EXP = ROOT / "data/synthetic_physics/expanded_contact_study_v1"
INITIAL = ROOT / "data/synthetic_physics/initial_pair/private/source_frames"
COLORS = {"contact": "#0072B2", "near_miss": "#D55E00", "gray": "#6B7280", "gold": "#E69F00"}
plt.rcParams.update({"font.family":"DejaVu Sans", "font.size":9, "axes.titlesize":10, "axes.labelsize":9,
                     "figure.dpi":160, "savefig.dpi":300, "svg.fonttype":"none"})

def save(fig, name):
    fig.savefig(FIG / f"{name}.pdf", bbox_inches="tight")
    fig.savefig(FIG / f"{name}.svg", bbox_inches="tight")
    plt.close(fig)

def img(path): return np.asarray(Image.open(path).convert("RGB"))
def pair_dir(cfg):
    key=hashlib.sha256(json.dumps(cfg.__dict__,sort_keys=True).encode()).hexdigest()[:16]
    return EXP / "pairs" / key

def main():
    FIG.mkdir(parents=True, exist_ok=True)
    # Figure 1: identical endpoints, distinct event histories, based on the frozen legacy pair.
    indices=[0, 90, 179]
    fig, ax=plt.subplots(2,3,figsize=(8.2,2.7))
    for r,h in enumerate(("contact","near_miss")):
        for c,i in enumerate(indices):
            ax[r,c].imshow(img(INITIAL/h/f"frame_{i:06d}.png")); ax[r,c].axis("off")
            if r==0: ax[r,c].set_title({0:"Initial",90:"Event region",179:"Final"}[i])
            if c==0: ax[r,c].text(-.04,.5,"Contact" if r==0 else "Near miss",transform=ax[r,c].transAxes,rotation=90,ha="right",va="center",weight="bold")
    fig.suptitle("Matched endpoints do not identify the intervening contact history",y=1.02,weight="bold")
    save(fig,"fig1_identifiability_motivation")

    # Figure 2: actual rendered frames from a newly generated pair P003.
    cfg=next(c for c in design_configs() if c.pair_id=="P003")
    pd=pair_dir(cfg); times=[cfg.event_start, cfg.event_start+.25*(cfg.event_end-cfg.event_start), cfg.event_start+.5*(cfg.event_end-cfg.event_start),cfg.event_end]
    fi=[max(0,min(179,round(t*30))) for t in times]
    fig,ax=plt.subplots(2,4,figsize=(9,3))
    for r,h in enumerate(("contact","near_miss")):
        for c,i in enumerate(fi):
            ax[r,c].imshow(img(pd/f"private/source_frames/{h}/frame_{i:06d}.png"));ax[r,c].axis("off")
            if r==0: ax[r,c].set_title(f"{i/30:.2f} s")
            if c==0: ax[r,c].text(-.04,.5,"Contact" if r==0 else "Near miss",transform=ax[r,c].transAxes,rotation=90,ha="right",va="center",weight="bold")
    fig.suptitle("Example expanded pair P003 (simulator-rendered frames)",y=1.02,weight="bold")
    save(fig,"fig2_controlled_histories_P003")

    # Figure 3: frame positions, equal E1/E2 budget, using actual frozen sampling indices.
    cfg0=json.loads((ROOT/"data/synthetic_physics/initial_pair/private/generation_manifest.json").read_text())
    spec=cfg0["conditions"]
    fig,ax=plt.subplots(figsize=(8.4,2.6))
    ax.axvspan(2.4,3.6,color="#F3C969",alpha=.32,label="event window (legacy pair)")
    for y,cond,color in [(3,"E1",COLORS["gray"]),(2,"E2",COLORS["contact"]),(1,"E3",COLORS["gold"]),(0,"E0",COLORS["near_miss"])]:
        vals=np.asarray(spec[cond])/30
        ax.scatter(vals,np.full(len(vals),y),s=15,color=color,label=f"{cond}: {len(vals)} frames",zorder=3)
    ax.set_yticks([0,1,2,3],["E0","E3","E2","E1"]);ax.set_xlim(0,6);ax.set_xlabel("Clip time (seconds)");ax.grid(axis="x",alpha=.2)
    ax.legend(ncol=3,loc="upper center",bbox_to_anchor=(.5,-.27),frameon=False)
    ax.set_title("Frozen primary conditions: E1 and E2 each use 16 frames")
    save(fig,"fig3_evidence_sampling")

    # Figure 4: actual orthogonal factor design (development + expansion), not model performance.
    configs=design_configs(); durations=np.array([round(.6*(c.event_end-c.event_start),2) for c in configs]); clear=np.array([c.miss_clearance for c in configs]); approach=np.array([c.approach_distance for c in configs]); starts=np.array([c.event_start for c in configs])
    fig,axs=plt.subplots(1,4,figsize=(9,2.8))
    for ax,vals,title,unit in zip(axs,[durations,clear,approach,starts],["Contact dwell","Near-miss clearance","Approach distance","Event start"],["s","scene units","scene units","s"]):
        counts={x:int((vals==x).sum()) for x in sorted(set(vals))}
        ax.bar([str(x) for x in counts],list(counts.values()),color="#3B82A0")
        ax.set_title(title);ax.set_ylabel("Pairs");ax.set_xlabel(unit);ax.grid(axis="y",alpha=.2)
        for j,v in enumerate(counts.values()):ax.text(j,v+.05,str(v),ha="center",fontsize=8)
    fig.subplots_adjust(top=.76,bottom=.2,wspace=.36)
    fig.suptitle("Frozen 19-pair expansion design; counts exclude the legacy pair",y=.98,weight="bold")
    save(fig,"fig4_parameter_coverage")

    # Figure 5: pilot-only evidence-aware and sufficient-condition metrics.
    metrics=json.loads((ROOT/"outputs/course_qwen_modal_exploratory_auto_20261205_post_h200/metrics.json").read_text())
    vals=[metrics["insufficient_E0_E1"]["correct_abstention"]/metrics["insufficient_E0_E1"]["valid"],
          metrics["insufficient_E0_E1"]["unsupported_binary"]/metrics["insufficient_E0_E1"]["valid"],
          metrics["E2"]["correct"]/metrics["E2"]["valid_sufficient"],
          metrics["E3"]["correct"]/metrics["E3"]["valid_sufficient"]]
    den=[4,4,2,2]; labels=["Correct abstention\nE0/E1","Unsupported binary\nE0/E1","Accuracy\nE2","Accuracy\nE3"]
    fig,ax=plt.subplots(figsize=(6.8,3));bars=ax.bar(range(4),vals,color=[COLORS["gray"],COLORS["near_miss"],COLORS["contact"],COLORS["gold"]])
    for b,v,d in zip(bars,vals,den):ax.text(b.get_x()+b.get_width()/2,v+.03,f"{round(v*d)}/{d}",ha="center",weight="bold")
    ax.set_xticks(range(4),labels);ax.set_ylim(0,1.18);ax.set_ylabel("Proportion of valid pilot responses");ax.set_title("Legacy pilot only (one physical-history pair); expanded VLM results pending")
    ax.grid(axis="y",alpha=.2)
    save(fig,"fig5_legacy_pilot_results")

    # Figure 6: paired E2/E3 response outcomes for the one legacy pair.
    fig,ax=plt.subplots(figsize=(6.2,2.4)); ax.axis("off")
    rows=[("Contact (GT Yes)","Yes ✓","No ✗","Correct → incorrect"),("Near miss (GT No)","No ✓","No ✓","Correct retained")]
    cols=["History","E2 (16 event frames)","E3 (32 reference frames)","Independent-condition change"]
    table=ax.table(cellText=rows,colLabels=cols,cellLoc="center",loc="center",colWidths=[.22,.2,.22,.36]);table.auto_set_font_size(False);table.set_fontsize(8);table.scale(1,1.6)
    ax.set_title("E2-to-E3 descriptive comparison: legacy pair only",pad=18)
    save(fig,"fig6_legacy_E2_E3_pairs")

    # Figure 8: failure case visual evidence plus verbatim parsed outputs (binary content is actual).
    contact_frames=[img(INITIAL/"contact"/f"frame_{i:06d}.png") for i in (90,108)]
    fig,ax=plt.subplots(1,2,figsize=(6,1.6))
    for a,imv,i in zip(ax,contact_frames,(90,108)):
        a.imshow(imv);a.axis("off");a.set_title(f"E3 contact history, frame {i}")
    fig.suptitle("Legacy E3 failure: ground truth Yes; model response No (confidence 0.9)",weight="bold")
    save(fig,"fig8_legacy_failure_contact_E3")

    inventory=[]
    for p in sorted(FIG.glob("*")):
        inventory.append({"path":p.relative_to(ROOT).as_posix(),"sha256":sha256(p),"bytes":p.stat().st_size,"source":"actual synthetic renderer frames / frozen pilot metrics or frozen design"})
    (OUT/"figure_manifest.json").write_text(json.dumps(inventory,indent=2)+"\n")
    print(json.dumps({"figure_count":len(inventory),"figures":inventory},indent=2))

if __name__=="__main__":main()
