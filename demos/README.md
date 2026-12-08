# demos — 每个概念一个可运行脚本

每个文件对应 PPT 里的一页，跑完能亲眼看到结论。

| 脚本 | 讲什么 | 需要网络/Key |
|---|---|---|
| `d01_token.py` | 一段话要多少 token，中文 vs 英文 | 否 |
| `d02_sampling.py` | 温度改变什么 | DeepSeek |
| `d03_attention.py` | 手算注意力权重，换词序看输出 | 否 |
| `d04_cost.py` | 多轮对话为什么越聊越贵 | DeepSeek |
| `d05_prompts.py` | 五种问法的输出差异 | DeepSeek |
| `d06_schema.py` | 结构化输出 + 校验 + 重试 | DeepSeek |
| `d07_eval.py` | 最小评测：用例/判据/通过率 | DeepSeek |
| `d08_injection.py` | 8 条提示词注入 | DeepSeek |
| `d09_embedding.py` | 语义搜索 vs 关键词 | 通义 |
| `d10_chunk.py` | 四种分块命中率 | 通义 |

## 运行

在仓库根目录：

```powershell
.\venv\Scripts\python.exe demos\d01_token.py
```

或者一次跑完不联网的两个：

```powershell
.\venv\Scripts\python.exe demos\d01_token.py
.\venv\Scripts\python.exe demos\d03_attention.py
```

## 说明

- 需要 Key 的脚本会读仓库根目录的 `.env`
- 所有脚本都有 `print` 说明，跑完直接看结论
- 这些脚本和正式代码（`extractor/`、`eval/`）分开，改坏了不影响主流程
