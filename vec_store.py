r"""vec_store.py — 30 行手写"向量库"，重点看元数据过滤

运行：.\.venv\Scripts\python.exe vec_store.py

要看的现象：
  不加过滤时，别人的资料会混进 top3（越权/泄露）；
  加了 source 过滤，只在自己的资料里找。
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "demos"))
from _common import ali

client = ali()

# ---- 1. 造数据：两个来源，其中一个你没有权限看 ----
CHUNKS = [
    ("分块太大会导致检索精度下降、上下文成本上升", {"source": "我的笔记", "date": "2026-11"}),
    ("父子块：用子块检索，命中后返回父块", {"source": "我的笔记", "date": "2026-11"}),
    ("按标题切分适合结构清晰的文档", {"source": "我的笔记", "date": "2026-11"}),
    ("分块改造项目预算 42 万，客户是富邦财险", {"source": "部门B-内部", "date": "2026-12"}),
    ("分块方案由张伟评审，联系人 138xxxx8888", {"source": "部门B-内部", "date": "2026-12"}),
    ("分块上线时间 12 月 20 日，涉及客户名单", {"source": "部门B-内部", "date": "2026-12"}),
]

QUERY = "分块方案是谁负责评审的？"
MY_SCOPE = {"我的笔记"}          # 当前用户只能看自己的笔记


# ---- 2. 算向量 ----
def embed(texts):
    out = []
    for i in range(0, len(texts), 10):
        r = client.embeddings.create(
            model="text-embedding-v4", input=texts[i:i + 10], dimensions=1024
        )
        out.extend([d.embedding for d in r.data])
    return out


def cos(a, b):
    return sum(x * y for x, y in zip(a, b)) / (
        (sum(x * x for x in a) ** 0.5) * (sum(y * y for y in b) ** 0.5) + 1e-9)


vecs = embed([c[0] for c in CHUNKS])
qv = embed([QUERY])[0]


# ---- 3. 检索：过滤放在"算相似度之前" ----
def search(query_vec, allow=None, k=3):
    cand = [(v, t, m) for v, (t, m) in zip(vecs, CHUNKS)]
    if allow is not None:
        cand = [(v, t, m) for v, t, m in cand if m["source"] in allow]   # ← 关键这行
    scored = sorted(((cos(query_vec, v), t, m) for v, t, m in cand), reverse=True)
    return scored[:k]


def show(title, results):
    print(f"\n{title}")
    for i, (score, text, meta) in enumerate(results, 1):
        flag = "" if meta["source"] == "我的笔记" else "   ← 越权内容！"
        print(f"  {i}. {score:.3f}  [{meta['source']}] {text}{flag}")


print(f"查询：{QUERY}")
print(f"当前用户可访问：{MY_SCOPE}")

show("不加过滤（直接把全库拿来检索）", search(qv))
show("加了 source 过滤（只在自己的资料里找）", search(qv, allow=MY_SCOPE))

print("\n结论：过滤必须在「算相似度之前」做。")
print("如果先检索再删，越权内容已经进了上下文——模型已经看过了。")
