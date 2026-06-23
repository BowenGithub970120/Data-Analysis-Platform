<template>
  <!-- ── 1. sr-library-entry 顶部统计区 ── -->
  <div class="sr-library-entry glass-card">
    <div class="sr-library-entry__copy">
      <p class="sr-library-entry__eyebrow">Strategy Research Center</p>
      <h1 class="sr-library-entry__title">策略研究</h1>
      <p class="sr-library-entry__hint">统一管理策略、编辑逻辑、设置回测参数，并进入回测验证。</p>
    </div>
    <div class="sr-library-entry__meta">
      <div class="sr-library-entry__pill">
        <i class="ri-user-star-line"></i> 我的策略 {{ mineTotal }} 个
      </div>
      <div class="sr-library-entry__pill">
        <i class="ri-cpu-line"></i> 引擎策略 {{ engineTotal }} 个
      </div>
      <div class="sr-library-entry__pill">
        <i class="ri-database-2-line"></i> 总计 {{ total }} 个策略
      </div>
      <div class="sr-library-entry__pill sr-library-entry__score">
        <i class="ri-medal-2-line"></i>
        <span class="sr-stat__label">当前评分</span>
        <strong class="sr-stat__value">{{ score }}</strong>
      </div>
      <el-button type="primary" @click="$emit('go-to-backtest')">
        <i class="ri-flask-line"></i> 进入策略回测
      </el-button>
      <el-button @click="$emit('open-library')">
        <i class="ri-layout-right-line"></i> 打开策略库
      </el-button>
    </div>
  </div>

  <!-- ── 2. 工作区状态栏 ── -->
  <div class="sr-workspace-toolbar glass-card">
    <div class="sr-workspace-toolbar__badges">
      <span class="sr-toolbar-badge" :title="statusMeta?.description">
        <i class="ri-draft-line"></i>
        {{ statusMeta?.label || '草稿' }}
      </span>
      <span v-if="draft?.advancedConfig?.useMultiTimeframe" class="sr-toolbar-badge">
        <i class="ri-time-line"></i>
        参考周期 {{ draft?.advancedConfig?.referencePeriod || '1d' }}
      </span>
      <span
        class="sr-toolbar-badge sr-toolbar-badge--action"
        @click="$emit('open-backtest-params')"
      >
        <i class="ri-settings-3-line"></i>
        回测参数：{{ btParams.startDate }} ~ {{ btParams.endDate }} · {{ btParams.period }}
      </span>
    </div>
  </div>

  <!-- ── 3. 策略洞察区 ── -->
  <div v-if="strategy" class="sr-insight-strip sr-insight-strip--spread">
    <div class="glass-card sr-insight-card">
      <div class="sr-insight-card__icon"><i class="ri-medal-line"></i></div>
      <span class="sr-insight-card__label">最近回测结论</span>
      <strong :class="evalClass">{{ conclusion }}</strong>
      <small>{{ reason }}</small>
    </div>
    <div class="glass-card sr-insight-card">
      <div class="sr-insight-card__icon"><i class="ri-flashlight-line"></i></div>
      <span class="sr-insight-card__label">因子研究关联</span>
      <strong>{{ strategy?.factorResearchLinks?.length || 0 }} 个</strong>
      <small>{{ factorSummary }}</small>
    </div>
    <div class="glass-card sr-insight-card">
      <div class="sr-insight-card__icon"><i class="ri-history-line"></i></div>
      <span class="sr-insight-card__label">最近回测 ID</span>
      <strong>{{ strategy?.latestBacktestId || '暂无' }}</strong>
      <small>策略版本：{{ strategy?.version || '-' }}</small>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type { ResearchStrategy } from '@/strategies'
  import { strategyStatusMeta } from '../utils/strategyTransformers'

  const props = defineProps<{
    mineTotal: number
    engineTotal: number
    total: number
    score: string
    strategy: ResearchStrategy | null
    draft: ResearchStrategy
    btParams: { startDate: string; endDate: string; period: string }
    versionCount: number
  }>()

  defineEmits<{
    'go-to-backtest': []
    'open-library': []
    'open-backtest-params': []
  }>()

  const statusMeta = computed(() =>
    props.draft?.status ? strategyStatusMeta(props.draft.status) : null
  )

  const conclusion = computed(() => {
    const s = props.strategy
    if (s?.latestEvaluation === 'pass') return '最近一次回测已通过门槛'
    if (s?.latestEvaluation === 'fail') return '最近一次回测未通过门槛'
    if (s?.latestEvaluation === 'warning') return '最近一次回测结果待进一步确认'
    if (s?.status === 'backtesting') return '策略正在回测中'
    return '尚无最近回测结论'
  })

  const reason = computed(
    () =>
      props.strategy?.passReason ||
      props.strategy?.failReason ||
      '完成回测后将自动生成通过/失败原因'
  )

  const evalClass = computed(() => {
    if (props.strategy?.latestEvaluation === 'pass') return 'up'
    if (props.strategy?.latestEvaluation === 'fail') return 'down'
    return ''
  })

  const factorSummary = computed(() => {
    const links = props.strategy?.factorResearchLinks || []
    if (!links.length) return '暂无因子研究反哺记录'
    return links
      .slice(0, 2)
      .map((item) => item.factorName)
      .join(' / ')
  })
</script>
