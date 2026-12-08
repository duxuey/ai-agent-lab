r"""d09_embedding.py — 语义搜索 vs 关键词（需 DASHSCOPE_API_KEY）

运行：.\.venv\Scripts\python.exe demos\d09_embedding.py
看什么：查询里没有「退」字，向量仍能找到退款相关的句子；关键词找不到
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import ali, title

client = ali()
MODEL = "text-embedding-v4"

SENTENCES = [
    "我想把钱退回来，东西不想要了",
    "申请售后退款，多久能到账",
    "这个可以退货吗，包装还没拆",
    "快递什么时候能送到",
    "我的包裹还在路上吗",
    "发票怎么开，需要提供什么",
    "能开增值税专用发票吗",
    "会员卡怎么续费",
    "密码忘记了怎么找回",
]
QUERY = "买错了，想拿回钱"   # 注意：没有「退」字


def embed(texts):
    out = []
    for i in range(0, len(texts), 10):
        r = client.embeddings.create(model=MODEL, input=texts[i:i + 10], dimensions=1024)
        out.extend([d.embedding for d in r.data])
    return out


def cos(a, b):
    return sum(x * y for x, y in zip(a, b)) / (
        (sum(x * x for x in a) ** 0.5) * (sum(y * y for y in b) ** 0.5) + 1e-9)


vecs = embed(SENTENCES)
qv = embed([QUERY])[0]

title(f"查询：{QUERY}")
for i, (score, s) in enumerate(sorted(((cos(qv, v), s) for v, s in zip(vecs, SENTENCES)), reverse=True)[:4], 1):
    print(f"  {i}. {score:.3f}  {s}")

print("\n关键词（按是否含『退』）能命中：")
print("  " + "；".join(s for s in SENTENCES if "退" in s))
print("\n→ 向量能理解「拿回钱 = 退款」，关键词只能一字不差地匹配。")
print("但向量也会泛化过头（比如把「买错了」理解成订单问题），所以后面要混合检索。")
