"""Build one-file, offline Stage 2 reviewer pages after both Stage 1 locks."""
from __future__ import annotations

import argparse
import base64
import csv
import html
import json
import re
import zipfile
from pathlib import Path

from .build_reviewer_pass_gate import verify_lock

ROOT = Path(__file__).resolve().parents[2]
PACKAGES = ROOT / "data/synthetic_physics/review_packages"
DESKTOP = Path.home() / "Desktop/Seeing_Enough_Manual_Review"
PREFIX = "stage2_hold_until_stage1_locked/"
FIELDS = [
    "trial_id", "event_start_guess_X_seconds", "event_end_guess_X_seconds",
    "answer_X_yes_no_insufficient", "sufficiency_X_sufficient_insufficient_uncertain",
    "event_start_guess_Y_seconds", "event_end_guess_Y_seconds",
    "answer_Y_yes_no_insufficient", "sufficiency_Y_sufficient_insufficient_uncertain",
    "initial_states_match_yes_no_uncertain", "final_states_match_yes_no_uncertain",
    "E1_excludes_event_evidence_yes_no_uncertain", "E2_covers_event_yes_no_uncertain",
    "E2_supports_both_answers_yes_no_uncertain", "shortcut_leakage_yes_no_uncertain",
    "shortcut_reason", "rationale",
]


def data_uri(content: bytes) -> str:
    return "data:image/png;base64," + base64.b64encode(content).decode("ascii")


def choice(field: str, label: str, values: list[tuple[str, str]]) -> str:
    opts = ''.join(f'<option value="{html.escape(v)}">{html.escape(t)}</option>' for v, t in values)
    return (f'<label>{html.escape(label)}<select data-field="{field}" required>'
            f'<option value="">请选择</option>{opts}</select></label>')


def number(field: str, label: str) -> str:
    return (f'<label>{html.escape(label)}<input type="number" min="0" max="6" step="0.01" '
            f'data-field="{field}" required placeholder="秒，例如 2.40"></label>')


def text(field: str, label: str, *, required: bool = False, placeholder: str = "") -> str:
    req = " required" if required else ""
    return (f'<label>{html.escape(label)}<textarea data-field="{field}"{req} '
            f'placeholder="{html.escape(placeholder)}"></textarea></label>')


def side_fields(side: str) -> str:
    return ''.join([
        number(f"event_start_guess_{side}_seconds", f"{side}：你观察到的经过/可能事件开始时间（秒）"),
        number(f"event_end_guess_{side}_seconds", f"{side}：你观察到的经过/可能事件结束时间（秒）"),
        choice(f"answer_{side}_yes_no_insufficient", f"{side}：红色冰球是否接触蓝色缓冲块？",
               [("yes", "Yes — 可见证据支持发生接触"), ("no", "No — 全过程足以支持没有接触"),
                ("insufficient", "Insufficient Evidence — 无法确定")]),
        choice(f"sufficiency_{side}_sufficient_insufficient_uncertain", f"{side}：完整来源是否足以回答？",
               [("sufficient", "Sufficient"), ("insufficient", "Insufficient"), ("uncertain", "Uncertain")]),
    ])


def comparison_fields() -> str:
    ynu = [("yes", "Yes"), ("no", "No"), ("uncertain", "Uncertain")]
    return ''.join([
        choice("initial_states_match_yes_no_uncertain", "X 与 Y 的初始物体状态是否基本匹配？", ynu),
        choice("final_states_match_yes_no_uncertain", "X 与 Y 的最终物体状态是否基本匹配？", ynu),
        choice("E1_excludes_event_evidence_yes_no_uncertain", "Stage 1 的 E1 观察是否没有显示可判定接触的关键证据？", ynu),
        choice("E2_covers_event_yes_no_uncertain", "Stage 1 的 E2 观察是否覆盖了关键经过？", ynu),
        choice("E2_supports_both_answers_yes_no_uncertain", "E2 观察是否足以支持 X 与 Y 各自的接触判断？", ynu),
        choice("shortcut_leakage_yes_no_uncertain", "是否存在可能透露答案的无关线索？", ynu),
        text("shortcut_reason", "可疑线索（没有可留空）"),
        text("rationale", "简短说明判断依据", required=True),
    ])


def build_page(reviewer: str) -> str:
    archive = PACKAGES / f"{reviewer}_stage2_hold_until_stage1_locked.zip"
    with zipfile.ZipFile(archive) as zf:
        if zf.testzip():
            raise ValueError(f"ZIP CRC validation failed: {archive}")
        with zf.open(PREFIX + "stage2_response_sheet.csv") as f:
            rows = list(csv.DictReader(line.decode("utf-8-sig") for line in f))
        if not rows or list(rows[0]) != FIELDS:
            raise ValueError(f"Frozen Stage 2 schema mismatch: {archive}")
        markup = zf.read(PREFIX + "full_source.html").decode("utf-8")
        articles = re.findall(r"<article><h2>Comparison .*?trial ([^<]+)</h2>(.*?)</article>", markup, re.S)
        if [trial for trial, _ in articles] != [row["trial_id"] for row in rows]:
            raise ValueError("Stage 2 trial order does not match its response sheet")

        sequence_ids: dict[str, str] = {}
        sequence_data: dict[str, list[str]] = {}
        comparison_blocks = []
        for i, (trial, article) in enumerate(articles, 1):
            ids = re.findall(r'src="assets/([^/]+)/frame_000\.png"', article)
            if len(ids) != 2:
                raise ValueError(f"Could not identify X/Y source sequences for {trial}")
            view_vars = re.findall(r"const (s[xy]_\d+)= \[(.*?)\];", article, re.S)
            if len(view_vars) != 2:
                raise ValueError(f"Could not parse full sequence arrays for {trial}")
            side_keys = []
            for _, array_text in view_vars:
                refs = re.findall(r'"assets/([^\"]+\.png)"', array_text)
                if len(refs) != 180:
                    raise ValueError(f"Expected 180 source frames for {trial}; found {len(refs)}")
                sid = refs[0].split("/")[0]
                if sid not in sequence_ids:
                    key = f"seq{len(sequence_ids)+1}"
                    sequence_ids[sid] = key
                    encoded = []
                    for ref in refs:
                        content = zf.read(PREFIX + "assets/" + ref)
                        encoded.append(data_uri(content))
                    sequence_data[key] = encoded
                side_keys.append(sequence_ids[sid])

            player_html = []
            for side, key in zip(("X", "Y"), side_keys):
                dom = f"c{i}_{side}"
                player_html.append(
                    f'<section class="video"><h3>侧面 {side}</h3>'
                    f'<img id="img_{dom}" data-seq="{key}" src="{sequence_data[key][0]}" alt="{side} 完整来源画面">'
                    f'<div class="player-controls"><button type="button" class="secondary" '
                    f'onclick="toggle(\'{dom}\',\'{key}\')">播放 / 暂停</button> '
                    f'<span id="count_{dom}">第 0 / 179 帧 · 0.00 秒</span></div>'
                    f'<input aria-label="{side}视频帧位置" type="range" min="0" max="179" value="0" '
                    f'oninput="seek(\'{dom}\',\'{key}\',this.value)"></section>'
                )
            comparison_blocks.append(
                f'<article data-trial="{html.escape(trial)}"><h2>比较 {i}</h2>'
                f'<p class="trial">记录码：{html.escape(trial)}</p>'
                f'<div class="pair">{"".join(player_html)}</div>'
                f'<div class="side-fields"><section><h3>X 的判断</h3>{side_fields("X")}</section>'
                f'<section><h3>Y 的判断</h3>{side_fields("Y")}</section></div>'
                f'<div class="comparison-fields">{comparison_fields()}</div></article>'
            )

    fields_js = json.dumps(FIELDS, ensure_ascii=False)
    sequences_js = json.dumps(sequence_data, separators=(",", ":"))
    return f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>独立人工审核 — Stage 2</title><style>
:root{{--ink:#202a39;--line:#d5dce7;--bg:#f2f5fa;--blue:#174ea6}}*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}}
header{{position:sticky;top:0;background:#fff;border-bottom:1px solid var(--line);padding:12px 20px;z-index:5;display:flex;justify-content:space-between;gap:14px;align-items:center}}
main{{max-width:1450px;margin:24px auto;padding:0 16px}}.panel,article{{background:#fff;border:1px solid var(--line);border-radius:12px;padding:20px;margin-bottom:22px}}
.question{{background:#eaf2ff;padding:14px;border-radius:8px}}.pair,.side-fields{{display:grid;grid-template-columns:1fr 1fr;gap:18px}}
.video,.side-fields section{{border:1px solid var(--line);border-radius:8px;padding:12px;min-width:0}}.video img{{display:block;width:100%;aspect-ratio:16/9;object-fit:contain;background:#edece5;border:1px solid #ccd3df}}
.player-controls{{display:flex;align-items:center;gap:12px;margin:8px 0}}input[type=range]{{width:100%}}label{{display:block;font-weight:600;margin:11px 0}}
select,textarea,input[type=number]{{display:block;width:100%;margin-top:5px;padding:9px;border:1px solid #aab5c4;border-radius:6px;background:white;font:inherit}}textarea{{min-height:68px;resize:vertical}}
.comparison-fields{{display:grid;grid-template-columns:1fr 1fr;gap:0 18px;border-top:1px solid var(--line);margin-top:16px;padding-top:8px}}
button{{background:var(--blue);border:0;color:#fff;border-radius:7px;padding:10px 14px;font:600 15px system-ui;cursor:pointer}}button.secondary{{background:#465266}}#status{{color:#596579}}
.notice{{background:#fff8e1;border-left:4px solid #d49b00;padding:10px 14px}}@media(max-width:850px){{.pair,.side-fields,.comparison-fields{{grid-template-columns:1fr}}header{{position:static;align-items:flex-start;flex-direction:column}}}}
</style></head><body>
<header><strong>独立审核 · Stage 2（Reviewer {reviewer[-1]}）</strong><span id="status">请完成后下载报告</span><button onclick="downloadReport()">下载 Stage 2 审核报告 CSV</button></header>
<main><section class="panel"><h1>完整来源审核</h1><p class="question"><b>固定问题：</b>红色冰球绕过蓝色缓冲块时，是否曾与蓝色缓冲块发生身体接触？<br>先分别判断 X 和 Y，再比较两边。Yes 表示完整画面支持发生接触；No 表示完整相关过程足以支持没有接触；如果仍无法确定，选“证据不足”。</p>
<p>每个视频按名义 30 帧/秒播放。可拖动滑条逐帧查看；时间约等于帧号除以 30。请估计画面中经过/可能事件的起止秒数。只依据画面，不修改 Stage 1 答案，不讨论彼此判断，也不要寻找隐藏标签或事件时间。</p>
<p class="notice">这是 Reviewer {reviewer[-1]} 对应的 Stage 2 页面。仅在 Stage 1 已完成并锁定后使用。填写内容只在本机页面中处理，不会上传；完成后下载 CSV 并只把 CSV 交回研究者。若把无关线索标为 Yes 或 Uncertain，请写明线索。</p></section>
{"".join(comparison_blocks)}<section class="panel"><button onclick="downloadReport()">下载 Stage 2 审核报告 CSV</button></section></main>
<script>
const FIELDS={fields_js};const SEQUENCES={sequences_js};const timers={{}};const indexes={{}};
function show(dom,key,n){{const seq=SEQUENCES[key];n=Math.max(0,Math.min(seq.length-1,Number(n)));indexes[dom]=n;document.getElementById('img_'+dom).src=seq[n];document.getElementById('count_'+dom).textContent=`第 ${{n}} / ${{seq.length-1}} 帧 · ${{(n/30).toFixed(2)}} 秒`;}}
function seek(dom,key,n){{if(timers[dom]){{clearInterval(timers[dom]);timers[dom]=null;}}show(dom,key,n);}}
function toggle(dom,key){{if(timers[dom]){{clearInterval(timers[dom]);timers[dom]=null;return;}}timers[dom]=setInterval(()=>{{let n=(indexes[dom]??0)+1;if(n>=SEQUENCES[key].length){{clearInterval(timers[dom]);timers[dom]=null;return;}}show(dom,key,n);}},1000/30);}}
document.querySelectorAll('[id^="img_"]').forEach(img=>{{show(img.id.slice(4),img.dataset.seq,0);}});
function csvCell(v){{return '"'+String(v??'').replaceAll('"','""')+'"';}}
function downloadReport(){{const cards=[...document.querySelectorAll('article[data-trial]')];for(const card of cards){{for(const c of card.querySelectorAll('[required]')){{if(!c.value.trim()){{c.focus();alert('请完成所有必填项。');return;}}}}const leak=card.querySelector('[data-field="shortcut_leakage_yes_no_uncertain"]');const reason=card.querySelector('[data-field="shortcut_reason"]');if(['yes','uncertain'].includes(leak.value)&&!reason.value.trim()){{reason.focus();alert('标记有可疑线索或不确定时，请说明线索。');return;}}}}
const lines=[FIELDS.map(csvCell).join(',')];for(const card of cards){{const row={{trial_id:card.dataset.trial}};for(const c of card.querySelectorAll('[data-field]'))row[c.dataset.field]=c.value.trim();lines.push(FIELDS.map(k=>csvCell(row[k]||'')).join(','));}}
const blob=new Blob([String.fromCharCode(65279)+lines.join('\\r\\n')+'\\r\\n'],{{type:'text/csv;charset=utf-8'}});const a=document.createElement('a'),url=URL.createObjectURL(blob);a.href=url;a.download='R{reviewer[-1]}_stage2_review_report.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);document.getElementById('status').textContent='Stage 2 CSV 已下载';}}
</script></body></html>'''


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reviewer", choices=("R1", "R2"), required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    # Stage 2 release requires both independent Stage 1 returns locked.
    verify_lock("R1", "stage1")
    verify_lock("R2", "stage1")
    output = args.output or DESKTOP / f"Reviewer_{args.reviewer[-1]}" / f"{args.reviewer}_Stage2_Interactive_Review.html"
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite existing page: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(build_page(args.reviewer), encoding="utf-8")
    print(f"Created self-contained Stage 2 page: {output} ({output.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
