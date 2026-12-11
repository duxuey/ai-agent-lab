r"""rag_eval.py — RAG 三维评测

运行：.\.venv\Scripts\python.exe rag_eval.py

三个指标（都用 1-5 分，由另一个模型当裁判）：
  faithfulness      答案里的结论，是否被检索到的片段支持（防编造）
  answer_relevance  是否直接回答了问题（防答非所问）
  context_precision 检索到的 3 段里，有几段是真正相关的（防噪声）

另外用代码做一件裁判做不了的事：校验引用编号是否越界。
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

ANSWER_SYS = """你是一个严格依据材料回答的助手。
规则：
1. 只能使用【材料】里的信息
2. 每个结论后面标出依据编号，形如 [1][2]
3. 材料不足以回答时，只输出：资料里没有提到
"""

JUDGE_SYS = """你是严格的 RAG 评审员，只输出 JSON，不要解释文字。

给你【问题】【答案】【检索片段】，请按 1-5 分打分：

- faithfulness：答案里的每个结论，是否都能在检索片段中找到依据？
  5=全部有依据；3=部分结论无依据；1=基本是编的
- answer_relevance：答案是否直接、完整地回答了问题？
  5=直接答到；3=沾边但没答全；1=答非所问
- context_precision：检索到的 3 段里，有几段和问题真正相关？
  严格按相关段数打分，不要凭感觉：
  3 段相关=5 分；2 段相关=3 分；1 段相关=2 分；0 段相关=1 分

输出格式：
{"faithfulness": 1-5, "answer_relevance": 1-5, "context_precision": 1-5,
 "unsupported_claim": "答案里哪一句在片段中找不到依据，没有就写 无"}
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


vecs = embed([c[0] for c in CHUNKS])


def retrieve(q, k=3):
    qv = embed([q])[0]
    return sorted(((cos(qv, v), t) for v, (t, _) in zip(vecs, CHUNKS)), reverse=True)[:k]


def generate(q, hits):
    material = "\n".join(f"[{i}] {t}" for i, (_, t) in enumerate(hits, 1))
    r = llm.chat.completions.create(
        model="deepseek-flash",
        messages=[{"role": "system", "content": ANSWER_SYS},
                  {"role": "user", "content": f"【材料】\n{material}\n\n【问题】\n{q}"}],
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
        temperature=0, max_tokens=300,
        response_format={"type": "json_object"},
        extra_body={"thinking": {"type": "disabled"}},
    )
    try:
        return json.loads(r.choices[0].message.content or "{}")
    except Exception:
        return {}


def cite_ok(ans, n):
    ids = [int(x) for x in re.findall(r"\[(\d+)\]", ans)]
    return (not ids) or all(1 <= i <= n for i in ids), ids


print(f"问题 {len(QUESTIONS)} 个，指标 1-5 分\n")
rows = []
for q in QUESTIONS:
    hits = retrieve(q)
    ans = generate(q, hits)
    s = judge(q, ans, hits)
    ok, ids = cite_ok(ans, len(hits))

    f = s.get("faithfulness", 0)
    a = s.get("answer_relevance", 0)
    p = s.get("context_precision", 0)
    rows.append((q, ans, f, a, p, ok, s.get("unsupported_claim", "")))

    print(f"【问题】{q}")
    print(f"  答案：{ans[:90]}")
    rel = {5: 3, 3: 2, 2: 1, 1: 0}.get(p, "?")
    print(f"  引用：{ids} {'有效' if ok else '越界！'}   "
          f"faithfulness={f}  relevance={a}  precision={p}（相关 {rel}/3 段）")
    if s.get("unsupported_claim") and s["unsupported_claim"] != "无":
        print(f"  ⚠ 无依据的句子：{s['unsupported_claim'][:60]}")
    print()

avg = lambda k: sum(r[k] for r in rows) / len(rows)
print("=" * 64)
print(f"faithfulness      {avg(2):.2f} / 5")
print(f"answer_relevance  {avg(3):.2f} / 5")
print(f"context_precision {avg(4):.2f} / 5")

bad = [r for r in rows if r[5] is False]
print(f"\n引用越界：{len(bad)} 条" + (f"（{bad[0][0]}）" if bad else ""))

weak = [r for r in rows if r[2] <= 3 and r[3] >= 4]
if weak:
    print(f"\n『答案看着对、但依据不足』的案例 {len(weak)} 条：")
    for r in weak:
        print(f"  - {r[0]}：faithfulness={r[2]}，relevance={r[3]}")
        print(f"    {r[6][:70]}")
else:
    print("\n本轮没有出现「答对但依据不足」的案例——说明这批问题太容易了（材料少、问题直白）。")

print("\n提示：三类指标要一起看。faithfulness 低=编造；relevance 低=答偏；precision 低=检索噪声。")
