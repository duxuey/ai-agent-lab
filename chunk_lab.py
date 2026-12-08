"""chunk_lab.py — 四种分块策略，比较"能否找回含答案的块"

注意：这里的 query 取自答案句的后半段（偏字面），测的是
"答案所在块能不能被召回"，不是"语义理解能力"（那部分昨天验证过）。

用法：
    .\.venv\Scripts\python.exe chunk_lab.py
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

client = OpenAI(
    api_key=os.environ["DASHSCOPE_API_KEY"],
    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
)
MODEL = "text-embedding-v4"


# ---------------- 四种切法 ----------------

def chunk_fixed(doc, size=300):
    return [{"text": doc[i:i + size], "start": i, "end": min(i + size, len(doc))}
            for i in range(0, len(doc), size)]


def chunk_recursive(doc, size=300):
    parts, buf, pos = [], "", 0
    starts = []
    offset = 0
    for para in doc.split("\n\n"):
        if not buf:
            starts.append(offset)
        if len(buf) + len(para) + 2 <= size:
            buf = (buf + "\n\n" + para) if buf else para
        else:
            if buf:
                parts.append({"text": buf, "start": starts[-1], "end": starts[-1] + len(buf)})
            buf = para
            starts.append(offset)
        offset += len(para) + 2
    if buf:
        parts.append({"text": buf, "start": starts[-1], "end": starts[-1] + len(buf)})
    return parts


def chunk_by_heading(doc):
    chunks, cur, cur_start = [], [], 0
    offset = 0
    for line in doc.splitlines(keepends=True):
        if line.startswith("# ") and cur:
            text = "".join(cur)
            chunks.append({"text": text, "start": cur_start, "end": cur_start + len(text)})
            cur, cur_start = [], offset
        cur.append(line)
        offset += len(line)
    if cur:
        text = "".join(cur)
        chunks.append({"text": text, "start": cur_start, "end": cur_start + len(text)})
    return chunks


def chunk_parent_child(doc, parent=800, child=300):
    """返回子块（用于检索），但每个子块记录所属父块的范围（用于判断命中）"""
    out = []
    for p_start in range(0, len(doc), parent):
        p_end = min(p_start + parent, len(doc))
        for c_start in range(p_start, p_end, child):
            c_end = min(c_start + child, p_end)
            out.append({"text": doc[c_start:c_end], "start": p_start, "end": p_end})
    return out


STRATEGIES = {
    "固定 300 字": lambda d: chunk_fixed(d, 300),
    "递归按段落": lambda d: chunk_recursive(d, 300),
    "按 Markdown 标题": chunk_by_heading,
    "父子块 800/300": lambda d: chunk_parent_child(d, 800, 300),
}


# ---------------- 工具 ----------------

def embed(texts):
    vecs = []
    for i in range(0, len(texts), 10):
        r = client.embeddings.create(model=MODEL, input=texts[i:i + 10], dimensions=1024)
        vecs.extend([d.embedding for d in r.data])
    return vecs


def cosine(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    return dot / ((sum(x * x for x in a) ** 0.5) * (sum(y * y for y in b) ** 0.5) + 1e-9)


def make_questions(doc, n=10):
    qs = []
    for i in range(n):
        target = int(len(doc) * (i + 0.5) / n)
        start = doc.rfind("。", 0, target) + 1
        end = doc.find("。", target)
        if end == -1:
            end = len(doc)
        needle = doc[start:end + 1].strip()
        if len(needle) < 20:
            continue
        q = needle[len(needle) // 2:][:30]
        qs.append({"query": q, "offset": start, "needle": needle[:40]})
    return qs


def main():
    doc = (ROOT / "samples" / "longdoc_base.md").read_text(encoding="utf-8")
    print(f"文档 {len(doc)} 字符\n")
    questions = make_questions(doc, 10)
    print(f"问题 {len(questions)} 个（示例：{questions[0]['query']}…）\n")

    rows = []
    for name, fn in STRATEGIES.items():
        chunks = fn(doc)
        vecs = embed([c["text"] for c in chunks])
        qvecs = embed([q["query"] for q in questions])

        hit = 0
        detail = []
        for q, qv in zip(questions, qvecs):
            scored = sorted(
                ((cosine(qv, v), c) for v, c in zip(vecs, chunks)), key=lambda x: -x[0]
            )[:3]
            ok = any(c["start"] <= q["offset"] < c["end"] for _, c in scored)
            hit += ok
            detail.append("✓" if ok else "✗")

        avg_len = sum(len(c["text"]) for c in chunks) / len(chunks)
        rows.append((name, len(chunks), avg_len, hit, len(questions), "".join(detail)))
        print(f"{name:<16} 块 {len(chunks):>3}  平均 {avg_len:>5.0f} 字  命中 {hit}/{len(questions)}  {''.join(detail)}")

    print("\n| 切法 | 块数 | 平均块长 | 命中率 | 明细 |")
    print("|---|---|---|---|---|")
    for name, n, avg, hit, total, detail in rows:
        print(f"| {name} | {n} | {avg:.0f} | {hit}/{total} = {hit / total:.0%} | {detail} |")

    lines = ["# day16 · 分块策略对比", "",
             f"文档 {len(doc)} 字符，{len(questions)} 个问题，top-3 命中", "",
             "| 切法 | 块数 | 平均块长 | 命中率 | 明细 |", "|---|---|---|---|---|"]
    for name, n, avg, hit, total, detail in rows:
        lines.append(f"| {name} | {n} | {avg:.0f} | {hit}/{total} = {hit / total:.0%} | {detail} |")
    out = ROOT / "notes" / "w3" / "day16_runs.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n已写入", out)


if __name__ == "__main__":
    main()
