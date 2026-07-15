<template>
  <ChainSection
    chain="overview"
    title="信号速览 — 多尺度气候驱动"
    :count="4"
    :open="open"
    @update:open="$emit('update:open', $event)"
  >
    <!-- 综合气候判断卡片 -->
    <el-card class="overview-section__judgment-card" shadow="hover">
      <div class="overview-section__judgment-header">
        <span class="overview-section__judgment-title">🌐 综合气候判断</span>
        <el-tag
          :type="
            climateJudgment.confidence === 'high'
              ? 'danger'
              : climateJudgment.confidence === 'medium'
                ? 'warning'
                : 'info'
          "
          size="small"
        >
          置信度:
          {{
            climateJudgment.confidence === 'high'
              ? '高'
              : climateJudgment.confidence === 'medium'
                ? '中'
                : '低'
          }}
        </el-tag>
      </div>
      <p class="overview-section__judgment-text">{{ climateJudgment.mainText }}</p>
      <div class="overview-section__judgment-drivers">
        <span class="overview-section__judgment-drivers-label">关键驱动:</span>
        <el-tag v-for="d in climateJudgment.keyDrivers" :key="d" size="small" type="info">{{
          d
        }}</el-tag>
      </div>
    </el-card>
    <div class="overview-section__cards">
      <!-- 年际信号卡片 -->
      <el-card class="overview-section__card" shadow="hover">
        <div class="overview-section__card-header">
          <span class="overview-section__card-icon">🌊</span>
          <span class="overview-section__card-title">年际信号 (ENSO/IOD)</span>
        </div>
        <div class="overview-section__card-body">
          <template v-if="ensoDiag">
            <div class="overview-section__card-row">
              <el-tag :type="ensoTagType" size="small" effect="dark">{{
                ensoDiag.phase === 'El Niño'
                  ? '厄尔尼诺'
                  : ensoDiag.phase === 'La Niña'
                    ? '拉尼娜'
                    : '中性'
              }}</el-tag>
              <span v-if="ensoDiag.strength" class="overview-section__card-sub"
                >{{ ensoDiag.strength }}强度</span
              >
            </div>
            <div class="overview-section__card-desc"
              >ONI {{ ensoDiag.oniValue >= 0 ? '+' : '' }}{{ ensoDiag.oniValue.toFixed(2) }}℃，连续
              {{ ensoDiag.oniQuarters }} 季度</div
            >
            <div v-if="iodDiag" class="overview-section__card-extra">
              <span class="overview-section__card-extra-label">IOD</span>
              <el-tag
                :type="
                  iodDiag.phase === 'Positive IOD'
                    ? 'warning'
                    : iodDiag.phase === 'Negative IOD'
                      ? 'primary'
                      : 'info'
                "
                size="small"
                effect="plain"
              >
                {{
                  iodDiag.phase === 'Positive IOD'
                    ? '正'
                    : iodDiag.phase === 'Negative IOD'
                      ? '负'
                      : iodDiag.phase === 'Off-Season'
                        ? '休眠'
                        : '中'
                }}
              </el-tag>
              <span class="overview-section__card-extra-val"
                >DMI {{ iodDiag.dmiValue >= 0 ? '+' : '' }}{{ iodDiag.dmiValue.toFixed(2) }}</span
              >
            </div>
          </template>
          <div v-else class="overview-section__card-empty">数据加载中...</div>
        </div>
        <div v-if="ensoSummary" class="overview-section__card-impact">{{ ensoSummary }}</div>
      </el-card>

      <!-- 年代际信号卡片 -->
      <el-card class="overview-section__card" shadow="hover">
        <div class="overview-section__card-header">
          <span class="overview-section__card-icon">📅</span>
          <span class="overview-section__card-title">年代际信号 (PDO/AMO)</span>
        </div>
        <div class="overview-section__card-body">
          <template v-if="pdoDiag">
            <div class="overview-section__card-row">
              <el-tag
                :type="pdoDiag.pdoPhase === 'Positive' ? 'danger' : 'primary'"
                size="small"
                effect="dark"
              >
                PDO {{ pdoDiag.pdoPhase === 'Positive' ? '+' : '−'
                }}{{ Math.abs(pdoDiag.pdoValue).toFixed(2) }}
              </el-tag>
              <el-tag
                :type="pdoDiag.amoPhase === 'Warm' ? 'warning' : 'info'"
                size="small"
                effect="dark"
              >
                AMO {{ pdoDiag.amoPhase === 'Warm' ? '暖' : '冷'
                }}{{ Math.abs(pdoDiag.amoValue).toFixed(2) }}
              </el-tag>
            </div>
            <div class="overview-section__card-desc">{{ pdoDiag.combinedSignal }}</div>
          </template>
          <div v-else class="overview-section__card-empty">数据加载中...</div>
        </div>
        <div v-if="pdoAmoSummary" class="overview-section__card-impact">{{ pdoAmoSummary }}</div>
      </el-card>

      <!-- 次季节信号卡片 -->
      <el-card class="overview-section__card" shadow="hover">
        <div class="overview-section__card-header">
          <span class="overview-section__card-icon">🌧</span>
          <span class="overview-section__card-title">次季节信号 (MJO)</span>
        </div>
        <div class="overview-section__card-body">
          <template v-if="mjoDiag">
            <div class="overview-section__card-row">
              <el-tag :type="mjoDiag.isActive ? 'warning' : 'info'" size="small" effect="dark">
                {{ mjoDiag.isActive ? `相位${mjoDiag.currentPhase}` : '弱MJO' }}
              </el-tag>
              <span class="overview-section__card-sub"
                >振幅 {{ mjoDiag.amplitude.toFixed(2) }}</span
              >
            </div>
            <div class="overview-section__card-desc">{{ mjoDiag.summary }}</div>
            <div v-if="mjoDiag.currentPhase > 0" class="overview-section__card-phase-desc">
              相位{{ mjoDiag.currentPhase }} → {{ MJO_PHASE_LABELS[mjoDiag.currentPhase] || '—' }}
            </div>
          </template>
          <div v-else class="overview-section__card-empty">数据加载中...</div>
        </div>
        <div v-if="mjoSummary" class="overview-section__card-impact">{{ mjoSummary }}</div>
      </el-card>
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'OverviewSection' })

  import { computed } from 'vue'
  import {
    computeEnsoDiagnosis,
    computePdoAmoDiagnosis,
    computeMjoDiagnosis,
    computeIodDiagnosis,
    computeClimateJudgment
  } from '@/utils/cattle-global/climate-aggregator'
  import ChainSection from './../charts/ChainSection.vue'
  import type { ClimateData } from '@/types/cattle-global'

  const props = defineProps<{ data: ClimateData; open: boolean }>()
  defineEmits<{ 'update:open': [v: boolean] }>()

  const ensoDiag = computed(() => computeEnsoDiagnosis(props.data))
  const pdoDiag = computed(() => computePdoAmoDiagnosis(props.data))
  const mjoDiag = computed(() => computeMjoDiagnosis(props.data))
  const iodDiag = computed(() => computeIodDiagnosis(props.data))

  const ensoTagType = computed(() => {
    const p = ensoDiag.value?.phase
    if (p === 'El Niño') return 'danger'
    if (p === 'La Niña') return 'primary'
    return 'info'
  })

  const MJO_PHASE_LABELS: Record<number, string> = {
    1: '西非/大西洋',
    2: '印度洋西部',
    3: '印度洋东部',
    4: '海洋大陆(印尼)',
    5: '海洋大陆(澳洲北)',
    6: '西太平洋',
    7: '太平洋中部',
    8: '东太平洋/南美'
  }

  const ensoSummary = computed(() => {
    const d = ensoDiag.value
    if (!d) return ''
    return d.summary?.length > 0 ? d.summary : ''
  })

  const pdoAmoSummary = computed(() => {
    const d = pdoDiag.value
    if (!d) return ''
    return d.combinedSignal?.length > 0 ? d.combinedSignal : ''
  })

  const mjoSummary = computed(() => {
    const d = mjoDiag.value
    if (!d) return ''
    return d.summary?.length > 0 ? d.summary : ''
  })

  const climateJudgment = computed(() => {
    const e = ensoDiag.value
    const i = iodDiag.value
    const p = pdoDiag.value
    return computeClimateJudgment(e, i, p)
  })
</script>

<style scoped>
  .overview-section__cards {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 16px;
    margin-bottom: 16px;
  }

  @media (width <= 1200px) {
    .overview-section__cards {
      grid-template-columns: repeat(2, 1fr);
    }
  }

  @media (width <= 768px) {
    .overview-section__cards {
      grid-template-columns: 1fr;
    }
  }

  /* 综合气候判断卡片 */
  .overview-section__judgment-card {
    margin-bottom: 16px;
    background: var(--card-bg, rgb(255 255 255 / 4%));
    border: 1px solid var(--border-color, rgb(255 255 255 / 6%));
    border-radius: 12px;
  }

  .overview-section__judgment-card :deep(.el-card__body) {
    padding: 14px 16px;
  }

  .overview-section__judgment-header {
    display: flex;
    gap: 10px;
    align-items: center;
    margin-bottom: 8px;
  }

  .overview-section__judgment-title {
    font-size: 0.95rem;
    font-weight: 700;
    color: var(--text-primary);
  }

  .overview-section__judgment-text {
    margin: 0 0 8px;
    font-size: 0.84rem;
    line-height: 1.6;
    color: var(--text-secondary);
  }

  .overview-section__judgment-drivers {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    align-items: center;
  }

  .overview-section__judgment-drivers-label {
    font-size: 0.75rem;
    color: var(--text-muted);
  }

  .overview-section__card {
    background: var(--card-bg, rgb(255 255 255 / 4%));
    border: 1px solid var(--border-color, rgb(255 255 255 / 6%));
    border-radius: 12px;
  }

  :deep(.el-card__body) {
    padding: 14px 16px;
  }

  .overview-section__card-header {
    display: flex;
    gap: 8px;
    align-items: center;
    margin-bottom: 10px;
  }

  .overview-section__card-icon {
    font-size: 1.2rem;
  }

  .overview-section__card-title {
    font-size: 0.85rem;
    font-weight: 700;
    color: var(--text-primary);
  }

  .overview-section__card-row {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    align-items: center;
    margin-bottom: 6px;
  }

  .overview-section__card-sub {
    font-size: 0.75rem;
    color: var(--text-muted);
  }

  .overview-section__card-desc {
    font-size: 0.78rem;
    line-height: 1.5;
    color: var(--text-secondary);
  }

  .overview-section__card-empty {
    padding: 8px 0;
    font-size: 0.8rem;
    color: var(--text-muted);
    text-align: center;
  }

  .overview-section__card-extra {
    display: flex;
    gap: 6px;
    align-items: center;
    padding-top: 6px;
    margin-top: 6px;
    border-top: 1px dashed var(--border-color, rgb(255 255 255 / 6%));
  }

  .overview-section__card-extra-label {
    font-size: 0.7rem;
    font-weight: 600;
    color: var(--text-muted);
  }

  .overview-section__card-extra-val {
    font-size: 0.75rem;
    color: var(--text-secondary);
  }

  .overview-section__card-phase-desc {
    margin-top: 4px;
    font-size: 0.75rem;
    font-style: italic;
    color: var(--text-muted);
  }

  .overview-section__card-impact {
    padding-top: 8px;
    margin-top: 8px;
    font-size: 0.72rem;
    line-height: 1.4;
    color: var(--text-muted);
    border-top: 1px solid var(--border-color, rgb(255 255 255 / 6%));
  }
</style>
