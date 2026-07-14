<template>
  <ChainSection
    chain="analog"
    title="历史事件对比器 — 相似气候年"
    :count="3"
    :open="open"
    @update:open="$emit('update:open', $event)"
  >
    <div v-if="matches.length > 0" class="analog-section">
      <div class="analog-section__summary">
        基于 ONI / SOI / DMI / MJO 四维特征匹配，当前气候状态与以下历史年份最相似：
      </div>

      <div class="analog-section__cards">
        <el-card
          v-for="match in matches"
          :key="match.event.year"
          :class="['analog-card', `analog-card--rank${match.rank}`]"
          shadow="hover"
        >
          <div class="analog-card__header">
            <el-tag :type="match.event.ensoType === 'El Niño' ? 'danger' : 'primary'" size="small" effect="dark">
              {{ match.event.ensoType === 'El Niño' ? '厄尔尼诺' : '拉尼娜' }}
            </el-tag>
            <span class="analog-card__rank">TOP {{ match.rank }}</span>
            <span class="analog-card__dist">距离 {{ match.distance.toFixed(2) }}</span>
          </div>

          <div class="analog-card__title">{{ match.event.label }}</div>

          <div class="analog-card__metrics">
            <div class="analog-card__metric">
              <span class="analog-card__metric-label">ONI 峰值</span>
              <span class="analog-card__metric-value">{{ match.event.oniPeak >= 0 ? '+' : '' }}{{ match.event.oniPeak.toFixed(1) }}</span>
            </div>
            <div class="analog-card__metric">
              <span class="analog-card__metric-label">IOD</span>
              <span class="analog-card__metric-value">
                {{ match.event.iodType === 'Positive' ? '正' : match.event.iodType === 'Negative' ? '负' : '中性' }}
                {{ match.event.dmiPeak >= 0 ? '+' : '' }}{{ match.event.dmiPeak.toFixed(1) }}
              </span>
            </div>
            <div class="analog-card__metric">
              <span class="analog-card__metric-label">MJO 振幅</span>
              <span class="analog-card__metric-value">{{ match.event.mjoMeanAmplitude.toFixed(1) }}</span>
            </div>
          </div>

          <div class="analog-card__impact">{{ match.event.impactSummary }}</div>
        </el-card>
      </div>
    </div>

    <div v-else class="analog-section__empty">暂无足够数据用于历史事件匹配</div>
  </ChainSection>
</template>

<script setup lang="ts">
defineOptions({ name: 'AnalogSection' })

import { computed } from 'vue'
import { computeAnalogMatches } from '@/utils/cattle-global/climate-aggregator'
import ChainSection from './../charts/ChainSection.vue'
import type { ClimateData } from '@/types/cattle-global'

const props = defineProps<{ data: ClimateData; open: boolean }>()
defineEmits<{ 'update:open': [v: boolean] }>()

const matches = computed(() => computeAnalogMatches(props.data))
</script>

<style scoped>
.analog-section { margin-bottom: 8px; }
.analog-section__summary {
  font-size: 0.85rem; color: var(--text-secondary); margin-bottom: 16px; line-height: 1.6;
}
.analog-section__cards {
  display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px;
}
@media (max-width: 768px) {
  .analog-section__cards { grid-template-columns: 1fr; }
}
.analog-section__empty {
  text-align: center; color: var(--text-muted); font-size: 0.85rem; padding: 24px 0;
}

.analog-card {
  border-radius: 12px;
  background: var(--card-bg, rgba(255,255,255,0.04));
  border: 1px solid var(--border-color, rgba(255,255,255,0.06));
}
.analog-card--rank1 {
  border-color: rgba(245,158,11,0.3);
  background: linear-gradient(135deg, rgba(245,158,11,0.06), rgba(245,158,11,0.01) 50%, var(--card-bg));
}
.analog-card--rank2 {
  border-color: rgba(148,163,184,0.2);
  background: linear-gradient(135deg, rgba(148,163,184,0.04), rgba(148,163,184,0.01) 50%, var(--card-bg));
}
.analog-card--rank3 {
  border-color: rgba(180,83,9,0.15);
  background: linear-gradient(135deg, rgba(180,83,9,0.03), rgba(180,83,9,0.01) 50%, var(--card-bg));
}
:deep(.el-card__body) { padding: 14px 16px; }

.analog-card__header {
  display: flex; align-items: center; gap: 8px; margin-bottom: 8px;
}
.analog-card__rank {
  font-size: 0.75rem; font-weight: 800; color: var(--text-muted);
  margin-left: auto;
}
.analog-card__dist {
  font-size: 0.7rem; color: var(--text-muted); font-variant-numeric: tabular-nums;
}
.analog-card__title {
  font-size: 0.95rem; font-weight: 700; color: var(--text-primary); margin-bottom: 10px;
}
.analog-card__metrics {
  display: flex; gap: 16px; margin-bottom: 10px;
}
.analog-card__metric { text-align: center; }
.analog-card__metric-label {
  font-size: 0.65rem; font-weight: 600; text-transform: uppercase; color: var(--text-muted); margin-bottom: 2px;
}
.analog-card__metric-value {
  font-size: 0.9rem; font-weight: 700; color: var(--text-primary);
}
.analog-card__impact {
  font-size: 0.78rem; line-height: 1.5; color: var(--text-secondary);
}
</style>
