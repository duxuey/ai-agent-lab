r"""build.py — 生成学习工作台 dashboard.html

v2：菜单栏 / 带主题的 84 天格子 / 可复制的待办 / 笔记树与详情
"""

import html as H
import json
import re
from datetime import date
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent.parent
TRACKER = ROOT / "data" / "tracker.xlsx"
CARDS = ROOT / "notes" / "cards"
OUT = ROOT / "dashboard.html"
START = date(2026, 11, 23)
TOTAL = 84

SHORT_LABELS = {
    1: "数 token 与分词",
    2: "注意力怎么算",
    3: "采样参数对比",
    4: "流式多轮聊天",
    5: "提示词 5 版对比",
    6: "JSON 抽取与重试",
    7: "W1 复盘",
    8: "上下文怎么分配",
    9: "CoT 与自洽投票",
    10: "提示词注入攻防",
    11: "建评测集与判据",
    12: "prompt 模板化",
    13: "每日一键脚本",
    14: "W2 复盘",
    15: "向量与相似度",
    16: "分块策略实验",
    17: "向量库与过滤",
    18: "检索指标评测",
    19: "混合检索 RRF",
    20: "最小 RAG 带引用",
    21: "W3 复盘",
    22: "重排 rerank",
    23: "query 改写",
    24: "引用与拒答",
    25: "RAG 三维评测",
    26: "消融实验对比",
    27: "FastAPI 服务化",
    28: "W4 复盘",
    29: "函数调用原理",
    30: "工具怎么设计",
    31: "多轮工具循环",
    32: "MCP 协议与 server",
    33: "工具权限与确认",
    34: "文件+数据库助手",
    35: "W5 复盘",
    36: "流程 vs 智能体",
    37: "手写 ReAct 循环",
    38: "计划与执行",
    39: "反思与重试",
    40: "记忆怎么设计",
    41: "研究 agent 实战",
    42: "W6 复盘",
    43: "LangGraph 状态图",
    44: "人工中断审批",
    45: "Agents SDK 对比",
    46: "多智能体分工",
    47: "上下文隔离成本",
    48: "深度调研报告",
    49: "W7 复盘",
    50: "评测难在哪",
    51: "设计评测集",
    52: "LLM 当裁判",
    53: "tracing 追踪",
    54: "成本与延迟优化",
    55: "评测报告",
    56: "W8 复盘",
    57: "威胁模型与红队",
    58: "三层护栏",
    59: "Docker 部署",
    60: "PII 与脱敏",
    61: "prompt 版本发布",
    62: "上线演示",
    63: "W9 复盘",
    64: "训练全景",
    65: "LoRA 与显存",
    66: "数据构造",
    67: "动手微调",
    68: "推理优化",
    69: "prompt/RAG/微调",
    70: "W10 复盘",
    71: "写 PRD 定范围",
    72: "架构与风险",
    73: "实现主干",
    74: "异常与边界",
    75: "评测迭代",
    76: "打磨界面",
    77: "W11 复盘",
    78: "部署与文档",
    79: "写项目博客",
    80: "面试 LLM 题",
    81: "面试 RAG 题",
    82: "系统设计演练",
    83: "模拟面试",
    84: "总复盘",
}


def short_label(topic: str) -> str:
    """兜底：按词边界回退，超长加省略号（新加的日期没写标签时用）。"""
    s = (topic or "").strip()
    if len(s) <= 10:
        return s
    cut = s[:10]
    if cut[-1].isascii() and cut[-1].isalnum():
        while cut and cut[-1].isascii() and cut[-1].isalnum():
            cut = cut[:-1]
    return cut.rstrip(" ，、/") + "…"


def load_days():
    ws = load_workbook(TRACKER, data_only=True)["每日打卡"]
    days = []
    for r in range(2, ws.max_row + 1):
        n = ws.cell(row=r, column=1).value
        if not isinstance(n, int):
            continue
        days.append({
            "n": n, "week": ws.cell(row=r, column=4).value,
            "topic": ws.cell(row=r, column=6).value or "",
            "done": ws.cell(row=r, column=9).value == "✓",
            "minutes": ws.cell(row=r, column=11).value or 0,
            "score": ws.cell(row=r, column=12).value,
            "note": ws.cell(row=r, column=13).value or "",
            "tomorrow": ws.cell(row=r, column=14).value or "",
        })
    return days


def load_projects():
    wb = load_workbook(TRACKER, data_only=True)
    if "项目清单" not in wb.sheetnames:
        return []
    ws = wb["项目清单"]
    out = []
    for r in range(2, ws.max_row + 1):
        name = ws.cell(row=r, column=2).value
        if not name:
            continue
        out.append((name, ws.cell(row=r, column=3).value or "",
                    ws.cell(row=r, column=4).value or "未开始",
                    ws.cell(row=r, column=5).value or ""))
    return out


def load_cards():
    p = CARDS / ".review.json"
    state = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    files = sorted(x.name for x in CARDS.glob("*.md"))
    today = date.today()
    due, allp = [], []
    for name in files:
        it = state.get(name)
        nxt = it.get("next") if it else None
        late = (today - date.fromisoformat(nxt)).days if nxt else 0
        allp.append((name, nxt or "未登记", late if nxt else None))
        if not it or (nxt and date.fromisoformat(nxt) <= today):
            due.append((name, max(late, 0)))
    return len(files), due, allp


def md2html(text: str) -> str:
    out, in_code, buf = [], False, []
    for line in text.splitlines():
        if line.strip().startswith("```"):
            if in_code:
                out.append("<pre>" + H.escape("\n".join(buf)) + "</pre>")
                buf, in_code = [], False
            else:
                in_code = True
            continue
        if in_code:
            buf.append(line)
            continue
        s = line.strip()
        if not s:
            continue
        if s.startswith("#"):
            lvl = min(len(s) - len(s.lstrip("#")), 4)
            out.append(f"<h{lvl+2}>{H.escape(s.lstrip('#').strip())}</h{lvl+2}>")
        elif s.startswith(("- ", "* ")):
            out.append(f"<li>{H.escape(s[2:])}</li>")
        else:
            out.append(f"<p>{H.escape(s)}</p>")
    if in_code:
        out.append("<pre>" + H.escape("\n".join(buf)) + "</pre>")
    txt = "\n".join(out)
    txt = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", txt)
    return txt


def load_notes():
    """按 notes/wN 分组"""
    groups = {}
    for p in sorted(ROOT.glob("notes/w*/*.md")):
        wk = p.parent.name
        title = ""
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.startswith("# "):
                title = line[2:].strip()
                break
        groups.setdefault(wk, []).append((p.relative_to(ROOT).as_posix(), title or p.stem))
    return dict(sorted(groups.items(), key=lambda kv: int(re.sub(r"\D", "", kv[0]) or 0)))


CSS = """
:root{--bg:#0e1014;--panel:#161920;--line:#252a34;--fg:#e7e9ef;--dim:#98a1b0;
--accent:#6ea8fe;--ok:#3fb950;--warn:#d29922;--bad:#f85149}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);
font:14px/1.65 "Segoe UI","Microsoft YaHei",system-ui,sans-serif}
a{color:var(--accent);text-decoration:none}
.wrap{max-width:1120px;margin:0 auto;padding:26px 20px 70px}
h1{font-size:19px;margin:0 0 2px}
.sub{color:var(--dim);font-size:12px;margin-bottom:18px}
input.tab{display:none}
nav{display:flex;gap:4px;border-bottom:1px solid var(--line);margin-bottom:20px;
position:sticky;top:0;background:var(--bg);padding-top:6px;z-index:5}
nav label{padding:9px 16px;cursor:pointer;color:var(--dim);border-bottom:2px solid transparent;
font-size:13px}
nav label:hover{color:var(--fg)}
#t1:checked~nav label[for=t1],#t2:checked~nav label[for=t2],
#t3:checked~nav label[for=t3],#t4:checked~nav label[for=t4],
#t5:checked~nav label[for=t5]{color:var(--fg);border-color:var(--accent)}
.panels>section{display:none}
#t1:checked~.panels>#p1,#t2:checked~.panels>#p2,#t3:checked~.panels>#p3,
#t4:checked~.panels>#p4,#t5:checked~.panels>#p5{display:block}
.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:22px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:14px 16px}
.k{color:var(--dim);font-size:12px}
.v{font-size:23px;font-weight:600;margin-top:2px}
.note{color:var(--dim);font-size:12px}
.bar{height:6px;background:var(--line);border-radius:99px;overflow:hidden;margin-top:9px}
.bar>i{display:block;height:100%;background:var(--accent)}
h2{font-size:12px;color:var(--dim);letter-spacing:.1em;text-transform:uppercase;margin:0 0 12px}
.weeks{display:flex;flex-direction:column;gap:6px}
.wrow{display:grid;grid-template-columns:40px repeat(7,1fr);gap:6px;align-items:stretch}
.wlab{color:var(--dim);font-size:11px;display:flex;align-items:center}
.cell{border-radius:8px;padding:6px 7px;min-height:54px;background:#1b202a;
border:1px solid transparent;overflow:hidden}
.cell b{display:block;font-size:11px;color:var(--dim);font-weight:600}
.cell span{display:block;font-size:11px;line-height:1.4;margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cell.h1{background:#173154}.cell.h2{background:#1f4373}.cell.h3{background:#2a5b96}
.cell.h4{background:#3d78bd}.cell.h5{background:#5f9ae0;color:#0b1220}
.cell.h5 b,.cell.h5 span{color:#0b1220}
.cell.today{border-color:var(--accent)}
.cell.empty{background:#12161d;border:1px dashed #232833}
.row{display:flex;justify-content:space-between;align-items:center;gap:12px;
padding:8px 0;border-bottom:1px dashed var(--line);font-size:13px}
.row:last-child{border:0}
.tag{font-size:11px;padding:1px 8px;border-radius:99px;border:1px solid var(--line);color:var(--dim)}
.btn{border:1px solid var(--line);background:#1d2330;color:var(--fg);border-radius:7px;
padding:4px 10px;font-size:12px;cursor:pointer}
.btn:hover{border-color:var(--accent);color:var(--accent)}
.done{color:var(--ok)}.todo{color:var(--dim)}.late{color:var(--bad)}
details{border:1px solid var(--line);border-radius:10px;margin-bottom:8px;background:var(--panel)}
summary{cursor:pointer;padding:10px 14px;font-size:13px}
summary::marker{color:var(--dim)}
details .body{padding:2px 16px 14px;border-top:1px solid var(--line)}
details h2,details h3,details h4{margin:12px 0 6px;font-size:13px;color:var(--fg);
letter-spacing:0;text-transform:none}
details pre{background:#0d1117;border:1px solid var(--line);border-radius:8px;
padding:10px;overflow:auto;font-size:12px}
details li{margin-left:18px}
.wk{color:var(--dim);font-size:12px;margin:16px 0 8px}
"""

JS = """
function cp(t){navigator.clipboard.writeText(t).then(function(){
  var b=document.getElementById('tip');b.textContent='已复制：'+t;b.style.opacity=1;
  setTimeout(function(){b.style.opacity=0},1800);
});}
"""


def esc(s):
    return H.escape(str(s or ""))


def main():
    days = load_days()
    done = [d for d in days if d["done"]]
    minutes = sum(d["minutes"] for d in done)
    scores = [d["score"] for d in done if isinstance(d["score"], int)]
    avg = sum(scores) / len(scores) if scores else 0
    today = date.today()
    current = min(max((today - START).days + 1, 1), TOTAL)
    pct = len(done) / TOTAL * 100

    card_total, due, allp = load_cards()
    projects = load_projects()
    notes = load_notes()

    by_n = {d["n"]: d for d in days}
    rows = []
    for w in range(1, 13):
        cells = []
        for i in range(7):
            n = (w - 1) * 7 + i + 1
            if n > TOTAL:
                cells.append('<div class="cell empty"></div>')
                continue
            d = by_n.get(n, {})
            topic = SHORT_LABELS.get(n) or short_label(d.get("topic") or "")
            score = d.get("score") if isinstance(d.get("score"), int) else 0
            cls = f"h{score}" if d.get("done") else ""
            if n == current:
                cls += " today"
            tip = esc(d.get("topic") or "") + ("｜" + esc(d.get("note")) if d.get("note") else "")
            cells.append(f'<div class="cell {cls}" title="{tip}">'
                         f'<b>第{n}天</b><span>{esc(topic)}</span></div>')
        rows.append(f'<div class="wrow"><div class="wlab">W{w}</div>{"".join(cells)}</div>')

    due_rows = "".join(
        f'<div class="row"><span>{esc(n[:-3])}</span><span class="tag '
        f'{("late" if late else "")}">{"逾期" + str(late) + "天" if late else "今天"}</span>'
        f'<button class="btn" onclick="cp(\'review_due.py --done {esc(n[:-3])}\')">完成</button></div>'
        for n, late in due
    ) or '<div class="row note">今天没有到期卡片 🎉</div>'
    all_names = " ".join(n[:-3] for n, _ in due)

    proj_rows = "".join(
        f'<div class="row"><span>{esc(n)}<br><span class="note">{esc(crit)[:46]}</span></span>'
        f'<span class="{"done" if s == "完成" else "todo"}">{esc(s)}</span></div>'
        for n, wk, s, crit in projects
    ) or '<div class="row note">暂无项目</div>'

    note_html = []
    for wk, items in notes.items():
        note_html.append(f'<div class="wk">{esc(wk.upper())} · {len(items)} 篇</div>')
        for path, title in items:
            body = md2html((ROOT / path).read_text(encoding="utf-8"))
            note_html.append(
                f'<details><summary>{esc(title)} <span class="note">{esc(path)}</span></summary>'
                f'<div class="body">{body}</div></details>')

    card_rows = "".join(
        f'<div class="row"><span>{esc(n[:-3])}</span><span class="tag '
        f'{("late" if late and late > 0 else "todo")}">'
        f'{("未登记" if late is None else ("逾期" + str(late) + "天" if late > 0 else "今天到期"))}</span></div>'
        for n, nxt, late in allp
    ) or '<div class="row note">暂无卡片</div>'

    last = done[-1] if done else {}
    html = f"""<!doctype html><html lang="zh"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AI Agent 学习工作台</title><style>{CSS}</style></head><body><div class="wrap">
<h1>AI Agent 学习工作台</h1>
<div class="sub">第 {current} 天 / {TOTAL} · {today:%Y-%m-%d} · 数据源 data/tracker.xlsx</div>

<input class="tab" type="radio" name="t" id="t1" checked>
<input class="tab" type="radio" name="t" id="t2">
<input class="tab" type="radio" name="t" id="t3">
<input class="tab" type="radio" name="t" id="t4">
<input class="tab" type="radio" name="t" id="t5">
<nav>
  <label for="t1">概览</label><label for="t2">每日待办</label>
  <label for="t3">学习内容</label><label for="t4">卡片</label><label for="t5">项目</label>
</nav>

<div class="panels">
<section id="p1">
  <div class="grid">
    <div class="card"><div class="k">总进度</div><div class="v">{pct:.1f}%</div>
      <div class="bar"><i style="width:{pct:.0f}%"></i></div></div>
    <div class="card"><div class="k">打卡</div><div class="v">{len(done)}<span class="note"> / {TOTAL}</span></div>
      <div class="bar"><i style="width:{pct:.0f}%"></i></div></div>
    <div class="card"><div class="k">累计投入</div><div class="v">{minutes / 60:.1f}<span class="note"> 小时</span></div>
      <div class="note">日均 {minutes / max(len(done), 1):.0f} 分钟</div></div>
    <div class="card"><div class="k">复习卡</div><div class="v">{card_total}</div>
      <div class="note">到期 {len(due)} · 平均自评 {avg:.1f}</div></div>
  </div>
  <h2>84 天</h2>
  <div class="weeks">{''.join(rows)}</div>
</section>

<section id="p2">
  <div class="grid">
    <div class="card"><div class="k">今日主题</div>
      <div class="v" style="font-size:16px">{esc(by_n.get(current, {}).get('topic', '—'))}</div>
      <div class="note">第 {current} 天</div></div>
    <div class="card"><div class="k">明日一件事</div>
      <div class="v" style="font-size:15px">{esc(last.get('tomorrow', '—'))}</div></div>
  </div>
  <h2>今天该复习（{len(due)}）</h2>
  <div class="card">{due_rows}
    <div style="margin-top:12px"><button class="btn" onclick="cp('review_due.py --done {all_names}')">复制全部完成命令</button>
    <span id="tip" class="note" style="opacity:0;margin-left:8px"></span></div>
  </div>
  <p class="note">静态页面不能直接改数据。点「完成」会复制命令，粘到终端回车即可。</p>
</section>

<section id="p3">{''.join(note_html)}</section>

<section id="p4"><div class="card">{card_rows}</div></section>

<section id="p5"><div class="card">{proj_rows}</div></section>
</div>

<script>{JS}</script>
</div></body></html>"""

    OUT.write_text(html, encoding="utf-8")
    print(f"ok: {OUT} ({len(html)} 字节)")
    print(f"打卡 {len(done)}/{TOTAL} · {minutes} 分钟 · 卡片 {card_total} · 到期 {len(due)} · 笔记 {sum(len(v) for v in notes.values())} 篇")


if __name__ == "__main__":
    main()
