r"""rerank.py — 重排（rerank）：召回 top-k，再让模型重新打分排序

运行：.\.venv\Scripts\python.exe rerank.py

流程：
  1. 召回：BM25 + 向量 → RRF 融合 → 取 top10
  2. 重排：把问题和候选一起给模型，让它给每个候选打 0-10 分
  3. 对比：RRF 的 top3 和重排后的 top3；看正确答案的排名变了多少

不需要装新包；DeepSeek 当重排器。
"""

import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "demos"))
from _common import ali, ds

emb = ali()
llm = ds()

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
    ("续费怎么操作？", None),
]


def tokenize(text):
    en = re.findall(r"[A-Za-z0-9]+", text.lower())
    zh = re.findall(r"[\u4e00-\u9fff]", text)
    return en + zh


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

    def score(self, q, i):
        d = self.docs[i]
        s = 0.0
        for t in tokenize(q):
            f = d.count(t)
            if f:
                s += self.idf(t) * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * len(d) / self.avgdl))
        return s

    def rank(self, q):
        scored = sorted(((self.score(q, i), i) for i in range(self.N)), reverse=True)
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


def recall(q, k=10):
    qv = embed([q])[0]
    vr = sorted(((cos(qv, v), i) for i, v in enumerate(VECS)), reverse=True)
    vr = [i for _, i in vr]
    br = BM.rank(q)
    score = {}
    for ranks in (vr, br):
        for pos, idx in enumerate(ranks, 1):
            score[idx] = score.get(idx, 0) + 1 / (60 + pos)
    fused = sorted(score, key=lambda i: -score[i])[:k]
    return fused, vr, br


RERANK_SYS = """你是检索结果重排器。按与问题的相关性，把全部候选片段从最相关到最不相关排序。

只输出 JSON：
{"order": [最相关的编号, 次相关的编号, ...]}

要求：order 里必须包含所有候选编号，每个只出现一次，不要漏。不要输出其他文字。"""


def rerank(q, candidate_ids):
    """让模型直接给出候选的完整排序（listwise rerank）"""
    cands = "\n".join(f"[{i}] {TEXTS[idx]}" for i, idx in enumerate(candidate_ids, 1))
    r = llm.chat.completions.create(
        model="deepseek-flash",
        messages=[{"role": "system", "content": RERANK_SYS},
                  {"role": "user", "content": f"【问题】{q}\n\n【候选】\n{cands}"}],
        temperature=0, max_tokens=800,
        response_format={"type": "json_object"},
        extra_body={"thinking": {"type": "disabled"}},
    )
    try:
        data = json.loads(r.choices[0].message.content or "{}")
        order_ids = [int(x) for x in data.get("order", [])]
    except Exception:
        order_ids = []

    # 规范化：去掉非法/重复，补上没出现的（按原顺序）
    out, seen = [], set()
    for oid in order_ids:
        if 1 <= oid <= len(candidate_ids) and oid not in seen:
            seen.add(oid)
            out.append(oid)
    for i in range(1, len(candidate_ids) + 1):
        if i not in seen:
            out.append(i)

    result = [candidate_ids[i - 1] for i in out]
    return result, order_ids


print(f"文档 {len(TEXTS)} 条，查询 {len(QUERIES)} 个\n")
for q, expect in QUERIES:
    fused, vr, br = recall(q, k=10)
    reranked, scores = rerank(q, fused)

    def rank_of(ids, idx):
        return ids.index(idx) + 1 if idx in ids else None

    exp_idx = None
    if expect:
        for i, t in enumerate(TEXTS):
            if expect in t:
                exp_idx = i
                break

    print(f"【问题】{q}")
    print(f"  RRF top3:   " + " | ".join(f"#{i} {TEXTS[i][:18]}" for i in fused[:3]))
    print(f"  重排 top3:  " + " | ".join(f"#{i} {TEXTS[i][:18]}" for i in reranked[:3]))
    if exp_idx is not None:
        print(f"  正确答案 # {exp_idx}：RRF 第 {rank_of(fused, exp_idx)} 位 → "
              f"重排第 {rank_of(reranked, exp_idx)} 位")
    else:
        print("  （资料里没有答案，看 top1 分数是否够低）")
    print()
