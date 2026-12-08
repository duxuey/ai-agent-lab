r"""d05_prompts.py — 同一件事，五种问法（需 DEEPSEEK_API_KEY）

运行：.\.venv\Scripts\python.exe demos\d05_prompts.py
看什么：含糊版会自作主张加结构；加约束后字数骤降但信息不减
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import ds, title

client = ds()

MEETING = """张伟：登录改版灰度 10%，暂无异常。
李娜：退出按钮问题我来跟，11 月 30 日前给结论。
王强：支付回调日志缺失，我去找陈明要权限，本周内搞定。
李娜：帮助中心有批链接失效，需要有人扫一遍。
张伟：这个先记着，下周排期再定。"""

PROMPTS = {
    "V1 含糊": "帮我整理一下这段会议记录。",
    "V2 只给任务": "提取待办事项。",
    "V3 加角色": "你是项目经理助理，提取待办事项。",
    "V4 加约束": "提取待办事项，每条含责任人、截止时间；原文没有的写「未提及」，不要猜测。",
    "V5 加格式": "提取待办事项，每条含责任人、截止时间；没有的写「未提及」。只输出 markdown 表格，"
                 "四列：待办 | 责任人 | 截止时间 | 原文依据。",
}

title("五种问法的输出对比")
for name, p in PROMPTS.items():
    r = client.chat.completions.create(
        model="deepseek-flash",
        messages=[{"role": "user", "content": p + "\n\n会议记录：\n" + MEETING}],
        temperature=0,
        max_tokens=700,
        extra_body={"thinking": {"type": "disabled"}},
    )
    out = (r.choices[0].message.content or "").strip()
    print(f"\n--- {name}（{len(out)} 字）---")
    print(out[:260] + ("…" if len(out) > 260 else ""))

print("\n\n结论：含糊不会让模型少做，只会让它「自己决定怎么做」——形态不可控。")
print("约束的作用是：少废话 + 允许说「不知道」。")
