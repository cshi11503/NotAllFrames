"""Build a single-file, offline Stage 1 review page for one reviewer.

The output embeds only that reviewer's blinded Stage 1 observations. It contains
no label map, full-source material, or external network dependencies. The CSV
download uses the existing frozen response-sheet schema for direct intake.
"""
from __future__ import annotations

import argparse
import base64
import csv
import html
import mimetypes
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACKETS = ROOT / "data/synthetic_physics/reviewer_packets"
DESKTOP = Path.home() / "Desktop/Seeing_Enough_Manual_Review"

FIELDS = [
    "trial_id",
    "answer_X_yes_no_insufficient",
    "sufficiency_X_sufficient_insufficient_uncertain",
    "confidence_X_1_to_5",
    "observed_evidence_X",
    "answer_Y_yes_no_insufficient",
    "sufficiency_Y_sufficient_insufficient_uncertain",
    "confidence_Y_1_to_5",
    "observed_evidence_Y",
    "pair_distinguishable_yes_no_uncertain",
    "shortcut_leakage_yes_no_uncertain",
    "shortcut_reason",
    "initial_state_appears_matched_yes_no_uncertain",
    "final_state_appears_matched_yes_no_uncertain",
    "rationale",
]


def embedded_image(path: Path, alt: str) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "image/png"
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f'<img loading="lazy" alt="{html.escape(alt)}" src="data:{mime};base64,{encoded}">'


def select(name: str, title: str, options: list[tuple[str, str]]) -> str:
    option_html = "".join(
        f'<option value="{html.escape(value)}">{html.escape(label)}</option>'
        for value, label in options
    )
    return (f'<label>{html.escape(title)}<select data-field="{name}" required>'
            f'<option value="">请选择</option>{option_html}</select></label>')


def textarea(name: str, title: str, *, required: bool = False, placeholder: str = "") -> str:
    req = " required" if required else ""
    return (f'<label>{html.escape(title)}<textarea data-field="{name}"{req} '
            f'placeholder="{html.escape(placeholder)}"></textarea></label>')


def side_form(trial: str, side: str) -> str:
    answer = select(
        f"answer_{side}_yes_no_insufficient", "你的判断",
        [("yes", "Yes"), ("no", "No"), ("insufficient", "Insufficient Evidence")],
    )
    suffix = "X" if side == "X" else "Y"
    sufficiency = select(
        f"sufficiency_{suffix}_sufficient_insufficient_uncertain", "这些观察是否足以回答？",
        [("sufficient", "Sufficient"), ("insufficient", "Insufficient"), ("uncertain", "Uncertain")],
    )
    confidence = select(
        f"confidence_{suffix}_1_to_5", "判断把握程度",
        [(str(n), str(n)) for n in range(1, 6)],
    )
    evidence = textarea(
        f"observed_evidence_{suffix}", "画面里实际看到的相关证据",
        required=True, placeholder="简短描述可见内容；若没有相关证据，请写明。",
    )
    return (f'<section class="side"><h3>侧面 {side}</h3>{answer}{sufficiency}{confidence}{evidence}'
            f'</section>')


def comparison_form(trial: str) -> str:
    return "".join([
        select("pair_distinguishable_yes_no_uncertain", "仅凭这些画面，能否判断 X 和 Y 对“是否发生接触”的答案不同？",
               [("yes", "Yes"), ("no", "No"), ("uncertain", "Uncertain")]),
        select("shortcut_leakage_yes_no_uncertain", "是否有无关线索可能透露答案？",
               [("yes", "Yes"), ("no", "No"), ("uncertain", "Uncertain")]),
        textarea("shortcut_reason", "可疑线索（没有可留空）"),
        select("initial_state_appears_matched_yes_no_uncertain", "X 与 Y 的初始状态看起来是否匹配？",
               [("yes", "Yes"), ("no", "No"), ("uncertain", "Uncertain")]),
        select("final_state_appears_matched_yes_no_uncertain", "X 与 Y 的最终状态看起来是否匹配？",
               [("yes", "Yes"), ("no", "No"), ("uncertain", "Uncertain")]),
        textarea("rationale", "简短说明你的判断", required=True,
                 placeholder="说明哪些可见证据支持判断，或为什么证据不足。"),
    ])


def page_for(reviewer: str) -> str:
    folder = PACKETS / f"reviewer_{reviewer}_stage1"
    with (folder / "response_sheet.csv").open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != FIELDS:
            raise ValueError(f"Frozen Stage 1 schema mismatch for {reviewer}")
        rows = list(reader)

    cards = []
    for row in rows:
        trial = row["trial_id"]
        trial_safe = html.escape(trial)
        match = (folder / "observations.html").read_text(encoding="utf-8")
        # Pull this trial's two opaque asset IDs from the existing neutral HTML.
        marker = f"<p>Trial code: {trial}</p>"
        start = match.index(marker)
        end = match.find("</article>", start)
        snippet = match[start:end]
        import re
        ids = re.findall(r'src="assets/([^/]+)/observation_\d+\.png"', snippet)
        # Four conditions, two sides each. Stage 1 has 1, 16, 32, and 1 frames.
        side_ids: list[str] = []
        for candidate in ids:
            if candidate not in side_ids:
                side_ids.append(candidate)
        if len(side_ids) != 2:
            raise ValueError(f"Could not resolve the two blinded sides for {trial}")
        sides_html = []
        for side, asset_id in zip(("X", "Y"), side_ids):
            images = sorted((folder / "assets" / asset_id).glob("observation_*.png"))
            if not images:
                raise ValueError(f"No observation images found for {trial} side {side}")
            img_html = "".join(embedded_image(img, f"观察帧 {i}") for i, img in enumerate(images, 1))
            sides_html.append(
                f'<div class="side-column"><h3>侧面 {side}</h3>'
                f'<div class="frames">{img_html}</div>{side_form(trial, side)}</div>'
            )
        cards.append(
            f'<article data-trial="{trial_safe}"><h2>比较 {len(cards)+1}</h2>'
            f'<div class="trial-code">记录码：{trial_safe}</div>'
            f'<div class="pair">{"".join(sides_html)}</div>'
            f'<div class="comparison-fields">{comparison_form(trial)}</div></article>'
        )

    field_json = __import__("json").dumps(FIELDS, ensure_ascii=False)
    return f'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>独立人工审核 — Stage 1</title>
<style>
:root{{--ink:#1f2937;--muted:#596579;--line:#d8dee8;--panel:#fff;--bg:#f3f6fb;--accent:#174ea6}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}}
header{{position:sticky;top:0;background:#fff;border-bottom:1px solid var(--line);padding:12px 20px;z-index:5;display:flex;gap:16px;align-items:center;justify-content:space-between}}
header strong{{font-size:18px}}main{{max-width:1500px;margin:24px auto;padding:0 18px}}.intro,article{{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:20px;margin-bottom:22px}}
.intro h1{{margin-top:0}}.notice{{background:#fff8e1;border-left:4px solid #d89b00;padding:10px 14px}}.pair{{display:grid;grid-template-columns:1fr 1fr;gap:18px}}
.question{{background:#eaf2ff;border:1px solid #b9cff4;border-radius:8px;padding:14px 16px;margin:14px 0}}.question strong{{display:block;font-size:18px;margin-bottom:7px}}.answer-guide{{color:#303b4d;margin:8px 0}}
.side-column{{min-width:0;border:1px solid var(--line);border-radius:8px;padding:12px}}.frames{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px;margin:10px 0 18px}}
.frames img{{display:block;width:100%;height:auto;border:1px solid #dce2ec;border-radius:3px;background:#eee}}.side{{border-top:1px solid var(--line);padding-top:12px}}
label{{display:block;font-weight:600;margin:12px 0}}select,textarea{{display:block;width:100%;margin-top:5px;padding:9px;border:1px solid #aab4c4;border-radius:6px;background:white;font:inherit}}
textarea{{min-height:74px;resize:vertical}}.comparison-fields{{border-top:1px solid var(--line);margin-top:16px;padding-top:8px;display:grid;grid-template-columns:1fr 1fr;gap:0 18px}}
button{{background:var(--accent);border:0;color:#fff;border-radius:7px;padding:10px 15px;font:600 15px system-ui;cursor:pointer}}button.secondary{{background:#465266}}#status{{color:var(--muted)}}.actions{{display:flex;align-items:center;gap:14px;flex-wrap:wrap}}
@media(max-width:850px){{.pair,.comparison-fields{{grid-template-columns:1fr}}.frames{{grid-template-columns:repeat(3,minmax(0,1fr))}}header{{position:static;align-items:flex-start;flex-direction:column}}}}
@media print{{header{{position:static}}button{{display:none}}body{{background:#fff}}article{{break-inside:avoid}}}}
</style></head><body>
<header><strong>独立审核 · Stage 1（Reviewer {reviewer}）</strong><div class="actions"><span id="status">进度保存在此浏览器中</span><button type="button" onclick="downloadReport()">下载已完成的审核报告 CSV</button></div></header>
<main><section class="intro"><h1>观察材料审核</h1>
<div class="question"><strong>每一侧都要回答同一个问题：</strong>红色冰球绕过蓝色缓冲块时，是否曾与蓝色缓冲块发生身体接触？<p class="answer-guide"><b>Yes：</b>画面证据能确认发生过接触。<br><b>No：</b>画面覆盖了相关经过，足以确认没有发生接触。<br><b>Insufficient Evidence（证据不足）：</b>画面无法确认是否接触；例如关键过程没有显示清楚。仅仅“没看到接触”不一定足以回答 No。</p></div>
<p><b>怎么比较：</b>X 和 Y 是两组不同的观察序列，不是两个相机角度。先分别判断 X，再分别判断 Y；最后回答“仅凭这些画面，能否判断两组的接触结果不同”。</p>
<p>只依据页面显示的画面作答，不要猜隐藏情况或寻找答案标签。请独立完成，不与另一位审核者讨论。</p>
<p>每侧填写判断、观察是否足够、把握程度和实际可见证据。每组还需判断两侧是否可区分、是否有可疑线索、初始/最终状态是否相似，并简述理由。Stage 1 只看这里的观察材料；提交后不要根据之后收到的完整视频修改本阶段答案。</p>
<p class="notice">这个页面只在本机浏览器运行，不会上传数据。浏览器允许时会保存本地草稿；完成后点击右上角按钮下载 CSV，再把下载的 CSV 文件交回研究者。CSV 下载才是正式提交。下载前请完成四组所有必填项。</p></section>
{"".join(cards)}
<section class="intro actions"><button type="button" onclick="downloadReport()">下载已完成的审核报告 CSV</button><button class="secondary" type="button" onclick="clearSaved()">清除此浏览器中的草稿</button><span id="statusBottom"></span></section></main>
<script>
const FIELDS={field_json};
const REVIEWER="{reviewer}";
const STORE="seeing-enough-stage1-{reviewer}-v1";
function controls(){{return [...document.querySelectorAll('[data-field]')];}}
function state(){{const o={{}};for(const c of controls())o[c.closest('article').dataset.trial+"|"+c.dataset.field]=c.value;return o;}}
let storageOk=true;
function restore(){{try{{const saved=JSON.parse(localStorage.getItem(STORE)||"{{}}");for(const c of controls()){{const k=c.closest('article').dataset.trial+"|"+c.dataset.field;if(k in saved)c.value=saved[k];}}}}catch{{storageOk=false;}}updateStatus();}}
function save(){{try{{localStorage.setItem(STORE,JSON.stringify(state()));}}catch{{storageOk=false;}}updateStatus();}}
function updateStatus(){{const all=controls();const filled=all.filter(c=>c.value.trim()).length;const s=`已填写 ${{filled}}/${{all.length}} 项（${{storageOk?'浏览器草稿可用':'浏览器草稿不可用，请及时下载 CSV'}}）`;document.getElementById('status').textContent=s;document.getElementById('statusBottom').textContent=s;}}
controls().forEach(c=>c.addEventListener('input',save));restore();
function csvCell(v){{return '"'+String(v??'').replaceAll('"','""')+'"';}}
function downloadReport(){{
  const cards=[...document.querySelectorAll('article[data-trial]')];
  for(const card of cards){{for(const c of card.querySelectorAll('[required]')){{if(!c.value.trim()){{c.focus();alert('请完成所有必填项。');return;}}}}}}
  for(const card of cards){{const leakage=card.querySelector('[data-field="shortcut_leakage_yes_no_uncertain"]');const reason=card.querySelector('[data-field="shortcut_reason"]');if(['yes','uncertain'].includes(leakage.value)&&!reason.value.trim()){{reason.focus();alert('标记有可疑线索或不确定时，请说明线索。');return;}}}}
  const lines=[FIELDS.map(csvCell).join(',')];
  for(const card of cards){{const row={{trial_id:card.dataset.trial}};for(const c of card.querySelectorAll('[data-field]'))row[c.dataset.field]=c.value.trim();lines.push(FIELDS.map(k=>csvCell(row[k]||'')).join(','));}}
  const blob=new Blob([String.fromCharCode(65279)+lines.join('\\r\\n')+'\\r\\n'],{{type:'text/csv;charset=utf-8'}});
  const url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download=REVIEWER+'_stage1_review_report.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}}
function clearSaved(){{if(confirm('清除本浏览器保存的所有 Stage 1 草稿？')){{localStorage.removeItem(STORE);controls().forEach(c=>c.value='');updateStatus();}}}}
</script></body></html>'''


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reviewer", choices=("1", "2"), required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    output = args.output or (DESKTOP / f"Reviewer_{args.reviewer}" / f"R{args.reviewer}_Stage1_Interactive_Review.html")
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite existing review page: {output}")
    output.write_text(page_for(args.reviewer), encoding="utf-8")
    print(f"Created self-contained Stage 1 review page: {output}")


if __name__ == "__main__":
    main()
