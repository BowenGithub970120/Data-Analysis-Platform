<!--
  PastureHealthSection — 牧场健康仪表盘（NDVI + GRACE 地下水）
  
  数据源：GEE NDVI (NASA POWER 代理) + GRACE (NASA JPL/PDSI 模拟)
  布局：区域选择器 + NDVI 趋势图 + TWS 柱状图 + 汇总卡片
-->
<template>
  <div class="pasture-health" style="display: contents">
    <!-- 区域选择器 -->
    <div class="ph-controls">
      <el-select
        v-model="selectedRegion"
        placeholder="选择牧区"
        size="small"
        style="width: 200px"
        @change="onRegionChange"
      >
        <el-option v-for="r in regions" :key="r.value" :label="r.label" :value="r.value" />
      </el-select>
      <el-tag v-if="twsTrend?.trend" :type="trendTagType" size="small" effect="dark">
        {{ trendLabel }}
      </el-tag>
    </div>

    <div v-if="loading" class="ph-loading">
      <el-icon class="is-loading"><i class="el-icon-loading" /></el-icon>
      加载牧场健康数据...
    </div>

    <div v-else-if="error" class="ph-error">
      <el-alert :title="error" type="error" :closable="false" show-icon />
    </div>

    <template v-else>
      <!-- NDVI 趋势图 -->
      <div v-if="ndviChartOption" class="ph-chart">
        <div class="ph-chart__title">🌿 NDVI 植被指数趋势</div>
        <ChartTableCard
          title="NDVI 植被指数趋势"
          :option="ndviChartOption"
          :loading="false"
          :meta="{ frequency: '每日', source: 'NASA POWER (MODIS代理)', unit: '0-1' }"
        />
      </div>

      <!-- GRACE TWS 柱状图 -->
      <div v-if="twsChartOption" class="ph-chart">
        <div class="ph-chart__title">💧 GRACE 地下水储量异常 (TWS)</div>
        <ChartTableCard
          title="GRACE 地下水储量异常"
          :option="twsChartOption"
          :loading="false"
          :meta="{ frequency: '月度', source: 'NASA GRACE/PDSI', unit: 'cm 等效水柱高' }"
        />
      </div>

      <!-- 汇总卡片 -->
      <div v-if="(ndviSummary?.length ?? 0) > 0 || (twsSummary?.length ?? 0) > 0" class="ph-cards">
        <div v-for="item in healthCards" :key="item.region" class="ph-card">
          <div class="ph-card__label">{{ item.label }}</div>
          <div class="ph-card__values">
            <span class="ph-card__ndvi">NDVI {{ item.ndvi }}</span>
            <span class="ph-card__tws">TWS {{ item.tws }}</span>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
  import { computed, onMounted } from 'vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import { usePastureHealth } from '../../composables/usePastureHealth'

  defineOptions({ name: 'PastureHealthSection' })

  const {
    loading,
    error,
    ndviChartOption,
    ndviSummary,
    selectedRegion,
    twsChartOption,
    twsSummary,
    twsTrend,
    fetchAll,
    selectRegion
  } = usePastureHealth()

  const regions = [
    { value: 'brazil_cerrado', label: '巴西塞拉多' },
    { value: 'argentina_pampas', label: '阿根廷潘帕斯' },
    { value: 'australia_qld', label: '澳大利亚昆士兰' },
    { value: 'australia_nsw', label: '澳大利亚新南威尔士' },
    { value: 'us_central', label: '美国中部平原' },
    { value: 'uruguay', label: '乌拉圭' },
    { value: 'paraguay', label: '巴拉圭' },
    { value: 'europe_france', label: '欧洲法国' }
  ]

  const trendTagType = computed(() => {
    const t = (twsTrend.value as Record<string, unknown>)?.trend as string | undefined
    if (t === 'improving') return 'success'
    if (t === 'declining') return 'danger'
    return 'warning'
  })

  const trendLabel = computed(() => {
    const d = twsTrend.value as Record<string, unknown>
    const t = d?.trend as string | undefined
    const s = d?.slope_cm_per_year as number | undefined
    if (t === 'improving') return `↑ 恢复中 (${s} cm/年)`
    if (t === 'declining') return `↓ 消耗中 (${s} cm/年)`
    return `→ 稳定 (${s} cm/年)`
  })

  const healthCards = computed(() => {
    const cards: { region: string; label: string; ndvi: string; tws: string }[] = []
    const ndviMap = new Map(
      (ndviSummary.value ?? []).map((d: Record<string, unknown>) => [d.region, d])
    )
    const twsMap = new Map(
      (twsSummary.value ?? []).map((d: Record<string, unknown>) => [d.region, d])
    )

    for (const r of regions) {
      const ndviItem = ndviMap.get(r.value) as Record<string, unknown> | undefined
      const twsItem = twsMap.get(r.value) as Record<string, unknown> | undefined
      if (!ndviItem && !twsItem) continue

      cards.push({
        region: r.value,
        label: r.label,
        ndvi: ndviItem ? ((ndviItem.ndvi as number)?.toFixed(2) ?? '--') : '--',
        tws: twsItem ? ((twsItem.tws_anomaly_cm as number)?.toFixed(1) ?? '--') + 'cm' : '--'
      })
    }
    return cards
  })

  function onRegionChange(region: string) {
    selectRegion(region)
  }

  onMounted(() => {
    fetchAll()
  })
</script>

<style scoped lang="scss">
  .ph-controls {
    display: flex;
    gap: 8px;
    align-items: center;
    margin-bottom: 12px;
  }

  .ph-loading,
  .ph-error {
    padding: 24px;
    text-align: center;
    color: var(--text-secondary);
  }

  .ph-chart {
    margin-bottom: 16px;

    &__title {
      margin-bottom: 8px;
      font-size: 14px;
      font-weight: 600;
      color: var(--primary-text);
    }
  }

  .ph-cards {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(160px, 1fr));
    gap: 8px;
  }

  .ph-card {
    padding: 10px 12px;
    background: var(--default-box-color);
    border: 1px solid var(--default-border);
    border-radius: 6px;

    &__label {
      margin-bottom: 4px;
      font-size: 12px;
      font-weight: 600;
      color: var(--text-secondary);
    }

    &__values {
      display: flex;
      gap: 12px;
      font-size: 13px;
    }

    &__ndvi {
      color: var(--art-success);
    }

    &__tws {
      color: var(--art-primary);
    }
  }
</style>
