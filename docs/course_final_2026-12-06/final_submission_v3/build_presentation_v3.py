from pathlib import Path
import re

out = Path(__file__).resolve().parent
source = out / "Seeing_Enough_Final_Presentation_v2.html"
html = source.read_text()

old = re.search(
    r'<section class="slide"><div class="kicker">Interpretation and limits</div>.*?</section>',
    html,
    re.S,
)
assert old, "Could not locate the pre-sampling interpretation slide"

new = '''<section class="slide"><div class="kicker">Frozen 16-frame sampling comparison · 114 new requests</div><h1>Motion-based scored higher than Uniform and Random</h1><div class="metricrow"><div class="metric"><b>21 / 38</b><span>Uniform · 55.3%</span></div><div class="metric"><b>21 / 38</b><span>Seeded random · 55.3%</span></div><div class="metric"><b>29 / 38</b><span>Motion-based · 76.3%</span></div><div class="metric"><b>38 / 38</b><span>Oracle E2 reused · 100%</span></div></div><div class="split"><div><ul><li>All 114 new outputs were valid; every non-oracle strategy remained No-biased.</li><li>Motion selected an average of 16 event-window frames, yet exact contact frames appeared in 13/19 positive histories; Uniform included them in 19/19.</li><li>Oracle reused existing E2 outputs; it is privileged and not deployable.</li><li>Motion scanned the full 180-frame source; only the VLM input budget was 16 frames.</li></ul><p class="callout">Descriptive result on 19 pairs; coverage differences do not establish causality or answerability.</p><p class="small">End-to-end: 2,422 s · peak allocated/reserved: 34.02/36.20 GiB · workspace meter +$4.32, $0 billed after credits; no provider hard cap.</p></div><img src="figures/12_sampling_results.png" alt="Sampling strategy accuracy and evidence coverage"></div><div class="footer"><span>60-request geometry-guided and 72-request reasoning studies remain pending</span><span>08</span></div></section>'''
html = html[: old.start()] + new + html[old.end() :]

# Amend the conclusion so the final slide reflects completed sampling evidence.
html = html.replace(
    "Geometry-guided selection improves selected coverage over uniform on two measures, with trade-offs against other samplers.",
    "Motion-based sampling scored 29/38 versus 21/38 for Uniform and Random; its source inspection and coverage trade-offs limit interpretation.",
)
html = html.replace(
    "32-frame resource increase is a run-specific engineering observation",
    "Legacy human-review NO-PASS and expanded-set shortcut concerns remain",
)

# Re-number the changed slide explicitly; deck order and all frozen content remain fixed.
dest = out / "Seeing_Enough_Final_Presentation_v3.html"
dest.write_text(html)
slides = re.findall(r'<section class="slide(?: active)?">.*?</section>', html, re.S)
assert len(slides) == 12, f"Expected 12 slides, found {len(slides)}"
assert "114 new requests" in slides[7]
assert "remain pending" in slides[7]
print(f"Wrote {dest} ({len(slides)} slides)")
