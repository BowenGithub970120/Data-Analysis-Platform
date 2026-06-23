#!/bin/bash
# ADR-002: Legacy 路由冻结检查
# 在 CI 中运行，检测 backend/routers/ 下是否有新增的 APIRouter 端点定义
#
# 用法: bash scripts/check-legacy-routes.sh
# 退出码: 0 = 无新增, 非0 = 需要人工审查的新增

set -euo pipefail

LEGACY_DIR="backend/routers"
BASELINE_FILE="scripts/.legacy-route-baseline"

echo "=== ADR-002 Legacy 路由冻结检查 ==="

# 生成当前基线（统计 legacy 路由下的 APIRouter 实例和路由装饰器）
current=$(grep -rn 'APIRouter\|router\.\(get\|post\|put\|delete\|patch\)\|@router\.' "$LEGACY_DIR" --include="*.py" 2>/dev/null | wc -l)

if [ ! -f "$BASELINE_FILE" ]; then
  echo "基线文件不存在，正在创建..."
  echo "$current" > "$BASELINE_FILE"
  echo "基线已创建: $current 个路由端点"
  exit 0
fi

baseline=$(cat "$BASELINE_FILE")

if [ "$current" -gt "$baseline" ]; then
  diff=$((current - baseline))
  echo "❌ 检测到 Legacy 路由新增: +${diff} 个端点"
  echo ""
  echo "根据 ADR-002，Legacy 路由已冻结，禁止新增端点。"
  echo "新功能必须在 backend/src/apps/ 的 DDD 应用中实现。"
  echo ""
  echo "如果这是故意的永久保留路由（如 Beef/Sktime），请更新基线:"
  echo "  bash scripts/check-legacy-routes.sh --update-baseline"
  exit 1
elif [ "$current" -lt "$baseline" ]; then
  echo "✅ Legacy 路由端点减少: $(($baseline - $current)) 个已迁移或清理"
  echo "建议更新基线: bash scripts/check-legacy-routes.sh --update-baseline"
  exit 0
else
  echo "✅ Legacy 路由端点数量不变 ($baseline)，无新增"
  exit 0
fi
