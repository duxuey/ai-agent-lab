r"""d03_attention.py — 手算注意力，看权重怎么分（不需要联网）

运行：.\.venv\Scripts\python.exe demos\d03_attention.py
看什么：1) 每行权重加和为 1  2) 加权求和的是 V  3) 换词序，输出只是换位
"""


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def softmax(xs):
    m = max(xs)
    es = [2.718281828 ** (x - m) for x in xs]
    s = sum(es)
    return [e / s for e in es]


def attention(words, vecs):
    scores = [[dot(q, k) for k in vecs] for q in vecs]
    weights = [softmax(row) for row in scores]
    out = [
        [sum(weights[i][j] * vecs[j][d] for j in range(len(vecs))) for d in range(len(vecs[0]))]
        for i in range(len(vecs))
    ]
    print("\n句子：" + " / ".join(words))
    print("\n权重矩阵（行=谁在看，列=谁被看）：")
    print("        " + "".join(f"{w:>8}" for w in words))
    for w, row in zip(words, weights):
        print(f"  {w:>4}  " + "".join(f"{v:>8.3f}" for v in row) + f"   和={sum(row):.2f}")
    print("\n每个词的新表示：")
    for w, a, b in zip(words, vecs, out):
        print(f"  {w}: {a} → [{b[0]:.3f}, {b[1]:.3f}]")
    return out


V = [[1.0, 0.0], [0.0, 1.0], [1.0, 1.0]]

attention(["你", "是", "谁"], V)

print("\n" + "-" * 62)
print("把词序换成「谁 是 你」，看看输出有什么变化：")
attention(["谁", "是", "你"], [V[2], V[1], V[0]])

print("\n结论：三行的数值完全相同，只是顺序倒了——attention 只认「配对」，不认「队形」。")
