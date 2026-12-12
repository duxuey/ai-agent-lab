r"""ablation.py — 消融实验：改一处，看三维指标掉多少

运行：.\.venv\Scripts\python.exe ablation.py

四组配置（每次只改一个变量）：
  A 基线     k=3，严格 prompt（必须引用）
  B 小 k     k=1，严格 prompt
  C 大 k     k=5，严格 prompt
  D 松 prompt k=3，但不再要求引用、允许用自己的知识

看的是：同一个问题集，哪个改动对三个指标影响最大。
"""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "demos"))
from _common import ali, ds

emb = ali()
llm = ds()

CHUNKS = [
    ("本项目做知识库问答，方案是向量检索加生成，代号 RAG-Lite。", "项目说明"),
    ("分块策略用父子块：子块 300 字用于检索，父块 800 字用于生成。", "技术方案"),
    ("嵌入模型使用 text-embedding-v4，向量维度 1024。", "技术方案"),
    ("生成模型使用 deepseek-flash，temperature 固定为 0。", "技术方案"),
    ("评测集共 20 条用例，分主集 16 条、hold-out 4 条。", "评测记录"),
    ("上线时间 2026 年 12 月 20 日，负责人张伟。", "排期表"),
    ("回滚窗口 30 分钟，超过就走应急预案。", "运维手册"),
    ("费用预算 42 万元，其中算力占 60%。", "预算表"),
]

QUESTIONS = [
    "用的什么嵌入模型？",
    "分块是怎么做的？",
    "评测集有多少条？",
    "什么时候上线、谁负责？",
    "回滚窗口多久？",
    "预算多少？",
]

PROMPT_STRICT = """你是一个严格依据材料回答的助手。
规则：
1. 只能使用【材料】里的信息
2. 每个结论后面标出依据编号，形如 [1][2]
3. 材料不足以回答时，只输出：资料里没有提到
"""

PROMPT_LOOSE = "你是一个乐于助人的助手，请回答问题。"

JUDGE_SYS = """你是严格的 RAG 评审员，只输出 JSON。

按 1-5 分打分：
- faithfulness：答案中的结论是否都能在检索片段中找到依据（5=全部有据，1=基本编造）
- answer_relevance：是否直接、完整回答问题（5=直接答到，1=答非所问）
- relevant_count：给出的片段里有几段和问题真正相关（整数，0 到片段总数）

输出：{"faithfulness":n,"answer_relevance":n,"relevant_count":n}
"""


def embed(texts):
    out = []
    for i in range(0, len(texts), 10):
        r = emb.embeddings.create(model="text-embedding-v4", input=texts[i:i + 10], dimensions=1024)
        out.extend([d.embedding for d in r.data])
    return out


def cos(a, b):
    return sum(x * y for x, y in zip(a, b)) / (
        (sum(x * x for x in a) ** 0.5) * (sum(y * y for y in b) ** 0.5) + 1e-9)


VECS = embed([c[0] for c in CHUNKS])


def retrieve(q, k):
    qv = embed([q])[0]
    return sorted(((cos(qv, v), t) for v, (t, _) in zip(VECS, CHUNKS)), reverse=True)[:k]


def generate(q, hits, system):
    if hits:
        material = "\n".join(f"[{i}] {t}" for i, (_, t) in enumerate(hits, 1))
        user = f"【材料】\n{material}\n\n【问题】\n{q}"
    else:
        user = f"【问题】\n{q}"
    r = llm.chat.completions.create(
        model="deepseek-flash",
        messages=[{"role": "system", "content": system},
                  {"role": "user", "content": user}],
        temperature=0, max_tokens=300,
        extra_body={"thinking": {"type": "disabled"}},
    )
    return (r.choices[0].message.content or "").strip()


def judge(q, ans, hits):
    material = "\n".join(f"[{i}] {t}" for i, (_, t) in enumerate(hits, 1))
    r = llm.chat.completions.create(
        model="deepseek-flash",
        messages=[{"role": "system", "content": JUDGE_SYS},
                  {"role": "user", "content": f"【问题】{q}\n\n【答案】{ans}\n\n【检索片段】\n{material}"}],
        temperature=0, max_tokens=200, response_format={"type": "json_object"},
        extra_body={"thinking": {"type": "disabled"}},
    )
    try:
        return json.loads(r.choices[0].message.content or "{}")
    except Exception:
        return {}


def cite_rate(ans, n):
    ids = [int(x) for x in re.findall(r"\[(\d+)\]", ans)]
    return bool(ids) and all(1 <= i <= n for i in ids)


CONFIGS = [
    ("A 基线 k=3", 3, PROMPT_STRICT, True),
    ("B 小 k=1", 1, PROMPT_STRICT, True),
    ("C 大 k=5", 5, PROMPT_STRICT, True),
    ("D 不用检索", 0, PROMPT_LOOSE, False),
]

print(f"{len(CONFIGS)} 组配置 × {len(QUESTIONS)} 题\n")
rows = []
for name, k, system, use_material in CONFIGS:
    f_sum = a_sum = p_sum = 0
    cite = 0
    for q in QUESTIONS:
        hits = retrieve(q, k) if use_material else []
        ans = generate(q, hits, system)
        s = judge(q, ans, hits)
        f_sum += s.get("faithfulness", 0)
        a_sum += s.get("answer_relevance", 0)
        # precision = 1 + 4 × (相关段数 / 总段数)，与 k 无关
        rel = max(0, min(int(s.get("relevant_count", 0)), len(hits))) if hits else 0
        p_sum += 1 + 4 * (rel / len(hits) if hits else 0)
        cite += cite_rate(ans, k)
    n = len(QUESTIONS)
    rows.append((name, f_sum / n, a_sum / n, p_sum / n, cite / n))
    print(f"{name:<16} faithfulness {f_sum/n:.2f}  relevance {a_sum/n:.2f}  "
          f"precision {p_sum/n:.2f}  引用率 {cite/n:.0%}")

print("\n| 配置 | faithfulness | relevance | precision | 引用率 |")
print("|---|---|---|---|---|")
for name, f, a, p, c in rows:
    print(f"| {name} | {f:.2f} | {a:.2f} | {p:.2f} | {c:.0%} |")

best = max(rows, key=lambda r: (r[1] + r[2] + r[3]) / 3)
print(f"\n综合最优：{best[0]}（三项均值 {(best[1]+best[2]+best[3])/3:.2f}）")

print("\n怎么读这张表：")
print("- k 越小 → precision 越高，但 relevance 可能掉（材料不够答不全）")
print("- 松 prompt → 引用率崩，faithfulness 掉（模型开始用自己的知识）")
print("- 一次只改一个变量，才能说『是它造成的』")
