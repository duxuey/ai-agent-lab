r"""vec_store_v2.py — 持久化向量库（无外部依赖，不依赖 Chroma）

背景：Chroma 1.5.9 在本机启动崩溃（Rust 内核访问冲突），0.5.23 无法在 Windows 编译。
改用 SQLite —— Python 标准库自带，一样能验证「持久化 + 过滤 + 不重算向量」。

运行：
  .\.venv\Scripts\python.exe vec_store_v2.py            # 首次建库，之后复用
  .\.venv\Scripts\python.exe vec_store_v2.py --rebuild  # 删表重建

两种模式：
  第一次：空库 → 算 embedding → 存进 SQLite
  第二次：直接读磁盘，0 次 embedding 调用
"""

import json
import os
import sqlite3
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent

import sys as _sys
_sys.path.insert(0, str(ROOT / "demos"))
from _common import ali

emb = ali()
DB = ROOT / "data" / "vectors.db"

CHUNKS = [
    ("本项目做知识库问答，方案是向量检索加生成，代号 RAG-Lite。", "项目说明"),
    ("分块策略用父子块：子块 300 字用于检索，父块 800 字用于生成。", "技术方案"),
    ("嵌入模型使用 text-embedding-v4，向量维度 1024。", "技术方案"),
    ("生成模型使用 deepseek-flash，temperature 固定为 0。", "技术方案"),
    ("评测集共 20 条用例，分主集 16 条、hold-out 4 条。", "评测记录"),
    ("上线时间 2026 年 12 月 20 日，负责人张伟。", "排期表"),
    ("回滚窗口 30 分钟，超过就走应急预案。", "运维手册"),
    ("费用预算 42 万元，其中算力占 60%。", "预算表"),
]

QUERY = "分块是怎么做的？"


def embed(texts):
    out = []
    for i in range(0, len(texts), 10):
        r = emb.embeddings.create(model="text-embedding-v4", input=texts[i:i + 10], dimensions=1024)
        out.extend([d.embedding for d in r.data])
    return out


def cos(a, b):
    return sum(x * y for x, y in zip(a, b)) / (
        (sum(x * x for x in a) ** 0.5) * (sum(y * y for y in b) ** 0.5) + 1e-9)


def init_db(rebuild=False):
    DB.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS chunks (
            id TEXT PRIMARY KEY,
            text TEXT NOT NULL,
            source TEXT NOT NULL,
            vec TEXT NOT NULL
        )""")
    conn.commit()
    if rebuild:
        cur.execute("DELETE FROM chunks")
        conn.commit()
        print("[rebuild] 已清空")
    n = cur.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
    if n == 0:
        print("[build] 空库，算 embedding 并写入 8 条")
        vecs = embed([c[0] for c in CHUNKS])
        for i, ((text, src), v) in enumerate(zip(CHUNKS, vecs)):
            cur.execute("INSERT INTO chunks VALUES (?,?,?,?)",
                        (f"doc{i}", text, src, json.dumps(v)))
        conn.commit()
        print(f"[build] 完成，共 {len(CHUNKS)} 条")
    else:
        print(f"[reuse] 直接读已有库，共 {n} 条（0 次 embedding 调用）")
    return conn


def search(conn, q, source=None, k=3):
    qv = embed([q])[0]      # 问题本身要算一次
    rows = conn.execute("SELECT id, text, source, vec FROM chunks").fetchall()
    scored = []
    for cid, text, src, vec in rows:
        if source and src != source:
            continue
        scored.append((cos(qv, json.loads(vec)), text, src))
    scored.sort(reverse=True)
    return scored[:k]


conn = init_db(rebuild="--rebuild" in sys.argv)

print(f"\n查询：{QUERY}")
for i, (score, text, src) in enumerate(search(conn, QUERY), 1):
    print(f"  {i}. {score:.3f} [{src}] {text[:40]}")

print(f"\n查询（只搜 source=技术方案）：")
for i, (score, text, src) in enumerate(search(conn, QUERY, source="技术方案"), 1):
    print(f"  {i}. {score:.3f} [{src}] {text[:40]}")
