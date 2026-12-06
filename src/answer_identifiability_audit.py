"""Post-hoc answer-identifiability audit; does not alter the frozen verifier/study."""
from __future__ import annotations

import json
import math
from pathlib import Path
from fractions import Fraction

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.optimize import minimize

from src.physical_evidence_density_study import (
    CONFIG, OUT as SOURCE_OUT, load_config, make_observation, relative,
    scenario_settings, times_for_budget,
)
from src.physical_evidence_verifier import (
    Certificate, Observation, Witness, WitnessPair, _witness_status,
    verify_contact_event,
)

ROOT = Path(__file__).resolve().parents[1]
AUDIT_DIR = ROOT / "outputs/development/answer_identifiability_audit_v1"
CASES_FILE = AUDIT_DIR / "frozen_cases.json"


def audit_inputs(case: dict, cfg: dict) -> tuple[tuple[Observation, ...], dict]:
    setting = next(s for s in scenario_settings(cfg) if s[0] == case["scenario"])
    name, truth, dwell, clearance, eps, phase = setting
    bounds = cfg["coverage_modes"][case["coverage"]]
    ts = times_for_budget(int(case["budget"]), tuple(bounds))
    rsum = sum(cfg["circle_radii"])
    observations = tuple(make_observation(t, truth, dwell, clearance, eps, phase, rsum) for t in ts)
    assumptions = {
        "window": tuple(cfg["query_interval"]), "radii": tuple(cfg["circle_radii"]),
        "speed_bound": float(cfg["relative_speed_bound"]),
    }
    return observations, assumptions


def witness_status(witness: Witness, observations: tuple[Observation, ...], assumptions: dict):
    return _witness_status(witness, observations, assumptions["window"],
                           assumptions["radii"][0], assumptions["radii"][1],
                           assumptions["speed_bound"])


def path_minimum(witness: Witness, window: tuple[float, float]) -> float:
    mins = []
    for (ta, pa), (tb, pb) in zip(witness.knots, witness.knots[1:]):
        if tb < window[0] or ta > window[1]:
            continue
        a, b = max(ta, window[0]), min(tb, window[1])
        fa, fb = (a-ta)/(tb-ta), (b-ta)/(tb-ta)
        p0 = np.asarray(pa) + fa * (np.asarray(pb)-np.asarray(pa))
        p1 = np.asarray(pa) + fb * (np.asarray(pb)-np.asarray(pa))
        delta = p1-p0
        u = 0.0 if float(delta@delta) == 0 else min(1.0, max(0.0, -float(p0@delta)/float(delta@delta)))
        mins.append(float(np.linalg.norm(p0+u*delta)))
    return min(mins) if mins else math.nan


def max_speed(witness: Witness) -> float:
    return max((math.dist(a[1], b[1])/(b[0]-a[0]) for a,b in zip(witness.knots,witness.knots[1:])), default=math.nan)


def pad_observations(observations: tuple[Observation, ...], window: tuple[float,float]):
    """Use constant endpoint extension where the observation window is incomplete."""
    nodes = [(o.timestamp, relative(o), "obs", i) for i,o in enumerate(observations)]
    if observations[0].timestamp > window[0]:
        nodes.append((window[0], relative(observations[0]), "free", None))
    if observations[-1].timestamp < window[1]:
        nodes.append((window[1], relative(observations[-1]), "free", None))
    return sorted(nodes, key=lambda x:x[0])


def direct_noncontact(observations: tuple[Observation, ...], assumptions: dict):
    nodes = pad_observations(observations, assumptions["window"])
    witness = Witness(tuple((t,tuple(p)) for t,p,_,_ in nodes))
    valid, contact, reason = witness_status(witness, observations, assumptions)
    if valid and not contact:
        return witness, reason
    return None, reason


def direct_sample_path(observations: tuple[Observation, ...], assumptions: dict):
    nodes=pad_observations(observations,assumptions["window"])
    witness=Witness(tuple((t,tuple(p)) for t,p,_,_ in nodes))
    valid,contact,reason=witness_status(witness,observations,assumptions)
    return (witness,contact,reason) if valid else (None,None,reason)


def no_contact_path_length_bound(observations: tuple[Observation, ...], assumptions: dict,
                                 boundary_subdivisions: int = 360):
    """Exact-rational lower bounds on path length through the contact disk.

    On each observed interval, minimize ||a-q||+||b-q|| over ||q||<=R. If the
    segment ab intersects the disk, the exact minimum is ||a-b||. Otherwise a
    minimizer is on the disk boundary. A rational parametrization samples that
    boundary with maximum angular gap <=2/N; since the sum of distances is
    2-Lipschitz in q, min(sampled values)-2R/N is a sound lower bound. Square
    roots are rounded downward using integer arithmetic. Endpoint observation
    error radii are then subtracted and the result compared with V*dt. Uncovered
    query-window ends use a one-endpoint distance-to-disk bound. This is a
    separate audit calculation, not a change to the frozen verifier.
    """
    R=sum((Fraction.from_float(float(x)) for x in assumptions["radii"]),Fraction(0))
    V=Fraction.from_float(float(assumptions["speed_bound"]))
    window=tuple(Fraction.from_float(float(x)) for x in assumptions["window"])
    # Keep exact relative coordinates as the difference of the original binary64
    # center coordinates, matching the unchanged verifier's arithmetic. A rounded
    # intermediate `relative(o)` is used only to propose support directions.
    positions=[relative(o) for o in observations]; margins=[]; details=[]

    def exact_relative(o):
        return (Fraction.from_float(float(o.object_a[0]))-Fraction.from_float(float(o.object_b[0])),
                Fraction.from_float(float(o.object_a[1]))-Fraction.from_float(float(o.object_b[1])))

    def sqrt_lower(x):
        if x <= 0:return Fraction(0)
        scale=10**12
        return Fraction(math.isqrt((x*scale*scale).numerator // (x*scale*scale).denominator),scale)

    def boundary_points():
        n=boundary_subdivisions
        points=set()
        # Rational unit-circle parametrization. The four arcs cover the circle;
        # adjacent angular spacing is bounded by 2/n.
        for k in range(n+1):
            t=Fraction(k,n)
            den=1+t*t
            x=(1-t*t)/den; y=2*t/den
            points.add((R*x,R*y))
            points.add((-R*x,R*y))
            points.add((-R*x,-R*y))
            points.add((R*x,-R*y))
        return points

    boundary=boundary_points()

    def pair_lower(af,bf,ea,eb):
        dx,dy=bf[0]-af[0],bf[1]-af[1]
        den=dx*dx+dy*dy
        if den==0:min_seg=af[0]*af[0]+af[1]*af[1]
        else:
            u=max(Fraction(0),min(Fraction(1),-(af[0]*dx+af[1]*dy)/den))
            x,y=af[0]+u*dx,af[1]+u*dy;min_seg=x*x+y*y
        if min_seg<=R*R:
            geometric=sqrt_lower(den)
        else:
            vals=[]
            for qx,qy in boundary:
                xa,ya=af[0]-qx,af[1]-qy;xb,yb=bf[0]-qx,bf[1]-qy
                vals.append(sqrt_lower(xa*xa+ya*ya)+sqrt_lower(xb*xb+yb*yb))
            geometric=min(vals)-Fraction(2)*R/Fraction(boundary_subdivisions)
        return geometric-ea-eb

    for i,(a,b) in enumerate(zip(positions,positions[1:])):
        dt=Fraction.from_float(observations[i+1].timestamp)-Fraction.from_float(observations[i].timestamp)
        ea=Fraction.from_float(observations[i].error_a)+Fraction.from_float(observations[i].error_b)
        eb=Fraction.from_float(observations[i+1].error_a)+Fraction.from_float(observations[i+1].error_b)
        lower=pair_lower(exact_relative(observations[i]),exact_relative(observations[i+1]),ea,eb)
        budget=V*dt;margin=lower-budget;margins.append(margin)
        details.append({"kind":"sample_interval","index":i,"lower_required_path_length_exact":str(lower),
                        "speed_path_budget_exact":str(budget),"margin_exact":str(margin),
                        "margin":float(margin),"bound_method":"rational_boundary_path_length"})
    if observations[0].timestamp>window[0]:
        gap=Fraction.from_float(observations[0].timestamp)-window[0];o=observations[0]
        p=exact_relative(o)
        err=Fraction.from_float(o.error_a)+Fraction.from_float(o.error_b)
        lower=sqrt_lower(p[0]*p[0]+p[1]*p[1])-R-err
        margin=lower-V*gap;margins.append(margin)
        details.append({"kind":"leading_unobserved_window","gap":float(gap),"margin_exact":str(margin),"margin":float(margin)})
    if observations[-1].timestamp<window[1]:
        gap=window[1]-Fraction.from_float(observations[-1].timestamp);o=observations[-1]
        p=exact_relative(o)
        err=Fraction.from_float(o.error_a)+Fraction.from_float(o.error_b)
        lower=sqrt_lower(p[0]*p[0]+p[1]*p[1])-R-err
        margin=lower-V*gap;margins.append(margin)
        details.append({"kind":"trailing_unobserved_window","gap":float(gap),"margin_exact":str(margin),"margin":float(margin)})
    min_margin=min(margins) if margins else None
    return bool(margins and min_margin>0),float(min_margin) if min_margin is not None else None,details


def contact_candidates(observations: tuple[Observation, ...], assumptions: dict):
    """Observation-only radial boundary candidates at all interval midpoints."""
    nodes = pad_observations(observations, assumptions["window"])
    radius = sum(assumptions["radii"])
    candidates=[]
    for i,(left,right) in enumerate(zip(nodes,nodes[1:])):
        t0,p0,_,_=left; t1,p1,_,_=right
        if t1<=t0: continue
        # Order by observed proximity, without access to fixture truth or labels.
        mid=(t0+t1)/2
        p=(np.asarray(p0)+np.asarray(p1))/2
        norm=float(np.linalg.norm(p))
        if norm<1e-12: direction=np.asarray([1.,0.])
        else: direction=p/norm
        target=direction*(radius-0.001)
        knots=[(t,tuple(pos)) for t,pos,_,_ in nodes]
        knots.append((mid,tuple(target)))
        witness=Witness(tuple(sorted(knots,key=lambda z:z[0])))
        candidates.append(((norm,t0,t1),witness))
    return [w for _,w in sorted(candidates,key=lambda x:x[0])]


def optimize_candidate(observations: tuple[Observation, ...], assumptions: dict,
                       event_time: float | None = None, require_noncontact: bool = False):
    """Small SLSQP feasibility search; every result is subsequently exact-checked.

    This is only a candidate proposer. Solver success/failure is never used as a
    proof; only the unchanged exact witness checker can validate returned paths.
    """
    window=assumptions["window"]; R=sum(assumptions["radii"]); V=assumptions["speed_bound"]
    nodes=pad_observations(observations,window)
    if event_time is not None:
        interp=None
        for a,b in zip(nodes,nodes[1:]):
            if a[0] <= event_time <= b[0]:
                f=(event_time-a[0])/(b[0]-a[0]); interp=np.asarray(a[1])+f*(np.asarray(b[1])-np.asarray(a[1])); break
        if interp is None: return None,"event time outside nodes"
        norm=float(np.linalg.norm(interp)); direction=interp/norm if norm>1e-12 else np.asarray([1.,0.])
        contact_init=direction*(R-.005)
        nodes.append((event_time,tuple(contact_init),"contact",None))
    nodes=sorted(nodes,key=lambda x:x[0])
    if any(nodes[i+1][0]-nodes[i][0] <= 1e-12 for i in range(len(nodes)-1)):
        return None,"duplicate knot times"
    x0=np.asarray([p for _,p,_,_ in nodes],dtype=float)
    n=len(nodes)
    bounds=[]
    for _,p,role,idx in nodes:
        if role=="obs":
            o=observations[idx]; err=o.error_a+o.error_b
            bounds.extend([(p[0]-err,p[0]+err),(p[1]-err,p[1]+err)])
        elif role=="contact":
            bounds.extend([(-10.,10.),(-10.,10.)])
        else:
            bounds.extend([(-10.,10.),(-10.,10.)])
    obs_nodes=[(j,observations[idx]) for j,(_,_,role,idx) in enumerate(nodes) if role=="obs"]
    contact_node=next((j for j,(_,_,role,_) in enumerate(nodes) if role=="contact"),None)

    def objective(flat):
        arr=flat.reshape(n,2); value=1e-5*float(np.sum((arr-x0)**2))
        for j,o in obs_nodes:
            value+=float(np.sum((arr[j]-np.asarray(relative(o)))**2))
        if contact_node is not None:
            # Favor the nearest feasible event point to the straight observation interpolation.
            value+=1e-4*float(np.sum((arr[contact_node]-x0[contact_node])**2))
        return value

    def constraints(flat):
        arr=flat.reshape(n,2); vals=[]
        for j,o in obs_nodes:
            err=o.error_a+o.error_b
            vals.append(err*err-float(np.sum((arr[j]-np.asarray(relative(o)))**2)))
        for j in range(n-1):
            dt=nodes[j+1][0]-nodes[j][0]
            vals.append((V*dt)**2-float(np.sum((arr[j+1]-arr[j])**2)))
        if contact_node is not None:
            vals.append((R-.0005)**2-float(arr[contact_node]@arr[contact_node]))
        if require_noncontact:
            for j in range(n-1):
                p0,p1=arr[j],arr[j+1]; d=p1-p0; den=float(d@d)
                u=0.0 if den==0 else min(1.0,max(0.0,-float(p0@d)/den))
                q=p0+u*d
                vals.append(float(q@q)-(R+.001)**2)
        return np.asarray(vals)

    result=minimize(objective,x0.ravel(),method="SLSQP",bounds=bounds,
                    constraints=[{"type":"ineq","fun":constraints}],
                    options={"maxiter":500,"ftol":1e-12,"disp":False})
    candidate=Witness(tuple((node[0],tuple(map(float,p))) for node,p in zip(nodes,result.x.reshape(n,2))))
    valid,contact,reason=witness_status(candidate,observations,assumptions)
    if valid and ((contact_node is not None and contact) or (require_noncontact and not contact)
                  or (event_time is None and not require_noncontact)):
        return candidate, f"exact verifier accepted candidate; optimizer_success={result.success}; {reason}"
    return None, f"candidate not exact-validated; optimizer_success={result.success}; {reason}"


def find_witnesses(observations: tuple[Observation, ...], assumptions: dict):
    sample_path,sample_contact,sample_reason=direct_sample_path(observations,assumptions)
    contact=sample_path if sample_path is not None and sample_contact else None
    contact_reason=sample_reason if contact is not None else "no candidate passed exact check"
    non=sample_path if sample_path is not None and not sample_contact else None
    non_reason=sample_reason if non is not None else ""
    if non is None:
        feasible,feasible_reason=optimize_candidate(observations,assumptions)
        if feasible is not None:
            valid,has_contact,_=witness_status(feasible,observations,assumptions)
            if valid and has_contact and contact is None:
                contact=feasible;contact_reason=feasible_reason
            elif valid and not has_contact:
                non=feasible;non_reason=feasible_reason
    if non is None:
        non,non_reason=optimize_candidate(observations,assumptions,require_noncontact=True)
    # Try every midpoint ordered only by observed proximity, then a continuous-time
    # constrained candidate from SLSQP for the most promising eight gaps.
    cand=contact_candidates(observations,assumptions)
    for witness in cand:
        valid,has_contact,reason=witness_status(witness,observations,assumptions)
        if valid and has_contact:
            contact=witness;contact_reason=reason;break
    if contact is None and cand:
        ordered=[]
        for witness in cand:
            ts=[t for t,_ in witness.knots]
            # contact knots are the non-observation timestamps in the witness.
            obs_ts={o.timestamp for o in observations}
            ordered.extend(t for t in ts if t not in obs_ts and assumptions["window"][0]<t<assumptions["window"][1])
        # Midpoints are unique; limit expensive constrained proposals to the first 8.
        for t in ordered[:8]:
            contact,contact_reason=optimize_candidate(observations,assumptions,event_time=t)
            if contact is not None: break
    return contact,contact_reason,non,non_reason


def interp_witness(witness: Witness,t:float):
    for (ta,pa),(tb,pb) in zip(witness.knots,witness.knots[1:]):
        if ta<=t<=tb:
            f=(t-ta)/(tb-ta)
            return tuple(pa[k]+f*(pb[k]-pa[k]) for k in range(2))
    return None


def selector_traces(case:dict,cfg:dict):
    """Reconstruct frozen selector times for the same scene/coverage up to case budget."""
    from src.physical_evidence_density_study import choose_next
    setting=next(s for s in scenario_settings(cfg) if s[0]==case["scenario"])
    name,truth,dwell,clearance,eps,phase=setting; rsum=sum(cfg["circle_radii"])
    if case["coverage"]=="complete": bounds=(0.,1.)
    else: bounds=(.1,.9)
    den=cfg["selector_candidate_grid_denominator"]; grid=[i/den for i in range(den+1)]
    traces={}
    for method in ("uniform","longest_unresolved_interval","physical_guided"):
        rng=__import__("random").Random(cfg["seed"]+sum(ord(c) for c in case["scenario"])*31)
        obs=tuple(make_observation(t,truth,dwell,clearance,eps,phase,rsum)
                  for t in cfg["selector_initial_timestamps"])
        seq=list(cfg["selector_initial_timestamps"])
        while len(seq)<int(case["budget"]):
            t=choose_next(method,obs,grid,cfg,rng);seq.append(t)
            obs=tuple(sorted((*obs,make_observation(t,truth,dwell,clearance,eps,phase,rsum)),key=lambda o:o.timestamp))
        traces[method]=seq
    return traces


def create_figure(audited:list[dict]):
    plot_cases=[r for r in audited if r.get("contact_witness") and r.get("noncontact_witness")]
    if not plot_cases: return None
    cols=2;rows=math.ceil(len(plot_cases)/cols)
    fig,axes=plt.subplots(rows,cols,figsize=(11,4.2*rows),squeeze=False)
    R=.5
    for ax,rec in zip(axes.flat,plot_cases):
        case=rec["case"]; obs=rec["observations"]
        for witness,color,label in ((rec["contact_witness"],"#c44e52","validated contact history"),
                                    (rec["noncontact_witness"],"#3274a1","validated non-contact history")):
            xy=np.asarray([k["relative_position"] for k in witness]);ax.plot(xy[:,0],xy[:,1],color=color,label=label,lw=2)
        ax.scatter([o["relative_position"][0] for o in obs],[o["relative_position"][1] for o in obs],c="#333333",s=14,label="observations")
        ax.add_patch(plt.Circle((0,0),R,fill=False,color="#777777",linestyle="--",label="contact boundary"))
        ax.set_aspect("equal",adjustable="datalim");ax.grid(alpha=.2)
        ax.set_title(f"{case['case_id']} · {case['scenario']} · {case['budget']} frames")
        ax.set_xlabel("Relative x position");ax.set_ylabel("Relative y position")
    for ax in axes.flat[len(plot_cases):]: ax.axis("off")
    handles,labels=axes.flat[0].get_legend_handles_labels();fig.legend(handles,labels,loc="lower center",ncol=4,frameon=False)
    fig.suptitle("Validated competing piecewise-linear histories",y=.995)
    fig.tight_layout(rect=(0,.04,1,.97))
    path=AUDIT_DIR/"validated_witnesses.png";fig.savefig(path,dpi=160);plt.close(fig)
    return str(path.relative_to(ROOT))


def main():
    cfg,_=load_config();frozen=json.loads(CASES_FILE.read_text())
    rows=[]
    for case in frozen["cases"]:
        observations,assumptions=audit_inputs(case,cfg)
        contact,cr,non,nr=find_witnesses(observations,assumptions)
        pair_status=None
        if contact is not None and non is not None:
            pair=verify_contact_event(observations,assumptions["window"],*assumptions["radii"],assumptions["speed_bound"],WitnessPair(contact,non))
            pair_status=pair.certificate.value
        baseline=next(r for r in csv_rows() if r["scenario"]==case["scenario"] and r["coverage"]==case["coverage"] and int(r["budget"])==int(case["budget"]))
        path_no, path_margin, path_details = no_contact_path_length_bound(observations,assumptions)
        if pair_status==Certificate.PHYSICALLY_AMBIGUOUS.value:
            objective="both_answers_feasible_proven"
        elif baseline["certificate"]==Certificate.CERTIFIED_POSITIVE.value and contact is not None:
            objective="yes_identifiable_by_sound_positive_certificate"
        elif baseline["certificate"]==Certificate.CERTIFIED_NEGATIVE.value and non is not None:
            objective="no_identifiable_by_sound_negative_certificate"
        elif path_no and non is not None:
            objective="no_identifiable_by_pairwise_path_length_bound"
        else:
            objective="not_resolved_by_this_audit"
        traces=selector_traces(case,cfg)
        distinguish={}
        if contact is not None and non is not None:
            eps=observations[0].error_a+observations[0].error_b
            for method,ts in traces.items():
                vals=[]
                for t in ts:
                    pc=interp_witness(contact,t);pn=interp_witness(non,t)
                    if pc is not None and pn is not None:
                        vals.append({"t":t,"history_separation":math.dist(pc,pn),"robustly_distinguishable_at_same_error_bound":math.dist(pc,pn)>2*eps})
                distinguish[method]=vals
        def ser(w):
            return None if w is None else [{"t":t,"relative_position":list(p)} for t,p in w.knots]
        rows.append({
            "case":case,"saved_certificate":baseline["certificate"],"objective_identifiability_audit":objective,
            "assumptions":assumptions,
            "observations":[{"t":o.timestamp,"relative_position":list(relative(o)),"error_radius":o.error_a+o.error_b} for o in observations],
            "feasible_contact_witness_found":contact is not None,"contact_search":cr,
            "feasible_noncontact_witness_found":non is not None,"noncontact_search":nr,
            "opposing_witness_pair_verifier_result":pair_status,
            "independent_no_contact_path_length_proof":path_no,
            "minimum_path_length_margin":path_margin,
            "path_length_interval_checks":path_details,
            "contact_witness":ser(contact),"noncontact_witness":ser(non),
            "contact_witness_max_speed":max_speed(contact) if contact else None,
            "noncontact_witness_max_speed":max_speed(non) if non else None,
            "contact_witness_min_separation":path_minimum(contact,assumptions["window"]) if contact else None,
            "noncontact_witness_min_separation":path_minimum(non,assumptions["window"]) if non else None,
            "selector_traces":{k:v for k,v in traces.items()},
            "selected_timestamp_witness_separation":distinguish,
            "limitations":"Candidate search is not complete over all Lipschitz paths; only exact-validated witnesses prove feasible answer classes. A missing witness does not prove infeasibility."
        })
    fig=create_figure(rows)
    output={"audit_id":frozen["audit_id"],"case_set_status":frozen["status"],"audit_type":frozen["audit_type"],"cases":rows,"visualization":fig}
    (AUDIT_DIR/"audit_results.json").write_text(json.dumps(output,indent=2)+"\n")
    print(json.dumps({"case_count":len(rows),"visualization":fig,"cases":[{"id":r["case"]["case_id"],"saved":r["saved_certificate"],"objective":r["objective_identifiability_audit"],"contact_witness":r["feasible_contact_witness_found"],"noncontact_witness":r["feasible_noncontact_witness_found"],"pair_result":r["opposing_witness_pair_verifier_result"],"c_speed":r["contact_witness_max_speed"],"n_speed":r["noncontact_witness_max_speed"],"c_min":r["contact_witness_min_separation"],"n_min":r["noncontact_witness_min_separation"]} for r in rows]},indent=2))


def csv_rows():
    import csv
    with (SOURCE_OUT/"density_results.csv").open() as f:return list(csv.DictReader(f))


if __name__=="__main__": main()
