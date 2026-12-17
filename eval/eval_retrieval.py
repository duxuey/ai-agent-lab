r"""eval_retrieval.py — 检索评测：recall@k + MRR

运行：.\.venv\Scripts\python.exe eval\eval_retrieval.py

语料：10 条原文 + 20 条干扰文档（话题相近但不回答问题）
用例：50 条原文改写题 + 10 条口语化困难题

指标：
  recall@1 / @3 / @5  正确答案进前 k 的比例
  MRR                  正确答案排名倒数的平均值（最高 1.0）
"""

import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "demos"))
from _common import ali

emb = ali()

# 10 条真正有答案的文档
CORPUS = [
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

# 20 条干扰文档：话题相近，但不回答问题
DISTRACTORS = [
    ("接口响应慢时要先看监控大盘。", "干扰"),
    ("上线前需要完成安全评审和回归测试。", "干扰"),
    ("预算外支出需要额外走审批流程。", "干扰"),
    ("日志分级为 INFO、WARN、ERROR 三档。", "干扰"),
    ("工单处理时效为受理后 24 小时内首次响应。", "干扰"),
    ("回滚前要先备份当前版本和数据库快照。", "干扰"),
    ("每日 6 点自动生成监控日报。", "干扰"),
    ("权限申请走 OA，通常一个工作日审批。", "干扰"),
    ("错误码统一以 E 开头，四位数字。", "干扰"),
    ("成本核算按月进行，跨月费用另计。", "干扰"),
    ("知识库问答入口放在门户首页搜索框。", "干扰"),
    ("向量相似度默认用余弦距离。", "干扰"),
    ("分块后的片段保留原文偏移量便于溯源。", "干扰"),
    ("重试策略需要设置最大次数，避免雪崩。", "干扰"),
    ("日志清理任务在每天凌晨 3 点调度。", "干扰"),
    ("客户工单编号规则为 T-年份-序号。", "干扰"),
    ("预算申请需附测算表和依据。", "干扰"),
    ("上线窗口避开业务高峰时段。", "干扰"),
    ("接口超时和网络抖动要区分处理。", "干扰"),
    ("应急演练每季度组织一次。", "干扰"),
]

TEXTS = [c[0] for c in CORPUS] + [d[0] for d in DISTRACTORS]


def tokenize(t):
    return re.findall(r"[A-Za-z0-9]+", t.lower()) + re.findall(r"[\u4e00-\u9fff]", t)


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

    def rank(self, q):
        out = []
        for i, d in enumerate(self.docs):
            s = 0.0
            for t in tokenize(q):
                f = d.count(t)
                if f:
                    n = self.df.get(t, 0)
                    idf = math.log((self.N - n + 0.5) / (n + 0.5) + 1)
                    s += idf * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * len(d) / self.avgdl))
            if s > 0:
                out.append((s, i))
        out.sort(reverse=True)
        return [i for _, i in out]


BM = BM25(TEXTS)


def embed(texts):
    vecs = []
    for i in range(0, len(texts), 10):
        r = emb.embeddings.create(model="text-embedding-v4", input=texts[i:i + 10], dimensions=1024)
        vecs.extend([d.embedding for d in r.data])
    return vecs


def cos(a, b):
    return sum(x * y for x, y in zip(a, b)) / (
        (sum(x * x for x in a) ** 0.5) * (sum(y * y for y in b) ** 0.5) + 1e-9)


VECS = embed(TEXTS)


def vector_rank(q):
    qv = embed([q])[0]
    return [i for _, i in sorted(((cos(qv, v), i) for i, v in enumerate(VECS)), reverse=True)]


def bm25_rank(q):
    return BM.rank(q)


def rrf_rank(q):
    sc = {}
    for ranks in (vector_rank(q), BM.rank(q)):
        for pos, i in enumerate(ranks, 1):
            sc[i] = sc.get(i, 0) + 1 / (60 + pos)
    return sorted(sc, key=lambda i: -sc[i])


def load(name):
    p = ROOT / "eval" / name
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


cases = load("rag_cases.jsonl")
hard = load("hard_cases.jsonl")

print(f"语料 {len(TEXTS)} 条（10 原文 + 20 干扰），用例 {len(cases)}+{len(hard)} 条\n")
for label, subset in (("基础 50 条", cases), ("困难 10 条", hard)):
    print(f"--- {label} ---")
    for name, fn in (("向量", vector_rank), ("BM25", bm25_rank), ("RRF", rrf_rank)):
        r1 = r3 = 0
        mrr = 0.0
        for c in subset:
            ids = fn(c["query"])
            exp = c["expected_doc"]
            r1 += exp in ids[:1]
            r3 += exp in ids[:3]
            mrr += (1.0 / (ids.index(exp) + 1)) if exp in ids else 0
        n = len(subset)
        print(f"  {name:<6} recall@1 {r1/n:.2f}  recall@3 {r3/n:.2f}  MRR {mrr/n:.3f}")
    print()

print("提醒：困难的 10 条是口语化问题（「钱的事谁管」），没有任何关键词重叠，")
print("      这类问题靠的是语义——看向量和 BM25 的差距，以及 RRF 有没有帮上忙。")
