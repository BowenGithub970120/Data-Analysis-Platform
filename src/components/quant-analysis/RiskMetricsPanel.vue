<template>
  <div class="risk-panel">
    <!-- 空状态 -->
    <QuantEmptyState
      v-if="!hasData"
      icon="ri-shield-check-line"
      title="暂无风险数据"
      description="运行回测后，风险分析结果将显示在此处"
    />

    <template v-else>
      <!-- 左侧配置面板（embedded=true 时隐藏） -->
      <aside v-if="!embedded" class="risk-config-panel glass-card">
        <h3 class="config-title">风险参数配置</h3>
        <div class="config-fields">
          <div class="field-row">
            <label>VaR 置信水平</label>
            <el-select v-model="varConfidence" size="small" class="resp-select-sm">
              <el-option label="95%" :value="0.95" />
              <el-option label="99%" :value="0.99" />
            </el-select>
          </div>
          <div class="field-row">
            <label>计算周期</label>
            <el-select v-model="riskPeriod" size="small" class="resp-select-sm">
              <el-option label="日度" value="daily" />
              <el-option label="周度" value="weekly" />
            </el-select>
          </div>
          <div class="field-row">
            <label>基准标的</label>
            <el-select v-model="benchmark" size="small" class="resp-select-md">
              <el-option label="无（策略）" value="none" />
              <el-option label="沪深300" value="000300.SH" />
              <el-option label="上证指数" value="000001.SH" />
            </el-select>
          </div>
        </div>
        <div class="risk-legend">
          <div class="legend-item"
            ><span class="legend-dot" style="background: var(--art-error)"></span> VaR / CVaR</div
          >
          <div class="legend-item"
            ><span class="legend-dot" style="background: var(--art-warning)"></span> 波动率</div
          >
          <div class="legend-item"
            ><span class="legend-dot" style="background: var(--art-purple, #8b5cf6)"></span>
            Beta</div
          >
        </div>
      </aside>

      <!-- 风险概览 KPI -->
      <RiskKpiGrid
        :risk-metrics="riskMetrics"
        :active-var="activeVar"
        :active-c-var="activeCVar"
        :var-confidence="varConfidence"
        :risk-period="riskPeriod"
        :risk-grade="riskGrade"
        :risk-grade-class="riskGradeClass"
        :risk-grade-desc="riskGradeDesc"
        :format-percent="formatPercent"
      />

      <!-- 止损建议 -->
      <div class="glass-card risk-advice-card">
        <div class="advice-header">
          <i class="ri-alert-line"></i>
          <span>止损建议</span>
        </div>
        <div class="advice-content">
          <div class="advice-item">
            <span class="advice-label">激进止损</span>
            <span class="advice-value danger">{{ formatPercent(activeVar * 1.5) }}</span>
            <span class="advice-hint">日内最大容忍损失</span>
          </div>
          <div class="advice-item">
            <span class="advice-label">标准止损</span>
            <span class="advice-value warning">{{ formatPercent(activeVar * 2) }}</span>
            <span class="advice-hint">常规止损线</span>
          </div>
          <div class="advice-item">
            <span class="advice-label">保守止损</span>
            <span class="advice-value info">{{
              formatPercent(riskMetrics.maxDrawdown * 0.5)
            }}</span>
            <span class="advice-hint">最大回撤 50% 时触发</span>
          </div>
        </div>
      </div>

      <!-- 回撤曲线（复用） -->
      <div class="chart-card glass-card">
        <h3 class="chart-title">水下回撤曲线</h3>
        <div ref="drawdownChartRef" class="chart-container"></div>
      </div>

      <!-- 风险因子分解 -->
      <div class="glass-card" style="padding: 20px">
        <h3 class="chart-title" style="margin-bottom: 14px">风险因子分解</h3>
        <div class="factor-grid">
          <div class="factor-item">
            <div class="factor-name">系统性风险 (Beta)</div>
            <div class="factor-bar">
              <div
                class="factor-fill"
                :style="{
                  width: Math.min(100, Math.abs(riskMetrics.beta) * 80) + '%',
                  background: riskMetrics.beta > 1 ? 'var(--art-error)' : 'var(--art-success)'
                }"
              ></div>
            </div>
            <div class="factor-value">{{ riskMetrics.beta.toFixed(3) }}</div>
          </div>
          <div class="factor-item">
            <div class="factor-name">波动率风险</div>
            <div class="factor-bar">
              <div
                class="factor-fill"
                :style="{
                  width: Math.min(100, riskMetrics.volatility * 500) + '%',
                  background: 'var(--art-warning)'
                }"
              ></div>
            </div>
            <div class="factor-value">{{ (riskMetrics.volatility * 100).toFixed(2) }}%</div>
          </div>
          <div class="factor-item">
            <div class="factor-name">最大回撤风险</div>
            <div class="factor-bar">
              <div
                class="factor-fill"
                :style="{
                  width: Math.min(100, Math.abs(riskMetrics.maxDrawdown) * 200) + '%',
                  background: 'var(--art-error)'
                }"
              ></div>
            </div>
            <div class="factor-value">{{ formatPercent(riskMetrics.maxDrawdown) }}</div>
          </div>
          <div class="factor-item">
            <div class="factor-name">尾部风险 (Tail Ratio)</div>
            <div class="factor-bar">
              <div
                class="factor-fill"
                :style="{
                  width: Math.min(100, riskMetrics.tailRatio * 50) + '%',
                  background: 'var(--art-purple, #8b5cf6)'
                }"
              ></div>
            </div>
            <div class="factor-value">{{ riskMetrics.tailRatio.toFixed(3) }}</div>
          </div>
        </div>
      </div>

      <!-- P10: Alpha/Beta 基准对比解读 -->
      <div
        class="glass-card risk-advice-card"
        style="background: linear-gradient(135deg, rgb(139 92 246 / 6%), rgb(30 41 59 / 2%))"
      >
        <div class="advice-header">
          <i class="ri-links-line"></i>
          <span>基准对比解读</span>
          <span
            class="advice-hint"
            style="margin-left: auto; font-size: 11px; color: var(--text-muted)"
            >Alpha = 年化超额收益 · Beta = 市场敏感度</span
          >
        </div>
        <div class="advice-content">
          <div class="advice-item">
            <span class="advice-label">Alpha</span>
            <span class="advice-value" :class="riskMetrics.alpha >= 0 ? 'success' : 'danger'">{{
              formatPercent(riskMetrics.alpha)
            }}</span>
            <span class="advice-hint">{{ alphaNarrative }}</span>
          </div>
          <div class="advice-item">
            <span class="advice-label">Beta</span>
            <span class="advice-value">{{ riskMetrics.beta.toFixed(3) }}</span>
            <span class="advice-hint">{{ betaNarrative }}</span>
          </div>
          <div class="advice-item">
            <span class="advice-label">信息比率</span>
            <span class="advice-value">{{ riskMetrics.infoRatio.toFixed(3) }}</span>
            <span class="advice-hint">{{ infoRatioNarrative }}</span>
          </div>
          <div class="advice-item">
            <span class="advice-label">跟踪误差</span>
            <span class="advice-value">{{ formatPercent(trackingError) }}</span>
            <span class="advice-hint">策略与基准的收益偏差程度</span>
          </div>
        </div>
      </div>

      <!-- 历史日收益表 -->
      <div class="glass-card" style="padding: 20px">
        <h3 class="chart-title" style="margin-bottom: 14px">历史日收益（最近30日）</h3>
        <el-table :data="recentReturns" stripe size="small">
          <el-table-column prop="date" label="日期" width="120" />
          <el-table-column label="日收益率" width="120">
            <template #default="{ row }">
              <span :class="row.ret >= 0 ? 'up' : 'down'">{{ formatPercent(row.ret) }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="nav" label="净值" />
        </el-table>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
  import { ref, computed, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
  import { echarts } from '@/plugins/echarts'
  import { useQuantSharedStore } from '@/store/modules/quant-shared'
  import QuantEmptyState from './QuantEmptyState.vue'
  import RiskKpiGrid from './RiskKpiGrid.vue'

  defineOptions({ name: 'RiskMetricsPanel' })

  withDefaults(defineProps<{ embedded?: boolean }>(), { embedded: false })

  const sharedStore = useQuantSharedStore()

  // 从 Store 注入最新回测结果
  const lastResult = computed(() => sharedStore.lastBacktestResult)
  const hasData = computed(
    () =>
      !!lastResult.value &&
      (Array.isArray(lastResult.value.returns) && lastResult.value.returns.length > 0
        ? true
        : Array.isArray(lastResult.value.equityCurve) && lastResult.value.equityCurve.length > 0)
  )

  interface KlineItem {
    date?: string
    time?: string
  }

  const normalizedTimestamps = computed(() => {
    const result = lastResult.value
    if (!result) return [] as string[]
    if (Array.isArray(result.timestamps) && result.timestamps.length) return result.timestamps
    const summary = (result.summary ?? {}) as Record<string, unknown>
    if (Array.isArray(summary.kline)) {
      return (summary.kline as KlineItem[])
        .map((item: KlineItem) => String(item.date ?? item.time ?? ''))
        .filter(Boolean)
    }
    const meta = (result.meta ?? {}) as Record<string, unknown>
    if (Array.isArray(meta.kline)) {
      return (meta.kline as KlineItem[])
        .map((item: KlineItem) => String(item.date ?? item.time ?? ''))
        .filter(Boolean)
    }
    return [] as string[]
  })

  // 风险参数（embedded=true 时不显示配置面板，但仍可渲染）
  const varConfidence = ref(0.95)
  const riskPeriod = ref<'daily' | 'weekly'>('daily')
  const benchmark = ref('none')

  const normalizedReturns = computed(() => {
    const values = Array.isArray(lastResult.value?.returns) ? lastResult.value?.returns || [] : []
    if (riskPeriod.value === 'daily') return values
    const weekly: number[] = []
    for (let i = 0; i < values.length; i += 5) {
      const slice = values.slice(i, i + 5)
      if (!slice.length) continue
      weekly.push(slice.reduce((nav, value) => nav * (1 + value), 1) - 1)
    }
    return weekly
  })

  // 风险指标计算
  interface RiskMetricValue {
    var95: number
    var99: number
    cvar95: number
    maxDrawdown: number
    maxDrawdownDuration: number
    volatility: number
    alpha: number
    beta: number
    correlation: number
    tailRatio: number
    omegaRatio: number
    stability: number
    maxConsecutiveLoss: number
    infoRatio: number
  }

  const riskMetrics = computed<RiskMetricValue>(() => {
    const r = lastResult.value
    if (!r) {
      return {
        var95: 0,
        var99: 0,
        cvar95: 0,
        maxDrawdown: 0,
        maxDrawdownDuration: 0,
        volatility: 0,
        alpha: 0,
        beta: 1,
        correlation: 0,
        tailRatio: 0,
        omegaRatio: 0,
        stability: 1,
        maxConsecutiveLoss: 0,
        infoRatio: 0
      }
    }

    const returns = normalizedReturns.value
    if (returns.length === 0) {
      return {
        var95: 0,
        var99: 0,
        cvar95: 0,
        maxDrawdown: 0,
        maxDrawdownDuration: 0,
        volatility: 0,
        alpha: Number(r.alpha ?? 0),
        beta: Number(r.beta ?? 1),
        correlation: Number(r.correlation ?? 0),
        tailRatio: 0,
        omegaRatio: 0,
        stability: 1,
        maxConsecutiveLoss: 0,
        infoRatio: Number(r.infoRatio ?? 0)
      }
    }

    const sorted = [...returns].sort((a, b) => a - b)
    const varIdx95 = Math.floor(returns.length * 0.05)
    const varIdx99 = Math.floor(returns.length * 0.01)
    const var95 = sorted[Math.max(0, varIdx95)] || 0
    const var99 = sorted[Math.max(0, varIdx99)] || 0
    const tailSlice = sorted.slice(0, Math.max(1, varIdx95 + 1))
    const cvar95 =
      tailSlice.length > 0 ? tailSlice.reduce((a, b) => a + b, 0) / tailSlice.length : 0

    const mean = returns.reduce((a, b) => a + b, 0) / returns.length
    const variance = returns.reduce((a, b) => a + (b - mean) ** 2, 0) / returns.length
    const annualBase = riskPeriod.value === 'daily' ? 252 : 52
    const volatility = Number(r.volatility ?? Math.sqrt(variance * annualBase))

    const equity = r.equityCurve || []
    let peak = equity[0] || 1
    let maxDD = 0
    let maxDDDur = 0
    let curDDDur = 0
    for (const v of equity) {
      if (v > peak) {
        peak = v
        curDDDur = 0
      }
      const dd = (v - peak) / peak
      if (dd < maxDD) {
        maxDD = dd
      }
      if (dd < 0) curDDDur++
      maxDDDur = Math.max(maxDDDur, curDDDur)
    }

    let maxConsLoss = 0,
      curConsLoss = 0
    for (const ret of returns) {
      if (ret < 0) {
        curConsLoss++
        maxConsLoss = Math.max(maxConsLoss, curConsLoss)
      } else curConsLoss = 0
    }

    const gains = returns.filter((value) => value > 0).reduce((sum, value) => sum + value, 0)
    const losses = Math.abs(
      returns.filter((value) => value < 0).reduce((sum, value) => sum + value, 0)
    )
    const omegaRatio = Number(r.omegaRatio ?? (losses > 0 ? gains / losses : gains > 0 ? gains : 0))
    const p95 = sorted[Math.floor(sorted.length * 0.95)] || 0
    const p05 = Math.abs(sorted[Math.floor(sorted.length * 0.05)] || 0)
    const tailRatio = Number(r.tailRatio ?? (p05 ? p95 / p05 : 0))

    return {
      var95,
      var99,
      cvar95,
      maxDrawdown: Number(r.maxDrawdown ?? maxDD),
      maxDrawdownDuration: maxDDDur,
      volatility,
      alpha: Number(r.alpha ?? 0),
      beta: Number(r.beta ?? 1),
      correlation: Number(r.correlation ?? 0),
      tailRatio,
      omegaRatio,
      stability: Number(r.stability ?? 1),
      maxConsecutiveLoss: maxConsLoss,
      infoRatio: Number(r.infoRatio ?? 0)
    }
  })

  const activeVar = computed<number>(() =>
    varConfidence.value >= 0.99 ? riskMetrics.value.var99 : riskMetrics.value.var95
  )
  const activeCVar = computed<number>(() => riskMetrics.value.cvar95)

  // 风险评级
  const riskGrade = computed(() => {
    const dd = Math.abs(riskMetrics.value.maxDrawdown)
    const vol = riskMetrics.value.volatility
    if (dd > 0.3 || vol > 0.4) return '极高'
    if (dd > 0.15 || vol > 0.25) return '高'
    if (dd > 0.08 || vol > 0.15) return '中'
    return '低'
  })

  const riskGradeClass = computed(() => {
    const grade = riskGrade.value
    if (grade === '极高') return 'grade-critical'
    if (grade === '高') return 'grade-high'
    if (grade === '中') return 'grade-medium'
    return 'grade-low'
  })

  const riskGradeDesc = computed(() => {
    const m = riskMetrics.value
    if (m.maxDrawdown < -0.3) return '回撤风险极大，建议降低仓位'
    if (m.volatility > 0.3) return '波动剧烈，建议优化策略参数'
    return '风险可控，建议持续监控'
  })

  // P10: Alpha/Beta 基准对比解读
  const alphaNarrative = computed(() => {
    const a = riskMetrics.value.alpha
    if (a > 0.05) return '优秀：策略超额收益显著（>5%/年），主动管理能力突出'
    if (a > 0.01) return '良好：策略有正超额收益，能够跑赢基准'
    if (a > 0) return '一般：策略勉强跑赢基准，超额收益有限'
    if (a > -0.01) return '偏弱：策略小幅落后基准，建议优化策略逻辑'
    return '较差：策略大幅落后基准，需要重新评估策略有效性'
  })

  const betaNarrative = computed(() => {
    const b = riskMetrics.value.beta
    if (b > 1.5) return '高波动：策略波动约为市场的1.5倍以上，适合高风险偏好'
    if (b > 1.2) return '偏激进：策略对市场敏感，涨跌幅度大于市场'
    if (b > 0.8) return '中性：策略与市场联动性适中'
    if (b > 0.5) return '防御型：策略波动低于市场，适合保守投资者'
    return '高度防御：策略几乎与市场无关，需要进一步分析'
  })

  const infoRatioNarrative = computed(() => {
    const ir = riskMetrics.value.infoRatio
    if (ir > 1) return '优秀：信息比率>1，单位跟踪误差换来超额收益突出'
    if (ir > 0.5) return '良好：信息比率>0.5，超额收益稳定性较好'
    if (ir > 0) return '一般：信息比率为正，超额收益尚能覆盖跟踪误差'
    return '较差：信息比率为负，超额收益无法弥补跟踪误差'
  })

  const trackingError = computed(() => {
    // 简化估算：跟踪误差 ≈ 波动率 × √(1 - 相关系数²)
    const vol = riskMetrics.value.volatility
    const corr = riskMetrics.value.correlation
    return vol * Math.sqrt(Math.max(0, 1 - corr * corr))
  })

  const recentReturns = computed(() => {
    const r = lastResult.value
    const timestamps = normalizedTimestamps.value
    if (!r || !timestamps.length) return []
    return timestamps.slice(-30).map((date, i) => {
      const actualIdx = timestamps.length - Math.min(30, timestamps.length) + i
      return {
        date,
        ret: r.returns?.[actualIdx] || 0,
        nav: r.equityCurve?.[actualIdx] || 0
      }
    })
  })

  // 图表
  const drawdownChartRef = ref<HTMLElement>()
  let drawdownChart: echarts.ECharts | null = null

  const formatPercent = (v: number) => {
    const sign = v >= 0 ? '+' : ''
    return `${sign}${(v * 100).toFixed(2)}%`
  }

  const renderDrawdown = () => {
    if (!drawdownChartRef.value || !hasData.value) return
    if (drawdownChart) {
      drawdownChart.dispose()
    }
    drawdownChart = echarts.init(drawdownChartRef.value)

    const equity = lastResult.value!.equityCurve || []
    const timestamps = normalizedTimestamps.value
    const drawdowns: number[] = []
    let peak = equity[0] || 0
    for (const v of equity) {
      if (v > peak) peak = v
      drawdowns.push(peak > 0 ? ((v - peak) / peak) * 100 : 0)
    }

    drawdownChart.setOption({
      backgroundColor: 'transparent',
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'rgba(30,41,59,0.95)',
        textStyle: { color: '#e2e8f0' },
        formatter: (p: Array<{ axisValue: string; value: number }>) =>
          `${p[0].axisValue}<br/>回撤: <strong style="color:var(--art-error)">${p[0].value.toFixed(2)}%</strong>`
      },
      grid: { left: '8%', right: '8%', bottom: '15%', top: '10%', containLabel: true },
      xAxis: {
        type: 'category',
        data: timestamps,
        axisLabel: { color: '#64748b' },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'value',
        min: (value: { min: number }) => Math.min(value.min, 0),
        max: 0,
        axisLabel: { formatter: (v: number) => `${v.toFixed(1)}%`, color: '#64748b' }
      },
      series: [
        {
          type: 'line',
          data: drawdowns,
          smooth: true,
          symbol: 'none',
          lineStyle: { color: 'var(--art-error)', width: 1.5 },
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: 'rgba(239,68,68,0.4)' },
              { offset: 1, color: 'rgba(239,68,68,0.02)' }
            ])
          }
        }
      ],
      dataZoom: [
        { type: 'inside', start: 0, end: 100, zoomOnMouseWheel: true, moveOnMouseMove: true },
        { type: 'slider', start: 0, end: 100, height: 22, bottom: 8 }
      ]
    })
  }

  const renderAll = () => {
    nextTick(() => {
      renderDrawdown()
    })
  }

  watch(
    lastResult,
    () => {
      if (hasData.value) renderAll()
    },
    { deep: true }
  )
  onMounted(() => {
    if (hasData.value) renderAll()
    window.addEventListener('resize', () => {
      drawdownChart?.resize()
    })
  })
  onBeforeUnmount(() => {
    drawdownChart?.dispose()
  })
</script>

<style scoped lang="scss">
  /* ============================================================
     风险指标面板 - 全局主题统一配色
     完全对齐项目 design system，支持主题切换
     ============================================================ */
  .risk-panel {
    display: flex;
    flex-direction: column;
    gap: 16px;

    /* 使用项目全局主题变量 */
    --risk-ink: var(--art-gray-900);
    --risk-soft: var(--art-gray-600);
    --risk-line: var(--art-card-border);
    --risk-surface: var(--default-box-color);
    --risk-display-font: 'Bahnschrift', 'Aptos Display', 'Segoe UI', sans-serif;
  }

  .risk-config-panel {
    padding: 18px;
    background: var(--default-box-color);
    border: 1px solid var(--art-card-border);
    border-radius: var(--radius-lg);
    box-shadow: var(--shadow-xs);

    .config-title {
      margin: 0 0 14px;
      font-size: 13px;
      font-weight: 700;
      color: var(--art-gray-900);
      letter-spacing: 0.03em;
    }

    .config-fields {
      display: flex;
      flex-direction: column;
      gap: 12px;
    }

    .field-row {
      display: flex;
      align-items: center;
      justify-content: space-between;

      label {
        font-size: 12px;
        color: var(--art-gray-600);
      }
    }

    .risk-legend {
      display: flex;
      flex-wrap: wrap;
      gap: 14px;
      margin-top: 14px;
    }

    .legend-item {
      display: flex;
      gap: 6px;
      align-items: center;
      font-size: 12px;
      color: var(--art-gray-600);
    }

    .legend-dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
    }
  }

  .risk-kpi-grid {
    display: grid;
    grid-template-columns: repeat(6, minmax(0, 1fr));
    gap: 12px;
  }

  .risk-kpi-card {
    position: relative;
    min-height: 122px;
    padding: 16px;
    overflow: hidden;
    text-align: left;
    background: var(--risk-surface);
    border: 1px solid var(--risk-line);
    border-radius: var(--radius-lg);
    box-shadow:
      inset 0 1px 0 color-mix(in srgb, var(--art-gray-0) 76%, transparent),
      var(--shadow-lg);

    &::before {
      position: absolute;
      inset: 0 auto 0 0;
      width: 4px;
      content: '';
      background: linear-gradient(
        180deg,
        color-mix(in srgb, var(--el-color-warning) 80%, transparent),
        transparent
      );
    }

    .kpi-label {
      margin-bottom: 8px;
      font-size: 11px;
      font-weight: 800;
      color: var(--art-gray-500);
      text-transform: uppercase;
      letter-spacing: 0.08em;
    }

    .kpi-value {
      font-family: var(--risk-display-font);
      font-size: 24px;
      font-weight: 800;
      line-height: 1.08;
      color: var(--risk-ink);
      letter-spacing: -0.03em;

      &.up {
        color: var(--el-color-success);
      }

      &.down {
        color: var(--el-color-danger);
      }
    }

    .kpi-hint {
      margin-top: 6px;
      font-size: 11px;
      line-height: 1.5;
      color: var(--risk-soft);
    }

    &--var {
      background:
        linear-gradient(
          180deg,
          color-mix(in srgb, var(--art-gray-0) 96%, transparent),
          color-mix(
            in srgb,
            var(--el-color-danger) 6%,
            color-mix(in srgb, var(--art-gray-0) 94%, transparent)
          )
        ),
        radial-gradient(
          circle at top right,
          color-mix(in srgb, var(--el-color-danger) 8%, transparent),
          transparent 28%
        );
      border-color: color-mix(in srgb, var(--el-color-danger) 16%, var(--risk-line));
    }

    &--cvar {
      background:
        linear-gradient(
          180deg,
          color-mix(in srgb, var(--art-gray-0) 96%, transparent),
          color-mix(
            in srgb,
            var(--el-color-warning) 6%,
            color-mix(in srgb, var(--art-gray-0) 94%, transparent)
          )
        ),
        radial-gradient(
          circle at top right,
          color-mix(in srgb, var(--el-color-warning) 8%, transparent),
          transparent 28%
        );
      border-color: color-mix(in srgb, var(--el-color-warning) 16%, var(--risk-line));
    }

    &--rating {
      grid-column: span 1;
    }
  }

  .risk-grade {
    font-size: 20px;

    &.grade-critical {
      color: var(--el-color-danger);
    }

    &.grade-high {
      color: var(--el-color-warning);
    }

    &.grade-medium {
      color: color-mix(in srgb, var(--el-color-warning) 85%, var(--art-gray-600));
    }

    &.grade-low {
      color: var(--el-color-success);
    }
  }

  .risk-advice-card {
    padding: 18px;
    background: var(--risk-surface);
    border: 1px solid color-mix(in srgb, var(--art-gray-0) 72%, transparent);
    border-radius: var(--radius-xl);
    box-shadow: var(--shadow-lg);
  }

  .advice-header {
    display: flex;
    gap: 8px;
    align-items: center;
    margin-bottom: 14px;
    font-size: 13px;
    font-weight: 800;
    color: var(--risk-ink);

    i {
      font-size: 16px;
      color: var(--el-color-warning);
    }
  }

  .advice-content {
    display: flex;
    flex-wrap: wrap;
    gap: 16px;
  }

  .advice-item {
    display: flex;
    flex: 1;
    flex-direction: column;
    gap: 4px;
    min-width: 140px;
    padding: 14px;
    text-align: left;
    background: color-mix(in srgb, var(--art-gray-0) 72%, transparent);
    border: 1px solid color-mix(in srgb, var(--art-gray-400) 12%, transparent);
    border-radius: var(--radius-lg);

    .advice-label {
      font-size: 11px;
      font-weight: 800;
      color: var(--art-gray-500);
      text-transform: uppercase;
      letter-spacing: 0.08em;
    }

    .advice-value {
      font-family: var(--risk-display-font);
      font-size: 20px;
      font-weight: 800;

      &.danger {
        color: var(--el-color-danger);
      }

      &.warning {
        color: var(--el-color-warning);
      }

      &.info {
        color: var(--theme-color);
      }

      &.success {
        color: var(--el-color-success);
      }
    }

    .advice-hint {
      font-size: 11px;
      line-height: 1.5;
      color: var(--risk-soft);
    }
  }

  .chart-card {
    padding: 20px;
    background: var(--risk-surface);
    border: 1px solid color-mix(in srgb, var(--art-gray-0) 72%, transparent);
    border-radius: var(--radius-xl);
    box-shadow: var(--shadow-xl);
  }

  .chart-title {
    margin: 0 0 16px;
    font-size: 15px;
    font-weight: 800;
    color: var(--risk-ink);
    letter-spacing: 0.02em;
  }

  .chart-container {
    height: 240px;
    overflow: visible;
  }

  .factor-grid {
    display: flex;
    flex-direction: column;
    gap: 14px;
  }

  .factor-item {
    display: grid;
    grid-template-columns: 140px 1fr 80px;
    gap: 12px;
    align-items: center;

    .factor-name {
      font-size: 12px;
      color: var(--risk-soft);
    }

    .factor-bar {
      height: 8px;
      overflow: hidden;
      background: color-mix(in srgb, var(--art-gray-400) 18%, transparent);
      border-radius: 999px;
    }

    .factor-fill {
      height: 100%;
      border-radius: 999px;
      transition: width 0.4s;
    }

    .factor-value {
      font-size: 13px;
      font-weight: 700;
      color: var(--risk-ink);
      text-align: right;
    }
  }

  .up {
    color: var(--el-color-success);
  }

  .down {
    color: var(--el-color-danger);
  }

  /* 暗黑主题适配 */
  :global(html.dark) {
    .risk-kpi-card {
      box-shadow:
        inset 0 1px 0 color-mix(in srgb, var(--art-gray-700) 30%, transparent),
        var(--shadow-lg);

      &::before {
        background: linear-gradient(
          180deg,
          color-mix(in srgb, var(--el-color-warning) 60%, transparent),
          transparent
        );
      }

      .kpi-label {
        color: var(--art-gray-400);
      }
    }

    .risk-kpi-card--var {
      background:
        linear-gradient(
          180deg,
          color-mix(in srgb, var(--art-gray-800) 80%, transparent),
          color-mix(in srgb, var(--el-color-danger) 8%, transparent)
        ),
        radial-gradient(
          circle at top right,
          color-mix(in srgb, var(--el-color-danger) 12%, transparent),
          transparent 28%
        );
      border-color: color-mix(in srgb, var(--el-color-danger) 25%, var(--art-gray-700));
    }

    .risk-kpi-card--cvar {
      background:
        linear-gradient(
          180deg,
          color-mix(in srgb, var(--art-gray-800) 80%, transparent),
          color-mix(in srgb, var(--el-color-warning) 8%, transparent)
        ),
        radial-gradient(
          circle at top right,
          color-mix(in srgb, var(--el-color-warning) 12%, transparent),
          transparent 28%
        );
      border-color: color-mix(in srgb, var(--el-color-warning) 25%, var(--art-gray-700));
    }

    .risk-advice-card {
      border-color: color-mix(in srgb, var(--art-gray-700) 50%, transparent);
      box-shadow: var(--shadow-lg);
    }

    .advice-item {
      background: color-mix(in srgb, var(--art-gray-800) 60%, transparent);
      border-color: color-mix(in srgb, var(--art-gray-700) 30%, transparent);

      .advice-label {
        color: var(--art-gray-400);
      }
    }

    .chart-card {
      border-color: color-mix(in srgb, var(--art-gray-700) 50%, transparent);
      box-shadow: var(--shadow-xl);
    }

    .factor-bar {
      background: color-mix(in srgb, var(--art-gray-600) 25%, transparent);
    }
  }

  @media (width <= 1800px) {
    .risk-kpi-grid {
      grid-template-columns: repeat(5, 1fr);
    }
  }

  @media (max-width: $breakpoint-wide) {
    .risk-kpi-grid {
      grid-template-columns: repeat(3, 1fr);
    }
  }

  @media (max-width: ($breakpoint-md - 1px)) {
    .risk-kpi-grid {
      grid-template-columns: repeat(2, 1fr);
    }

    .advice-content {
      flex-direction: column;
    }

    .factor-item {
      grid-template-columns: 1fr;
      gap: 4px;
    }
  }

  @media (max-width: ($breakpoint-sm - 1px)) {
    .risk-kpi-grid {
      grid-template-columns: 1fr;
    }
  }

  /* 响应式选择器 — 小屏全宽，大屏固定宽度 */
  .resp-select-sm {
    width: 100px;
  }

  .resp-select-md {
    width: 120px;
  }

  @media (max-width: ($breakpoint-sm - 1px)) {
    .resp-select-sm,
    .resp-select-md {
      width: 100%;
    }
  }
</style>
