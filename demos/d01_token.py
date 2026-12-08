r"""d01_token.py — 同一段话，中文/英文/代码各要多少 token（不需要联网）

运行：.\.venv\Scripts\python.exe demos\d01_token.py
看什么：为什么中文"字少"却不一定"token 少"
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import title

import tiktoken

enc = tiktoken.get_encoding("cl100k_base")

SAMPLES = {
    "中文": "我想把这件衣服退掉，钱能退回来吗",
    "英文": "I want to return this jacket, can I get my money back",
    "代码": "def refund(order_id):\n    return refund_api(order_id)",
    "JSON": '{"action":"refund","order_id":"A1001"}',
}

title("每种文本要多少 token")
for name, text in SAMPLES.items():
    n_char, n_tok = len(text), len(enc.encode(text))
    print(f"{name:<4} {n_char:>3} 字符 → {n_tok:>3} token   （1 token 约 {n_char/n_tok:.1f} 个字符）")

title("把「我想退款」切开看看")
for ch in ["我想退款", "我想把这件衣服退掉"]:
    toks = [enc.decode([t]) for t in enc.encode(ch)]
    print(f"{ch}  →  {toks}")

print("\n结论：中文常见 1 字 ≈ 1~2 token；英文约 4 字符 ≈ 1 token；代码和 JSON 的符号各自成 token。")
