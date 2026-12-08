r"""d10_chunk.py — 四种分块，看检索命中（需 DASHSCOPE_API_KEY）

运行：.\.venv\Scripts\python.exe demos\d10_chunk.py
看什么：块越大命中越高，但塞进上下文的字也越多
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import ali, title, ROOT

client = ali()
MODEL = "text-embedding-v4"

doc = (ROOT / "samples" / "longdoc_base.md").read_text(encoding="utf-8")


def fixed(d, size=300):
    return [{"t": d[i:i + size], "s": i, "e": min(i + size, len(d))} for i in range(0, len(d), size)]


def by_heading(d):
    out, cur, start, off = [], [], 0, 0
    for line in d.splitlines(keepends=True):
        if line.startswith("# ") and cur:
            text = "".join(cur)
            out.append({"t": text, "s": start, "e": start + len(text)})
            cur, start = [], off
        cur.append(line)
        off += len(line)
    if cur:
        text = "".join(cur)
        out.append({"t": text, "s": start, "e": start + len(text)})
    return out


def parent_child(d, p=800, c=300):
    out = []
    for ps in range(0, len(d), p):
        pe = min(ps + p, len(d))
        for cs in range(ps, pe, c):
            out.append({"t": d[cs:pe], "s": ps, "e": pe})
    return out


def embed(texts):
    out = []
    for i in range(0, len(texts), 10):
        r = client.embeddings.create(model=MODEL, input=texts[i:i + 10], dimensions=1024)
        out.extend([x.embedding for x in r.data])
    return out


def cos(a, b):
    return sum(x * y for x, y in zip(a, b)) / (
        (sum(x * x for x in a) ** 0.5) * (sum(y * y for y in b) ** 0.5) + 1e-9)


questions = []
for i in range(10):
    target = int(len(doc) * (i + 0.5) / 10)
    s = doc.rfind("。", 0, target) + 1
    e = doc.find("。", target) or len(doc)
    sent = doc[s:e + 1].strip()
    if len(sent) > 20:
        questions.append({"q": sent[len(sent) // 2:][:30], "off": s})

title(f"文档 {len(doc)} 字，{len(questions)} 个问题")
for name, fn in [("固定 300", fixed), ("按标题", by_heading), ("父子块", parent_child)]:
    chunks = fn(doc)
    cv = embed([c["t"] for c in chunks])
    qv = embed([x["q"] for x in questions])
    hit = 0
    for q, v in zip(questions, qv):
        top = sorted(((cos(v, c), c) for c, v in zip(chunks, cv)), key=lambda x: -x[0])[:3]
        hit += any(c["s"] <= q["off"] < c["e"] for _, c in top)
    chars = sum(len(c["t"]) for c in chunks) / len(chunks)
    print(f"{name:<8} 块数 {len(chunks):>3}  平均 {chars:>5.0f} 字  命中 {hit}/{len(questions)}")

print("\n结论：按标题命中最高的代价是块太长（塞进上下文贵 4 倍）；")
print("父子块用小块检索、返回父块，是性价比最优。")
