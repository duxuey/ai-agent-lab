r"""d04_cost.py — 多轮对话为什么越聊越贵（需 DEEPSEEK_API_KEY）

运行：.\.venv\Scripts\python.exe demos\d04_cost.py
看什么：第 n 轮的 prompt_tokens 一直在涨，因为每轮都重发全部历史
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import ds, title

client = ds()
history = [{"role": "system", "content": "你是一个简洁的助手，每次回答不超过 20 字。"}]
total = 0

title("连续聊 6 轮，观察 prompt_tokens")
for turn in range(1, 7):
    history.append({"role": "user", "content": f"第 {turn} 句：随便说一句关于数字 {turn} 的话。"})
    r = client.chat.completions.create(
        model="deepseek-flash",
        messages=history,
        temperature=0,
        max_tokens=100,
        extra_body={"thinking": {"type": "disabled"}},
    )
    reply = (r.choices[0].message.content or "").strip()
    history.append({"role": "assistant", "content": reply})
    u = r.usage
    total += u.prompt_tokens + u.completion_tokens
    print(f"第 {turn} 轮  prompt={u.prompt_tokens:>4}  completion={u.completion_tokens:>3}  累计={total:>5}")

print("\n结论：历史越长，单轮 prompt 越大；累计成本接近平方增长。")
print("所以长对话要做截断 / 摘要 / 检索式记忆。")
