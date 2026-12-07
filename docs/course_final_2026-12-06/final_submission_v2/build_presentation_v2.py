from pathlib import Path
import re, shutil

root = Path(__file__).resolve().parents[3]
out = Path(__file__).resolve().parent
assets = {
    "figures/01_controlled_histories.svg": root / "docs/course_final_2026-12-06/figures/01_controlled_histories.svg",
    "figures/02_e0_e3_design.svg": root / "docs/course_final_2026-12-06/figures/02_e0_e3_design.svg",
    "figures/03_primary_evidence_awareness_and_accuracy.png": root / "docs/course_final_2026-12-06/figures/03_primary_evidence_awareness_and_accuracy.png",
    "figures/06_e2_e3_transitions.png": root / "docs/course_final_2026-12-06/figures/06_e2_e3_transitions.png",
    "figures/09_diagnostic_conditions.png": root / "docs/course_final_2026-12-06/figures/09_diagnostic_conditions.png",
    "figures/10_runtime_memory.png": root / "docs/course_final_2026-12-06/figures/10_runtime_memory.png",
    "figures/matched_vlm_rgb_accuracy.png": out / "figures/matched_vlm_rgb_accuracy.png",
    "figures/e2_e3_matched_outcomes.png": out / "figures/e2_e3_matched_outcomes.png",
    "outputs/method_development/geometry_guided_v1/figures/P008_yes_distance_selection.png": root / "outputs/method_development/geometry_guided_v1/figures/P008_yes_distance_selection.png",
    "outputs/method_development/geometry_guided_v1/figures/selection_comparison.png": root / "outputs/method_development/geometry_guided_v1/figures/selection_comparison.png",
    "outputs/expanded_primary_h200_20261205/real_hoi_feasibility/hot3d_selected/clip-001853_early_release_frames_review.jpg": root / "outputs/expanded_primary_h200_20261205/real_hoi_feasibility/hot3d_selected/clip-001853_early_release_frames_review.jpg",
    "outputs/expanded_primary_h200_20261205/real_hoi_feasibility/hot3d_selected/clip-001853_late_sequence_16frame_review.jpg": root / "outputs/expanded_primary_h200_20261205/real_hoi_feasibility/hot3d_selected/clip-001853_late_sequence_16frame_review.jpg",
    "outputs/expanded_primary_h200_20261205/real_hoi_feasibility/hot3d_selected/HOT3D_CLIP_001853_BOUNDED_REVIEW_2026-12-06.md": root / "outputs/expanded_primary_h200_20261205/real_hoi_feasibility/hot3d_selected/HOT3D_CLIP_001853_BOUNDED_REVIEW_2026-12-06.md",
}
for rel, src in assets.items():
    dest = out / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    if src.resolve() != dest.resolve():
        shutil.copy2(src, dest)

src = (root / "docs/course_final_2026-12-06/COURSE_FINAL_PRESENTATION_METHOD_V1.html").read_text()
src = src.replace("114 sampling requests remain pending; offline frame coverage is not model performance.", "114 sampling calls, the 60-call geometry-guided VLM comparison, and the 72-call geometry-grounded reasoning proposal remain pending.")
src = src.replace("A simple RGB proximity rule solves this controlled slice; incremental VLM contribution is not established.", "The 8 px RGB rule is perfect on E2/E3 here but fails to represent insufficient evidence; its threshold is not independently calibrated.")
src = src.replace("The model answered the synthetic contact question correctly when event frames were available, but did not abstain when the frozen observations omitted them. Adding 16 reference frames was associated with poorer answers and invalid outputs in this run.", "The model answered the synthetic contact question correctly in the independent E2 condition, but did not abstain under E0/E1. Accuracy was lower in the separate E3 condition, with valid errors and invalid outputs.")
style = re.search(r"<style>(.*?)</style>", src, re.S).group(1)
slides = re.findall(r'<section class="slide(?: active)?">.*?</section>', src, re.S)
slides[0] = slides[0].replace("<span>01</span>", "<span>01</span>")
slides[1] = slides[1].replace("<span>02</span>", "<span>02</span>")
slides[2] = slides[2].replace("<span>03</span>", "<span>03</span>")
comparison = '''<section class="slide"><div class="kicker">Matched offline comparison · same visible frames</div><h1>The RGB rule matches the VLM's E0/E1 failure</h1><div class="split"><div><ul><li>E0/E1: both systems answer No on all 38 histories; 0 appropriate abstentions and 38 unsupported binary answers per condition.</li><li>Balanced labels make raw accuracy 19/38, but these are not evidence-aware successes.</li><li>E2: both achieve 38/38 label accuracy at 16 frames.</li><li>E3: VLM 13/38; RGB proximity rule 38/38.</li><li>The 8 px threshold was not independently calibrated; this is not a physical contact certificate.</li></ul><p class="callout">RGB rule: Yes iff minimum visible estimated gap ≤ 8 px; it cannot abstain.</p></div><img src="figures/matched_vlm_rgb_accuracy.png" alt="Direct VLM and RGB classifier comparison"></div><div class="footer"><span>Classifier applied to exact saved model-visible PNGs</span><span>05</span></div></section>'''
slides.insert(4, comparison)
# Update the old slide numbering after the inserted comparison.
for idx, slide in enumerate(slides):
    slide = re.sub(r"<span>\d{2}</span>(</div></section>)$", f"<span>{idx+1:02d}</span>\\1", slide)
    slides[idx] = slide
regression = '''<section class="slide"><div class="kicker">Independent-condition outcomes</div><h1>VLM accuracy is lower in E3; the minimum rule cannot flip Yes to No</h1><div class="split"><div><ul><li>Independent E2 requests: VLM 38/38 correct. Independent E3 requests: 13 correct, 16 valid wrong, 9 invalid.</li><li>Matched across histories: 16 E2-correct/E3-wrong; 13 correct in both; no valid improvements.</li><li>RGB classifier returns identical labels: 38/38 correct in both conditions.</li><li>For nested observation sets, the E3 minimum gap cannot exceed the E2 minimum gap. A thresholded Yes cannot flip to No.</li></ul><p class="callout">This is a mathematical property of min aggregation, not learned physical reasoning. E2 and E3 were separate requests.</p></div><img src="figures/e2_e3_matched_outcomes.png" alt="Matched independent E2 and E3 outcomes"></div><div class="footer"><span>No causal mechanism is established</span><span>07</span></div></section>'''
# Replace the original primary regression slide, now at index 5 after insertion.
slides[5] = regression
for idx, slide in enumerate(slides):
    slide = re.sub(r"<span>\d{2}</span>(</div></section>)$", f"<span>{idx+1:02d}</span>\\1", slide)
    slide = slide.replace("../../outputs/", "outputs/")
    slides[idx] = slide
body = "\\n".join(slides)
html = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Not All Frames Matter — Final Course Project</title><style>{style}</style></head><body>{body}<nav class="controls"><button id="prev" aria-label="Previous slide">←</button><span id="counter"></span><button id="next" aria-label="Next slide">→</button><span>Arrow keys · Print to PDF</span></nav><script>const slides=[...document.querySelectorAll('.slide')];let i=0;function show(n){{i=Math.max(0,Math.min(slides.length-1,n));slides.forEach((s,j)=>s.classList.toggle('active',j===i));document.getElementById('counter').textContent=`${{i+1}} / ${{slides.length}}`;document.getElementById('prev').disabled=i===0;document.getElementById('next').disabled=i===slides.length-1}}document.getElementById('prev').onclick=()=>show(i-1);document.getElementById('next').onclick=()=>show(i+1);document.addEventListener('keydown',e=>{{if(e.key==='ArrowRight'||e.key===' '){{e.preventDefault();show(i+1)}}if(e.key==='ArrowLeft')show(i-1)}});show(0);</script></body></html>'''
(out / "Seeing_Enough_Final_Presentation_v2.html").write_text(html)
print(f"Wrote {out / 'Seeing_Enough_Final_Presentation_v2.html'} with {len(slides)} slides")
