"""position_test_v2.py — lost in the middle：加干扰项 + 埋进散文

改动：
1. 五份格式完全相同的项目档案散在全文里，只有"蓝鲸"那份是真的
2. 没有标题、没有换行排版，混在段落之间
3. 问题带前缀"蓝鲸项目的…"，逼模型先定位再取值
4. 只移动蓝鲸那份的位置（5 个槽位）
"""

import os
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent

for line in (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines():
    if "=" in line and not line.strip().startswith("#"):
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())

from openai import OpenAI

client = OpenAI(api_key=os.environ["DEEPSEEK_API_KEY"], base_url="https://api.deepseek.com")

TRUE_NAME = "蓝鲸"

ARCHIVES = {
    "蓝鲸": ("42 万元", "陈默", "2027-03-15", "30 分钟"),
    "海豚": ("68 万元", "林岚", "2027-05-20", "15 分钟"),
    "信天翁": ("24 万元", "周野", "2027-01-08", "60 分钟"),
    "鲸鲨": ("90 万元", "苏芮", "2027-08-30", "45 分钟"),
    "白鲸": ("51 万元", "何川", "2027-02-11", "20 分钟"),
}

SLOTS = [0.05, 0.25, 0.50, 0.75, 0.95]

QUESTIONS = [
    ("负责人是谁", "陈默"),
    ("预算是多少", "42"),
    ("上线日期是哪天", "2027"),
    ("回滚窗口多长时间", "30"),
]


def make_sentence(name):
    budget, owner, date, window = ARCHIVES[name]
    return (
        f"补充一条背景：项目代号：{name}；预算：{budget}；负责人：{owner}；"
        f"上线：{date}；回滚窗口：{window}。"
    )


def build_doc(base, slot_index):
    """把真档案放在 SLOTS[slot_index]，其余干扰档案填满其余槽位。"""
    names = [n for n in ARCHIVES if n != TRUE_NAME]
    assignment = {slot_index: TRUE_NAME}
    for i, n in enumerate(names):
        assignment[(slot_index + i + 1) % len(SLOTS)] = n

    out = base
    for slot in sorted(assignment, key=lambda s: SLOTS[s], reverse=True):
        off = int(len(base) * SLOTS[slot])
        out = out[:off] + "\n" + make_sentence(assignment[slot]) + "\n" + out[off:]
    return out


def ask(question, doc):
    r = client.chat.completions.create(
        model="deepseek-flash",
        messages=[
            {"role": "system", "content": "只根据文档回答，答案尽量短。"},
            {"role": "user", "content": f"文档：\n{doc}\n\n问题：{question}"},
        ],
        temperature=0,
        max_tokens=150,
        extra_body={"thinking": {"type": "disabled"}},
    )
    return (r.choices[0].message.content or "").strip()


def hit(answer, keyword):
    a = answer.replace(" ", "").replace(",", "").lower()
    return keyword.replace(" ", "").lower() in a


def main():
    base = (ROOT / "samples" / "longdoc_base.md").read_text(encoding="utf-8")
    scale = int(os.environ.get("DOC_SCALE", "1"))
    base = base * scale
    qn = int(os.environ.get("QN", str(len(QUESTIONS))))
    questions = QUESTIONS[:qn]
    print(f"底稿 {len(base)} 字符（×{scale}），问题 {qn} 个\n")

    rows = []
    for idx in range(len(SLOTS)):
        doc = build_doc(base, idx)
        correct = 0
        detail = []
        for q, kw in questions:
            ans = ask(f"{TRUE_NAME}项目的{q}？", doc)
            ok = hit(ans, kw)
            correct += ok
            detail.append("✓" if ok else "✗")
        pct = SLOTS[idx]
        rows.append((pct, correct, "".join(detail)))
        print(f"位置 {pct:>4.0%}  正确 {correct}/{len(questions)}  {''.join(detail)}")

    print("\n| 真档案位置 | 正确 | 正确率 | 明细 |")
    print("|---|---|---|---|")
    for pct, correct, detail in rows:
        print(f"| {pct:.0%} | {correct}/{len(questions)} | {correct / len(questions):.0%} | {detail} |")

    lines = [
        "# day08 · lost in the middle（干扰项版）",
        "",
        f"底稿 {len(base)} 字符；5 份档案，只有「蓝鲸」为真；位置按字符百分比。",
        "",
        "| 真档案位置 | 正确 | 正确率 | 明细 |",
        "|---|---|---|---|",
    ]
    for pct, correct, detail in rows:
        lines.append(f"| {pct:.0%} | {correct}/{len(questions)} | {correct / len(questions):.0%} | {detail} |")
    out = ROOT / "notes" / "w2" / "day08_runs.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n已写入", out)


if __name__ == "__main__":
    main()
