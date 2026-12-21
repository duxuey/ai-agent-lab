r"""tools_demo.py — 函数调用（tool calling）最小闭环

运行：.\.venv\Scripts\python.exe tools_demo.py

看三件事：
1. 模型只输出「要调哪个函数、传什么参数」的 JSON，不执行
2. 代码执行后把结果作为 role=tool 的消息发回去
3. 模型拿到结果再回答用户
"""

import ast
import json
import operator
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "demos"))
from _common import ds

client = ds()

# ---------- 真实函数（模型永远不会直接调用它们）----------

def get_weather(city: str) -> str:
    data = {"北京": "晴，18°C", "上海": "多云，22°C", "沈阳": "小雨，12°C"}
    return data.get(city, f"查不到 {city} 的天气")


_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.Pow: operator.pow, ast.USub: operator.neg}

def calc(expr: str) -> str:
    """只允许数字和 + - * / ** ()，防止 -- 注入到 eval"""
    def ev(node):
        if isinstance(node, ast.Constant):
            return node.value
        if isinstance(node, ast.BinOp):
            return _OPS[type(node.op)](ev(node.left), ev(node.right))
        if isinstance(node, ast.UnaryOp):
            return _OPS[type(node.op)](ev(node.operand))
        raise ValueError("不支持的表达式")
    try:
        return str(ev(ast.parse(expr, mode="eval").body))
    except Exception as e:
        return f"计算失败：{e}"


# ---------- 给模型看的工具说明（JSON Schema）----------

TOOLS = [
    {"type": "function", "function": {
        "name": "get_weather",
        "description": "查询某个城市的天气",
        "parameters": {"type": "object", "properties": {
            "city": {"type": "string", "description": "城市名，如 北京"}},
            "required": ["city"]}}},
    {"type": "function", "function": {
        "name": "calc",
        "description": "计算数学表达式，支持 + - * / ** 和括号",
        "parameters": {"type": "object", "properties": {
            "expr": {"type": "string", "description": "数学表达式，如 23*17"}},
            "required": ["expr"]}}},
]

IMPL = {"get_weather": get_weather, "calc": calc}


def ask(question: str):
    print("=" * 64)
    print(f"用户：{question}")
    messages = [{"role": "user", "content": question}]

    # 第 1 轮：模型决定调不调工具
    r = client.chat.completions.create(
        model="deepseek-flash", messages=messages, tools=TOOLS,
        temperature=0, max_tokens=500,
        extra_body={"thinking": {"type": "disabled"}},
    )
    msg = r.choices[0].message
    calls = msg.tool_calls or []
    print(f"模型：finish_reason={r.choices[0].finish_reason}，tool_calls={len(calls)} 个")

    if not calls:
        print(f"（没有调用工具，直接回答）{msg.content}")
        return

    for tc in calls:
        fn = tc.function.name
        args = json.loads(tc.function.arguments)
        print(f"  → 模型要调 {fn}({args})")
        print("     注意：模型只是『说』要调，真正执行的是下面这行代码")
        result = IMPL[fn](**args)
        print(f"     代码执行结果：{result}")
        messages.append({
            "role": "assistant", "content": None,
            "tool_calls": [{"id": tc.id, "type": "function",
                            "function": {"name": fn, "arguments": tc.function.arguments}}]})
        messages.append({"role": "tool", "tool_call_id": tc.id, "content": result})

    # 第 2 轮：把工具结果交给模型，让它组织回答
    r2 = client.chat.completions.create(
        model="deepseek-flash", messages=messages, tools=TOOLS,
        temperature=0, max_tokens=500,
        extra_body={"thinking": {"type": "disabled"}},
    )
    print(f"模型最终回答：{r2.choices[0].message.content}")
    print()


ask("北京明天天气怎么样？顺便帮我算一下 23*17")
ask("我这边算一下（123+456）*2，另外上海天气呢")

# 参数错误演示：看模型会不会传错参数
print("=" * 64)
print("参数错误演示：直接给它一个非法表达式")
r = client.chat.completions.create(
    model="deepseek-flash",
    messages=[{"role": "user", "content": "用 calc 工具帮我算 一百乘以二"}],
    tools=TOOLS, temperature=0, max_tokens=300,
    extra_body={"thinking": {"type": "disabled"}},
)
for tc in r.choices[0].message.tool_calls or []:
    print(f"  模型传参：{tc.function.name}({tc.function.arguments})")
    print(f"  代码执行：{IMPL[tc.function.name](**json.loads(tc.function.arguments))}")
