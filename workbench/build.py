r"""build.py — 生成学习工作台 dashboard.html

v3：笔记正文排版（标题/列表/表格/代码块）+ 卡片页可展开学习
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
    1: "数 token 与分词", 2: "注意力怎么算", 3: "采样参数对比", 4: "流式多轮聊天",
    5: "提示词 5 版对比", 6: "JSON 抽取与重试", 7: "W1 复盘",
    8: "上下文怎么分配", 9: "CoT 与自洽投票", 10: "提示词注入攻防", 11: "建评测集与判据",
    12: "prompt 模板化", 13: "每日一键脚本", 14: "W2 复盘",
    15: "向量与相似度", 16: "分块策略实验", 17: "向量库与过滤", 18: "检索指标评测",
    19: "混合检索 RRF", 20: "最小 RAG 带引用", 21: "W3 复盘",
    22: "重排 rerank", 23: "query 改写", 24: "引用与拒答", 25: "RAG 三维评测",
    26: "消融实验对比", 27: "FastAPI 服务化", 28: "W4 复盘",
    29: "函数调用原理", 30: "工具怎么设计", 31: "多轮工具循环", 32: "MCP 协议与 server",
    33: "工具权限与确认", 34: "文件+数据库助手", 35: "W5 复盘",
    36: "流程 vs 智能体", 37: "手写 ReAct 循环", 38: "计划与执行", 39: "反思与重试",
    40: "记忆怎么设计", 41: "研究 agent 实战", 42: "W6 复盘",
    43: "LangGraph 状态图", 44: "人工中断审批", 45: "Agents SDK 对比", 46: "多智能体分工",
    47: "上下文隔离成本", 48: "深度调研报告", 49: "W7 复盘",
    50: "评测难在哪", 51: "设计评测集", 52: "LLM 当裁判", 53: "tracing 追踪",
    54: "成本与延迟优化", 55: "评测报告", 56: "W8 复盘",
    57: "威胁模型与红队", 58: "三层护栏", 59: "Docker 部署", 60: "PII 与脱敏",
    61: "prompt 版本发布", 62: "上线演示", 63: "W9 复盘",
    64: "训练全景", 65: "LoRA 与显存", 66: "数据构造", 67: "动手微调",
    68: "推理优化", 69: "prompt/RAG/微调", 70: "W10 复盘",
    71: "写 PRD 定范围", 72: "架构与风险", 73: "实现主干", 74: "异常与边界",
    75: "评测迭代", 76: "打磨界面", 77: "W11 复盘",
    78: "部署与文档", 79: "写项目博客", 80: "面试 LLM 题", 81: "面试 RAG 题",
    82: "系统设计演练", 83: "模拟面试", 84: "总复盘",
}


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
        if name:
            out.append((name, ws.cell(row=r, column=3).value or "",
                        ws.cell(row=r, column=4).value or "未开始",
                        ws.cell(row=r, column=5).value or ""))
    return out


def load_cards():
    p = CARDS / ".review.json"
    state = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    files = sorted(CARDS.glob("*.md"))
    today = date.today()
    items = []
    for f in files:
        it = state.get(f.name, {})
        nxt = it.get("next")
        late = (today - date.fromisoformat(nxt)).days if nxt else None
        items.append({"name": f.name, "path": f, "next": nxt, "late": late,
                      "step": it.get("step", 0)})
    due = [c for c in items if c["late"] is not None and c["late"] >= 0]
    other = [c for c in items if c not in due]
    return items, due, other


# ---------------- markdown 渲染 ----------------

def inline(s: str) -> str:
    s = H.escape(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"`(.+?)`", r"<code>\1</code>", s)
    return s


def md2html(text: str) -> str:
    out, i, lines = [], 0, text.splitlines()
    n = len(lines)
    while i < n:
        line = lines[i]
        s = line.strip()

        if s.startswith("```"):
            i += 1
            buf = []
            while i < n and not lines[i].strip().startswith("```"):
                buf.append(lines[i])
                i += 1
            i += 1
            out.append("<pre><code>" + H.escape("\n".join(buf)) + "</code></pre>")
            continue

        if not s:
            i += 1
            continue

        m = re.match(r"^(#{1,4})\s+(.*)$", s)
        if m:
            lvl = min(len(m.group(1)) + 1, 5)
            out.append(f"<h{lvl}>{inline(m.group(2))}</h{lvl}>")
            i += 1
            continue

        if s.startswith(">"):
            buf = []
            while i < n and lines[i].strip().startswith(">"):
                buf.append(lines[i].strip().lstrip(">").strip())
                i += 1
            out.append("<blockquote>" + inline(" ".join(buf)) + "</blockquote>")
            continue

        if s.startswith("|") and i + 1 < n and set(lines[i + 1].strip()) <= set("|-: "):
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            head, body = rows[0], rows[2:]
            t = ["<table><thead><tr>"] + [f"<th>{inline(c)}</th>" for c in head] + ["</tr></thead><tbody>"]
            for r in body:
                t.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>")
            t.append("</tbody></table>")
            out.append("".join(t))
            continue

        if re.match(r"^(\-|\*)\s+", s):
            items = []
            while i < n and re.match(r"^(\-|\*)\s+", lines[i].strip()):
                items.append(lines[i].strip()[2:])
                i += 1
            out.append("<ul>" + "".join(f"<li>{inline(x)}</li>" for x in items) + "</ul>")
            continue

        if re.match(r"^\d+[.、]\s+", s):
            items = []
            while i < n and re.match(r"^\d+[.、]\s+", lines[i].strip()):
                items.append(re.sub(r"^\d+[.、]\s+", "", lines[i].strip()))
                i += 1
            out.append("<ol>" + "".join(f"<li>{inline(x)}</li>" for x in items) + "</ol>")
            continue

        if s in ("---", "***"):
            out.append("<hr>")
            i += 1
            continue

        buf = []
        while i < n and lines[i].strip() and not re.match(r"^(#{1,4}\s|\||>|\- |\* |\d+[.、]\s|```|---)", lines[i].strip()):
            buf.append(lines[i].strip())
            i += 1
        out.append("<p>" + inline(" ".join(buf)) + "</p>")
    return "\n".join(out)


def card_parts(path: Path):
    """拆出标题、问题、正文 html"""
    text = path.read_text(encoding="utf-8")
    title = path.stem
    for line in text.splitlines():
        if line.startswith("# "):
            title = line[2:].strip()
            break
    m = re.search(r"\*\*Q[：:]\*\*\s*(.+?)(?:\n\n|\*\*A)", text, re.S)
    q = m.group(1).strip().replace("\n", " ") if m else ""
    return title, q, md2html(text)


def load_notes():
    groups = {}
    for p in sorted(ROOT.glob("notes/w*/*.md")):
        groups.setdefault(p.parent.name, []).append(p)
    key = lambda kv: int(re.sub(r"\D", "", kv[0]) or 0)
    return dict(sorted(groups.items(), key=key))


CSS = """
:root{
--bg:#f4f5f7;--panel:#ffffff;--line:#e2e5eb;--line2:#edf0f4;
--fg:#111827;--mid:#4b5563;--dim:#6b7280;
--accent:#3b5bdb;--accent-soft:#eef2ff;--accent-line:#c7d2fe;
--ok:#0f7b3f;--ok-soft:#ecfdf3;--bad:#b42318;--bad-soft:#fef3f2;
--shadow:0 1px 2px rgba(16,24,40,.05),0 6px 16px rgba(16,24,40,.05);
}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);
font:14.5px/1.85 "Segoe UI","Microsoft YaHei",system-ui,sans-serif;
-webkit-font-smoothing:antialiased}
a{color:var(--accent);text-decoration:none}
a:hover{text-decoration:underline}
.wrap{max-width:1060px;margin:0 auto;padding:32px 24px 96px}
h1{font-size:21px;font-weight:700;margin:0 0 4px;letter-spacing:-.01em}
.sub{color:var(--dim);font-size:12.5px;margin-bottom:20px}

input.tab{display:none}
nav{display:flex;gap:6px;border-bottom:1px solid var(--line);margin-bottom:26px;
position:sticky;top:0;background:rgba(244,245,247,.92);backdrop-filter:blur(8px);
padding:10px 0;z-index:5}
nav label{padding:8px 16px;cursor:pointer;color:var(--mid);border-radius:9px;
font-size:13.5px;transition:.16s}
nav label:hover{background:#e9ebf0;color:var(--fg)}
#t1:checked~nav label[for=t1],#t2:checked~nav label[for=t2],#t3:checked~nav label[for=t3],
#t4:checked~nav label[for=t4],#t5:checked~nav label[for=t5]{
background:var(--accent);color:#fff;font-weight:600;box-shadow:0 2px 6px rgba(59,91,219,.25)}
.panels>section{display:none}
#t1:checked~.panels>#p1,#t2:checked~.panels>#p2,#t3:checked~.panels>#p3,
#t4:checked~.panels>#p4,#t5:checked~.panels>#p5{display:block}

.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:16px;margin-bottom:30px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;
padding:18px 20px;box-shadow:var(--shadow)}
.k{color:var(--dim);font-size:12.5px;font-weight:500}
.v{font-size:26px;font-weight:700;margin-top:5px;letter-spacing:-.02em}
.note{color:var(--dim);font-size:12px}
.bar{height:6px;background:#eef0f4;border-radius:99px;overflow:hidden;margin-top:12px}
.bar>i{display:block;height:100%;background:linear-gradient(90deg,#5b7cfa,#3b5bdb);border-radius:99px}

h2{font-size:14px;color:var(--fg);font-weight:700;margin:30px 0 14px;
padding-left:11px;border-left:3px solid var(--accent);line-height:1.2}

.weeks{display:flex;flex-direction:column;gap:8px;background:var(--panel);
border:1px solid var(--line);border-radius:14px;padding:16px;box-shadow:var(--shadow)}
.wrow{display:grid;grid-template-columns:40px repeat(7,1fr);gap:8px}
.wlab{color:var(--dim);font-size:11px;font-weight:600;display:flex;align-items:center}
.cell{border-radius:9px;padding:8px 9px;min-height:74px;background:#fafbfc;
border:1px solid var(--line2);overflow:hidden}
.cell b{display:block;font-size:10.5px;color:var(--dim);font-weight:600}
.cell span{display:block;font-size:11px;line-height:1.45;margin-top:3px;color:var(--mid)}
.cell.h1{background:#eef2ff;border-color:#dde4f8}
.cell.h2{background:#dfe6fb;border-color:#ccd7f6}
.cell.h3{background:#c9d6f7;border-color:#b6c7f3}
.cell.h4{background:#a9bcf1;border-color:#94abec}
.cell.h5{background:#7f9ae8;border-color:#6b89e2}
.cell.h4 span,.cell.h5 span,.cell.h4 b,.cell.h5 b{color:#16255c}
.cell.today{outline:2px solid var(--accent);outline-offset:1px}
.cell.empty{background:#f7f8fa;border:1px dashed #e6e9ef}

.row{display:flex;justify-content:space-between;align-items:center;gap:14px;
padding:11px 0;border-bottom:1px solid var(--line2);font-size:13.5px}
.row:last-child{border:0}
.tag{font-size:11px;padding:2px 10px;border-radius:99px;border:1px solid var(--line);
color:var(--dim);background:#f8f9fb;font-weight:500}
.btn{border:1px solid var(--line);background:#fff;color:var(--mid);border-radius:8px;
padding:6px 12px;font-size:12px;font-weight:500;cursor:pointer;transition:.16s}
.btn:hover{border-color:var(--accent);color:var(--accent);background:var(--accent-soft)}
.done{color:var(--ok);font-weight:600}.todo{color:var(--dim)}.late{color:var(--bad);font-weight:600}

/* 笔记区块 */
.wk{color:var(--mid);font-size:12.5px;font-weight:700;margin:30px 0 12px;
display:flex;align-items:center;gap:8px}
.wk::before{content:"";width:7px;height:7px;border-radius:50%;background:var(--accent)}
details.note{background:var(--panel);border:1px solid var(--line);border-radius:14px;
margin-bottom:12px;overflow:hidden;box-shadow:var(--shadow)}
details.note>summary{cursor:pointer;padding:15px 22px;font-size:14.5px;font-weight:650;
list-style:none;color:var(--fg);display:flex;align-items:center;gap:10px}
details.note>summary::-webkit-details-marker{display:none}
details.note>summary::before{content:"";width:4px;height:16px;border-radius:2px;
background:var(--accent-line);flex:none}
details.note[open]>summary::before{background:var(--accent)}
details.note>summary:hover{background:#fafbfd}
details.note .body{padding:4px 28px 24px;border-top:1px solid var(--line2);background:#fff}

.md{font-size:13.5px;line-height:1.9;color:#374151}
.md h2{font-size:15px;color:#111827;margin:26px 0 10px;padding:0 0 8px;border:0;
border-bottom:1px solid var(--line2);letter-spacing:0;font-weight:700}
.md h3{font-size:13.5px;color:#3b5bdb;margin:20px 0 8px;letter-spacing:0;font-weight:650}
.md h4,.md h5{font-size:13px;color:#374151;margin:16px 0 6px;font-weight:650}
.md p{margin:10px 0}
.md ul,.md ol{margin:10px 0;padding-left:24px}
.md li{margin:6px 0}
.md strong{color:#111827;font-weight:650}
.md code{background:#f3f4f6;border:1px solid #e5e7eb;border-radius:5px;
padding:1px 6px;font-size:12px;color:#9333ea}
.md pre{background:#f8fafc;border:1px solid var(--line);border-left:3px solid var(--accent-line);
border-radius:10px;padding:14px 18px;overflow:auto;margin:14px 0}
.md pre code{background:none;border:0;padding:0;color:#334155;font-size:12.5px;line-height:1.7}
.md blockquote{margin:14px 0;padding:12px 16px;border-left:3px solid var(--accent);
background:var(--accent-soft);border-radius:0 8px 8px 0;color:#312e81}
.md table{border-collapse:separate;border-spacing:0;width:100%;margin:16px 0;
font-size:12.5px;border:1px solid var(--line);border-radius:10px;overflow:hidden}
.md th{background:#f8f9fb;color:#111827;text-align:left;padding:10px 12px;
border-bottom:1px solid var(--line);font-weight:650}
.md td{padding:9px 12px;border-bottom:1px solid var(--line2)}
.md tr:last-child td{border-bottom:0}
.md tr:nth-child(even) td{background:#fcfcfd}
.md hr{border:0;border-top:1px solid var(--line);margin:22px 0}

/* 卡片区块 */
.carditem{background:var(--panel);border:1px solid var(--line);border-left:4px solid var(--accent-line);
border-radius:12px;margin-bottom:12px;overflow:hidden;box-shadow:var(--shadow)}
.carditem.due{border-left-color:var(--bad)}
.carditem>summary{cursor:pointer;padding:16px 22px;list-style:none}
.carditem>summary::-webkit-details-marker{display:none}
.carditem>summary:hover{background:#fafbfd}
.cq{font-size:14.5px;font-weight:650;color:#111827;line-height:1.65}
.cmeta{margin-top:8px;font-size:11.5px;color:var(--dim);display:flex;
gap:10px;align-items:center;flex-wrap:wrap}
.badge{font-size:11px;padding:2px 9px;border-radius:99px;font-weight:600}
.badge.hot{background:var(--bad-soft);color:var(--bad);border:1px solid #fecdca}
.badge.ok{background:#f8f9fb;color:var(--dim);border:1px solid var(--line)}
.carditem .body{padding:0 26px 22px;border-top:1px solid var(--line2);background:#fcfcfd}
.ans{display:flex;align-items:center;gap:10px;margin:16px 0 6px;color:var(--dim);
font-size:11.5px;font-weight:700;letter-spacing:.06em}
.ans::after{content:"";flex:1;height:1px;background:var(--line)}
.carditem .body .md{font-size:13px}
"""

JS = """
function cp(t){navigator.clipboard.writeText(t).then(function(){
  var b=document.getElementById('tip');if(b){b.textContent='已复制：'+t;b.style.opacity=1;
  setTimeout(function(){b.style.opacity=0},1800);}});}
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

    cards, due, other = load_cards()
    projects = load_projects()
    notes = load_notes()
    by_n = {d["n"]: d for d in days}

    # 热力图
    rows = []
    for w in range(1, 13):
        cells = []
        for i in range(7):
            n = (w - 1) * 7 + i + 1
            if n > TOTAL:
                cells.append('<div class="cell empty"></div>')
                continue
            d = by_n.get(n, {})
            label = SHORT_LABELS.get(n, "")
            score = d.get("score") if isinstance(d.get("score"), int) else 0
            cls = f"h{score}" if d.get("done") else ""
            if n == current:
                cls += " today"
            tip = esc(d.get("topic")) + ("｜" + esc(d.get("note")) if d.get("note") else "")
            cells.append(f'<div class="cell {cls}" title="{tip}"><b>第{n}天</b><span>{esc(label)}</span></div>')
        rows.append(f'<div class="wrow"><div class="wlab">W{w}</div>{"".join(cells)}</div>')

    # 待办
    due_rows = "".join(
        f'<div class="row"><span>{esc(c["name"][:-3])}</span>'
        f'<span class="tag {("late" if c["late"] else "")}">'
        f'{"逾期" + str(c["late"]) + "天" if c["late"] else "今天"}</span>'
        f'<button class="btn" onclick="cp(\'review_due.py --done {esc(c["name"][:-3])}\')">完成</button></div>'
        for c in due
    ) or '<div class="row note">今天没有到期卡片 🎉</div>'
    due_cmd = " ".join(c["name"][:-3] for c in due)

    # 项目
    proj_rows = "".join(
        f'<div class="row"><span>{esc(n)}<br><span class="note">{esc(crit)[:52]}</span></span>'
        f'<span class="{"done" if s == "完成" else "todo"}">{esc(s)}</span></div>'
        for n, wk, s, crit in projects
    ) or '<div class="row note">暂无项目</div>'

    # 笔记树
    note_html = []
    for wk, files in notes.items():
        note_html.append(f'<div class="wk">{esc(wk.upper())} · {len(files)} 篇</div>')
        for f in files:
            text = f.read_text(encoding="utf-8")
            title = f.stem
            for line in text.splitlines():
                if line.startswith("# "):
                    title = line[2:].strip()
                    break
            note_html.append(
                f'<details class="note" open><summary>{esc(title)}</summary>'
                f'<div class="body md">{md2html(text)}</div></details>'
            )

    # 卡片页
    def card_block(c):
        title, q, body = card_parts(c["path"])
        is_due = c["late"] is not None and c["late"] >= 0
        badge = ("逾期 " + str(c["late"]) + " 天") if c["late"] else "今天"
        cls = "badge hot" if is_due else "badge ok"
        wrap_cls = "carditem due" if is_due else "carditem"
        return (
            f'<details class="{wrap_cls}"><summary>'
            f'<div class="cq">{esc(q or title)}</div>'
            f'<div class="cmeta"><span class="{cls}">{badge}</span>'
            f'<span>第 {c["step"] + 1}/5 次</span><span>{esc(c["name"][:-3])}</span></div>'
            f'</summary><div class="body"><div class="ans">答 案</div>'
            f'<div class="md">{body}</div></div></details>'
        )

    due_cards = "".join(card_block(c) for c in due) or '<div class="row note">今天没有到期卡片</div>'
    other_cards = "".join(card_block(c) for c in sorted(other, key=lambda x: x["name"]))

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
    <div class="card"><div class="k">复习卡</div><div class="v">{len(cards)}</div>
      <div class="note">到期 {len(due)} · 平均自评 {avg:.1f}</div></div>
  </div>
  <h2>84 天</h2>
  <div class="weeks">{"".join(rows)}</div>
</section>

<section id="p2">
  <div class="grid">
    <div class="card"><div class="k">今日主题</div>
      <div class="v" style="font-size:16px">{esc(by_n.get(current, {}).get("topic", "—"))}</div>
      <div class="note">第 {current} 天</div></div>
    <div class="card"><div class="k">明日一件事</div>
      <div class="v" style="font-size:15px">{esc(last.get("tomorrow", "—"))}</div></div>
  </div>
  <h2>今天该复习（{len(due)}）</h2>
  <div class="card">{due_rows}
    <div style="margin-top:12px">
      <button class="btn" onclick="cp('review_due.py --done {due_cmd}')">复制全部完成命令</button>
      <span id="tip" class="note" style="opacity:0;margin-left:8px"></span>
    </div>
  </div>
  <p class="note">静态页面不能改数据：点「完成」会复制命令，粘到终端回车即可。</p>
</section>

<section id="p3">{"".join(note_html)}</section>

<section id="p4">
  <h2>今天该复习（{len(due)}）</h2>
  {due_cards}
  <h2 style="margin-top:24px">全部卡片（{len(other)}）</h2>
  {other_cards}
  <p class="note">点开卡片看答案；先自己回答，再展开核对。</p>
</section>

<section id="p5"><div class="card">{proj_rows}</div></section>
</div>

<script>{JS}</script>
</div></body></html>"""

    OUT.write_text(html, encoding="utf-8")
    print(f"ok: {OUT} ({len(html)} 字节)")
    print(f"打卡 {len(done)}/{TOTAL} · 笔记 {sum(len(v) for v in notes.values())} 篇 · "
          f"卡片 {len(cards)}（到期 {len(due)}）")


if __name__ == "__main__":
    main()
