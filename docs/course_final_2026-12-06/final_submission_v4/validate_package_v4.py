from pathlib import Path
import hashlib, re
import pymupdf
from html.parser import HTMLParser
ROOT=Path(__file__).resolve().parent
required=[
 'Seeing_Enough_Final_Report_v4.pdf','Seeing_Enough_Final_Report_v4.tex','references.bib',
 'Seeing_Enough_Final_Presentation_v4.html','Speaker_Notes_v4.md','FINAL_EXPERIMENT_SUMMARY_v4.md',
 'TEAM_CONTRIBUTION_STATEMENT_v4.md','FINAL_REPRODUCIBILITY_CHECKLIST_v4.md',
 'SUBMISSION_INSTRUCTIONS_v4.md','COURSE_REQUIREMENTS_AUDIT_v4.md','REFERENCE_AUDIT_v4.md',
 'FINAL_REVIEW_AUDIT_v4.md','README_FINAL_SUBMISSION_v4.md','THIRD_PARTY_ATTRIBUTION_v4.md',
 'proposal_materials/Original_One_Page_Proposal.pdf','proposal_materials/Original_Proposal_Presentation.pdf',
 'dense32_request_results.csv','dense32_rgb_rule_results.csv','figures/15_dense32_contact_frames.png']
missing=[x for x in required if not (ROOT/x).is_file()]
assert not missing, f'Missing required package files: {missing}'
pdf=pymupdf.open(ROOT/'Seeing_Enough_Final_Report_v4.pdf')
assert len(pdf)==8, f'Expected 8 report pages, found {len(pdf)}'
text='\n'.join(page.get_text() for page in pdf)
for phrase in ['8/8','0/8','4/8','300 px/s','NO-PASS','non-increase','13/38','38/38','0/19','Dense32']:
 assert phrase in text, f'Missing report claim: {phrase}'
assert 'Attention dilution' not in text
class Deck(HTMLParser):
 def __init__(self): super().__init__(); self.slides=0; self.refs=[]; self.in_slide=False
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='section' and 'slide' in a.get('class','').split(): self.slides+=1
  for k in ('src','href'):
   v=a.get(k)
   if v and not v.startswith(('http://','https://','#','data:')): self.refs.append(v)
deckpath=ROOT/'Seeing_Enough_Final_Presentation_v4.html'
d=Deck();d.feed(deckpath.read_text())
assert d.slides==15, f'Expected 15 slides, found {d.slides}'
missingrefs=[r for r in d.refs if not (ROOT/r).exists()]
assert not missingrefs, f'Missing local deck resources: {missingrefs}'
tex=(ROOT/'Seeing_Enough_Final_Report_v4.tex').read_text()
figs=re.findall(r'\\includegraphics(?:\[[^]]*\])?\{([^}]+)\}',tex)
missingfigs=[f for f in figs if not (ROOT/f).is_file()]
assert not missingfigs, f'Missing report figures: {missingfigs}'
# Ensure every citation key has a BibTeX entry.
cites=set()
for group in re.findall(r'\\cite[a-zA-Z]*\{([^}]+)\}',tex): cites.update(x.strip() for x in group.split(','))
bib=(ROOT/'references.bib').read_text()
keys=set(re.findall(r'@\w+\s*\{\s*([^,]+),',bib))
assert cites<=keys, f'Unresolved BibTeX keys: {sorted(cites-keys)}'
# Verify PDF text does not contain unresolved citation or reference markers.
assert not re.search(r'\[\?\]|\(\?\)',text)
files=[ROOT/x for x in required]
with (ROOT/'FILE_MANIFEST_SHA256_v4.txt').open('w') as f:
 for p in sorted(set(files)):
  h=hashlib.sha256(p.read_bytes()).hexdigest()
  f.write(f'{h}  {p.relative_to(ROOT).as_posix()}\n')
print(f'PASS: {len(required)} required files; {len(pdf)} report pages; {d.slides} slides; {len(figs)} report figures; {len(d.refs)} local deck references; {len(cites)} citation keys.')
