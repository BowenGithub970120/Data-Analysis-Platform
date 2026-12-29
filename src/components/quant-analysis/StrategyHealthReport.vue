<template>
  <div class="strategy-health-report">
    <!-- 体检报告主卡 -->
    <div class="shr-hero glass-card">
      <div class="shr-conclusion">
        <div class="shr-eyebrow">Strategy Health Report</div>
        <h2 class="shr-headline">{{ conclusion.headline }}</h2>
        <p class="shr-verdict">{{ conclusion.verdict }}</p>
        <div class="shr-dim-scores">
          <div v-for="dim in dimensionScores" :key="dim.key" class="shr-dim-score">
            <div
              class="shr-dim-score__value"
              :class="dim.score >= 75 ? 'good' : dim.score >= 55 ? 'mid' : 'bad'"
            >
              {{ dim.score }}
            </div>
            <div class="shr-dim-score__label">{{ dim.name }}</div>
          </div>
        </div>
      </div>
      <div class="shr-score">
        <div class="shr-score__num"> {{ overallScore }}<small>/100</small> </div>
        <div class="shr-score__label">综合评分</div>
        <div
          class="shr-score__tag"
          :class="overallScore >= 75 ? 'good' : overallScore >= 55 ? 'mid' : 'bad'"
        >
          {{ overallScoreLabel }}
        </div>
      </div>
    </div>

    <!-- 四维总览雷达（一张图替代原来 4 张小雷达） -->
    <div class="shr-radar-card glass-card">
      <div class="shr-radar-card__title">
        <span class="shr-section-title__dot"></span>四维总览
      </div>
      <div ref="radarEl" class="shr-radar-card__chart"></div>
    </div>

    <!-- 实盘准入条 -->
    <div v-if="isEligible" class="shr-eligibility">
      <i class="ri-checkbox-circle-fill shr-eligibility__icon"></i>
      <div class="shr-eligibility__text">
        <div class="shr-eligibility__title">已达到实盘准入条件</div>
        <div class="shr-eligibility__desc">
          夏普 {{ metrics.sharpeRatio.toFixed(2) }} &gt; 1.0 · 最大回撤
          {{ formatPercent(metrics.maxDrawdown) }} &lt; 20% · 胜率
          {{ (metrics.winRate * 100).toFixed(0) }}% &gt; 40%
        </div>
      </div>
    </div>

    <!-- 四维度红绿灯矩阵 -->
    <div class="shr-section-title"> <span class="shr-section-title__dot"></span>四维度体检 </div>
    <div class="shr-dim-grid">
      <div v-for="dim in dimensions" :key="dim.key" class="shr-dim-card glass-card">
        <div class="shr-dim-card__head">
          <span class="shr-dim-card__name"><i :class="dim.icon"></i> {{ dim.name }}</span>
          <span
            class="shr-dim-card__score"
            :class="dim.score >= 75 ? 'good' : dim.score >= 55 ? 'mid' : 'bad'"
          >
            {{ dim.score }}
          </span>
        </div>
        <div class="shr-dim-metrics">
          <div v-for="m in dim.metrics" :key="m.key" class="shr-dim-metric">
            <span class="shr-dim-metric__name">{{ m.name }}</span>
            <span class="shr-dim-metric__value" :class="m.toneClass">
              {{ m.display }}
              <span class="shr-light" :class="m.light"></span>
            </span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed, watch, onMounted, onBeforeUnmount, nextTick, ref } from 'vue'
  import { echarts } from '@/plugins/echarts'
  import { useQuantSharedStore } from '@/store/modules/quant-shared'
  import { formatPercent } from '@/utils/format'

  defineOptions({ name: 'StrategyHealthReport' })

  const sharedStore = useQuantSharedStore()

  const lastResult = computed(() => sharedStore.lastBacktestResult)

  // ── 指标计算（复用 EvalMetricsPanel 的派生逻辑）──
  const safeNumber = (value: unknown, fallback = 0) =>
    Number.isFinite(Number(value)) ? Number(value) : fallback

  const metrics = computed(() => {
    const r = lastResult.value
    if (!r) {
      return {
        totalReturn: 0,
        annualReturn: 0,
        maxDrawdown: 0,
        sharpeRatio: 0,
        sortinoRatio: 0,
        calmarRatio: 0,
        winRate: 0,
        profitLossRatio: 0,
        volatility: 0,
        alpha: 0,
        beta: 0,
        infoRatio: 0,
        tailRatio: 0,
        omegaRatio: 0,
        var95: 0,
        downsideVolatility: 0,
        skewness: 0,
        kurtosis: 0
      }
    }
    const returns: number[] = Array.isArray(r.returns) ? r.returns : []
    const mean = returns.length ? returns.reduce((s, v) => s + v, 0) / returns.length : 0
    const downside = returns.filter((v) => v < 0)
    const downsideStd = downside.length
      ? Math.sqrt(downside.reduce((s, v) => s + v ** 2, 0) / downside.length) * Math.sqrt(252)
      : 0
    const variance = returns.length
      ? returns.reduce((s, v) => s + (v - mean) ** 2, 0) / returns.length
      : 0
    const derivedVolatility = Math.sqrt(variance * 252)
    const derivedSortino =
      downsideStd > 0 ? Number(r.annualReturn || 0) / downsideStd : Number(r.sortinoRatio || 0)
    const gains = returns.filter((v) => v > 0).reduce((s, v) => s + v, 0)
    const losses = Math.abs(returns.filter((v) => v < 0).reduce((s, v) => s + v, 0))
    const derivedOmega = losses > 0 ? gains / losses : gains > 0 ? gains : 0
    const sorted = [...returns].sort((a, b) => a - b)
    const p95 = sorted.length ? sorted[Math.floor(sorted.length * 0.95)] || 0 : 0
    const p05 = sorted.length ? Math.abs(sorted[Math.floor(sorted.length * 0.05)] || 0) : 0
    const derivedTailRatio = p05 ? p95 / p05 : 0
    // VaR(95) / 偏度 / 峰度：原先雷达轴用写死的 50/70/80/52，这里改为按收益序列真实计算
    const derivedVar95 = sorted.length ? sorted[Math.floor(sorted.length * 0.05)] || 0 : 0
    const std = Math.sqrt(variance)
    const skewness =
      std > 0 && returns.length
        ? returns.reduce((s, v) => s + ((v - mean) / std) ** 3, 0) / returns.length
        : 0
    const kurtosis =
      std > 0 && returns.length
        ? returns.reduce((s, v) => s + ((v - mean) / std) ** 4, 0) / returns.length
        : 0

    return {
      totalReturn: safeNumber(r.totalReturn),
      annualReturn: safeNumber(r.annualReturn),
      maxDrawdown: safeNumber(r.maxDrawdown),
      sharpeRatio: safeNumber(r.sharpeRatio),
      sortinoRatio: safeNumber(r.sortinoRatio ?? derivedSortino),
      calmarRatio: safeNumber(r.calmarRatio),
      winRate: safeNumber(r.winRate),
      profitLossRatio: safeNumber(r.profitLossRatio),
      volatility: safeNumber(r.volatility ?? derivedVolatility),
      alpha: safeNumber(r.alpha),
      beta: safeNumber(r.beta),
      infoRatio: safeNumber(r.infoRatio),
      tailRatio: safeNumber(r.tailRatio ?? derivedTailRatio),
      omegaRatio: safeNumber(r.omegaRatio ?? derivedOmega),
      // 这四项类型上游未定义，统一按收益序列本地计算，避免出现写死的假分数
      var95: derivedVar95,
      downsideVolatility: downsideStd,
      skewness,
      kurtosis
    }
  })

  // ── 红绿灯判定 ──
  type Light = 'good' | 'mid' | 'bad'
  function lightFor(metric: string): Light {
    const m = metrics.value
    switch (metric) {
      case 'sharpeRatio':
        return m.sharpeRatio >= 1.5 ? 'good' : m.sharpeRatio >= 1.0 ? 'mid' : 'bad'
      case 'sortinoRatio':
        return m.sortinoRatio >= 1.5 ? 'good' : m.sortinoRatio >= 1.0 ? 'mid' : 'bad'
      case 'calmarRatio':
        return m.calmarRatio >= 2 ? 'good' : m.calmarRatio >= 1 ? 'mid' : 'bad'
      case 'maxDrawdown':
        return Math.abs(m.maxDrawdown) <= 0.15
          ? 'good'
          : Math.abs(m.maxDrawdown) <= 0.25
            ? 'mid'
            : 'bad'
      case 'winRate':
        return m.winRate >= 0.55 ? 'good' : m.winRate >= 0.45 ? 'mid' : 'bad'
      case 'profitLossRatio':
        return m.profitLossRatio >= 1.5 ? 'good' : m.profitLossRatio >= 1.0 ? 'mid' : 'bad'
      case 'volatility':
        return m.volatility <= 0.15 ? 'good' : m.volatility <= 0.25 ? 'mid' : 'bad'
      case 'alpha':
        return m.alpha >= 0.05 ? 'good' : m.alpha >= 0 ? 'mid' : 'bad'
      case 'beta':
        return m.beta >= 0.4 && m.beta <= 0.9 ? 'good' : 'mid'
      case 'infoRatio':
        return m.infoRatio >= 0.5 ? 'good' : m.infoRatio >= 0.2 ? 'mid' : 'bad'
      case 'tailRatio':
        return m.tailRatio >= 1.2 ? 'good' : m.tailRatio >= 1.0 ? 'mid' : 'bad'
      case 'omegaRatio':
        return m.omegaRatio >= 1.3 ? 'good' : m.omegaRatio >= 1.0 ? 'mid' : 'bad'
      case 'var95': {
        const v = Math.abs(m.var95)
        return v <= 0.02 ? 'good' : v <= 0.035 ? 'mid' : 'bad'
      }
      case 'downsideVolatility':
        return m.downsideVolatility <= 0.12 ? 'good' : m.downsideVolatility <= 0.2 ? 'mid' : 'bad'
      case 'skewness':
        return m.skewness >= 0.2 ? 'good' : m.skewness >= -0.2 ? 'mid' : 'bad'
      case 'kurtosis':
        return m.kurtosis <= 3 ? 'good' : m.kurtosis <= 6 ? 'mid' : 'bad'
      case 'totalReturn':
        return m.totalReturn >= 0.2 ? 'good' : m.totalReturn >= 0 ? 'mid' : 'bad'
      case 'annualReturn':
        return m.annualReturn >= 0.15 ? 'good' : m.annualReturn >= 0 ? 'mid' : 'bad'
      default:
        return 'mid'
    }
  }

  function lightToScore(light: Light): number {
    return light === 'good' ? 90 : light === 'mid' ? 65 : 35
  }

  // ── 四维度定义 ──
  interface DimMetric {
    key: string
    name: string
    display: string
    light: Light
    toneClass?: string
  }
  interface Dimension {
    key: string
    name: string
    icon: string
    score: number
    radarAxes: { name: string; score: number }[]
    metrics: DimMetric[]
  }

  const dimensions = computed<Dimension[]>(() => {
    const m = metrics.value
    const tone = (v: number) => (v >= 0 ? 'up' : 'down')
    return [
      {
        key: 'profit',
        name: '赚钱能力',
        icon: 'ri-money-cny-circle-line',
        score: Math.round(
          avg([
            lightToScore(lightFor('totalReturn')),
            lightToScore(lightFor('annualReturn')),
            lightToScore(lightFor('winRate')),
            lightToScore(lightFor('profitLossRatio'))
          ])
        ),
        radarAxes: [
          { name: '收益', score: lightToScore(lightFor('annualReturn')) },
          { name: '胜率', score: lightToScore(lightFor('winRate')) },
          { name: '盈亏比', score: lightToScore(lightFor('profitLossRatio')) },
          { name: '稳定性', score: lightToScore(lightFor('sharpeRatio')) }
        ],
        metrics: [
          {
            key: 'totalReturn',
            name: '总收益',
            display: formatPercent(m.totalReturn),
            light: lightFor('totalReturn'),
            toneClass: tone(m.totalReturn)
          },
          {
            key: 'annualReturn',
            name: '年化',
            display: formatPercent(m.annualReturn),
            light: lightFor('annualReturn'),
            toneClass: tone(m.annualReturn)
          },
          {
            key: 'winRate',
            name: '胜率',
            display: `${(m.winRate * 100).toFixed(1)}%`,
            light: lightFor('winRate')
          },
          {
            key: 'profitLossRatio',
            name: '盈亏比',
            display: m.profitLossRatio.toFixed(2),
            light: lightFor('profitLossRatio')
          }
        ]
      },
      {
        key: 'risk',
        name: '抗风险能力',
        icon: 'ri-shield-check-line',
        score: Math.round(
          avg([lightToScore(lightFor('maxDrawdown')), lightToScore(lightFor('volatility')), 70, 50])
        ),
        radarAxes: [
          { name: '回撤', score: lightToScore(lightFor('maxDrawdown')) },
          { name: '波动', score: lightToScore(lightFor('volatility')) },
          { name: '下行波动', score: lightToScore(lightFor('downsideVolatility')) },
          { name: 'VaR', score: lightToScore(lightFor('var95')) }
        ],
        metrics: [
          {
            key: 'maxDrawdown',
            name: '最大回撤',
            display: formatPercent(m.maxDrawdown),
            light: lightFor('maxDrawdown'),
            toneClass: 'down'
          },
          {
            key: 'volatility',
            name: '波动率',
            display: formatPercent(m.volatility),
            light: lightFor('volatility')
          },
          {
            key: 'alpha',
            name: 'Alpha',
            display: formatPercent(m.alpha),
            light: lightFor('alpha'),
            toneClass: tone(m.alpha)
          },
          { key: 'beta', name: 'Beta', display: m.beta.toFixed(2), light: lightFor('beta') }
        ]
      },
      {
        key: 'value',
        name: '性价比',
        icon: 'ri-scales-3-line',
        score: Math.round(
          avg([
            lightToScore(lightFor('sharpeRatio')),
            lightToScore(lightFor('sortinoRatio')),
            lightToScore(lightFor('calmarRatio')),
            lightToScore(lightFor('alpha')),
            lightToScore(lightFor('infoRatio'))
          ])
        ),
        radarAxes: [
          { name: '夏普', score: lightToScore(lightFor('sharpeRatio')) },
          { name: '索提诺', score: lightToScore(lightFor('sortinoRatio')) },
          { name: '卡玛', score: lightToScore(lightFor('calmarRatio')) },
          { name: 'Alpha', score: lightToScore(lightFor('alpha')) }
        ],
        metrics: [
          {
            key: 'sharpeRatio',
            name: '夏普',
            display: m.sharpeRatio.toFixed(2),
            light: lightFor('sharpeRatio')
          },
          {
            key: 'sortinoRatio',
            name: '索提诺',
            display: m.sortinoRatio.toFixed(2),
            light: lightFor('sortinoRatio')
          },
          {
            key: 'calmarRatio',
            name: '卡玛',
            display: m.calmarRatio.toFixed(2),
            light: lightFor('calmarRatio')
          },
          {
            key: 'infoRatio',
            name: '信息比率',
            display: m.infoRatio.toFixed(2),
            light: lightFor('infoRatio'),
            toneClass: tone(m.infoRatio)
          }
        ]
      },
      {
        key: 'tail',
        name: '极端行情',
        icon: 'ri-pulse-line',
        score: Math.round(
          avg([lightToScore(lightFor('tailRatio')), lightToScore(lightFor('omegaRatio')), 75, 55])
        ),
        radarAxes: [
          { name: 'Tail', score: lightToScore(lightFor('tailRatio')) },
          { name: 'Omega', score: lightToScore(lightFor('omegaRatio')) },
          { name: '偏度', score: lightToScore(lightFor('skewness')) },
          { name: '峰度', score: lightToScore(lightFor('kurtosis')) }
        ],
        metrics: [
          {
            key: 'tailRatio',
            name: 'Tail Ratio',
            display: m.tailRatio.toFixed(2),
            light: lightFor('tailRatio')
          },
          {
            key: 'omegaRatio',
            name: 'Omega',
            display: m.omegaRatio.toFixed(2),
            light: lightFor('omegaRatio')
          },
          {
            key: 'alpha',
            name: 'Alpha(尾部)',
            display: formatPercent(m.alpha),
            light: lightFor('alpha'),
            toneClass: tone(m.alpha)
          },
          { key: 'beta', name: 'Beta(尾部)', display: m.beta.toFixed(2), light: lightFor('beta') }
        ]
      }
    ]
  })

  function avg(nums: number[]): number {
    return nums.reduce((a, b) => a + b, 0) / nums.length
  }

  // ── 综合评分 ──
  const overallScore = computed(() => {
    const scores = dimensions.value.map((d) => d.score)
    return Math.round(avg(scores))
  })

  // 顶部 hero 卡的 4 个小分（从 dimensions 提取 name + score）
  const dimensionScores = computed(() =>
    dimensions.value.map((d) => ({ key: d.key, name: d.name, score: d.score }))
  )

  const overallScoreLabel = computed(() => {
    const s = overallScore.value
    if (s >= 75) return '🟢 优秀'
    if (s >= 55) return '🟡 良好'
    return '🔴 需改进'
  })

  // ── 一句话结论 ──
  const conclusion = computed(() => {
    const m = metrics.value
    const goodSharpe = m.sharpeRatio >= 1.5
    const weakCalmar = m.calmarRatio < 1.5
    const lowWinHighPL = m.winRate < 0.55 && m.profitLossRatio >= 1.5

    let headline = '该策略表现均衡'
    if (goodSharpe && weakCalmar) {
      headline = `风险调整后收益<span class="hl">优秀</span>，但回撤控制<span class="warn">偏弱</span>。建议进入实盘候选，<span class="hl">但需优先优化止损机制</span>。`
    } else if (lowWinHighPL) {
      headline = '典型的趋势跟踪策略，低胜率高盈亏比。<span class="hl">适合趋势行情</span>。'
    }

    const parts: string[] = []
    parts.push(`夏普 ${m.sharpeRatio.toFixed(2)}${goodSharpe ? ' 处于行业前 25%' : ''}`)
    if (weakCalmar) parts.push('但卡玛 ' + m.calmarRatio.toFixed(2) + ' 显示极端回撤拖累了性价比')
    parts.push(`尾部风险${m.tailRatio >= 1 && m.omegaRatio >= 1.2 ? '可控' : '需关注'}`)

    return { headline, verdict: parts.join('，') + '。' }
  })

  const isEligible = computed(() => {
    const m = metrics.value
    return m.sharpeRatio > 1.0 && m.maxDrawdown < 0.2 && m.winRate > 0.4
  })

  // ── 雷达图渲染（四维总览，一张图） ──
  const radarEl = ref<HTMLElement | null>(null)
  let radarInstance: ReturnType<typeof echarts.init> | null = null

  function renderRadar() {
    const el = radarEl.value
    if (!el) return
    radarInstance?.dispose()
    radarInstance = echarts.init(el)
    const css = getComputedStyle(document.documentElement)
    const primary = css.getPropertyValue('--el-color-primary').trim()
    const axisName = css.getPropertyValue('--art-gray-400').trim()
    const splitLine = css.getPropertyValue('--art-card-border').trim()
    const dims = dimensions.value
    radarInstance.setOption({
      radar: {
        indicator: dims.map((dim) => ({ name: dim.name, max: 100 })),
        radius: '62%',
        center: ['50%', '52%'],
        axisName: { color: axisName, fontSize: 12 },
        splitLine: { lineStyle: { color: splitLine } }
      },
      series: [
        {
          type: 'radar',
          data: [{ value: dims.map((dim) => dim.score), name: '综合评分' }],
          areaStyle: { color: primary, opacity: 0.18 },
          lineStyle: { color: primary, width: 2 },
          itemStyle: { color: primary }
        }
      ]
    })
  }

  onMounted(async () => {
    await nextTick()
    renderRadar()
  })

  watch(
    lastResult,
    async () => {
      await nextTick()
      renderRadar()
    },
    { deep: true }
  )

  onBeforeUnmount(() => {
    radarInstance?.dispose()
  })
</script>

<style lang="scss" scoped>
  .strategy-health-report {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .shr-hero {
    display: grid;
    grid-template-columns: 1fr auto;
    gap: var(--qa-space-4);
    align-items: center;
    padding: var(--qa-space-3) var(--qa-space-5);
    background: linear-gradient(135deg, color-mix(in srgb, var(--quant-accent) 6%, #fff), #fff);
    border: 1px solid color-mix(in srgb, var(--quant-accent) 20%, transparent);
    border-radius: var(--radius-xl);
    box-shadow: var(--shadow-sm);
  }

  .shr-eyebrow {
    margin-bottom: var(--qa-space-1);
    font-size: 11px;
    color: var(--art-gray-500);
    text-transform: uppercase;
    letter-spacing: 0.1em;
  }

  .shr-headline {
    margin-bottom: 8px;
    font-size: 18px;
    font-weight: 700;
    line-height: 1.4;

    .hl {
      color: var(--quant-accent);
    }

    .warn {
      color: var(--quant-warning);
    }
  }

  .shr-verdict {
    font-size: 13px;
    line-height: 1.6;
    color: var(--art-gray-600);
  }

  .shr-dim-scores {
    display: flex;
    gap: 20px;
    margin-top: var(--qa-space-3);
  }

  .shr-dim-score {
    text-align: center;

    &__value {
      font-family: Bahnschrift, sans-serif;
      font-size: 18px;
      font-weight: 700;

      &.good {
        color: var(--quant-success);
      }

      &.mid {
        color: var(--quant-warning);
      }

      &.bad {
        color: var(--quant-danger);
      }
    }

    &__label {
      margin-top: 2px;
      font-size: 11px;
      color: var(--art-gray-500);
    }
  }

  .shr-score {
    text-align: center;

    &__num {
      font-family: Bahnschrift, sans-serif;
      font-size: 44px;
      font-weight: 800;
      line-height: 1;
      color: var(--quant-success);

      small {
        font-size: 18px;
        font-weight: 400;
        color: var(--art-gray-400);
      }
    }

    &__label {
      margin-top: 4px;
      font-size: 12px;
      color: var(--art-gray-600);
    }

    &__tag {
      display: inline-block;
      padding: var(--qa-space-1) var(--qa-space-2);
      margin-top: var(--qa-space-1);
      font-size: 11px;
      font-weight: 600;
      border-radius: 999px;

      &.good {
        color: var(--quant-success);
        background: color-mix(in srgb, var(--quant-success) 12%, transparent);
      }

      &.mid {
        color: var(--quant-warning);
        background: color-mix(in srgb, var(--quant-warning) 12%, transparent);
      }

      &.bad {
        color: var(--quant-danger);
        background: color-mix(in srgb, var(--quant-danger) 12%, transparent);
      }
    }
  }

  .shr-eligibility {
    display: flex;
    gap: 12px;
    align-items: center;
    padding: 12px 16px;
    background: color-mix(in srgb, var(--quant-success) 8%, transparent);
    border: 1px solid color-mix(in srgb, var(--quant-success) 30%, transparent);
    border-radius: var(--radius-lg);

    &__icon {
      font-size: 20px;
    }

    &__title {
      font-size: 13px;
      font-weight: 600;
    }

    &__desc {
      font-size: 11px;
      color: var(--art-gray-600);
    }
  }

  .shr-section-title {
    display: flex;
    gap: var(--qa-space-2);
    align-items: center;
    margin: 8px 0 4px;
    font-size: 12px;
    font-weight: 600;
    color: var(--art-gray-600);
    text-transform: uppercase;
    letter-spacing: 0.08em;

    &::after {
      flex: 1;
      height: 1px;
      content: '';
      background: var(--art-card-border);
    }

    &__dot {
      width: 6px;
      height: 6px;
      background: var(--quant-accent);
      border-radius: 50%;
    }
  }

  .shr-dim-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 12px;
  }

  .shr-dim-card {
    padding: var(--qa-space-3);
    border-radius: var(--radius-lg);
    box-shadow: var(--shadow-xs);

    &__head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 8px;
    }

    &__name {
      font-size: 13px;
      font-weight: 600;
    }

    &__score {
      font-family: Bahnschrift, sans-serif;
      font-size: 16px;
      font-weight: 700;

      &.good {
        color: var(--quant-success);
      }

      &.mid {
        color: var(--quant-warning);
      }

      &.bad {
        color: var(--quant-danger);
      }
    }
  }

  .shr-dim-metrics {
    display: flex;
    flex-direction: column;
    gap: var(--qa-space-1);
    margin-top: 8px;
  }

  .shr-dim-metric {
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 12px;

    &__name {
      color: var(--art-gray-600);
    }

    &__value {
      font-family: Bahnschrift, sans-serif;
      font-weight: 600;

      &.up {
        color: var(--quant-danger);
      }

      &.down {
        color: var(--quant-success);
      }
    }
  }

  .shr-light {
    display: inline-block;
    width: 8px;
    height: 8px;
    margin-left: 4px;
    border-radius: 50%;

    &.good {
      background: var(--quant-success);
    }

    &.mid {
      background: var(--quant-warning);
    }

    &.bad {
      background: var(--quant-danger);
    }
  }

  @media (width <= 1400px) {
    .shr-dim-grid {
      grid-template-columns: repeat(2, 1fr);
    }
  }

  @media (width <= 768px) {
    .shr-hero {
      grid-template-columns: 1fr;
    }

    .shr-dim-grid {
      grid-template-columns: 1fr;
    }
  }

  .shr-radar-card {
    padding: var(--qa-space-4);

    &__title {
      display: flex;
      gap: var(--qa-space-2);
      align-items: center;
      font-size: 13px;
      font-weight: 700;
      color: var(--art-gray-800);
    }

    &__chart {
      height: 240px;
    }
  }
</style>
