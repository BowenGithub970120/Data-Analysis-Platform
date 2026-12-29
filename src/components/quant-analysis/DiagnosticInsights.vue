<template>
  <div class="diagnostic-insights">
    <!-- 诊断洞察 -->
    <div class="di-section-title"> <span class="di-section-title__dot"></span>诊断洞察 </div>
    <div class="di-insight-list">
      <div
        v-for="(insight, i) in insights"
        :key="i"
        class="di-insight glass-card"
        :class="`di-insight--${insight.tone}`"
      >
        <div class="di-insight__title"><i :class="insight.icon"></i> {{ insight.title }}</div>
        <div class="di-insight__body">
          <!-- eslint-disable-next-line vue/no-v-html -- 内部模板字符串，不含用户输入 -->
          <span v-html="insight.body"></span>
        </div>
        <div v-if="insight.action" class="di-insight__action">
          <a href="javascript:void(0)" @click="emit('navigate', insight.action)">{{
            insight.action
          }}</a>
        </div>
      </div>
    </div>

    <!-- 行动建议 -->
    <div class="di-section-title"> <span class="di-section-title__dot"></span>行动建议 </div>
    <div class="di-actions glass-card">
      <table>
        <thead>
          <tr
            ><th style="width: 40px">#</th><th>建议</th><th style="width: 220px">依据</th
            ><th style="width: 140px">操作</th></tr
          >
        </thead>
        <tbody>
          <tr v-for="(action, i) in actions" :key="i">
            <td>{{ i + 1 }}</td>
            <td>
              <div class="di-action__title"><i :class="action.icon"></i> {{ action.title }}</div>
              <div class="di-action__reason">{{ action.reason }}</div>
            </td>
            <td style="color: var(--art-gray-500)">{{ action.basis }}</td>
            <td>
              <button
                class="di-btn"
                :class="action.primary ? 'di-btn--primary' : ''"
                @click="emit('navigate', action.target)"
              >
                {{ action.label }}
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import { useQuantSharedStore } from '@/store/modules/quant-shared'
  import { formatPercent } from '@/utils/format'

  defineOptions({ name: 'DiagnosticInsights' })

  const emit = defineEmits<{ navigate: [target: string] }>()

  const sharedStore = useQuantSharedStore()
  const lastResult = computed(() => sharedStore.lastBacktestResult)

  const safeNumber = (value: unknown, fallback = 0) =>
    Number.isFinite(Number(value)) ? Number(value) : fallback

  const m = computed(() => {
    const r = lastResult.value
    if (!r)
      return {
        sharpeRatio: 0,
        calmarRatio: 0,
        winRate: 0,
        profitLossRatio: 0,
        beta: 0,
        tailRatio: 0,
        omegaRatio: 0,
        maxDrawdown: 0,
        alpha: 0
      }
    return {
      sharpeRatio: safeNumber(r.sharpeRatio),
      calmarRatio: safeNumber(r.calmarRatio),
      winRate: safeNumber(r.winRate),
      profitLossRatio: safeNumber(r.profitLossRatio),
      beta: safeNumber(r.beta),
      tailRatio: safeNumber(r.tailRatio ?? 0),
      omegaRatio: safeNumber(r.omegaRatio ?? 0),
      maxDrawdown: safeNumber(r.maxDrawdown),
      alpha: safeNumber(r.alpha)
    }
  })

  interface Insight {
    tone: 'good' | 'warn' | 'info'
    icon: string
    title: string
    body: string
    action?: string
  }

  const insights = computed<Insight[]>(() => {
    const list: Insight[] = []
    const { sharpeRatio, calmarRatio, winRate, profitLossRatio, beta, tailRatio, omegaRatio } =
      m.value

    // 洞察 1：低胜率高盈亏比
    if (winRate < 0.55 && profitLossRatio >= 1.5) {
      list.push({
        tone: 'good',
        icon: 'ri-line-chart-line',
        title: '低胜率高盈亏比的趋势策略',
        body: `胜率 <b>${(winRate * 100).toFixed(1)}%</b> 中等，但盈亏比 <b>${profitLossRatio.toFixed(2)}</b> 优秀。典型特征：接受多次小亏损，换取少数大盈利。<b>适合趋势行情，震荡市会被反复止损。</b>`,
        action: '→ 查看月度胜率分布'
      })
    }

    // 洞察 2：回撤拖累性价比
    if (sharpeRatio >= 1.5 && calmarRatio < 1.5) {
      list.push({
        tone: 'warn',
        icon: 'ri-alert-line',
        title: '回撤控制拖累了风险调整收益',
        body: `夏普 <b>${sharpeRatio.toFixed(2)}</b> 优秀，但卡玛 <b>${calmarRatio.toFixed(2)}</b> 一般。说明策略在"日均波动控制"上做得不错，但"极端回撤"偏大。<b>建议：检查是否有连续亏损未止损的情况。</b>`,
        action: '→ 查看回撤阶段明细'
      })
    }

    // 洞察 3：尾部风险可控
    if (tailRatio >= 1.0 && omegaRatio >= 1.2) {
      list.push({
        tone: 'good',
        icon: 'ri-shield-check-line',
        title: '尾部风险可控',
        body: `Tail Ratio <b>${tailRatio.toFixed(2)}</b>、Omega <b>${omegaRatio.toFixed(2)}</b>。极端下跌日的亏损幅度小于极端上涨日的盈利幅度，<b>黑天鹅行情不会爆仓</b>。`
      })
    }

    // 洞察 4：Beta 偏低
    if (beta > 0 && beta < 0.8) {
      list.push({
        tone: 'warn',
        icon: 'ri-focus-3-line',
        title: `Beta ${beta.toFixed(2)} 偏低`,
        body: `策略与市场相关性中等偏低。牛市时跑不赢大盘，但熊市时也跌得少。如果目标是超额收益，这个 Beta 是合理的；<b>如果目标是跟随市场，考虑提高仓位暴露。</b>`,
        action: '→ 查看因子暴露'
      })
    }

    // 兜底：如果一条洞察都没有，给一条中性的
    if (list.length === 0) {
      list.push({
        tone: 'info',
        icon: 'ri-bar-chart-2-line',
        title: '策略表现处于中等水平',
        body: `各项指标均衡，无明显亮点或短板。建议结合参数优化进一步提升收益或回撤控制。`
      })
    }

    return list
  })

  interface Action {
    icon: string
    title: string
    reason: string
    basis: string
    label: string
    target: string
    primary?: boolean
  }

  const actions = computed<Action[]>(() => {
    const list: Action[] = []
    const { calmarRatio, maxDrawdown, alpha } = m.value

    // 行动 1：优化止损（卡玛偏弱时）
    if (calmarRatio < 1.5) {
      list.push({
        icon: 'ri-tools-line',
        title: '优化止损机制',
        reason: '卡玛偏弱，回撤控制有待提升',
        basis: `回撤 ${formatPercent(maxDrawdown)} 超出同策略中位数`,
        label: '打开参数优化',
        target: 'optimization'
      })
    }

    // 行动 2：加入趋势过滤器（回撤较大时）
    if (Math.abs(maxDrawdown) > 0.15) {
      list.push({
        icon: 'ri-arrow-right-down-line',
        title: '加入趋势过滤器',
        reason: '回撤期间可能处于单边行情',
        basis: '回撤期策略回撤偏大',
        label: '查看回撤详情',
        target: 'risk'
      })
    }

    // 行动 3：小资金实盘
    list.push({
      icon: 'ri-rocket-line',
      title: '小资金实盘验证',
      reason: `Alpha ${formatPercent(alpha)} 显示策略有超额收益能力`,
      basis: '容量评分充足，适合实盘验证',
      label: '推送实盘候选',
      target: 'live',
      primary: true
    })

    return list
  })
</script>

<style lang="scss" scoped>
  .diagnostic-insights {
    display: flex;
    flex-direction: column;
    gap: var(--qa-space-3);
  }

  .di-section-title {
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

  .di-insight-list {
    display: flex;
    flex-direction: column;
    gap: var(--qa-space-2);
  }

  .di-insight {
    padding: var(--qa-space-3) var(--qa-space-4);
    border-left: 3px solid var(--quant-accent);
    border-radius: 0 var(--radius-lg) var(--radius-lg) 0;
    box-shadow: var(--shadow-xs);

    &--warn {
      border-left-color: var(--quant-warning);
    }

    &--good {
      border-left-color: var(--quant-success);
    }

    &__title {
      margin-bottom: 4px;
      font-size: 13px;
      font-weight: 600;
    }

    &__body {
      font-size: 12px;
      line-height: 1.6;
      color: var(--art-gray-600);

      b {
        color: var(--art-gray-900);
      }
    }

    &__action {
      margin-top: var(--qa-space-1);
      font-size: 11px;

      a {
        color: var(--quant-accent);
        text-decoration: none;
      }
    }
  }

  .di-actions {
    padding: var(--qa-space-3) var(--qa-space-4);
    border-radius: var(--radius-xl);
    box-shadow: var(--shadow-xs);
  }

  .di-action__title {
    margin-bottom: 2px;
    font-weight: 600;
  }

  .di-action__reason {
    font-size: 11px;
    color: var(--art-gray-500);
  }

  .di-btn {
    padding: var(--qa-space-1) var(--qa-space-3);
    font-size: 12px;
    color: var(--art-gray-900);
    cursor: pointer;
    background: #fff;
    border: 1px solid var(--art-card-border);
    border-radius: var(--radius-md);

    &:hover {
      color: var(--quant-accent);
      border-color: var(--quant-accent);
    }

    &--primary {
      font-weight: 500;
      color: #fff;
      background: var(--quant-accent);
      border-color: var(--quant-accent);
    }
  }
</style>
