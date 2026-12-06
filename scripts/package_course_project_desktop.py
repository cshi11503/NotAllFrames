#!/usr/bin/env python3
"""Create a curated, self-contained course-project folder on the user's Desktop.
Copies frozen results; does not run models or modify source records.
"""
from pathlib import Path
import shutil, hashlib, csv, sys

ROOT = Path(__file__).resolve().parents[1]
DEST = Path.home() / 'Desktop' / 'Seeing Enough - Course Project'
if DEST.exists():
    raise SystemExit(f'Refusing to overwrite existing folder: {DEST}')


def cp(src, dst):
    src = ROOT / src
    dst = DEST / dst
    if not src.exists():
        print(f'WARNING missing: {src.relative_to(ROOT)}')
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)

def tree(src, dst, ignore=None):
    src = ROOT / src
    dst = DEST / dst
    if not src.exists():
        print(f'WARNING missing tree: {src.relative_to(ROOT)}')
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, dst, ignore=ignore, dirs_exist_ok=True)

DEST.mkdir(parents=True)
# Final submission materials. HTML links are adjusted only in the packaged copy
# so its local figures and qualitative HOT3D images resolve from this folder.
cp('docs/course_final_2026-12-06/COURSE_FINAL_REPORT.md','01_Final_Deliverables/COURSE_FINAL_REPORT.md')
cp('output/pdf/COURSE_FINAL_REPORT_2026-12-06.pdf','01_Final_Deliverables/COURSE_FINAL_REPORT.pdf')
cp('docs/course_final_2026-12-06/COURSE_FINAL_PRESENTATION_NOTES.md','01_Final_Deliverables/PRESENTATION_NOTES.md')
cp('docs/course_final_2026-12-06/FINAL_REPRODUCIBILITY_CHECKLIST.md','01_Final_Deliverables/REPRODUCIBILITY_CHECKLIST.md')
cp('docs/course_final_2026-12-06/CONSOLIDATED_EXPERIMENT_AUDIT.md','01_Final_Deliverables/CONSOLIDATED_EXPERIMENT_AUDIT.md')
cp('docs/course_final_2026-12-06/SAMPLING_BASELINE_EXECUTION_REQUEST.md','06_Pending/SAMPLING_BASELINE_EXECUTION_REQUEST.md')
html_src = ROOT / 'docs/course_final_2026-12-06/COURSE_FINAL_PRESENTATION.html'
html_dst = DEST / '01_Final_Deliverables/COURSE_FINAL_PRESENTATION.html'
html_dst.parent.mkdir(parents=True, exist_ok=True)
s = html_src.read_text(encoding='utf-8')
s = s.replace('../../outputs/expanded_primary_h200_20261205/real_hoi_feasibility/hot3d_selected/', '../07_Qualitative_HOT3D/')
html_dst.write_text(s, encoding='utf-8')
tree('docs/course_final_2026-12-06/figures','01_Final_Deliverables/figures')
tree('docs/course_final_2026-12-06/tables','01_Final_Deliverables/tables')

# Code snapshot: all source and tests retained, Python cache files omitted.
def ignore_pycache(directory, names):
    return {n for n in names if n == '__pycache__' or n.endswith('.pyc')}
tree('scripts','02_Code/scripts',ignore_pycache)
tree('src','02_Code/src',ignore_pycache)
tree('tests','02_Code/tests',ignore_pycache)
for name in ['requirements.txt','requirements-modal.txt','requirements-modal-image.txt','requirements-modal-download-image.txt']:
    cp(name,'02_Code/'+name)

# Frozen model-visible evidence only; private labels/crosswalks and reviewer returns are omitted.
base='data/synthetic_physics/expanded_contact_study_v1'
cp(f'{base}/model_visible/request_manifest.jsonl',f'03_Frozen_Inputs/{base}/model_visible/request_manifest.jsonl')
for name in ['design_sha256.txt','freeze_record.json','frozen_primary_config.json','automated_validation_report.json','automated_validation_report_supplemental_v2.json','automated_validation_report_supplemental_v3.json','stage_a_validation.json','stage_a_validation_supplemental_exact_index.json','stage_b_validation.json']:
    cp(f'{base}/{name}',f'03_Frozen_Inputs/{base}/{name}')
pairs=ROOT/base/'pairs'
for pair in sorted(pairs.iterdir()):
    mv=pair/'model_visible'
    if mv.is_dir():
        rel=mv.relative_to(ROOT)
        tree(str(rel),f'03_Frozen_Inputs/{rel}',ignore_pycache)

# Empirical records and their exact raw outputs; no raw file is edited.
out='outputs/expanded_primary_h200_20261205'
for name in ['raw_outputs.jsonl','execution_records.jsonl','run_config.json','execution_status.json','checkpoint.json']:
    cp(f'{out}/{name}',f'04_Empirical_Record/{out}/{name}')
for name in ['RESULTS_SUMMARY.md','condition_counts.csv','e2_e3_transitions_by_history.csv','expanded_primary_results.json','pair_physical_features_and_speeds.csv','pair_results.csv','physical_factor_results.csv','raw_responses_index.csv','sample_diagnostics.csv']:
    cp(f'{out}/analysis_expanded_19_pairs/{name}',f'04_Empirical_Record/{out}/analysis_expanded_19_pairs/{name}')
for name in ['FAILURE_MECHANISM_REPORT.md','MECHANISM_DIAGNOSTIC_RESULTS.md','e3_audit_summary.json','e3_response_audit.csv','source_hashes.json','mechanism_diagnostic_public_manifest.json','e3_mechanism_allowlist.json']:
    cp(f'{out}/analysis_e3_failure_mechanism/{name}',f'04_Empirical_Record/{out}/analysis_e3_failure_mechanism/{name}')
for name in ['raw_outputs.jsonl','execution_records.jsonl','execution_status.json']:
    cp(f'{out}/analysis_e3_failure_mechanism/diagnostic_run/{name}',f'04_Empirical_Record/{out}/analysis_e3_failure_mechanism/diagnostic_run/{name}')
tree(f'{out}/diagnostic_condition_audit_2026-12-06',f'04_Empirical_Record/{out}/diagnostic_condition_audit_2026-12-06')
# The sampling work is frozen but unevaluated; include only public manifests and offline summaries.
for name in ['sampling_request_manifest_public.jsonl','sampling_manifest_audit.json']:
    cp(f'{out}/sampling_baselines_v1/{name}',f'06_Pending/sampling_baselines_v1/{name}')
cp('docs/course_final_2026-12-06/tables/sampling_event_coverage.csv','06_Pending/sampling_event_coverage_offline.csv')
cp('docs/course_final_2026-12-06/tables/sampling_strategy_summary.csv','06_Pending/sampling_strategy_summary_not_model_evaluated.csv')

# Legacy one-pair record and existing human-review status; no reviewer data are repackaged.
tree('docs/pre_recovery_2026-12-05','05_Legacy_Pilot/pre_recovery_deliverables')
for d in sorted((ROOT/'outputs').glob('course_qwen_modal_e3_recovery_h200_sdpa_20261205*')):
    tree(str(d.relative_to(ROOT)),f'05_Legacy_Pilot/{d.name}')
for dname in ['course_qwen_modal_exploratory_auto_20261205','course_qwen_modal_exploratory_auto_20261205_post_h200']:
    tree(f'outputs/{dname}',f'05_Legacy_Pilot/{dname}')

# HOT3D remains a stopped feasibility screen, not evaluation. Do not copy source archives.
hot='outputs/expanded_primary_h200_20261205/real_hoi_feasibility/hot3d_selected'
for name in ['HOT3D_CLIP_001853_BOUNDED_REVIEW_2026-12-06.md','clip-001853_early_release_frames_review.jpg','clip-001853_release_interval_frames_38-56.jpg','clip-001853_late_sequence_16frame_review.jpg','clip-001853_pose_proximity_trace.csv']:
    cp(f'{hot}/{name}',f'07_Qualitative_HOT3D/{name}')

readme='''# Seeing Enough - Course Project Materials\n\nThis folder gathers the current course-project report, slides, figures, code, frozen synthetic inputs, analysis records, and legacy pilot. It is a curated copy; the repository remains the source of truth.\n\n## Start here\n\n1. Read `01_Final_Deliverables/COURSE_FINAL_REPORT.pdf`.\n2. Open `01_Final_Deliverables/COURSE_FINAL_PRESENTATION.html` in a browser. Its figure and HOT3D links are adjusted for this package copy.\n3. Use `01_Final_Deliverables/PRESENTATION_NOTES.md` for speaker notes and `REPRODUCIBILITY_CHECKLIST.md` for provenance.\n\n## Current status\n\n- Expanded synthetic primary: 19 pairs, 152 requests; E0/E1 correct abstention 0/76, unsupported binary answers 76/76; E2 38/38 correct; E3 13/38 expected correct, 13/29 valid correct, 9 invalid; PIS 0/19.\n- Separate diagnostic: 48 requests; 35 parser-valid, all valid answers No; 18/48 full-denominator correct; 13 invalid. These are exploratory results, not causal mechanism evidence.\n- Legacy human review: original NO-PASS preserved. The later automated-validation amendment does not change that decision. The 19-pair expansion has no independent human validation; shortcut concerns remain.\n- Sampling strategies: 114 VLM requests are still pending. Offline coverage manifests are not model results.\n- HOT3D clip-001853: STOP for model evaluation; qualitative motivation only. No source archives are included here.\n\n## Folder guide\n\n- `01_Final_Deliverables/`: report PDF/source, presentation, notes, audit, checklist, figures and tables.\n- `02_Code/`: source snapshot, tests, scripts, and dependency lists. Analysis/figure commands are documented in the checklist. Inference adapters are included as code records only; this package does not authorize or launch inference.\n- `03_Frozen_Inputs/`: model-visible synthetic frame inputs and frozen manifests/configuration. Private labels, analysis crosswalks, and reviewer submissions are intentionally excluded.\n- `04_Empirical_Record/`: raw outputs, execution logs, analysis summaries, and the 48-call diagnostic records.\n- `05_Legacy_Pilot/`: pre-recovery deliverables and legacy recovery records.\n- `06_Pending/`: sampling manifests and offline coverage, clearly marked not evaluated.\n- `07_Qualitative_HOT3D/`: bounded visual feasibility review and selected derived images; no original HOT3D archives. Dataset terms still apply to these derivatives.\n\n## Integrity\n\nCopied files have a SHA-256 inventory in `SHA256SUMS.csv`. Frozen raw outputs and experiment records are copied byte-for-byte. The HTML presentation copy only has its local HOT3D asset paths adjusted; the repository source presentation is unchanged.\n'''
(DEST/'00_README_START_HERE.md').write_text(readme,encoding='utf-8')
# Record checksums for every packaged file except the checksum file itself.
rows=[]
for f in sorted(p for p in DEST.rglob('*') if p.is_file() and p.name!='SHA256SUMS.csv'):
    h=hashlib.sha256(f.read_bytes()).hexdigest()
    rows.append((h,str(f.relative_to(DEST))))
with (DEST/'SHA256SUMS.csv').open('w',newline='',encoding='utf-8') as fh:
    w=csv.writer(fh); w.writerow(['sha256','relative_path']); w.writerows(rows)
print(f'Created {DEST}')
print(f'Files: {len(rows)+2}; bytes: {sum(p.stat().st_size for p in DEST.rglob("*") if p.is_file())}')
