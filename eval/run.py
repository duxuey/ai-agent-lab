"""run.py — 评测 extractor：5 条用例，看通过率

判据（先自测再用）：
1. items 数量 == 期望数量
2. 期望的责任人，都能在 items 的 owner 里找到（忽略顺序）
"""

import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from extractor.extract import extract_once


def judge(result, case):
    if result is None:
        return False, "抽取失败"
    items = result.items
    if len(items) != case["n_items"]:
        return False, f"条目数 {len(items)} != {case['n_items']}"
    got = [i.owner.strip() for i in items]
    for want in case["owners"]:
        if not any(want in g or g in want for g in got):
            return False, f"缺负责人 {want}，实际 {got}"
    return True, "ok"


def main():
    cases = [json.loads(l) for l in (Path(__file__).parent / "cases.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    passed = 0
    rows = []
    for c in cases:
        result, attempts, err, _ = extract_once(c["input"])
        ok, why = judge(result, c)
        passed += ok
        rows.append((c["id"], ok, why, attempts))
        print(f"[{'通过' if ok else '失败'}] {c['id']}  尝试{attempts}  {why}")

    print(f"\n通过 {passed}/{len(cases)} = {passed / len(cases):.0%}")

    lines = ["# day11 · 评测基线", "",
             f"用例 {len(cases)} 条，通过 {passed} 条（{passed / len(cases):.0%}）", "",
             "| 用例 | 结果 | 原因 | 尝试 |", "|---|---|---|---|"]
    for cid, ok, why, att in rows:
        lines.append(f"| {cid} | {'✓' if ok else '✗'} | {why} | {att} |")
    out = ROOT / "notes" / "w2" / "day11_runs.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("已写入", out)


if __name__ == "__main__":
    main()
