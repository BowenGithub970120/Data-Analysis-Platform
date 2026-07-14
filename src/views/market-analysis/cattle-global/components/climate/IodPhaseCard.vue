<template>
  <el-card
    v-loading="!!loading"
    :class="['iod-phase-card', `iod-phase-card--${cardTheme}`]"
    shadow="hover"
  >
    <!-- 头部：相位名 + 相位tag + 活动季tag -->
    <div class="iod-phase-card__header">
      <span class="iod-phase-card__phase-label">{{ phaseLabel }}</span>
      <el-tag v-if="diagnosis" :type="phaseTagType" size="small" effect="dark">{{ phaseBadge }}</el-tag>
      <el-tag v-if="diagnosis?.isActiveSeason" size="small" effect="plain" type="warning">活动季</el-tag>
    </div>

    <!-- 指标区：grid 2列 -->
    <div v-if="diagnosis" class="iod-phase-card__metrics">
      <div class="iod-phase-card__metric-card">
        <span class="iod-phase-card__metric-label">DMI 值</span>
        <span class="iod-phase-card__metric-value" :style="{ color: dmiColor }">{{ formatValue(diagnosis.dmiValue) }}</span>
        <span class="iod-phase-card__metric-unit">℃</span>
      </div>
      <div class="iod-phase-card__metric-card">
        <span class="iod-phase-card__metric-label">持续月数</span>
        <span class="iod-phase-card__metric-value">{{ diagnosis.consecutiveMonths }}</span>
        <span class="iod-phase-card__metric-unit">个月</span>
      </div>
    </div>

    <!-- 诊断摘要一行 -->
    <div v-if="diagnosis" class="iod-phase-card__summary">{{ diagnosis.summary }}</div>

    <!-- 指标解读：el-collapse 可折叠（默认展开） -->
    <el-collapse v-if="diagnosis" v-model="interpretationOpen" class="iod-phase-card__collapse">
      <el-collapse-item title="📖 指标解读" name="interpretation">
        <div class="iod-phase-card__knowledge">
          <!-- 当前状态解读（左边框高亮块） -->
          <div class="iod-phase-card__interpretation">
            <strong>当前状态解读：</strong>{{ currentInterpretation }}
          </div>
          <!-- 科学原理 -->
          <div class="iod-phase-card__science">
            <h4>科学原理</h4>
            <p><strong>DMI（偶极子模态指数）：</strong>西印度洋（50°E-70°E, 10°S-10°N）海温距平减去东南印度洋（90°E-110°E, 10°S-0°）海温距平。澳大利亚 BOM 参考阈值：DMI ≥ +0.4℃ → 正 IOD（西暖东冷）；DMI ≤ −0.4℃ → 负 IOD（西冷东暖）。</p>
            <p><strong>季节性特征：</strong>IOD 通常在冬春季（5-6月）开始发展、夏秋季（9-11月）达到峰值，12月至次年4月受季风干扰进入"休眠期"（Off-Season），期间 DMI 信号不可靠。</p>
          </div>
          <!-- 畜牧业影响 -->
          <div class="iod-phase-card__impact">
            <h4>畜牧业影响</h4>
            <p>正 IOD → 澳大利亚南部/东部冬春季干旱 → 小麦带降水减少 → 饲料谷物减产 → 肉牛养殖成本攀升。负 IOD → 澳洲降水偏多 → 牧草丰产利好。正 IOD 叠加厄尔尼诺时，澳洲干旱加剧，牛肉供应链受双重打击。</p>
          </div>
          <!-- 历史案例 -->
          <div class="iod-phase-card__history">
            <h4>历史案例</h4>
            <p>2019 年极强正 IOD（DMI 峰值 +2.1℃），在 ENSO 中性背景下独立形成，导致澳大利亚遭遇百年大旱，小麦产量骤降 40%，肉牛存栏大幅下降，全球牛肉价格随之走高。</p>
          </div>
        </div>
      </el-collapse-item>
    </el-collapse>

    <div v-else-if="!loading" class="iod-phase-card__empty">暂无 IOD 数据</div>
  </el-card>
</template>

<script setup lang="ts">
defineOptions({ name: 'IodPhaseCard' })

import { computed, ref } from 'vue'
import type { IodDiagnosis } from '@/utils/cattle-global/climate-aggregator'

const props = defineProps<{
  diagnosis: IodDiagnosis | null
  loading?: boolean
}>()

// el-collapse 展开状态（默认展开）
const interpretationOpen = ref(['interpretation'])

const phaseLabel = computed(() => {
  if (!props.diagnosis) return '—'
  const map: Record<string, string> = {
    'Positive IOD': '正 IOD', 'Negative IOD': '负 IOD',
    'Neutral': 'IOD 中性', 'Off-Season': 'IOD 休眠'
  }
  return map[props.diagnosis.phase] ?? props.diagnosis.phase
})
const phaseBadge = computed(() => {
  if (!props.diagnosis) return ''
  const map: Record<string, string> = { 'Positive IOD': '+', 'Negative IOD': '−', 'Neutral': '中', 'Off-Season': '休' }
  return map[props.diagnosis.phase] ?? ''
})
const cardTheme = computed(() => {
  if (!props.diagnosis) return 'neutral'
  if (props.diagnosis.phase === 'Positive IOD') return 'positive'
  if (props.diagnosis.phase === 'Negative IOD') return 'negative'
  if (props.diagnosis.phase === 'Off-Season') return 'offseason'
  return 'neutral'
})
const phaseTagType = computed(() => {
  if (!props.diagnosis) return 'info'
  if (props.diagnosis.phase === 'Positive IOD') return 'danger'
  if (props.diagnosis.phase === 'Negative IOD') return 'primary'
  return 'info'
})
const dmiColor = computed(() => {
  const v = props.diagnosis?.dmiValue ?? 0
  if (v >= 0.4) return 'var(--art-error, #ef4444)'
  if (v <= -0.4) return '#3b82f6'
  return 'var(--text-muted, #9ca3af)'
})

const currentInterpretation = computed(() => {
  const d = props.diagnosis
  if (!d) return '暂无 IOD 诊断数据'

  if (!d.isActiveSeason) {
    const dmi = d.dmiValue
    const dmiNote = dmi >= 0.4 ? `当前 DMI=${dmi.toFixed(2)} 虽偏高，但处于休眠期信号不可靠。` :
      dmi <= -0.4 ? `当前 DMI=${dmi.toFixed(2)} 虽偏低，但处于休眠期信号不可靠。` :
      `当前 DMI=${dmi.toFixed(2)}。`
    return `⚠ 当前为 IOD 休眠期（12月至次年4月），受亚洲季风环流干扰，DMI 信号不可靠，不宜据此判断 IOD 相位。${dmiNote} 预计 5 月进入活动季后信号将恢复可判读性。`
  }

  const dmi = d.dmiValue
  const cons = d.consecutiveMonths
  if (dmi >= 0.8) {
    return `截至最新数据，DMI=${dmi.toFixed(2)}℃，已触发强正 IOD 事件（≥+0.8℃），西印度洋显著偏暖、东南印度洋偏冷，已持续 ${cons} 个月。澳洲南部冬春季面临干旱风险，牧草和冬小麦生长受威胁。`
  }
  if (dmi >= 0.4) {
    if (cons >= 2) {
      return `截至最新数据，DMI=${dmi.toFixed(2)}℃，已触发正 IOD 阈值（≥+0.4℃）且持续 ${cons} 个月，正 IOD 事件成立。西印度洋偏暖，澳洲降水偏少风险升高。`
    }
    return `截至最新数据，DMI=${dmi.toFixed(2)}℃，已触及正 IOD 阈值（≥+0.4℃），但仅持续 ${cons} 个月，尚未达到事件判定标准（需持续 ≥ 2 个月）。需关注后续月份数据。`
  }
  if (dmi <= -0.8) {
    return `截至最新数据，DMI=${dmi.toFixed(2)}℃，已触发强负 IOD 事件（≤−0.8℃），东南印度洋偏暖，已持续 ${cons} 个月。澳洲降水偏多预期增强，牧草生长条件有利。`
  }
  if (dmi <= -0.4) {
    if (cons >= 2) {
      return `截至最新数据，DMI=${dmi.toFixed(2)}℃，已触发负 IOD 阈值（≤−0.4℃）且持续 ${cons} 个月，负 IOD 事件成立。东南印度洋偏暖，澳洲降水条件有利。`
    }
    return `截至最新数据，DMI=${dmi.toFixed(2)}℃，已触及负 IOD 阈值（≤−0.4℃），但仅持续 ${cons} 个月，尚未达到事件判定标准（需持续 ≥ 2 个月）。需关注后续月份数据。`
  }
  return `截至最新数据，DMI=${dmi.toFixed(2)}℃，处于 IOD 中性状态（−0.4℃ ~ +0.4℃），印度洋东西海温距平差异不显著，偶极子未形成。`
})

function formatValue(v: number | undefined | null): string {
  if (v == null || isNaN(v)) return '—'
  return v.toFixed(2)
}
</script>

<style scoped>
.iod-phase-card {
  margin-bottom: 8px;
  border-radius: 8px;
  background: var(--card-bg, rgba(255, 255, 255, 0.04));
  border: 1px solid var(--border-color, rgba(255, 255, 255, 0.06));
}
.iod-phase-card--positive {
  border-color: rgba(239, 68, 68, 0.2);
  background: linear-gradient(135deg, rgba(239, 68, 68, 0.06) 0%, rgba(239, 68, 68, 0.01) 50%, var(--card-bg, rgba(255, 255, 255, 0.04)) 100%);
}
.iod-phase-card--negative {
  border-color: rgba(59, 130, 246, 0.2);
  background: linear-gradient(135deg, rgba(59, 130, 246, 0.06) 0%, rgba(59, 130, 246, 0.01) 50%, var(--card-bg, rgba(255, 255, 255, 0.04)) 100%);
}

:deep(.el-card__body) {
  padding: 12px 16px;
}

/* ── 头部 ── */
.iod-phase-card__header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
}
.iod-phase-card__phase-label {
  font-size: 1.05rem;
  font-weight: 700;
  letter-spacing: 0.02em;
  color: var(--text-primary, #f1f5f9);
}
.iod-phase-card--positive .iod-phase-card__phase-label { color: #fca5a5; }
.iod-phase-card--negative .iod-phase-card__phase-label { color: #93c5fd; }

/* ── 指标区：grid 2列 ── */
.iod-phase-card__metrics {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 8px;
  margin-bottom: 12px;
}
.iod-phase-card__metric-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  padding: 8px 6px;
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.03);
  border: 1px solid var(--border-color, rgba(255, 255, 255, 0.05));
}
.iod-phase-card__metric-label {
  font-size: 0.68rem;
  font-weight: 600;
  color: var(--text-muted, #9ca3af);
}
.iod-phase-card__metric-value {
  font-size: 1.1rem;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  line-height: 1.2;
}
.iod-phase-card__metric-unit {
  font-size: 0.65rem;
  color: var(--text-muted, #9ca3af);
}

/* ── 诊断摘要 ── */
.iod-phase-card__summary {
  font-size: 0.78rem;
  line-height: 1.4;
  color: var(--text-secondary, #cbd5e1);
  padding-top: 8px;
  border-top: 1px solid var(--border-color, rgba(255, 255, 255, 0.06));
  margin-bottom: 8px;
}

.iod-phase-card__empty {
  text-align: center;
  color: var(--text-muted, #9ca3af);
  font-size: 0.8rem;
}

/* ── el-collapse 去边框透明背景 ── */
.iod-phase-card__collapse {
  margin-top: 0;
  border: none;
}
.iod-phase-card__collapse :deep(.el-collapse-item__header) {
  height: 36px;
  line-height: 36px;
  font-size: 0.82rem;
  font-weight: 600;
  color: var(--text-primary, #f1f5f9);
  background: transparent;
  border: none;
  padding: 0 4px;
}
.iod-phase-card__collapse :deep(.el-collapse-item__wrap) {
  background: transparent;
  border: none;
}
.iod-phase-card__collapse :deep(.el-collapse-item__content) {
  padding: 0 4px 4px;
  color: var(--text-secondary, #cbd5e1);
  font-size: 0.78rem;
  line-height: 1.55;
}

/* ── 解读区内部 ── */
.iod-phase-card__knowledge {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.iod-phase-card__knowledge h4 {
  margin: 0 0 4px;
  font-size: 0.8rem;
  font-weight: 600;
  color: var(--text-primary, #f1f5f9);
}
.iod-phase-card__knowledge p {
  margin: 0 0 3px;
}
.iod-phase-card__interpretation {
  padding: 8px 12px;
  border-radius: 4px;
  background: rgba(59, 130, 246, 0.05);
  border-left: 3px solid rgba(59, 130, 246, 0.4);
  font-size: 0.78rem;
  line-height: 1.5;
  color: var(--text-primary, #f1f5f9);
}
.iod-phase-card--positive .iod-phase-card__interpretation {
  background: rgba(239, 68, 68, 0.05);
  border-left-color: rgba(239, 68, 68, 0.4);
}
.iod-phase-card--negative .iod-phase-card__interpretation {
  background: rgba(59, 130, 246, 0.05);
  border-left-color: rgba(59, 130, 246, 0.4);
}
</style>
