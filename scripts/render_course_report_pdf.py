#!/usr/bin/env python3
"""Render the frozen course report Markdown to a paginated PDF."""
from pathlib import Path
import re, html, shutil
import fitz
import markdown
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle, PageBreak, KeepTogether
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'docs/course_final_2026-12-06/COURSE_FINAL_REPORT.md'
OUT = ROOT / 'output/pdf/COURSE_FINAL_REPORT_2026-12-06.pdf'
TMP = ROOT / 'tmp/pdfs/course_report_assets'
TMP.mkdir(parents=True, exist_ok=True)
OUT.parent.mkdir(parents=True, exist_ok=True)

font_path = Path('/System/Library/Fonts/Supplemental/Arial.ttf')
if font_path.exists():
    pdfmetrics.registerFont(TTFont('Arial', str(font_path)))
    body_font = 'Arial'
else:
    body_font = 'Helvetica'

styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name='ReportTitle', parent=styles['Title'], fontName=body_font, fontSize=20, leading=24, alignment=TA_CENTER, textColor=colors.HexColor('#16324F'), spaceAfter=14))
styles.add(ParagraphStyle(name='Meta', parent=styles['Normal'], fontName=body_font, fontSize=9, leading=12, alignment=TA_CENTER, textColor=colors.HexColor('#526273'), spaceAfter=3))
styles.add(ParagraphStyle(name='H1x', parent=styles['Heading1'], fontName=body_font, fontSize=15, leading=18, textColor=colors.HexColor('#16324F'), spaceBefore=11, spaceAfter=6, keepWithNext=True))
styles.add(ParagraphStyle(name='H2x', parent=styles['Heading2'], fontName=body_font, fontSize=11.5, leading=14, textColor=colors.HexColor('#245B78'), spaceBefore=8, spaceAfter=4, keepWithNext=True))
styles.add(ParagraphStyle(name='Bodyx', parent=styles['BodyText'], fontName=body_font, fontSize=8.8, leading=12.1, spaceAfter=6, alignment=TA_LEFT, splitLongWords=True))
styles.add(ParagraphStyle(name='Captionx', parent=styles['BodyText'], fontName=body_font, fontSize=7.8, leading=10, textColor=colors.HexColor('#4B5563'), spaceBefore=2, spaceAfter=9))
styles.add(ParagraphStyle(name='Listx', parent=styles['BodyText'], fontName=body_font, fontSize=8.6, leading=11.5, leftIndent=14, firstLineIndent=-8, spaceAfter=3))
styles.add(ParagraphStyle(name='Mathx', parent=styles['Code'], fontName='Courier', fontSize=8, leading=10, alignment=TA_CENTER, spaceBefore=3, spaceAfter=7))
styles.add(ParagraphStyle(name='TableCell', parent=styles['BodyText'], fontName=body_font, fontSize=6.8, leading=8.5, spaceAfter=0))
styles.add(ParagraphStyle(name='TableHead', parent=styles['BodyText'], fontName=body_font, fontSize=6.8, leading=8.5, textColor=colors.white, spaceAfter=0))

# Normalize typographic characters unsupported by some PDF consumers and keep ASCII hyphens.
def normalize(s):
    return (s.replace('\u2011','-').replace('\u2013','-').replace('\u2014','-')
             .replace('\u2212','-').replace('\u00a0',' ').replace('→','->').replace('×','x'))

def inline_markup(s):
    s = normalize(s)
    # Preserve inline code while escaping source text.
    tokens = []
    def hold(pattern, repl, text):
        def sub(m):
            tokens.append(repl(m))
            return f'ZZTOKEN{len(tokens)-1}ZZ'
        return re.sub(pattern, sub, text)
    s = hold(r'\[([^\]]+)\]\(([^)]+)\)', lambda m: f'<link href="{html.escape(m.group(2), quote=True)}" color="#1B6A8A">{html.escape(m.group(1))}</link>', s)
    s = hold(r'`([^`]+)`', lambda m: f'<font name="Courier">{html.escape(m.group(1))}</font>', s)
    s = html.escape(s, quote=False)
    s = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', s)
    s = re.sub(r'(?<!\*)\*([^*]+)\*(?!\*)', r'<i>\1</i>', s)
    for i, t in enumerate(tokens): s = s.replace(f'ZZTOKEN{i}ZZ', t)
    s = re.sub(r'\$([^$]+)\$', lambda m: '<i>'+html.escape(m.group(1))+'</i>', s)
    return s

def resolve_asset(src):
    p = (SOURCE.parent / src).resolve()
    if p.suffix.lower() == '.svg' and p.exists():
        q = p.with_suffix('.pdf')
        if q.exists(): p = q
    if not p.exists():
        # Figure references commonly point to SVG; use the sibling PDF for rasterization.
        if p.suffix.lower() == '.svg':
            q = p.with_suffix('.pdf')
            if q.exists(): p = q
        if not p.exists(): return None
    if p.suffix.lower() == '.pdf':
        doc = fitz.open(p)
        page = doc[0]
        pix = page.get_pixmap(matrix=fitz.Matrix(2.2, 2.2), alpha=False)
        out = TMP / (re.sub(r'[^A-Za-z0-9_.-]','_',p.stem)+'.png')
        pix.save(out)
        doc.close()
        return out
    return p

def image_flow(src):
    p = resolve_asset(src)
    if not p: return Paragraph('[Image unavailable: '+html.escape(src)+']', styles['Captionx'])
    img = Image(str(p))
    maxw, maxh = 6.8*inch, 4.5*inch
    scale = min(maxw/img.imageWidth, maxh/img.imageHeight, 1.0)
    img.drawWidth, img.drawHeight = img.imageWidth*scale, img.imageHeight*scale
    img.hAlign = 'CENTER'
    return img

def footer(canvas, doc):
    canvas.saveState()
    w, h = LETTER
    canvas.setStrokeColor(colors.HexColor('#D7DEE7'))
    canvas.line(doc.leftMargin, 0.55*inch, w-doc.rightMargin, 0.55*inch)
    canvas.setFont(body_font, 7.5)
    canvas.setFillColor(colors.HexColor('#667085'))
    canvas.drawString(doc.leftMargin, 0.36*inch, 'Seeing Enough - Course Final Project')
    canvas.drawRightString(w-doc.rightMargin, 0.36*inch, f'{doc.page}')
    canvas.restoreState()

def table_from(lines):
    rows=[]
    for line in lines:
        cells=[c.strip() for c in line.strip().strip('|').split('|')]
        if cells and all(re.fullmatch(r':?-{3,}:?', c.replace(' ','')) for c in cells): continue
        rows.append(cells)
    if not rows: return None
    n=max(map(len,rows)); data=[]
    for ri,row in enumerate(rows):
        row += ['']*(n-len(row))
        st=styles['TableHead'] if ri==0 else styles['TableCell']
        data.append([Paragraph(inline_markup(c), st) for c in row])
    avail=6.9*inch
    # Distribute evenly; this remains readable and avoids columns extending beyond the page.
    widths=[avail/n]*n
    t=Table(data, colWidths=widths, repeatRows=1, hAlign='LEFT')
    t.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,0),colors.HexColor('#245B78')),
        ('TEXTCOLOR',(0,0),(-1,0),colors.white),
        ('GRID',(0,0),(-1,-1),0.35,colors.HexColor('#C8D1DC')),
        ('VALIGN',(0,0),(-1,-1),'TOP'),
        ('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#F4F7FA')]),
        ('LEFTPADDING',(0,0),(-1,-1),4),('RIGHTPADDING',(0,0),(-1,-1),4),
        ('TOPPADDING',(0,0),(-1,-1),4),('BOTTOMPADDING',(0,0),(-1,-1),4),
    ]))
    return t

lines=SOURCE.read_text(encoding='utf-8').splitlines()
story=[]; i=0; first_title=True
while i<len(lines):
    raw=lines[i]; s=raw.strip()
    if not s: i+=1; continue
    if s.startswith('!['):
        m=re.match(r'!\[(.*?)\]\((.*?)\)',s)
        if m:
            story.extend([Spacer(1,4), image_flow(m.group(2)), Spacer(1,3)])
        i+=1; continue
    if s.startswith('|'):
        group=[]
        while i<len(lines) and lines[i].strip().startswith('|'):
            group.append(lines[i]); i+=1
        t=table_from(group)
        if t: story.extend([Spacer(1,3),t,Spacer(1,7)])
        continue
    if s.startswith('# '):
        title=inline_markup(s[2:])
        if first_title:
            story.append(Paragraph(title,styles['ReportTitle'])); first_title=False
        else: story.append(Paragraph(title,styles['H1x']))
        i+=1; continue
    if s.startswith('## '):
        story.append(Paragraph(inline_markup(s[3:]),styles['H1x'])); i+=1; continue
    if s.startswith('### '):
        story.append(Paragraph(inline_markup(s[4:]),styles['H2x'])); i+=1; continue
    if s.startswith('**') and s.endswith('**'):
        story.append(Paragraph(inline_markup(s),styles['Meta'])); i+=1; continue
    if s in ('\\[','\\]') or s.startswith('\\['):
        eq=[]
        if s.startswith('\\[') and s!='\\[': eq.append(s[2:])
        i+=1
        while i<len(lines) and lines[i].strip()!='\\]': eq.append(lines[i].strip()); i+=1
        i+=1
        tex=normalize(' '.join(eq)).replace('\\mathcal','').replace('\\{','{').replace('\\}','}').replace('\\ne',' != ').replace('\\in',' in ').replace('\\quad', '   ').replace('\\,',' ')
        tex=re.sub(r'\\text\{([^}]*)\}',r'\1',tex); tex=tex.replace('\\','')
        story.append(Paragraph(html.escape(tex),styles['Mathx'])); continue
    if re.match(r'^[-*] ',s):
        items=[]
        while i<len(lines) and re.match(r'^\s*[-*] ',lines[i]):
            items.append(lines[i].strip()[2:]); i+=1
        for item in items: story.append(Paragraph('&bull; '+inline_markup(item),styles['Listx']))
        story.append(Spacer(1,3)); continue
    if re.match(r'^\d+\. ',s):
        items=[]
        while i<len(lines) and re.match(r'^\s*\d+\. ',lines[i]):
            m=re.match(r'^\s*(\d+)\.\s+(.*)',lines[i]); items.append((m.group(1),m.group(2))); i+=1
        for num,item in items: story.append(Paragraph(num+'. '+inline_markup(item),styles['Listx']))
        story.append(Spacer(1,3)); continue
    # Join wrapped source lines into a paragraph, stopping at the next block.
    para=[s]; i+=1
    while i<len(lines):
        q=lines[i].strip()
        if not q or q.startswith(('#','|','![')) or re.match(r'^[-*] |^\d+\. ',q) or q in ('\\[','\\]') or (q.startswith('**') and q.endswith('**')): break
        para.append(q); i+=1
    text=' '.join(para)
    if text.startswith('**Figure'):
        story.append(Paragraph(inline_markup(text),styles['Captionx']))
    else:
        story.append(Paragraph(inline_markup(text),styles['Bodyx']))

doc=SimpleDocTemplate(str(OUT),pagesize=LETTER,rightMargin=0.8*inch,leftMargin=0.8*inch,topMargin=0.72*inch,bottomMargin=0.72*inch,title='Not All Frames Matter: Physical Evidence Sufficiency in Embodied Video Reasoning',author='Seeing Enough Course Project',subject='Exploratory synthetic evaluation')
doc.build(story,onFirstPage=footer,onLaterPages=footer)
print(OUT)
