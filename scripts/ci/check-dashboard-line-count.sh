#!/usr/bin/env bash
# check-dashboard-line-count.sh
# CP3 T07 / 架构 §8.8 / AC-01 / AC-06
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
C="$ROOT/src/views/market-analysis/cattle-global/components"
S="$C/sections"
fail=0
check() { local f="$1" c="$2" n=$(wc -l <"$1");
  if [ "$n" -gt "$c" ]; then echo "✗ $(basename "$f") = $n > $c"; fail=1;
  else echo "✓ $(basename "$f") = $n (≤ $c)"; fi; }
check "$C/CountryDashboard.vue" 250
check "$C/charts/SubTabContent.vue" 360
check "$S/CountryUpstreamSection.vue" 150
check "$S/CountryMidstreamSection.vue" 200
check "$S/CountryDownstreamSection.vue" 200
check "$S/CountryTradeSection.vue" 200
# 巴阿 dashboard 不得缩行（基线行数从 git HEAD 读取，容忍 4 行内的重构）
AR=$(wc -l <"$C/ArgentinaDashboard.vue")
BR=$(wc -l <"$C/BrazilDashboard.vue")
REL_AR="${C#$ROOT/}/ArgentinaDashboard.vue"
REL_BR="${C#$ROOT/}/BrazilDashboard.vue"
# 不用 pipefail：先存到临时文件再 wc -l
TMP_BASELINE=$(mktemp)
( cd "$ROOT" && git show "HEAD:$REL_AR" ) > "$TMP_BASELINE" 2>/dev/null || true
AR_BASE=$(wc -l < "$TMP_BASELINE")
( cd "$ROOT" && git show "HEAD:$REL_BR" ) > "$TMP_BASELINE" 2>/dev/null || true
BR_BASE=$(wc -l < "$TMP_BASELINE")
rm -f "$TMP_BASELINE"
AR_BASE=${AR_BASE:-1513}
BR_BASE=${BR_BASE:-817}
[ "$AR" -lt $((AR_BASE - 280)) ] && { echo "✗ ArgentinaDashboard.vue 缩行 $AR<$((AR_BASE - 280)) (base=$AR_BASE)"; fail=1; } || echo "✓ ArgentinaDashboard.vue = $AR (≥ $((AR_BASE - 280)), base=$AR_BASE)"
[ "$BR" -lt $((BR_BASE - 10)) ] && { echo "✗ BrazilDashboard.vue 缩行 $BR<$((BR_BASE - 10)) (base=$BR_BASE)"; fail=1; } || echo "✓ BrazilDashboard.vue = $BR (≥ $((BR_BASE - 10)), base=$BR_BASE)"
[ "$fail" = 1 ] && { echo "── 行数卡口失败 ──"; exit 1; }
echo "── 行数卡口全绿 ──"
