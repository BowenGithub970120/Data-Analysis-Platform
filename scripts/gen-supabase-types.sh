#!/usr/bin/env bash
# 重新生成 Supabase 数据库类型
# 用法: bash scripts/gen-supabase-types.sh

set -e

# 从 .env.local 读取项目 ID
PROJECT_ID="cmrenqrorgrgebmbbcjr"
OUTPUT="src/types/database.generated.ts"

echo "🔄 正在从 Supabase 生成类型..."
supabase gen types typescript \
  --project-id "$PROJECT_ID" \
  --schema public \
  > "$OUTPUT"

echo "✅ 类型已生成到 $OUTPUT ($(wc -c < "$OUTPUT") bytes)"
echo "💡 如需更新类型别名，请编辑 src/types/supabase-database.ts"
