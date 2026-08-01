<!--
  PastureGraceSection — GRACE 地下水储量异常 (TWS)

  独立数据源：通过 usePastureHealth composable 调用 /grace/* API
  展示：区域选择器 + TWS 柱状图 + 趋势标签 + 汇总卡片
-->
<template>
  <div v-if="loading" class="pgrace-loading">
    <el-icon class="is-loading"><i class="el-icon-loading" /></el-icon>
    加载 GRACE 地下水数据...
  </div>

  <div v-else-if="error" class="pgrace-error">
    <el-alert :title="error" type="error" :closable="false" show-icon />
  </div>

  <template v-else>
    <!-- TWS 柱状图 -->
    <ChartTableCard
      v-if="twsChartOption"
      height="380px"
      :option="twsChartOption"
      :loading="false"
      :meta="{
        frequency: '月度',
        source: 'NASA GRACE/PDSI',
        unit: 'cm 等效水柱高',
        updateFrequency: '每月15号左右'
      }"
      title="TWS 地下水储量异常"
      badge="GRACE"
    >
      <template #title-extra>
        <el-select
          v-model="selectedRegion"
          placeholder="选择牧区"
          size="small"
          style="width: 180px"
          @change="onRegionChange"
        >
          <el-option v-for="r in regions" :key="r.value" :label="r.label" :value="r.value" />
        </el-select>
        <el-tag v-if="twsTrend?.trend" :type="trendTagType" size="small" effect="dark">
          {{ trendLabel }}
        </el-tag>
      </template>
    </ChartTableCard>
  </template>
</template>

<script setup lang="ts">
  import { computed, onMounted } from 'vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import { usePastureHealth } from '../../composables/use-pasture-health'

  defineOptions({ name: 'PastureGraceSection' })

  const { loading, error, selectedRegion, twsChartOption, twsTrend, fetchAll, selectRegion } =
    usePastureHealth()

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
    if (t === 'improving') return `↑ 恢复中 (+${s} cm/年)`
    if (t === 'declining') return `↓ 消耗中 (${s} cm/年)`
    return `→ 稳定 (${s} cm/年)`
  })

  function onRegionChange(region: string) {
    selectRegion(region)
  }

  onMounted(() => {
    fetchAll()
  })
</script>

<style scoped lang="scss">
  .pgrace-loading,
  .pgrace-error {
    padding: 24px;
    color: var(--text-secondary);
    text-align: center;
  }
</style>
