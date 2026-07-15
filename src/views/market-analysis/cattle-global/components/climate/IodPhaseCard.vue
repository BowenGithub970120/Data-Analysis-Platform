<template>
  <el-card
    v-loading="!!loading"
    :class="['iod-phase-card', `iod-phase-card--${cardTheme}`]"
    shadow="hover"
  >
    <!-- 头部：相位名 + 相位tag + 活动季tag -->
    <div class="iod-phase-card__header">
      <span class="iod-phase-card__phase-label">{{ phaseLabel }}</span>
      <el-tag v-if="diagnosis" :type="phaseTagType" size="small" effect="dark">{{
        phaseBadge
      }}</el-tag>
      <el-tag v-if="diagnosis?.isActiveSeason" size="small" effect="plain" type="warning"
        >活动季</el-tag
      >
    </div>

    <!-- 指标区：grid 2列 -->
    <div v-if="diagnosis" class="iod-phase-card__metrics">
      <div class="iod-phase-card__metric-card">
        <span class="iod-phase-card__metric-label">IOD 指数</span>
        <span class="iod-phase-card__metric-value" :style="{ color: dmiColor }">{{
          formatValue(diagnosis.dmiValue)
        }}</span>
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
            <p
              ><strong>DMI（偶极子模态指数）：</strong>西印度洋（50°E-70°E,
              10°S-10°N）海温距平减去东南印度洋（90°E-110°E, 10°S-0°）海温距平。澳大利亚 BOM
              参考阈值：DMI ≥ +0.4℃ → 正 IOD（西暖东冷）；DMI ≤ −0.4℃ → 负 IOD（西冷东暖）。</p
            >
            <p
              ><strong>季节性特征：</strong>IOD
              通常在冬春季（5-6月）开始发展、夏秋季（9-11月）达到峰值，12月至次年4月受季风干扰进入"休眠期"（Off-Season），期间
              DMI 信号不可靠。</p
            >
          </div>
          <!-- 畜牧业影响 -->
          <div class="iod-phase-card__impact">
            <h4>畜牧业影响</h4>
            <p
              >正 IOD → 澳大利亚南部/东部冬春季干旱 → 小麦带降水减少 → 饲料谷物减产 →
              肉牛养殖成本攀升。负 IOD → 澳洲降水偏多 → 牧草丰产利好。正 IOD
              叠加厄尔尼诺时，澳洲干旱加剧，牛肉供应链受双重打击。</p
            >
          </div>
          <!-- 历史案例 -->
          <div class="iod-phase-card__history">
            <h4>历史案例</h4>
            <p
              >2019 年极端正 IOD（DMI 峰值 +2.0℃+，为 1997 年以来最强），在 ENSO
              中性背景下独立形成。澳大利亚遭遇严重干旱（新南威尔士州 99%
              面积处于干旱），小麦产量降至 12 年来最低（约 1,520 万吨，同比 −18%），牛群缩减约
              6%，牛肉出口价格走高。</p
            >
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
      'Positive IOD': '正 IOD',
      'Negative IOD': '负 IOD',
      Neutral: 'IOD 中性',
      'Off-Season': 'IOD 休眠'
    }
    return map[props.diagnosis.phase] ?? props.diagnosis.phase
  })
  const phaseBadge = computed(() => {
    if (!props.diagnosis) return ''
    const map: Record<string, string> = {
      'Positive IOD': '+',
      'Negative IOD': '−',
      Neutral: '中',
      'Off-Season': '休'
    }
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
      const iVal = d.dmiValue
      const iNote =
        iVal >= 0.4
          ? `当前 IOD 指数=${iVal.toFixed(2)} 虽偏高，但处于休眠期信号不可靠。`
          : iVal <= -0.4
            ? `当前 IOD 指数=${iVal.toFixed(2)} 虽偏低，但处于休眠期信号不可靠。`
            : `当前 IOD 指数=${iVal.toFixed(2)}。`
      return `⚠ 当前为 IOD 休眠期（12月至次年4月），受亚洲季风环流干扰，IOD 信号不可靠，不宜据此判断 IOD 相位。${iNote} 预计 5 月进入活动季后信号将恢复可判读性。`
    }

    const iVal = d.dmiValue
    const cons = d.consecutiveMonths
    if (iVal >= 0.8) {
      return `截至最新数据，IOD 指数=${iVal.toFixed(2)}℃，已触发强正 IOD 事件（≥+0.8℃），西印度洋显著偏暖、东南印度洋偏冷，已持续 ${cons} 个月。澳洲南部冬春季面临干旱风险，牧草和冬小麦生长受威胁。`
    }
    if (iVal >= 0.4) {
      if (cons >= 2) {
        return `截至最新数据，IOD 指数=${iVal.toFixed(2)}℃，已触发正 IOD 阈值（≥+0.4℃）且持续 ${cons} 个月，正 IOD 事件成立。西印度洋偏暖，澳洲降水偏少风险升高。`
      }
      return `截至最新数据，IOD 指数=${iVal.toFixed(2)}℃，已触及正 IOD 阈值（≥+0.4℃），但仅持续 ${cons} 个月，尚未达到事件判定标准（需持续 ≥ 2 个月）。需关注后续月份数据。`
    }
    if (iVal <= -0.8) {
      return `截至最新数据，IOD 指数=${iVal.toFixed(2)}℃，已触发强负 IOD 事件（≤−0.8℃），东南印度洋偏暖，已持续 ${cons} 个月。澳洲降水偏多预期增强，牧草生长条件有利。`
    }
    if (iVal <= -0.4) {
      if (cons >= 2) {
        return `截至最新数据，IOD 指数=${iVal.toFixed(2)}℃，已触发负 IOD 阈值（≤−0.4℃）且持续 ${cons} 个月，负 IOD 事件成立。东南印度洋偏暖，澳洲降水条件有利。`
      }
      return `截至最新数据，IOD 指数=${iVal.toFixed(2)}℃，已触及负 IOD 阈值（≤−0.4℃），但仅持续 ${cons} 个月，尚未达到事件判定标准（需持续 ≥ 2 个月）。需关注后续月份数据。`
    }
    return `截至最新数据，IOD 指数=${iVal.toFixed(2)}℃，处于 IOD 中性状态（−0.4℃ ~ +0.4℃），印度洋东西海温距平差异不显著，偶极子未形成。`
  })

  function formatValue(v: number | undefined | null): string {
    if (v == null || isNaN(v)) return '—'
    return v.toFixed(2)
  }
</script>

<style scoped>
  .iod-phase-card {
    margin-bottom: 8px;
    background: var(--card-bg, rgb(255 255 255 / 4%));
    border: 1px solid var(--border-color, rgb(255 255 255 / 6%));
    border-radius: 8px;
  }

  .iod-phase-card--positive {
    background: linear-gradient(
      135deg,
      rgb(239 68 68 / 6%) 0%,
      rgb(239 68 68 / 1%) 50%,
      var(--card-bg, rgb(255 255 255 / 4%)) 100%
    );
    border-color: rgb(239 68 68 / 20%);
  }

  .iod-phase-card--negative {
    background: linear-gradient(
      135deg,
      rgb(59 130 246 / 6%) 0%,
      rgb(59 130 246 / 1%) 50%,
      var(--card-bg, rgb(255 255 255 / 4%)) 100%
    );
    border-color: rgb(59 130 246 / 20%);
  }

  :deep(.el-card__body) {
    padding: 12px 16px;
  }

  /* ── 头部 ── */
  .iod-phase-card__header {
    display: flex;
    gap: 8px;
    align-items: center;
    margin-bottom: 12px;
  }

  .iod-phase-card__phase-label {
    font-size: 1.05rem;
    font-weight: 700;
    color: var(--text-primary, #f1f5f9);
    letter-spacing: 0.02em;
  }

  .iod-phase-card--positive .iod-phase-card__phase-label {
    color: #fca5a5;
  }

  .iod-phase-card--negative .iod-phase-card__phase-label {
    color: #93c5fd;
  }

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
    gap: 2px;
    align-items: center;
    padding: 8px 6px;
    background: rgb(255 255 255 / 3%);
    border: 1px solid var(--border-color, rgb(255 255 255 / 5%));
    border-radius: 8px;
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
    padding-top: 8px;
    margin-bottom: 8px;
    font-size: 0.78rem;
    line-height: 1.4;
    color: var(--text-secondary, #cbd5e1);
    border-top: 1px solid var(--border-color, rgb(255 255 255 / 6%));
  }

  .iod-phase-card__empty {
    font-size: 0.8rem;
    color: var(--text-muted, #9ca3af);
    text-align: center;
  }

  /* ── el-collapse 去边框透明背景 ── */
  .iod-phase-card__collapse {
    margin-top: 0;
    border: none;
  }

  .iod-phase-card__collapse :deep(.el-collapse-item__header) {
    height: 36px;
    padding: 0 4px;
    font-size: 0.82rem;
    font-weight: 600;
    line-height: 36px;
    color: var(--text-primary, #f1f5f9);
    background: transparent;
    border: none;
  }

  .iod-phase-card__collapse :deep(.el-collapse-item__wrap) {
    background: transparent;
    border: none;
  }

  .iod-phase-card__collapse :deep(.el-collapse-item__content) {
    padding: 0 4px 4px;
    font-size: 0.78rem;
    line-height: 1.55;
    color: var(--text-secondary, #cbd5e1);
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
    font-size: 0.78rem;
    line-height: 1.5;
    color: var(--text-primary, #f1f5f9);
    background: rgb(59 130 246 / 5%);
    border-left: 3px solid rgb(59 130 246 / 40%);
    border-radius: 4px;
  }

  .iod-phase-card--positive .iod-phase-card__interpretation {
    background: rgb(239 68 68 / 5%);
    border-left-color: rgb(239 68 68 / 40%);
  }

  .iod-phase-card--negative .iod-phase-card__interpretation {
    background: rgb(59 130 246 / 5%);
    border-left-color: rgb(59 130 246 / 40%);
  }
</style>
