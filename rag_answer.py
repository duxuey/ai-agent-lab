r"""rag_answer.py — 最小 RAG：检索 → 带引用生成 → 校验引用 → 敢说不知道

运行：.\.venv\Scripts\python.exe rag_answer.py

两个关键机制：
1. 引用可校验：模型只能输出 [1][2] 这种编号，代码检查编号是否真实存在
2. 敢拒答：top1 相似度低于阈值时，直接回「资料里没有提到」，不调模型
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "demos"))
from _common import ali, ds

emb = ali()
llm = ds()

THRESHOLD = 0.55          # top1 相似度低于此值 → 拒答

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
    ("用的什么嵌入模型？", "text-embedding-v4"),
    ("分块是怎么做的？", "父子块"),
    ("评测集有多少条？", "20"),
    ("什么时候上线、谁负责？", "12 月 20"),
    ("回滚窗口多久？", "30"),
    ("预算多少？", "42"),
    # 下面这些资料里没有（语义上和材料无关，容易拒答）
    ("系统现在有多少日活用户？", None),
    ("用的是哪家云厂商？", None),
    ("支持几种语言？", None),
    ("开发团队有多少人？", None),
    # 硬题：语义上和材料高度相关，但材料里确实没有答案
    ("预算是谁审批的？", None),
    ("为什么选择父子块而不是按标题切？", None),
]

SYSTEM = """你是一个严格依据材料回答的助手。

规则：
1. 只能使用【材料】里的信息，不要补充常识
2. 每个结论后面标出依据编号，形如 [1][2]
3. 材料不足以回答时，只输出这一句：资料里没有提到

不要输出其它任何内容。"""


def embed(texts):
    out = []
    for i in range(0, len(texts), 10):
        r = emb.embeddings.create(model="text-embedding-v4", input=texts[i:i + 10], dimensions=1024)
        out.extend([d.embedding for d in r.data])
    return out


def cos(a, b):
    return sum(x * y for x, y in zip(a, b)) / (
        (sum(x * x for x in a) ** 0.5) * (sum(y * y for y in b) ** 0.5) + 1e-9)


chunk_vecs = embed([c[0] for c in CHUNKS])


def retrieve(query, k=3):
    qv = embed([query])[0]
    return sorted(((cos(qv, v), t, s) for v, (t, s) in zip(chunk_vecs, CHUNKS)), reverse=True)[:k]


def answer(query):
    hits = retrieve(query)
    top = hits[0][0]

    # ---- 机制 2：证据不足就直接拒答，不浪费一次调用 ----
    if top < THRESHOLD:
        return {"refused": True, "text": "资料里没有提到", "hits": hits, "top": top,
                "cited": [], "cite_ok": True}

    material = "\n".join(f"[{i}] {t}" for i, (_, t, s) in enumerate(hits, 1))
    r = llm.chat.completions.create(
        model="deepseek-flash",
        messages=[{"role": "system", "content": SYSTEM},
                  {"role": "user", "content": f"【材料】\n{material}\n\n【问题】{query}"}],
        temperature=0,
        max_tokens=300,
        extra_body={"thinking": {"type": "disabled"}},
    )
    text = (r.choices[0].message.content or "").strip()

    # ---- 机制 1：校验引用编号是否真实存在 ----
    cited = [int(x) for x in re.findall(r"\[(\d+)\]", text)]
    if "资料里没有提到" in text:
        cite_ok = True          # 拒答时本来就不该有引用，不算无效
    else:
        cite_ok = all(1 <= c <= len(hits) for c in cited) and len(cited) > 0

    return {"refused": "资料里没有提到" in text, "text": text, "hits": hits,
            "top": top, "cited": cited, "cite_ok": cite_ok}


def main():
    print(f"材料 {len(CHUNKS)} 条，问题 {len(QUESTIONS)} 个，拒答阈值 {THRESHOLD}\n")

    hit_ok = 0
    refuse_ok = 0
    cite_ok = 0
    answerable = [q for q in QUESTIONS if q[1]]
    unanswerable = [q for q in QUESTIONS if not q[1]]

    for q, expect in QUESTIONS:
        res = answer(q)
        flag = ""
        if expect is None:                        # 资料里没有的题
            good = res["refused"]
            refuse_ok += good
            flag = "拒答✓" if good else "误答✗"
        else:                                     # 有答案的题
            good = (not res["refused"]) and (expect in res["text"])
            hit_ok += good
            flag = "答对✓" if good else "答错✗"
            cite_ok += res["cite_ok"]
        print(f"[top={res['top']:.3f}] {q}")
        print(f"    → {res['text'][:70]}")
        cite_txt = "—（拒答无需引用）" if res["refused"] else (
            f"{res['cited']} " + ("有效" if res["cite_ok"] else "无效（编造了编号）"))
        print(f"    {flag}  引用={cite_txt}")

    print("\n" + "=" * 60)
    print(f"可答题  答对 {hit_ok}/{len(answerable)}")
    print(f"不可答题 拒答 {refuse_ok}/{len(unanswerable)}   （误答 {len(unanswerable)-refuse_ok} 条）")
    print("  注：最后两题是「高相似但无答案」的硬题，最能暴露固定阈值的局限")
    print(f"引用有效率 {cite_ok}/{len(answerable)}")
    print("\n两个指标必须一起看：只报答对率会掩盖乱答，只报拒答率会掩盖什么都答不出。")


if __name__ == "__main__":
    main()
