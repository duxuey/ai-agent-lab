r"""build.py — 读打卡表 / 复习卡 / 笔记，生成静态工作台 dashboard.html

用法：
    .\.venv\Scripts\python.exe workbench\build.py
"""

import json
from datetime import date
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent.parent
TRACKER = ROOT / "data" / "tracker.xlsx"
CARDS = ROOT / "notes" / "cards"
OUT = ROOT / "dashboard.html"
START = date(2026, 11, 23)
TOTAL = 84


def load_days():
    ws = load_workbook(TRACKER, data_only=True)["每日打卡"]
    days = []
    for r in range(2, ws.max_row + 1):
        n = ws.cell(row=r, column=1).value
        if not isinstance(n, int):
            continue
        days.append({
            "n": n,
            "date": ws.cell(row=r, column=2).value,
            "week": ws.cell(row=r, column=4).value,
            "topic": ws.cell(row=r, column=6).value,
            "done": ws.cell(row=r, column=9).value == "✓",
            "cards": ws.cell(row=r, column=10).value or 0,
            "minutes": ws.cell(row=r, column=11).value or 0,
            "score": ws.cell(row=r, column=12).value,
            "note": ws.cell(row=r, column=13).value,
            "tomorrow": ws.cell(row=r, column=14).value,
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
        out.append((name, ws.cell(row=r, column=3).value or "", ws.cell(row=r, column=4).value or "未开始"))
    return out


def load_cards():
    p = CARDS / ".review.json"
    state = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    files = sorted(x.name for x in CARDS.glob("*.md"))
    today = date.today()
    due = []
    for name, it in state.items():
        nxt = it.get("next")
        if nxt and date.fromisoformat(nxt) <= today:
            due.append((name, (today - date.fromisoformat(nxt)).days))
    # 还没登记进 .review.json 的新卡，视为今天到期
    for name in files:
        if name not in state:
            due.append((name, 0))
    return state, sorted(due, key=lambda x: -x[1]), len(files)


def load_notes(limit=8):
    items = sorted(ROOT.glob("notes/w*/*.md"), key=lambda p: p.stat().st_mtime, reverse=True)
    out = []
    for p in items[:limit]:
        title = ""
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.startswith("# "):
                title = line[2:].strip()
                break
        out.append((p.relative_to(ROOT).as_posix(), title or p.stem))
    return out


def esc(s):
    return (s if isinstance(s, str) else "").replace("&", "&amp;").replace("<", "&lt;")


CSS = """
:root{--bg:#0f1115;--panel:#171a21;--line:#262b36;--fg:#e6e8ee;--dim:#9aa3b2;
--accent:#6ea8fe;--ok:#3fb950;--warn:#d29922;--bad:#f85149}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);
font:14px/1.6 "Segoe UI","Microsoft YaHei",system-ui,sans-serif}
.wrap{max-width:1080px;margin:0 auto;padding:28px 20px 60px}
h1{font-size:20px;margin:0 0 4px}
.sub{color:var(--dim);font-size:12px;margin-bottom:22px}
.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:20px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:14px 16px}
.k{color:var(--dim);font-size:12px}
.v{font-size:24px;font-weight:600;margin-top:4px}
.bar{height:6px;background:var(--line);border-radius:99px;overflow:hidden;margin-top:10px}
.bar>i{display:block;height:100%;background:var(--accent)}
section{margin:26px 0}
h2{font-size:13px;color:var(--dim);font-weight:600;letter-spacing:.08em;
text-transform:uppercase;margin:0 0 12px}
.heat{display:grid;grid-template-columns:repeat(14,1fr);gap:5px}
.heat div{aspect-ratio:1;border-radius:4px;background:#1d222b}
.h1{background:#1f3b63}.h2{background:#2a5188}.h3{background:#3a6fb5}
.h4{background:#5b90da}.h5{background:#7fb0f0}
.hdone{outline:1px solid #2f3644}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.row{display:flex;justify-content:space-between;gap:12px;padding:7px 0;
border-bottom:1px dashed var(--line);font-size:13px}
.row:last-child{border:0}
.tag{font-size:11px;padding:1px 7px;border-radius:99px;border:1px solid var(--line);color:var(--dim)}
.done{color:var(--ok)}.todo{color:var(--dim)}
.note{color:var(--dim);font-size:12px}
a{color:var(--accent);text-decoration:none}
"""


def main():
    days = load_days()
    done = [d for d in days if d["done"]]
    minutes = sum(d["minutes"] for d in done)
    scores = [d["score"] for d in done if isinstance(d["score"], int)]
    avg = sum(scores) / len(scores) if scores else 0
    today = date.today()
    current = min(max((today - START).days + 1, 1), TOTAL)
    pct = round(len(done) / TOTAL * 100, 1)

    state, due, card_total = load_cards()
    projects = load_projects()
    notes = load_notes()
    p_done = sum(1 for _, _, s in projects if s == "完成")

    cells = []
    for d in days:
        s = d["score"] if isinstance(d["score"], int) else 0
        cls = f"h{s}" if d["done"] else ""
        tip = f"第{d['n']}天 {d['date']:%m-%d} {d['topic']}"
        if d["done"]:
            tip += f"｜{d['minutes']}分钟 自评{d['score']}｜{d['note'] or ''}"
        cells.append(f'<div class="{cls}" title="{esc(tip)}"></div>')

    due_rows = "".join(
        f'<div class="row"><span>{esc(n[:-3])}</span><span class="tag">'
        f'{"逾期" + str(late) + "天" if late else "今天"}</span></div>'
        for n, late in due[:8]
    ) or '<div class="row note">今天没有到期卡片</div>'

    proj_rows = "".join(
        f'<div class="row"><span>{esc(n)}</span>'
        f'<span class="{"done" if s == "完成" else "todo"}">{esc(s)}</span></div>'
        for n, wk, s in projects
    ) or '<div class="row note">暂无项目</div>'

    note_rows = "".join(
        f'<div class="row"><a href="{p}">{esc(t)}</a>'
        f'<span class="note">{p}</span></div>' for p, t in notes
    )

    last = done[-1] if done else None
    tomorrow = (last or {}).get("tomorrow") or "—"

    html = f"""<!doctype html>
<html lang="zh"><head><meta charset="utf-8">
<title>AI Agent 学习工作台</title><style>{CSS}</style></head>
<body><div class="wrap">
<h1>AI Agent 学习工作台</h1>
<div class="sub">第 {current} 天 / {TOTAL} · 生成于 {today:%Y-%m-%d} · 数据源 data/tracker.xlsx</div>

<div class="grid">
  <div class="card"><div class="k">总进度</div><div class="v">{pct}%</div>
    <div class="bar"><i style="width:{pct}%"></i></div></div>
  <div class="card"><div class="k">打卡</div><div class="v">{len(done)}<span class="note"> / {TOTAL}</span></div>
    <div class="bar"><i style="width:{len(done) / TOTAL * 100:.0f}%"></i></div></div>
  <div class="card"><div class="k">累计投入</div><div class="v">{minutes / 60:.1f}<span class="note"> 小时</span></div>
    <div class="note">日均 {minutes / max(len(done), 1):.0f} 分钟</div></div>
  <div class="card"><div class="k">复习卡</div><div class="v">{card_total}</div>
    <div class="note">今日到期 {len(due)} · 平均自评 {avg:.1f}</div></div>
</div>

<section><h2>84 天</h2><div class="heat">{''.join(cells)}</div></section>

<section><div class="cols">
  <div class="card"><h2>今天该复习</h2>{due_rows}</div>
  <div class="card"><h2>六项目</h2>{proj_rows}</div>
</div></section>

<section><div class="card"><h2>最近笔记</h2>
<p class="note">明日一件事：{esc(tomorrow)}</p>{note_rows}</div></section>

</div></body></html>"""

    OUT.write_text(html, encoding="utf-8")
    print(f"ok: {OUT}  ({len(html)} 字节)")
    print(f"打卡 {len(done)}/{TOTAL} · {minutes} 分钟 · 自评 {avg:.1f} · 卡片 {card_total} · 到期 {len(due)}")


if __name__ == "__main__":
    main()
