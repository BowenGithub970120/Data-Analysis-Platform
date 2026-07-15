<template>
  <el-card
    v-loading="!!loading"
    :class="['enso-phase-card', `enso-phase-card--${cardTheme}`]"
    shadow="hover"
  >
    <!-- 头部：相位名称 + 强度tag + NOAA tag -->
    <div class="enso-phase-card__header">
      <span class="enso-phase-card__phase-label">{{ phaseLabel }}</span>
      <el-tag v-if="diagnosis?.strength" :type="strengthTagType" size="small" effect="dark">
        {{ strengthLabel }}
      </el-tag>
      <el-tag v-if="diagnosis" :type="phaseTagType" size="small">NOAA</el-tag>
    </div>

    <!-- 指标区：grid 三列小卡片 -->
    <div class="enso-phase-card__metrics">
      <div class="enso-phase-card__metric-card">
        <span class="enso-phase-card__metric-label">ONI</span>
        <span class="enso-phase-card__metric-value" :style="{ color: oniColor }">{{
          formatValue(diagnosis?.oniValue)
        }}</span>
        <span class="enso-phase-card__metric-sub">{{ oniQuartersText }}</span>
      </div>
      <div class="enso-phase-card__metric-card">
        <span class="enso-phase-card__metric-label">RONI</span>
        <span class="enso-phase-card__metric-value" :style="{ color: roniColor }">{{
          formatValue(diagnosis?.roniValue)
        }}</span>
        <span class="enso-phase-card__metric-sub">{{ roniQuartersText }}</span>
      </div>
      <div class="enso-phase-card__metric-card">
        <span class="enso-phase-card__metric-label">SOI</span>
        <span class="enso-phase-card__metric-value" :style="{ color: soiColor }">{{
          formatValue(diagnosis?.soiValue)
        }}</span>
        <span class="enso-phase-card__metric-sub">{{ soiTrendIcon }}</span>
      </div>
      <div class="enso-phase-card__metric-card">
        <span class="enso-phase-card__metric-label">MEI</span>
        <span class="enso-phase-card__metric-value" :style="{ color: meiColor }">{{
          formatValue(diagnosis?.meiValue)
        }}</span>
        <span class="enso-phase-card__metric-sub">{{ meiTrendIcon }}</span>
      </div>
    </div>

    <!-- 底部：验证信息紧凑一行 -->
    <div v-if="diagnosis" class="enso-phase-card__footer">
      <el-tag :type="verificationTagType" size="small" effect="plain">
        <template v-if="diagnosis.verification === 'consistent'">✓ NOAA/BOM 一致</template>
        <template v-else-if="diagnosis.verification === 'divergent'"
          >⚠ BOM: {{ bomPhaseLabel }}</template
        >
        <template v-else>均为中性</template>
      </el-tag>
      <span class="enso-phase-card__summary">{{ diagnosis.summary }}</span>
    </div>

    <!-- 指标解读：el-collapse 可折叠（默认展开） -->
    <el-collapse v-if="diagnosis" v-model="interpretationOpen" class="enso-phase-card__collapse">
      <el-collapse-item title="📖 指标解读" name="interpretation">
        <div class="enso-phase-card__knowledge">
          <!-- 当前状态解读（左边框高亮块） -->
          <div class="enso-phase-card__interpretation">
            <strong>当前状态解读：</strong>{{ currentInterpretation }}
          </div>
          <!-- 科学原理 -->
          <div class="enso-phase-card__science">
            <h4>科学原理</h4>
            <p
              ><strong>ONI（海洋尼诺指数）：</strong>基于 Niño-3.4 区域（5°N-5°S,
              120°W-170°W）海表温度距平的三个月滑动平均值。NOAA/CPC 判定标准：ONI ≥ +0.5℃ 持续 5
              个重叠季节 → 厄尔尼诺；ONI ≤ −0.5℃ → 拉尼娜。澳大利亚 BOM 使用 +0.8℃ / −0.8℃
              更严格阈值，因此 BOM 判定通常滞后于 NOAA。</p
            >
            <p
              ><strong>SOI（南方涛动指数）：</strong>塔希提与达尔文气压差标准化值，反映大气对 ENSO
              的响应。SOI &lt; −7 持续 → 厄尔尼诺大气耦合确认；SOI &gt; +7 → 拉尼娜。</p
            >
            <p
              ><strong>MEI（多变量ENSO指数）：</strong>整合海平面气压、纬向/经向风、SST、OLR
              五变量的综合指数，比 ONI 更全面反映海洋-大气耦合状态。</p
            >
          </div>
          <!-- 畜牧业影响 -->
          <div class="enso-phase-card__impact">
            <h4>畜牧业影响</h4>
            <p
              >厄尔尼诺 → 澳大利亚东部/东南亚干旱 → 牧草减产 → 饲料成本上升 →
              肉牛出栏加速（短期供给增加后收紧）→ 中长期牛肉供给收缩。拉尼娜 → 澳洲降水偏多 →
              牧草丰产 → 养殖成本下降，但洪涝风险增加。</p
            >
          </div>
          <!-- 历史案例 -->
          <div class="enso-phase-card__history">
            <h4>历史案例</h4>
            <p
              >1997-98 超强厄尔尼诺：ONI 峰值 +2.4℃，澳大利亚东部严重干旱，牛肉产量下降
              8%，全球饲料价格飙升。2015-16 超强厄尔尼诺：ONI 峰值
              +2.6℃，东南亚干旱导致棕榈油/饲料原料价格大涨，澳洲肉牛存栏降至 20 年低点。</p
            >
          </div>
        </div>
      </el-collapse-item>
    </el-collapse>

    <div v-else-if="!loading" class="enso-phase-card__empty">暂无 ENSO 诊断数据</div>
  </el-card>
</template>

<script setup lang="ts">
  defineOptions({ name: 'EnsoPhaseCard' })

  import { computed, ref } from 'vue'
  import type { EnsoDiagnosis } from '@/types/cattle-global'

  const props = defineProps<{
    diagnosis: EnsoDiagnosis | null
    loading?: boolean
  }>()

  // el-collapse 展开状态（默认展开）
  const interpretationOpen = ref(['interpretation'])

  const phaseLabel = computed(() => {
    if (!props.diagnosis) return '—'
    const map: Record<string, string> = {
      'El Niño': 'El Niño 厄尔尼诺',
      'La Niña': 'La Niña 拉尼娜',
      Neutral: 'Neutral 中性'
    }
    return map[props.diagnosis.phase] ?? props.diagnosis.phase
  })

  const strengthLabel = computed(() => {
    if (!props.diagnosis?.strength) return ''
    const map: Record<string, string> = {
      Weak: '弱',
      Moderate: '中等',
      Strong: '强',
      'Very Strong': '很强',
      Super: '超强'
    }
    return map[props.diagnosis.strength] ?? props.diagnosis.strength
  })

  const bomPhaseLabel = computed(() => {
    if (!props.diagnosis) return ''
    const map: Record<string, string> = {
      'El Niño': '厄尔尼诺',
      'La Niña': '拉尼娜',
      Neutral: '中性'
    }
    return map[props.diagnosis.bomPhase] ?? props.diagnosis.bomPhase
  })

  const oniQuartersText = computed(() =>
    props.diagnosis ? `连续 ${props.diagnosis.oniQuarters} 季` : ''
  )
  const roniQuartersText = computed(() =>
    props.diagnosis ? `连续 ${props.diagnosis.roniQuarters} 季` : ''
  )

  const cardTheme = computed(() => {
    if (!props.diagnosis) return 'neutral'
    if (props.diagnosis.phase === 'El Niño') return 'elnino'
    if (props.diagnosis.phase === 'La Niña') return 'lanina'
    return 'neutral'
  })

  const oniColor = computed(() => {
    const v = props.diagnosis?.oniValue ?? 0
    if (v >= 0.5) return 'var(--art-error, #ef4444)'
    if (v <= -0.5) return '#3b82f6'
    return 'var(--text-muted, #9ca3af)'
  })
  const roniColor = computed(() => {
    const v = props.diagnosis?.roniValue ?? 0
    if (v >= 0.5) return 'var(--art-error, #ef4444)'
    if (v <= -0.5) return '#3b82f6'
    return 'var(--text-muted, #9ca3af)'
  })
  const soiColor = computed(() => {
    const v = props.diagnosis?.soiValue ?? 0
    if (v < -7) return 'var(--art-error, #ef4444)'
    if (v > 7) return '#22c55e'
    return 'var(--text-muted, #9ca3af)'
  })
  const meiColor = computed(() => {
    const v = props.diagnosis?.meiValue ?? 0
    if (v >= 0.5) return 'var(--art-error, #ef4444)'
    if (v <= -0.5) return '#3b82f6'
    return 'var(--text-muted, #9ca3af)'
  })

  const soiTrendIcon = computed(() => {
    const v = props.diagnosis?.soiValue ?? 0
    if (v < -7) return '🔥'
    if (v > 7) return '💧'
    return ''
  })
  const meiTrendIcon = computed(() => {
    const v = props.diagnosis?.meiValue ?? 0
    if (v >= 0.5) return '🔥'
    if (v <= -0.5) return '💧'
    return ''
  })

  const phaseTagType = computed(() => {
    if (!props.diagnosis) return 'info'
    if (props.diagnosis.phase === 'El Niño') return 'danger'
    if (props.diagnosis.phase === 'La Niña') return 'primary'
    return 'info'
  })
  const strengthTagType = computed(() => {
    if (!props.diagnosis?.strength) return 'info'
    const s = props.diagnosis.strength
    if (s === 'Super' || s === 'Very Strong') return 'danger'
    if (s === 'Strong') return 'warning'
    return 'info'
  })
  const verificationTagType = computed(() => {
    if (!props.diagnosis) return 'info'
    if (props.diagnosis.verification === 'consistent') return 'success'
    if (props.diagnosis.verification === 'divergent') return 'warning'
    return 'info'
  })

  const currentInterpretation = computed(() => {
    const d = props.diagnosis
    if (!d) return '暂无 ENSO 诊断数据'
    const oni = d.oniValue
    const soi = d.soiValue
    const mei = d.meiValue
    const ver = d.verification

    let phaseText = ''
    if (oni >= 1.0) {
      phaseText = `ONI=${oni.toFixed(2)}℃，已触发强厄尔尼诺暖事件（≥+1.0℃），赤道中东太平洋显著偏暖。`
    } else if (oni >= 0.5) {
      phaseText = `ONI=${oni.toFixed(2)}℃，已触发厄尔尼诺暖事件阈值（≥+0.5℃）。需关注后续季节 ONI 是否持续 ≥ 0.5℃ 以确认事件成立。`
    } else if (oni <= -1.0) {
      phaseText = `ONI=${oni.toFixed(2)}℃，已触发强拉尼娜冷事件（≤−1.0℃），赤道中东太平洋显著偏冷。`
    } else if (oni <= -0.5) {
      phaseText = `ONI=${oni.toFixed(2)}℃，已触发拉尼娜冷事件阈值（≤−0.5℃），赤道中东太平洋海温持续偏低。`
    } else {
      phaseText = `ONI=${oni.toFixed(2)}℃，处于 ENSO 中性状态（−0.5℃ ~ +0.5℃），赤道太平洋海温接近气候平均值。`
    }

    let atmosText = ''
    if (soi < -10) {
      atmosText = `SOI=${soi.toFixed(1)}（<−10），大气沃克环流显著减弱，热带大气已对暖海温做出响应——海洋-大气耦合确认。`
    } else if (soi < -7) {
      atmosText = `SOI=${soi.toFixed(1)}（<−7），南方涛动偏负，大气正在响应暖海温信号。`
    } else if (soi > 10) {
      atmosText = `SOI=${soi.toFixed(1)}（>+10），沃克环流显著增强，大气已对冷海温做出响应——海洋-大气耦合确认。`
    } else if (soi > 7) {
      atmosText = `SOI=${soi.toFixed(1)}（>+7），南方涛动偏正，大气正在响应冷海温信号。`
    } else {
      atmosText = `SOI=${soi.toFixed(1)}，大气信号中性，沃克环流强度正常。`
    }

    let meiText = ''
    if (mei >= 0.5) {
      meiText = `MEI=${mei.toFixed(2)}（≥+0.5），多变量综合指数确认暖事件特征。`
    } else if (mei <= -0.5) {
      meiText = `MEI=${mei.toFixed(2)}（≤−0.5），多变量综合指数确认冷事件特征。`
    } else {
      meiText = `MEI=${mei.toFixed(2)}，综合指数处于中性区间。`
    }

    let verText = ''
    if (ver === 'consistent') {
      verText = `BOM 判定与 NOAA 一致（${bomPhaseLabel.value}），海洋+大气双重确认，事件可信度高。`
    } else if (ver === 'divergent') {
      verText = `⚠ BOM 判定为「${bomPhaseLabel.value}」，与 NOAA 不一致——海洋已响应但大气耦合可能尚未完成，或 BOM 使用更严格阈值（±0.8℃）导致判定滞后。需持续关注后续月份数据。`
    } else {
      verText = `BOM 与 NOAA 均判定为中性，暂无厄尔尼诺或拉尼娜事件。`
    }

    return `截至最新数据，${phaseText} ${atmosText} ${meiText} ${verText}`
  })

  function formatValue(v: number | undefined | null): string {
    if (v == null || isNaN(v)) return '—'
    if (Math.abs(v) < 10) return v.toFixed(2)
    return v.toFixed(1)
  }
</script>

<style scoped>
  .enso-phase-card {
    margin-bottom: 8px;
    background: var(--card-bg, rgb(255 255 255 / 6%));
    backdrop-filter: blur(12px);
    border: 1px solid var(--border-color, rgb(255 255 255 / 8%));
    border-radius: 8px;
    transition:
      background-color 0.4s ease,
      border-color 0.4s ease;
  }

  .enso-phase-card--elnino {
    background: linear-gradient(
      135deg,
      rgb(239 68 68 / 8%) 0%,
      rgb(239 68 68 / 2%) 50%,
      var(--card-bg, rgb(255 255 255 / 6%)) 100%
    );
    border-color: rgb(239 68 68 / 20%);
  }

  .enso-phase-card--lanina {
    background: linear-gradient(
      135deg,
      rgb(59 130 246 / 8%) 0%,
      rgb(59 130 246 / 2%) 50%,
      var(--card-bg, rgb(255 255 255 / 6%)) 100%
    );
    border-color: rgb(59 130 246 / 20%);
  }

  .enso-phase-card--neutral {
    background: linear-gradient(
      135deg,
      rgb(156 163 175 / 4%) 0%,
      rgb(156 163 175 / 1%) 50%,
      var(--card-bg, rgb(255 255 255 / 6%)) 100%
    );
    border-color: rgb(156 163 175 / 12%);
  }

  :deep(.el-card__body) {
    padding: 12px 16px;
  }

  /* ── 头部 ── */
  .enso-phase-card__header {
    display: flex;
    gap: 8px;
    align-items: center;
    margin-bottom: 12px;
  }

  .enso-phase-card__phase-label {
    font-size: 1.05rem;
    font-weight: 700;
    line-height: 1.3;
    color: var(--text-primary, #f1f5f9);
    letter-spacing: 0.02em;
  }

  .enso-phase-card--elnino .enso-phase-card__phase-label {
    color: #fca5a5;
  }

  .enso-phase-card--lanina .enso-phase-card__phase-label {
    color: #93c5fd;
  }

  .enso-phase-card--neutral .enso-phase-card__phase-label {
    color: var(--text-muted, #9ca3af);
  }

  /* ── 指标区：grid 三列小卡片 ── */
  .enso-phase-card__metrics {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 8px;
    margin-bottom: 12px;
  }

  .enso-phase-card__metric-card {
    display: flex;
    flex-direction: column;
    gap: 2px;
    align-items: center;
    padding: 8px 6px;
    background: rgb(255 255 255 / 3%);
    border: 1px solid var(--border-color, rgb(255 255 255 / 5%));
    border-radius: 8px;
  }

  .enso-phase-card__metric-label {
    font-size: 0.68rem;
    font-weight: 600;
    color: var(--text-muted, #9ca3af);
    text-transform: uppercase;
    letter-spacing: 0.06em;
  }

  .enso-phase-card__metric-value {
    font-size: 1.1rem;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
    line-height: 1.2;
  }

  .enso-phase-card__metric-sub {
    font-size: 0.65rem;
    color: var(--text-muted, #9ca3af);
  }

  /* ── 底部：验证 + 摘要 单行 ── */
  .enso-phase-card__footer {
    display: flex;
    gap: 8px;
    align-items: center;
    padding-top: 8px;
    margin-bottom: 8px;
    border-top: 1px solid var(--border-color, rgb(255 255 255 / 6%));
  }

  .enso-phase-card__summary {
    flex: 1;
    min-width: 0;
    font-size: 0.78rem;
    line-height: 1.4;
    color: var(--text-secondary, #cbd5e1);
  }

  .enso-phase-card__empty {
    font-size: 0.8rem;
    color: var(--text-muted, #9ca3af);
    text-align: center;
  }

  /* ── el-collapse 去边框透明背景 ── */
  .enso-phase-card__collapse {
    margin-top: 0;
    border: none;
  }

  .enso-phase-card__collapse :deep(.el-collapse-item__header) {
    height: 36px;
    padding: 0 4px;
    font-size: 0.82rem;
    font-weight: 600;
    line-height: 36px;
    color: var(--text-primary, #f1f5f9);
    background: transparent;
    border: none;
  }

  .enso-phase-card__collapse :deep(.el-collapse-item__wrap) {
    background: transparent;
    border: none;
  }

  .enso-phase-card__collapse :deep(.el-collapse-item__content) {
    padding: 0 4px 4px;
    font-size: 0.78rem;
    line-height: 1.55;
    color: var(--text-secondary, #cbd5e1);
  }

  /* ── 解读区内部 ── */
  .enso-phase-card__knowledge {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .enso-phase-card__knowledge h4 {
    margin: 0 0 4px;
    font-size: 0.8rem;
    font-weight: 600;
    color: var(--text-primary, #f1f5f9);
  }

  .enso-phase-card__knowledge p {
    margin: 0 0 3px;
  }

  .enso-phase-card__interpretation {
    padding: 8px 12px;
    font-size: 0.78rem;
    line-height: 1.5;
    color: var(--text-primary, #f1f5f9);
    background: rgb(59 130 246 / 5%);
    border-left: 3px solid rgb(59 130 246 / 40%);
    border-radius: 4px;
  }

  .enso-phase-card--elnino .enso-phase-card__interpretation {
    background: rgb(239 68 68 / 5%);
    border-left-color: rgb(239 68 68 / 40%);
  }

  .enso-phase-card--lanina .enso-phase-card__interpretation {
    background: rgb(59 130 246 / 5%);
    border-left-color: rgb(59 130 246 / 40%);
  }
</style>
