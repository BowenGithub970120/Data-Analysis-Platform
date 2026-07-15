<template>
  <ChainSection
    chain="analog"
    title="历史事件对比器 — 相似气候年"
    :count="3"
    :open="open"
    @update:open="$emit('update:open', $event)"
  >
    <!-- 加载中 -->
    <div v-if="loading" class="analog-section__loading">
      <el-skeleton :rows="3" animated />
    </div>

    <!-- 有匹配结果 -->
    <div v-else-if="matches.length > 0" class="analog-section">
      <div class="analog-section__summary">
        基于 ONI / SOI / DMI / PDO / MJO 五维特征匹配，当前气候状态与以下历史年份最相似：
      </div>

      <div class="analog-section__cards">
        <el-card
          v-for="match in matches"
          :key="match.event.year"
          :class="['analog-card', `analog-card--rank${match.rank}`]"
          shadow="hover"
        >
          <div class="analog-card__header">
            <el-tag
              :type="match.event.ensoType === 'El Niño' ? 'danger' : 'primary'"
              size="small"
              effect="dark"
            >
              {{ match.event.ensoType === 'El Niño' ? '厄尔尼诺' : '拉尼娜' }}
            </el-tag>
            <span class="analog-card__rank">TOP {{ match.rank }}</span>
            <span class="analog-card__dist">距离 {{ match.distance.toFixed(2) }}</span>
          </div>

          <div class="analog-card__title">{{ match.event.label }}</div>

          <div class="analog-card__metrics">
            <div class="analog-card__metric">
              <span class="analog-card__metric-label">ONI 峰值</span>
              <span class="analog-card__metric-value"
                >{{ match.event.oniPeak >= 0 ? '+' : '' }}{{ match.event.oniPeak.toFixed(1) }}</span
              >
            </div>
            <div class="analog-card__metric">
              <span class="analog-card__metric-label">SOI</span>
              <span class="analog-card__metric-value"
                >{{ match.event.soiPeak >= 0 ? '+' : '' }}{{ match.event.soiPeak.toFixed(1) }}</span
              >
            </div>
            <div class="analog-card__metric">
              <span class="analog-card__metric-label">DMI</span>
              <span class="analog-card__metric-value"
                >{{ match.event.dmiPeak >= 0 ? '+' : '' }}{{ match.event.dmiPeak.toFixed(1) }}</span
              >
            </div>
            <div class="analog-card__metric">
              <span class="analog-card__metric-label">PDO</span>
              <span class="analog-card__metric-value"
                >{{ match.event.pdoPeak >= 0 ? '+' : '' }}{{ match.event.pdoPeak.toFixed(1) }}</span
              >
            </div>
            <div class="analog-card__metric">
              <span class="analog-card__metric-label">MJO 振幅</span>
              <span class="analog-card__metric-value">{{
                match.event.mjoMeanAmplitude.toFixed(1)
              }}</span>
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

  import { ref, computed, watchEffect } from 'vue'
  import {
    computeAnalogMatches,
    aggregateClimateData
  } from '@/utils/cattle-global/climate-aggregator'
  import ChainSection from './../charts/ChainSection.vue'
  import type { ClimateData } from '@/types/cattle-global'

  const props = defineProps<{ data: ClimateData; open: boolean }>()
  defineEmits<{ 'update:open': [v: boolean] }>()

  // 独立加载全量气候数据（不带 dateRange），确保 extractEventFeatures 能命中 1997/2015 等历史年份
  const fullData = ref<ClimateData | null>(null)
  const loading = ref(false)

  watchEffect(async () => {
    if (!props.open) return
    if (fullData.value) return
    loading.value = true
    try {
      fullData.value = await aggregateClimateData()
    } finally {
      loading.value = false
    }
  })

  const matches = computed(() => {
    const source = fullData.value ?? props.data
    return computeAnalogMatches(source)
  })
</script>

<style scoped>
  .analog-section {
    margin-bottom: 8px;
  }

  .analog-section__loading {
    padding: 16px 0;
  }

  .analog-section__summary {
    margin-bottom: 16px;
    font-size: 0.85rem;
    line-height: 1.6;
    color: var(--text-secondary);
  }

  .analog-section__cards {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 16px;
  }

  @media (width <= 768px) {
    .analog-section__cards {
      grid-template-columns: 1fr;
    }
  }

  .analog-section__empty {
    padding: 24px 0;
    font-size: 0.85rem;
    color: var(--text-muted);
    text-align: center;
  }

  .analog-card {
    background: var(--card-bg, rgb(255 255 255 / 4%));
    border: 1px solid var(--border-color, rgb(255 255 255 / 6%));
    border-radius: 12px;
  }

  .analog-card--rank1 {
    background: linear-gradient(
      135deg,
      rgb(245 158 11 / 6%),
      rgb(245 158 11 / 1%) 50%,
      var(--card-bg)
    );
    border-color: rgb(245 158 11 / 30%);
  }

  .analog-card--rank2 {
    background: linear-gradient(
      135deg,
      rgb(148 163 184 / 4%),
      rgb(148 163 184 / 1%) 50%,
      var(--card-bg)
    );
    border-color: rgb(148 163 184 / 20%);
  }

  .analog-card--rank3 {
    background: linear-gradient(135deg, rgb(180 83 9 / 3%), rgb(180 83 9 / 1%) 50%, var(--card-bg));
    border-color: rgb(180 83 9 / 15%);
  }

  :deep(.el-card__body) {
    padding: 14px 16px;
  }

  .analog-card__header {
    display: flex;
    gap: 8px;
    align-items: center;
    margin-bottom: 8px;
  }

  .analog-card__rank {
    margin-left: auto;
    font-size: 0.75rem;
    font-weight: 800;
    color: var(--text-muted);
  }

  .analog-card__dist {
    font-size: 0.7rem;
    font-variant-numeric: tabular-nums;
    color: var(--text-muted);
  }

  .analog-card__title {
    margin-bottom: 10px;
    font-size: 0.95rem;
    font-weight: 700;
    color: var(--text-primary);
  }

  .analog-card__metrics {
    display: flex;
    gap: 16px;
    margin-bottom: 10px;
  }

  .analog-card__metric {
    text-align: center;
  }

  .analog-card__metric-label {
    margin-bottom: 2px;
    font-size: 0.65rem;
    font-weight: 600;
    color: var(--text-muted);
    text-transform: uppercase;
  }

  .analog-card__metric-value {
    font-size: 0.9rem;
    font-weight: 700;
    color: var(--text-primary);
  }

  .analog-card__impact {
    font-size: 0.78rem;
    line-height: 1.5;
    color: var(--text-secondary);
  }
</style>
