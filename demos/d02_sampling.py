r"""d02_sampling.py — 温度到底改变什么（需 DEEPSEEK_API_KEY）

运行：.\.venv\Scripts\python.exe demos\d02_sampling.py
看什么：T=0 三次几乎一样；T=0.7/1.5 三次都不一样
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import ds, title

client = ds()
PROMPT = "给「能自动整理会议纪要的工具」起 3 个产品名，每个不超过 6 个字。"

for temp in (0, 0.7, 1.5):
    title(f"temperature = {temp}")
    outs = []
    for i in range(3):
        r = client.chat.completions.create(
            model="deepseek-flash",
            messages=[{"role": "user", "content": PROMPT}],
            temperature=temp,
            max_tokens=200,
            extra_body={"thinking": {"type": "disabled"}},
        )
        text = (r.choices[0].message.content or "").strip().replace("\n", " / ")
        outs.append(text)
        print(f"  第 {i+1} 次：{text}")
    print(f"  → 3 次里有 {len(set(outs))} 种不同结果")

print("\n结论：温度不改变「什么是对的」，只改变「敢不敢押注」。T=0 也不保证跨调用完全一致。")
