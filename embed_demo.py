"""embed_demo.py — 语义搜索 vs 关键词搜索

用通义 text-embedding-v4 给 20 句话算向量，看它能不能把"同义表达"找出来，
而关键词搜索做不到。

用法：
    .\.venv\Scripts\python.exe embed_demo.py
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
DIMS = 1024

# 三组同义表达 + 干扰句
SENTENCES = [
    # A 组：退款 / 退货
    "我想把钱退回来，东西不想要了",
    "申请售后退款，多久能到账",
    "这个可以退货吗，包装还没拆",
    # B 组：物流 / 配送
    "快递什么时候能送到",
    "我的包裹还在路上吗",
    "配送太慢了，一周了还没到",
    # C 组：发票
    "发票怎么开，需要提供什么",
    "能开增值税专用发票吗",
    "报销需要发票，怎么申请",
    # 干扰句（不同主题）
    "会员卡怎么续费",
    "密码忘记了怎么找回",
    "这个手机支持 5G 吗",
    "有没有优惠券可以领",
    "客服电话是多少",
    "商品什么时候补货",
    "支持花呗分期吗",
    "收货地址填错了能改吗",
    "怎么联系卖家",
    "保修期是多久",
    "可以开发票抬头吗",
]

QUERY = "买错了，想拿回钱"


def embed(texts):
    """分批调用（单次最多 10 条）"""
    vectors = []
    for i in range(0, len(texts), 10):
        batch = texts[i:i + 10]
        r = client.embeddings.create(model=MODEL, input=batch, dimensions=DIMS, encoding_format="float")
        vectors.extend([d.embedding for d in r.data])
    return vectors


def cosine(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    na = sum(x * x for x in a) ** 0.5
    nb = sum(y * y for y in b) ** 0.5
    return dot / (na * nb + 1e-9)


def keyword_hits(query, sentences):
    """最朴素的关键词：查询里的每个字，出现在句子里就算命中"""
    chars = [c for c in query if not c.isspace()]
    return [(s, sum(1 for c in chars if c in s)) for s in sentences]


def main():
    print(f"句子数 {len(SENTENCES)}，查询：{QUERY}\n")

    vecs = embed(SENTENCES)
    qv = embed([QUERY])[0]

    scored = sorted(
        ((cosine(qv, v), s) for v, s in zip(vecs, SENTENCES)), reverse=True
    )

    print("=== 向量搜索 Top 5 ===")
    for i, (score, s) in enumerate(scored[:5], 1):
        print(f"{i}. {score:.3f}  {s}")

    print("\n=== 关键词搜索 Top 5（按命中字数）===")
    kw = sorted(keyword_hits(QUERY, SENTENCES), key=lambda x: -x[1])
    for i, (s, hit) in enumerate(kw[:5], 1):
        mark = "命中" if hit else "0 命中"
        print(f"{i}. {mark}  {s}")

    # 关键对比：向量结果里的同义句，关键词能不能找到
    top3 = [s for _, s in scored[:3]]
    print("\n=== 对比 ===")
    print(f"向量 Top3 是否都属于「退款」语义：", all(("退" in s or "钱" in s or "包" in s) for s in top3))
    zero = [s for s, hit in kw if hit == 0][:3]
    print(f"关键词 0 命中的句子（举例）：{zero}")


if __name__ == "__main__":
    main()
