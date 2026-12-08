r"""d07_eval.py — 最小评测：用例 + 判据 + 通过率（需 DEEPSEEK_API_KEY）

运行：.\.venv\Scripts\python.exe demos\d07_eval.py
看什么：三条判据各自抓什么问题；一个数字（通过率）怎么来
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import ds, title

client = ds()

SYSTEM = """你是信息抽取器，只输出 JSON：{"items":[{"todo":"...","owner":"...","due":"..."}]}
owner 和 due 原文没有就写「未提及」。进展汇报不是待办。"""

CASES = [
    {"text": "李娜：退出按钮问题我来跟，11/30 前给结论。王强：支付日志缺失，我本周内找陈明开权限。",
     "n": 2, "owners": ["李娜", "王强"], "keys": ["退出", "日志"]},
    {"text": "今天天气不错，中午吃了拉面。", "n": 0, "owners": [], "keys": []},
    {"text": "张伟：登录改版灰度 10%，暂无异常。", "n": 0, "owners": [], "keys": []},
    {"text": "陈静：这周五前把预算表交上来。李娜：收到，我周四给你。",
     "n": 1, "owners": ["李娜"], "keys": ["预算"]},
]


def extract(text):
    r = client.chat.completions.create(
        model="deepseek-flash",
        messages=[{"role": "system", "content": SYSTEM},
                  {"role": "user", "content": text}],
        temperature=0, max_tokens=600,
        response_format={"type": "json_object"},
        extra_body={"thinking": {"type": "disabled"}},
    )
    raw = (r.choices[0].message.content or "").strip()
    try:
        import json
        return json.loads(raw).get("items", []), raw
    except Exception:
        return None, raw


def judge(items, case):
    if items is None:
        return False, "JSON 不合法"
    if len(items) != case["n"]:
        return False, f"数量 {len(items)}≠{case['n']}"
    owners = [str(i.get("owner", "")) for i in items]
    for w in case["owners"]:
        if not any(w in o or o in w for o in owners):
            return False, f"缺责任人 {w}"
    for k in case["keys"]:
        if not any(k in str(i.get("todo", "")) for i in items):
            return False, f"缺关键词 {k}"
    return True, "ok"


title("逐条判定")
ok = 0
for i, c in enumerate(CASES, 1):
    items, raw = extract(c["text"])
    good, why = judge(items, c)
    ok += good
    print(f"[{'通过' if good else '失败'}] 用例{i}  {why}")
    if items is not None:
        for it in items:
            print(f"      - {it.get('todo')} | {it.get('owner')}")

print(f"\n通过率 {ok}/{len(CASES)} = {ok/len(CASES):.0%}")
print("提示：用例 4 是「谁提出 ≠ 谁执行」的经典陷阱，看模型有没有归错人。")
