<template>
  <el-card
    v-loading="!!loading"
    :class="['mjo-phase-card', { 'mjo-phase-card--active': diagnosis?.isActive }]"
    shadow="hover"
  >
    <!-- 头部：相位名 + 活跃/弱 tag -->
    <div class="mjo-phase-card__header">
      <span class="mjo-phase-card__phase-label">相位 {{ diagnosis?.currentPhase ?? '—' }}</span>
      <el-tag v-if="diagnosis?.isActive" type="warning" size="small" effect="dark">活跃</el-tag>
      <el-tag v-else-if="diagnosis" type="info" size="small" effect="dark">弱</el-tag>
    </div>

    <template v-if="diagnosis">
      <!-- 指标区：grid 2列×2行 -->
      <div class="mjo-phase-card__metrics">
        <div class="mjo-phase-card__metric-card">
          <span class="mjo-phase-card__metric-label">振幅</span>
          <span class="mjo-phase-card__metric-value">{{ diagnosis.amplitude.toFixed(2) }}</span>
          <span class="mjo-phase-card__metric-sub">{{
            diagnosis.amplitude >= 1 ? '信号清晰' : '信号偏弱'
          }}</span>
        </div>
        <div class="mjo-phase-card__metric-card">
          <span class="mjo-phase-card__metric-label">相位描述</span>
          <span class="mjo-phase-card__metric-value mjo-phase-card__metric-value--sm">{{
            diagnosis.phaseLabel
          }}</span>
        </div>
        <div class="mjo-phase-card__metric-card">
          <span class="mjo-phase-card__metric-label">传播方向</span>
          <span class="mjo-phase-card__metric-value mjo-phase-card__metric-value--sm">
            {{
              diagnosis.propagationDirection === 'eastward'
                ? '→ 东传'
                : diagnosis.propagationDirection === 'westward'
                  ? '← 西传'
                  : '· 停滞'
            }}
          </span>
        </div>
        <div class="mjo-phase-card__metric-card">
          <span class="mjo-phase-card__metric-label">牧业影响</span>
          <span class="mjo-phase-card__metric-value mjo-phase-card__metric-value--sm">{{
            diagnosis.pastoralImpact
          }}</span>
        </div>
      </div>

      <!-- 诊断摘要一行 -->
      <div class="mjo-phase-card__summary">{{ diagnosis.summary }}</div>

      <!-- 指标解读：el-collapse 可折叠（默认展开） -->
      <el-collapse v-model="interpretationOpen" class="mjo-phase-card__collapse">
        <el-collapse-item title="📖 指标解读" name="interpretation">
          <div class="mjo-phase-card__knowledge">
            <!-- 当前状态解读（左边框高亮块） -->
            <div class="mjo-phase-card__interpretation">
              <strong>当前状态解读：</strong>{{ currentInterpretation }}
            </div>
            <!-- 科学原理 -->
            <div class="mjo-phase-card__science">
              <h4>科学原理</h4>
              <p
                ><strong>RMM 指数（实时多变量MJO指数）：</strong>基于 Wheeler-Hendon (2004)
                方法，将热带大气对流（OLR）和纬向风（850hPa/200hPa）投影到经验正交函数（EOF）前两个主分量
                RMM1 和 RMM2 上。振幅 = √(RMM1² + RMM2²)，振幅 &gt; 1 表示 MJO 信号清晰；相位角
                atan2(RMM2, RMM1) 决定 1-8 相位，对应对流活跃区在不同经度位置。</p
              >
              <p
                ><strong>次季节节奏（2-4 周）：</strong>MJO 是热带大气季节内振荡（30-60
                天周期）的主要模态，主导 2-4 周尺度的降雨波动。MJO 活跃期 → 热带对流有组织东传 →
                影响季风爆发/中断、热带气旋生成频率。</p
              >
            </div>
            <!-- 畜牧业影响 -->
            <div class="mjo-phase-card__impact">
              <h4>畜牧业影响</h4>
              <p
                >MJO 通过季节内对流调制 ENSO/IOD 发展节奏。相位 4-6（海洋大陆→西太平洋）活跃时 →
                澳洲北部/印尼降水增加 → 牧草生长条件改善；相位 2-3（印度洋）活跃时 →
                澳洲降水偏少。强 MJO 事件可触发或中断 ENSO 事件的发展进程。</p
              >
            </div>
            <!-- MJO 8相位表格 -->
            <div class="mjo-phase-card__phase-table">
              <h4>MJO 8 相位含义</h4>
              <el-table :data="mjoPhaseTableData" size="small" border class="mjo-phase-card__table">
                <el-table-column prop="phase" label="相位" width="52" align="center" />
                <el-table-column prop="location" label="对流活跃区" width="140" />
                <el-table-column prop="impact" label="典型影响" />
              </el-table>
            </div>
          </div>
        </el-collapse-item>
      </el-collapse>
    </template>

    <span v-else-if="!loading" class="mjo-phase-card__empty">暂无 MJO 数据</span>
  </el-card>
</template>

<script setup lang="ts">
  defineOptions({ name: 'MjoPhaseCard' })

  import { computed, ref } from 'vue'
  import type { MjoDiagnosis } from '@/utils/cattle-global/climate-aggregator'

  const props = defineProps<{
    diagnosis: MjoDiagnosis | null
    loading?: boolean
  }>()

  // el-collapse 展开状态（默认展开）
  const interpretationOpen = ref(['interpretation'])

  const currentInterpretation = computed(() => {
    const phase = props.diagnosis?.currentPhase
    const amp = props.diagnosis?.amplitude
    if (phase == null || amp == null) return '暂无 MJO 数据'
    const activeStr = amp >= 1 ? '活跃（振幅 ≥ 1，信号清晰）' : '偏弱（振幅 < 1，信号不显著）'
    const label = props.diagnosis?.phaseLabel ?? `相位${phase}`
    const dirMap: Record<string, string> = {
      eastward: '东传',
      westward: '西传',
      stationary: '停滞'
    }
    const dir = dirMap[props.diagnosis?.propagationDirection ?? 'stationary']
    return `当前 MJO 位于 ${label}（相位 ${phase}），振幅 ${amp.toFixed(2)}，${activeStr}。传播方向：${dir}。`
  })

  const mjoPhaseTableData = [
    { phase: 1, location: '西非/大西洋', impact: '大西洋热带对流活跃，南美东北部降水偏多' },
    { phase: 2, location: '印度洋西部', impact: '东非降水偏多，澳洲降水偏少' },
    { phase: 3, location: '印度洋东部', impact: '印度洋对流东移，海洋大陆降水开始增多' },
    { phase: 4, location: '海洋大陆（印尼）', impact: '印尼/澳洲北部降水偏多，牧草生长有利' },
    { phase: 5, location: '海洋大陆（澳洲北）', impact: '澳洲北部降水偏多，菲律宾海对流活跃' },
    { phase: 6, location: '西太平洋', impact: '西太平洋热带对流增强，南美降水偏少' },
    { phase: 7, location: '太平洋中部', impact: '中太平洋对流增强，南美西海岸降水增多' },
    { phase: 8, location: '东太平洋/南美', impact: '南美降水增多，大西洋/非洲对流减弱' }
  ]
</script>

<style scoped>
  .mjo-phase-card {
    margin-bottom: 8px;
    border-radius: 8px;
    background: var(--card-bg, var(--el-bg-color));
    border: 1px solid var(--border-color, var(--el-border-color-lighter));
  }
  .mjo-phase-card--active {
    border-color: rgba(147, 51, 234, 0.25);
    background: linear-gradient(
      135deg,
      rgba(147, 51, 234, 0.06) 0%,
      rgba(147, 51, 234, 0.01) 50%,
      var(--card-bg, var(--el-bg-color)) 100%
    );
  }

  :deep(.el-card__body) {
    padding: 12px 16px;
  }

  /* ── 头部 ── */
  .mjo-phase-card__header {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 12px;
  }
  .mjo-phase-card__phase-label {
    font-size: 1.05rem;
    font-weight: 700;
    letter-spacing: 0.02em;
    color: var(--text-primary, var(--el-text-color-primary));
  }
  .mjo-phase-card--active .mjo-phase-card__phase-label {
    color: #c084fc;
  }

  /* ── 指标区：1行×4列 ── */
  .mjo-phase-card__metrics {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 8px;
    margin-bottom: 12px;
  }
  .mjo-phase-card__metric-card {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 2px;
    padding: 8px 6px;
    border-radius: 8px;
    background: var(--card-bg-metric, var(--el-fill-color-lighter));
    border: 1px solid var(--border-color, var(--el-border-color-lighter));
  }
  .mjo-phase-card__metric-label {
    font-size: 0.68rem;
    font-weight: 600;
    color: var(--text-muted, var(--el-text-color-placeholder));
  }
  .mjo-phase-card__metric-value {
    font-size: 1.1rem;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
    line-height: 1.2;
    text-align: center;
  }
  .mjo-phase-card__metric-value--sm {
    font-size: 0.88rem;
  }
  .mjo-phase-card__metric-sub {
    font-size: 0.65rem;
    color: var(--text-muted, var(--el-text-color-placeholder));
  }

  /* ── 诊断摘要 ── */
  .mjo-phase-card__summary {
    font-size: 0.78rem;
    line-height: 1.4;
    color: var(--text-secondary, var(--el-text-color-secondary));
    padding-top: 8px;
    border-top: 1px solid var(--border-color, var(--el-border-color-lighter));
    margin-bottom: 8px;
  }

  .mjo-phase-card__empty {
    text-align: center;
    color: var(--text-muted, var(--el-text-color-placeholder));
    font-size: 0.8rem;
  }

  /* ── el-collapse 去边框透明背景 ── */
  .mjo-phase-card__collapse {
    margin-top: 0;
    border: none;
  }
  .mjo-phase-card__collapse :deep(.el-collapse-item__header) {
    height: 36px;
    line-height: 36px;
    font-size: 0.82rem;
    font-weight: 600;
    color: var(--text-primary, #f1f5f9);
    background: transparent;
    border: none;
    padding: 0 4px;
  }
  .mjo-phase-card__collapse :deep(.el-collapse-item__wrap) {
    background: transparent;
    border: none;
  }
  .mjo-phase-card__collapse :deep(.el-collapse-item__content) {
    padding: 0 4px 4px;
    color: var(--text-secondary, #cbd5e1);
    font-size: 0.78rem;
    line-height: 1.55;
  }

  /* ── 解读区内部 ── */
  .mjo-phase-card__knowledge {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .mjo-phase-card__knowledge h4 {
    margin: 0 0 4px;
    font-size: 0.8rem;
    font-weight: 600;
    color: var(--text-primary, #f1f5f9);
  }
  .mjo-phase-card__knowledge p {
    margin: 0 0 3px;
  }
  .mjo-phase-card__interpretation {
    padding: 8px 12px;
    border-radius: 4px;
    background: rgba(147, 51, 234, 0.05);
    border-left: 3px solid rgba(147, 51, 234, 0.4);
    font-size: 0.78rem;
    line-height: 1.5;
    color: var(--text-primary, #f1f5f9);
  }

  /* ── MJO 相位表格 ── */
  .mjo-phase-card__table {
    margin-top: 4px;
  }
  .mjo-phase-card__table :deep(.el-table__header th) {
    font-size: 0.7rem;
    padding: 4px 0;
  }
  .mjo-phase-card__table :deep(.el-table__body td) {
    font-size: 0.7rem;
    padding: 3px 4px;
  }
</style>
