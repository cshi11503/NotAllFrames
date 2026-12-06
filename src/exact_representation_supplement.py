"""Exact-rational reruns for the zero-error branches that failed float encoding.

This is a separate diagnostic, not a change to the frozen float-based verifier.
It consumes only the frozen observations and validated witness files. It mirrors
the existing verifier's positive/negative decision inequalities using Fraction
inputs so that a rational synthetic measurement is not rounded to binary64.
"""
from __future__ import annotations

from fractions import Fraction
import json
import math
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
AUDIT=ROOT/'outputs/development/answer_identifiability_audit_v1/audit_results.json'
OUT=ROOT/'outputs/development/numerical_representation_supplement_v1'


def F(x):
    """Interpret a serialized binary64 value exactly, as the frozen verifier does."""
    return Fraction.from_float(float(x))


def qtext(x):
    return f"{x.numerator}/{x.denominator}"


def path_at(w,t):
    for tk,p in w:
        if t==tk:return p
    for (ta,pa),(tb,pb) in zip(w,w[1:]):
        if ta<=t<=tb:
            u=(t-ta)/(tb-ta)
            return tuple(pa[k]+u*(pb[k]-pa[k]) for k in range(2))
    raise ValueError('time outside witness')


def deserialize_witness(rows):
    return [(F(x['t']),tuple(F(v) for v in x['relative_position'])) for x in rows]


def validate_witness(w,obs,window,R,V):
    if len(w)<2 or w[0][0]>window[0] or w[-1][0]<window[1]:return False,'coverage'
    for (ta,a),(tb,b) in zip(w,w[1:]):
        dt=tb-ta;d=(b[0]-a[0],b[1]-a[1])
        if d[0]**2+d[1]**2>(V*dt)**2:return False,'speed'
    for o in obs:
        p=path_at(w,o['t']);d=(p[0]-o['p'][0],p[1]-o['p'][1])
        if d[0]**2+d[1]**2>o['eps']**2:return False,'observation_consistency'
    minimum=None
    for (ta,a),(tb,b) in zip(w,w[1:]):
        lo=max(ta,window[0]);hi=min(tb,window[1])
        if lo>hi:continue
        p0=path_at(w,lo);p1=path_at(w,hi);d=(p1[0]-p0[0],p1[1]-p0[1]);den=d[0]**2+d[1]**2
        u=Fraction(0) if den==0 else max(Fraction(0),min(Fraction(1),-(p0[0]*d[0]+p0[1]*d[1])/den))
        q=(p0[0]+u*d[0],p0[1]+u*d[1]);sq=q[0]**2+q[1]**2
        minimum=sq if minimum is None else min(minimum,sq)
    return True,('contact' if minimum is not None and minimum<=R**2 else 'noncontact')


def max_nearest_gap(left,right):
    mid=(left['t']+right['t'])/2
    return max(min(t-left['t'],right['t']-t) for t in (left['t'],right['t'],mid))


def exact_verifier(obs,window,R,V):
    """Exact Fraction version of the unchanged verifier's observed certificates."""
    pos=[]
    for o in obs:
        if window[0]<=o['t']<=window[1] and o['eps']<=R:
            sq=o['p'][0]**2+o['p'][1]**2
            if sq<=(R-o['eps'])**2:pos.append(o)
    if pos:return 'certified_positive'
    covered=obs[0]['t']<=window[0] and obs[-1]['t']>=window[1]
    if covered:
        passed=True
        for a,b in zip(obs,obs[1:]):
            if a['t']>window[1] or b['t']<window[0]:continue
            gap=max_nearest_gap(a,b)
            for o in (a,b):
                threshold=o['eps']+R+V*gap
                sq=o['p'][0]**2+o['p'][1]**2
                if sq<=threshold**2:passed=False
        if passed:return 'certified_negative'
    return 'unresolved'


def as_observation(t,p,eps):
    return {'t':t,'p':p,'eps':eps}


def float_quantization(p):
    q=tuple(Fraction.from_float(float(x)) for x in p)
    delta=(q[0]-p[0],q[1]-p[1])
    return {'nearest_binary64': [float(q[0]),float(q[1])],
            'component_error_exact':[qtext(delta[0]),qtext(delta[1])],
            'euclidean_error_upper':math.sqrt(float(delta[0]**2+delta[1]**2))}


def obs_dict(o):
    return {'timestamp_exact':qtext(o['t']),'relative_position_exact':[qtext(x) for x in o['p']],
            'error_radius_exact':qtext(o['eps'])}


def run_case(rec,cid,branch_kind):
    case=rec['case'];window=tuple(F(v) for v in rec['assumptions']['window'])
    R=sum((F(v) for v in rec['assumptions']['radii']),Fraction(0));V=F(rec['assumptions']['speed_bound'])
    obs=[as_observation(F(x['t']),tuple(F(v) for v in x['relative_position']),F(x['error_radius'])) for x in rec['observations']]
    contact=deserialize_witness(rec['contact_witness']) if rec['contact_witness'] else None
    non=deserialize_witness(rec['noncontact_witness']) if rec['noncontact_witness'] else None
    exp=json.loads((ROOT/'outputs/development/reasoning_vs_observation_v1/results.json').read_text())
    rr=next(x for x in exp['cases'] if x['case_id']==cid)['conditions']
    if branch_kind=='C2':
        t=F(rr['C2']['observation_time'])
        pc,pn=path_at(contact,t),path_at(non,t)
        p=tuple((pc[k]+pn[k])/2 for k in range(2))
        eps=obs[0]['eps'];new=as_observation(t,p,eps);obs2=sorted(obs+[new],key=lambda x:x['t'])
        vc=validate_witness(contact,obs2,window,R,V);vn=validate_witness(non,obs2,window,R,V)
        out={'case_id':cid,'condition':'C2','time':qtext(t),'measurement':obs_dict(new),
             'contact_witness_check':vc,'noncontact_witness_check':vn,
             'exact_verifier_status':exact_verifier(obs2,window,R,V),
             'float_conversion':float_quantization(p),
             'original_float_run_status':rr['C2']['status']}
        return out
    t=F(rr['C3']['observation_time']);w=non if branch_kind=='C3_noncontact' else contact
    opposing=contact if branch_kind=='C3_noncontact' else non
    p=path_at(w,t);eps=obs[0]['eps'];new=as_observation(t,p,eps);obs2=sorted(obs+[new],key=lambda x:x['t'])
    keep=validate_witness(w,obs2,window,R,V);exclude=validate_witness(opposing,obs2,window,R,V)
    out={'case_id':cid,'condition':branch_kind,'time':qtext(t),'measurement':obs_dict(new),
         'selected_history_check':keep,'opposing_history_check':exclude,
         'exact_verifier_status':exact_verifier(obs2,window,R,V),
         'float_conversion':float_quantization(p),
         'original_float_run_status':rr['C3']['branches']['noncontact_history' if branch_kind=='C3_noncontact' else 'contact_history']['status']}
    return out


def main():
    audit=json.loads(AUDIT.read_text());rows={x['case']['case_id']:x for x in audit['cases']}
    targets=[('A1','C2'),('A1','C3_noncontact'),('A4','C3_noncontact')]
    results=[run_case(rows[c],c,k) for c,k in targets]
    OUT.mkdir(parents=True,exist_ok=True)
    payload={'supplement_id':'numerical-representation-supplement-v1',
             'status':'separate_exact_rational_diagnostic; original_failed_runs_preserved',
             'uncertainty_assumptions':'unchanged; exact zero-error values remain zero-error',
             'method':'Original binary64 inputs are converted to their exact represented rationals; intervention values are exact rational PL interpolations; exact witness and original certificate inequalities are evaluated without float conversion.',
             'results':results}
    (OUT/'results.json').write_text(json.dumps(payload,indent=2)+'\n')
    print(json.dumps(payload,indent=2))


if __name__=='__main__':main()
