r"""rag_cli.py — 交互式问答：检索 → 带引用回答 → 拒答

运行：.\.venv\Scripts\python.exe rag_cli.py

命令：
  直接输入问题回车
  /k     查看知识库里的材料
  /exit  退出
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from rag_answer import CHUNKS, THRESHOLD, answer


def main():
    print(f"RAG CLI · 知识库 {len(CHUNKS)} 条 · 拒答阈值 {THRESHOLD}")
    print("输入问题回车；/k 查看材料；/exit 退出\n")
    while True:
        try:
            q = input("问> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not q:
            continue
        if q in ("/exit", "/quit"):
            break
        if q == "/k":
            for i, (text, src) in enumerate(CHUNKS, 1):
                print(f"  [{i}] ({src}) {text}")
            print()
            continue

        res = answer(q)
        print(f"\n答> {res['text']}")
        if res["refused"]:
            print("   （资料里没有，按规则拒答）")
        else:
            cite = ", ".join(f"[{c}]" for c in res["cited"]) or "（无）"
            print(f"   引用 {cite} · {'有效' if res['cite_ok'] else '编号越界，判为编造'}")
            print("\n   依据片段：")
            for c in res["cited"]:
                if 1 <= c <= len(res["hits"]):
                    _, text, src = res["hits"][c - 1]
                    print(f"     [{c}] ({src}) {text}")
        print(f"   top1 相似度 {res['top']:.3f}（阈值 {THRESHOLD}）\n")


if __name__ == "__main__":
    main()
