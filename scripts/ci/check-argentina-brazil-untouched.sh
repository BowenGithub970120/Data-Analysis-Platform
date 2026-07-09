#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────
# check-argentina-brazil-untouched.sh
# CP3 T07 / AC-06 / 架构 §8.7
#
# 强约束：ArgentinaDashboard.vue / BrazilDashboard.vue 业务逻辑零改动
# 通过 git diff 校验：
#   - 与 HEAD~1 比较：未修改 → 0 行
#   - 若已 commit N 次：与 main 分支比较
# ─────────────────────────────────────────────────────────────
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"

# 选择 diff 基线：优先 main，其次 HEAD~1
if git rev-parse --verify main >/dev/null 2>&1; then
  BASE="main"
elif git rev-parse --verify HEAD~1 >/dev/null 2>&1; then
  BASE="HEAD~1"
else
  echo "ℹ 仓库无 main/HEAD~1，跳过 diff 检查（首次提交）"
  exit 0
fi

DIFF=$(git diff --name-only "$BASE"...HEAD 2>/dev/null || git diff --name-only "$BASE" 2>/dev/null || true)
BAD=$(echo "$DIFF" | grep -E "ArgentinaDashboard\.vue|BrazilDashboard\.vue" || true)

if [ -n "$BAD" ]; then
  echo "✗ 巴阿 dashboard 业务逻辑被修改："
  echo "$BAD"
  exit 1
fi
echo "✓ ArgentinaDashboard.vue / BrazilDashboard.vue 未修改"
echo "── 巴阿零改动卡口全绿 ──"
