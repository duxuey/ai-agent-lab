<#
.SYNOPSIS
  每日一键：检查到期复习 → 跑评测 → 刷新工作台 → 显示待提交改动

.EXAMPLE
  .\daily.ps1                 # 标准流程
  .\daily.ps1 -SkipEval       # 跳过评测（赶时间）
  .\daily.ps1 -SkipEval -Commit -Message "day13: xxx"
#>
param(
    [switch]$SkipEval,
    [switch]$Commit,
    [string]$Message = "chore: daily sync"
)

$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $MyInvocation.MyCommand.Path
$py = Join-Path $repo ".venv\Scripts\python.exe"
Set-Location $repo
$env:PYTHONUTF8 = "1"

$start = (Get-Date -Date "2026-11-23")
$day = [math]::Floor(((Get-Date) - $start).TotalDays) + 1
Write-Host "`n=== 第 $day 天 / 84 ===" -ForegroundColor Magenta

Write-Host "`n[1/4] 到期复习" -ForegroundColor Cyan
& $py review_due.py

if (-not $SkipEval) {
    Write-Host "`n[2/4] 评测" -ForegroundColor Cyan
    & $py "eval\run.py"
} else {
    Write-Host "`n[2/4] 评测（已跳过）" -ForegroundColor DarkGray
}

Write-Host "`n[3/4] 刷新工作台" -ForegroundColor Cyan
& $py "workbench\build.py"

Write-Host "`n[4/4] 待提交改动" -ForegroundColor Cyan
git status --short

if ($Commit) {
    git add -A
    git commit -m $Message
    git push
    Write-Host "`n已提交并推送：$Message" -ForegroundColor Green
} else {
    Write-Host "`n提交请运行：" -ForegroundColor DarkGray
    Write-Host '  git add -A; git commit -m "dayXX: ..."; git push' -ForegroundColor DarkGray
}
