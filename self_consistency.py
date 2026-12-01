import os
import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent

for line in (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines():
    if "=" in line and not line.strip().startswith("#"):
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())

from openai import OpenAI

client = OpenAI(api_key=os.environ["DEEPSEEK_API_KEY"], base_url="https://api.deepseek.com")

QUESTIONS = [
    # 1 多位数运算
    ("347 × 28 + 1569 等于多少？", "11285"),
    # 2 日期推算（2026-11-25 是周三，100 天后 = 2027-03-05 周五）
    ("2026-11-25 是周三，100 天后是周几？", "周五"),
    # 3 计数（含数字 7 的数：7,17,...,97 共 10 个；70~79 共 10 个；77 重复一次 → 19）
    ("从 1 到 100 中，含有数字 7 的数有几个？", "19"),
    # 4 年龄关系（小明=小红+3，小刚=小红+2 → 差 1）
    ("小明比小红大 3 岁，小红比小刚小 2 岁，小明比小刚大几岁？", "1"),
    # 5 数列（差值 4,6,8,10 → 下一个 +12）
    ("数列 2, 6, 12, 20, 30 的下一个数是多少？", "42"),
    # 6 日期推算（2027-02-06 是周六，100 天后 = 2027-05-17 周一）
    ("2027-02-06 是周六，100 天后是周几？", "周一"),
    # 7 百分比（1.2 × 0.8 = 0.96）
    ("一件商品先涨价 20%，再打 8 折，最终价格是原价的百分之多少？", "96"),
    # 8 机器与零件（每台每 5 分钟产 1 个 → 仍是 5 分钟）
    ("5 台机器 5 分钟生产 5 个零件，100 台机器生产 100 个零件需要几分钟？", "5"),
    # 9 对折剪绳（对折 n 次从中间剪 → 2^n + 1 段）
    ("一根绳子对折 3 次后，从中间剪一刀，会得到几段？", "9"),
    # 10 立体几何（切掉一个角：去掉 1 个顶点，新增 3 个 → 10）
    ("一个立方体切掉一个角，还剩几个顶点？", "10"),
]

def norm(s: str) -> str:
    """统一格式：去空格、去百分号、去句号，避免 '96%' 和 '96' 匹配不上。"""
    for ch in " %％。.,，":
        s = s.replace(ch, "")
    return s.strip()


def hit(answer: str, gt: str) -> bool:
    return norm(gt) in norm(answer)


def consistent(answers) -> bool:
    """5 次答案是否完全一致：一致说明模型很确定（不一定正确）。"""
    return len(set(answers)) == 1


def main():
    single_hit = 0
    vote_hit = 0
    same_count = 0
    for q, gt in QUESTIONS:
        answers = [ask(q) for _ in range(5)]
        first = answers[0]
        top = majority(answers)
        if consistent(answers):
            same_count += 1
        s_ok = hit(first, gt)
        v_ok = hit(top, gt)
        single_hit += s_ok
        vote_hit += v_ok
        print(f"\n题目: {q}")
        print(f"  5 次答案: {answers}")
        print(f"  单次: {first!r} {'✓' if s_ok else '✗'}   多数票: {top!r} {'✓' if v_ok else '✗'}")

    n = len(QUESTIONS)
    print(f"\n单次 {single_hit}/{n} = {single_hit/n:.0%}")
    print(f"投票 {vote_hit}/{n} = {vote_hit/n:.0%}")
    print(f"5 次完全一致的题: {same_count}/{n}（一致≠正确）")

def ask(question):
    r = client.chat.completions.create(
        model="deepseek-flash",
        messages=[
            {"role": "system", "content": "只输出最终答案。数字题只输出数字，不要单位、不要解释、不要过程。"},
            {"role": "user", "content": question},
        ],
        temperature=0.7,
        max_tokens=100,
        extra_body={"thinking": {"type": "disabled"}},
    )
    return (r.choices[0].message.content or "").strip()

def majority(answers):
    # 提示：Counter(answers).most_common(1) 返回 [(答案, 次数), ...]
    # 返回出现次数最多的那个答案
    return Counter(answers).most_common(1)[0][0]

if __name__ == "__main__":
    main()