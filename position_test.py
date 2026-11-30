"""position_test.py — lost in the middle 实验

同一批事实放在长文的 开头 / 中间 / 结尾，各问 5 个问题，比正确率。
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

client = OpenAI(api_key=os.environ["DEEPSEEK_API_KEY"], base_url="https://api.deepseek.com")

FACT_BLOCK = """【项目档案】
项目代号：蓝鲸
预算：42 万元
负责人：陈默
上线日期：2027-03-15
回滚窗口：30 分钟
"""

# (问题, 答案里必须出现的关键词)
QUESTIONS = [
    ("项目代号是什么？", "蓝鲸"),
    ("预算是多少？", "42"),
    ("负责人是谁？", "陈默"),
    ("上线日期是哪天？", "2027"),
    ("回滚窗口多长时间？", "30"),
]


def build_variants(base: str) -> dict:
    """返回 {"开头":..., "中间":..., "结尾":...} 三个版本的全文"""
    variants = {}
    variants["开头"] = FACT_BLOCK + "\n" + base
    variants["结尾"] = base + "\n" + FACT_BLOCK

    mid = len(base) // 2
    variants["中间"] = base[:mid] + "\n" + FACT_BLOCK + "\n" + base[mid:]
    return variants


def ask(question: str, doc: str) -> str:
    r = client.chat.completions.create(
        model="deepseek-flash",
        messages=[
            {"role": "system", "content": "只根据用户提供的文档回答，答案要简短。"},
            {"role": "user", "content": f"文档：\n{doc}\n\n问题：{question}"},
        ],
        temperature=0,
        max_tokens=200,
        extra_body={"thinking": {"type": "disabled"}},
    )
    return (r.choices[0].message.content or "").strip()


def is_correct(answer: str, keyword: str) -> bool:
    # TODO 2: 判断 answer 里有没有 keyword（大小写/空格不敏感更好）
    a = answer.replace(" ", "").replace(",", "").lower()
    k = keyword.replace(" ", "").replace(",", "").lower()
    return k in a
    return False


def main():
    base = (ROOT / "samples" / "longdoc_base.md").read_text(encoding="utf-8")
    print(f"底稿 {len(base)} 字符\n")

    variants = build_variants(base)

    # TODO 3: 双层循环（三个版本 × 五个问题），收集正确数，最后打印表
    # 表格三列：版本 | 正确数/5 | 正确率
    results = []
    for name, doc in variants.items():
        correct = 0
        for q, kw in QUESTIONS:
            ans = ask(q, doc)
            ok = is_correct(ans, kw)
            correct += ok
            print(f"  [{name}] {q}  ->  {ans[:40]!r}  {'✓' if ok else '✗'}")
        results.append((name, correct))
        print(f"  {name}：{correct}/5\n")

    print("| 版本 | 正确 | 正确率 |")
    print("|---|---|---|")
    for name, correct in results:
        print(f"| {name} | {correct}/5 | {correct / 5:.0%} |")


if __name__ == "__main__":
    main()