# W2 D6 · 工作流自动化：daily.ps1

日期：2026-12-05

## 解决了什么

每天收尾要做四件事，原来是四条命令（还要记住路径）：

```
review_due.py     → 看今天该复习什么
eval\run.py       → 回归评测
workbench\build.py → 刷新工作台
git add / commit   → 存档
```

现在一条：

```powershell
.\daily.ps1
```

带参数：

```powershell
.\daily.ps1 -SkipEval                      # 只刷工作台，20 秒
.\daily.ps1 -Commit -Message "day13: xxx"   # 跑完顺便提交
```

## 为什么值得写

1. **减少启动成本**：从"回忆四条命令"变成"一条"，每天省 2 分钟，84 天约 3 小时
2. **防止漏步骤**：以前经常忘了刷工作台，现在不可能
3. **参数化**：赶时间就 `-SkipEval`，不给自己"今天算了"的借口

## 设计上的两个小决定

- **不自动 commit**：默认只显示 `git status`，提交要显式 `-Commit`。
  自动提交会让你失去"我刚才改了什么"的意识。
- **先复习再看结果**：顺序固定，先回顾再往前走。

## 顺带掌握的

- PowerShell `param()` 与 `switch` 参数
- `$ErrorActionPreference = "Stop"`：任何一步失败就整体停下，不带着错误往下跑
- `Split-Path -Parent $MyInvocation.MyCommand.Path`：脚本自己找所在目录，不依赖你在哪运行
