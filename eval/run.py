"""run.py — 评测 extractor

用法：
    python eval\run.py              跑主用例集
    python eval\run.py --verbose    逐条打印判定过程（排查用）
    python eval\run.py --holdout    跑 hold-out（调优期间不要跑）
"""

import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from extractor.extract import extract_once

HERE = Path(__file__).parent
VERBOSE = "--verbose" in sys.argv


def check(result, case):
    """返回 (是否通过, 原因, 失败类型, 明细列表)"""
    detail = []
    if result is None:
        return False, "抽取失败", "schema", ["抽取返回 None（JSON 不合法或重试耗尽）"]

    items = result.items
    detail.append(f"模型输出 {len(items)} 条：")
    for i, it in enumerate(items, 1):
        detail.append(f"    {i}. {it.todo} | {it.owner} | {it.due}")

    if len(items) != case["n_items"]:
        detail.append(f"判据1 数量：{len(items)} != {case['n_items']}  ✗")
        return False, f"条目数 {len(items)} != {case['n_items']}", "数量", detail
    detail.append(f"判据1 数量：{len(items)} == {case['n_items']}  ✓")

    owners = [i.owner.strip() for i in items]
    for want in case["owners"]:
        if not any(want in o or o in want for o in owners):
            detail.append(f"判据2 责任人：缺「{want}」，实际 {owners}  ✗")
            return False, f"缺责任人 {want}", "责任人", detail
    detail.append(f"判据2 责任人：{case['owners'] or '（无需）'}  ✓")

    for kw in case["todo_keywords"]:
        if not any(kw.lower() in i.todo.lower() for i in items):
            detail.append(f"判据3 关键词：缺「{kw}」  ✗")
            return False, f"缺关键词 {kw}", "关键词", detail
    detail.append(f"判据3 关键词：{case['todo_keywords'] or '（无需）'}  ✓")

    return True, "ok", "", detail


def main():
    holdout = "--holdout" in sys.argv
    path = HERE / ("cases_holdout.jsonl" if holdout else "cases.jsonl")
    cases = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]

    passed, reasons, rows = 0, {}, []
    for c in cases:
        result, attempts, err, _ = extract_once(c["input"])
        ok, why, kind, detail = check(result, c)
        passed += ok
        if not ok:
            reasons[kind] = reasons.get(kind, 0) + 1
        rows.append((c["id"], ok, why, attempts))

        if VERBOSE:
            print(f"\n===== {c['id']} ===== {'通过' if ok else '失败'}")
            print("输入:", c["input"][:60].replace("\n", " "), "...")
            for line in detail:
                print(line)
        else:
            print(f"[{'通过' if ok else '失败'}] {c['id']}  尝试{attempts}  {why}")

    total = len(cases)
    tag = "hold-out" if holdout else "主集"
    print(f"\n{tag} 通过 {passed}/{total} = {passed / total:.0%}")
    if reasons:
        print("失败分布:", reasons)

    out = ROOT / "notes" / "w2" / f"day12_runs{'_holdout' if holdout else ''}.md"
    lines = [f"# 评测结果（{tag}）", "", f"通过 {passed}/{total} = {passed / total:.0%}", "",
             "| 用例 | 结果 | 原因 | 尝试 |", "|---|---|---|---|"]
    for cid, ok, why, att in rows:
        lines.append(f"| {cid} | {'✓' if ok else '✗'} | {why} | {att} |")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("已写入", out)


if __name__ == "__main__":
    main()
