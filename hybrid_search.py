r"""hybrid_search.py — 混合检索：BM25 + 向量 + RRF

运行：.\.venv\Scripts\python.exe hybrid_search.py

看什么：
1. 向量擅长"意思像"，BM25 擅长"字面精确"（编号、专名）
2. RRF 不比分数量纲，只比排名——两路都认可的优先
"""

import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "demos"))
from _common import ali

emb = ali()

CHUNKS = [
    ("项目代号 RAG-Lite，做知识库问答。", "项目说明"),
    ("嵌入模型 text-embedding-v4，向量维度 1024。", "技术方案"),
    ("分块用父子块：子块 300 字检索，父块 800 字生成。", "技术方案"),
    ("错误码 E1023 表示接口超时，需要重试三次。", "运维手册"),
    ("错误码 E2048 表示权限不足，请联系管理员。", "运维手册"),
    ("上线时间 2026-12-20，负责人张伟。", "排期表"),
    ("回滚窗口 30 分钟，超过就走应急预案。", "运维手册"),
    ("费用预算 42 万元，算力占 60%。", "预算表"),
    ("客户工单 T-2026-0417 已转交李娜处理。", "工单系统"),
    ("日志保留 30 天，到期自动清理。", "运维手册"),
]

QUERIES = [
    ("text-embedding-v4 用多少维度？", "嵌入模型"),
    ("错误码 E1023 是什么问题？", "超时"),
    ("工单 T-2026-0417 谁在处理？", "李娜"),
    ("回滚要多久？", "30 分钟"),
    ("续费怎么操作？", None),          # 资料里没有
]


def tokenize(text):
    """中文按字 + 英文数字按词"""
    en = re.findall(r"[A-Za-z0-9]+", text.lower())
    zh = re.findall(r"[\u4e00-\u9fff]", text)
    return en + zh


# ---------- BM25（纯 Python） ----------

class BM25:
    def __init__(self, docs, k1=1.5, b=0.75):
        self.docs = [tokenize(d) for d in docs]
        self.k1, self.b = k1, b
        self.N = len(self.docs)
        self.avgdl = sum(len(d) for d in self.docs) / self.N
        self.df = {}
        for d in self.docs:
            for t in set(d):
                self.df[t] = self.df.get(t, 0) + 1

    def idf(self, t):
        n = self.df.get(t, 0)
        return math.log((self.N - n + 0.5) / (n + 0.5) + 1)

    def score(self, query, idx):
        d = self.docs[idx]
        s = 0.0
        for t in tokenize(query):
            f = d.count(t)
            if f == 0:
                continue
            s += self.idf(t) * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * len(d) / self.avgdl))
        return s

    def rank(self, query):
        scored = [(self.score(query, i), i) for i in range(self.N)]
        scored.sort(reverse=True)
        return [i for s, i in scored if s > 0]


def embed(texts):
    out = []
    for i in range(0, len(texts), 10):
        r = emb.embeddings.create(model="text-embedding-v4", input=texts[i:i + 10], dimensions=1024)
        out.extend([d.embedding for d in r.data])
    return out


def cos(a, b):
    return sum(x * y for x, y in zip(a, b)) / (
        (sum(x * x for x in a) ** 0.5) * (sum(y * y for y in b) ** 0.5) + 1e-9)


TEXTS = [c[0] for c in CHUNKS]
VECS = embed(TEXTS)
BM = BM25(TEXTS)


def vector_rank(query):
    qv = embed([query])[0]
    scored = sorted(((cos(qv, v), i) for i, v in enumerate(VECS)), reverse=True)
    return [i for _, i in scored]


def vector_scores(query):
    qv = embed([query])[0]
    return sorted(((cos(qv, v), i) for i, v in enumerate(VECS)), reverse=True)


def rrf(rank_lists, k=60):
    score = {}
    for ranks in rank_lists:
        for pos, idx in enumerate(ranks, 1):
            score[idx] = score.get(idx, 0) + 1 / (k + pos)
    return sorted(score, key=lambda i: -score[i])


def show(title, ids):
    print(f"  {title}: " + " | ".join(f"#{i} {TEXTS[i][:22]}" for i in ids[:3]))


print(f"文档 {len(CHUNKS)} 条，查询 {len(QUERIES)} 个\n")
for q, expect in QUERIES:
    print(f"【问题】{q}")
    v = vector_scores(q)
    vr = vector_rank(q)
    br = BM.rank(q)
    fused = rrf([vr, br]) if br else vr
    show("向量", vr)
    show("BM25", br)
    show("融合", fused)
    top = TEXTS[fused[0]]
    if expect:
        ok = expect in top
        print(f"  → Top1 {'命中预期' if ok else '未命中'}（期望含「{expect}」）")
    else:
        print("  → 资料里没有相关内容（注意各方法 top1 得分，可用来设阈值）")
    print()

