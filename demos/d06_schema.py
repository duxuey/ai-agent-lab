r"""d06_schema.py — 结构化输出 + 校验 + 错误回灌重试（需 DEEPSEEK_API_KEY）

运行：.\.venv\Scripts\python.exe demos\d06_schema.py
看什么：故意让 schema 比 prompt 更严，观察模型如何靠错误信息自我修正
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import ds, title

from pydantic import BaseModel, Field, ValidationError

client = ds()

TEXT = """张伟：登录改版灰度 10%。
李娜：退出按钮问题我来跟，11 月 30 日前给结论。
王强：支付回调日志缺失，我去找陈明要权限，本周内搞定。"""


class Item(BaseModel):
    todo: str = Field(min_length=2)
    owner: str
    due: str
    priority: str = Field(pattern="^(高|中|低)$")   # prompt 里故意不提这个字段


class Result(BaseModel):
    items: list[Item]


SYSTEM = """你是信息抽取器，只输出 JSON。
结构：{"items":[{"todo":"...","owner":"...","due":"..."}]}
owner 和 due 原文没有就写「未提及」。"""

messages = [
    {"role": "system", "content": SYSTEM},
    {"role": "user", "content": "抽取待办：\n" + TEXT},
]

title("三次尝试（第 1、2 次会失败）")
for attempt in range(1, 4):
    r = client.chat.completions.create(
        model="deepseek-flash", messages=messages, temperature=0, max_tokens=800,
        response_format={"type": "json_object"},
        extra_body={"thinking": {"type": "disabled"}},
    )
    raw = (r.choices[0].message.content or "").strip()
    print(f"\n--- 第 {attempt} 次 ---")
    try:
        data = json.loads(raw)
        res = Result.model_validate(data)
        for it in res.items:
            print(f"  ✓ {it.todo} | {it.owner} | {it.due} | 优先级={it.priority}")
        break
    except (json.JSONDecodeError, ValidationError) as e:
        err = str(e).replace("\n", " ")[:150]
        print(f"  ✗ {err}")
        messages.append({"role": "assistant", "content": raw})
        messages.append({"role": "user", "content": f"输出不合法：{err}\n请修正，只输出合法 JSON。"})

print("\n注意：最后一次虽然通过，但 priority 多半全填「中」——格式对，内容未必对。")
