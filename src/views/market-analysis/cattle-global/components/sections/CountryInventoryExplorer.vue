<template>
  <div class="cgv2-cs-inventory-explorer">
    <ChartTableCard
      v-if="hasData"
      :title="cardTitle"
      :option="option"
      :meta="meta"
      :loading="loading"
      height="420px"
    >
      <template v-if="availableDimensions.length > 1" #actions>
        <el-segmented v-model="dimension" :options="dimensionOptions" size="small" />
        <el-select
          v-if="dimension === 'category' && availableCategories.length > 1"
          v-model="selectedCategory"
          size="small"
          placeholder="切换畜种"
          style="width: 140px; margin-left: 8px"
          clearable
        >
          <el-option v-for="c in availableCategories" :key="c" :label="tCategory(c)" :value="c" />
        </el-select>
        <el-select
          v-else-if="dimension === 'country' && availableCountries.length > 1"
          v-model="selectedCountry"
          size="small"
          placeholder="切换地区"
          style="width: 140px; margin-left: 8px"
          filterable
          clearable
        >
          <el-option v-for="g in availableCountries" :key="g" :label="g" :value="g" />
        </el-select>
      </template>
    </ChartTableCard>
    <div v-else-if="false" class="cgv2-cs-inventory-explorer__empty">
      <CountryEmptyState
        variant="db-missing"
        :meta="{ country: countryId, section: 'midstream', field: 'inventory-explorer' }"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
  /**
   * CountryInventoryExplorer — 存栏按国别/畜种切换面板
   *
   * 模式：
   *   - total: 6 国全存栏（已有，slaughterProduction 提取）
   *   - category: 按畜种（年龄段/类别）堆叠
   *   - country: 按国家/州/省堆叠
   *
   * 维度数据来源：
   *   - inventoryByCategory：6 国切换面板
   *   - inventoryByCountry：6 国切换面板
   */
  defineOptions({ name: 'CountryInventoryExplorer' })

  import { computed, ref } from 'vue'
  import type { CountrySectionProps } from './country-section-types'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import CountryEmptyState from '../empty/CountryEmptyState.vue'
  import { buildStackedBarChart } from '@/utils/cattle-global/echarts-builder'
  import { MIDSTREAM_LABELS } from '@/utils/cattle-global/midstream-labels'

  const props = defineProps<CountrySectionProps>()

  // ── 畜种/国家名翻译（与 CountryMidstreamSection 复用）──
  const CATEGORY_LABEL_MAP: Record<string, string> = {
    // 欧盟
    活牛总计: '活牛总计',
    '1-2岁公牛': '1-2岁公牛',
    '2岁以上公牛': '2岁以上公牛',
    '2岁以上母牛': '2岁以上母牛',
    // 美国
    'ALL CLASSES': '全部类别',
    'BULLS & STEERS, INCL BULL & STEER CALVES, GE 1 YEAR': '公牛 & 阉牛（≥1岁）',
    'CALVES, LT 1 YEAR': '犊牛（<1岁）',
    COWS: '母牛',
    'HEIFER & HEIFER CALVES, GE 1 YEAR': '育成母牛 & 育成犊牛（≥1岁）',
    'STEERS & STEER CALVES': '阉牛 & 阉牛犊',
    'COWS, BEEF': '肉用母牛',
    'COWS, MILK': '奶用母牛',
    // 加拿大
    'Total cattle (excluding calves)': '牛总数（不含犊牛）',
    'Beef cows': '肉用母牛',
    'Dairy cows': '奶用母牛',
    // 澳大利亚
    'Cattle (excl. calves)': '大牛（不含犊牛）',
    Calves: '犊牛',
    'Cows and heifers': '母牛与育成母牛',
    'Bulls, bullocks and steers': '公牛 / 阉牛',
    Lambs: '羊羔',
    Sheep: '绵羊',
    Pigs: '猪',
    Chickens: '鸡'
  }
  function tCategory(s: string): string {
    return CATEGORY_LABEL_MAP[s] || MIDSTREAM_LABELS[s] || s
  }

  // ── 维度切换 ──
  type Dimension = 'total' | 'category' | 'country'
  const dimension = ref<Dimension>('total')

  const hasCategoryData = computed(
    () => (props.data.midstream.inventoryByCategory?.length ?? 0) > 0
  )
  const hasCountryData = computed(() => (props.data.midstream.inventoryByCountry?.length ?? 0) > 0)

  const availableDimensions = computed(() => {
    const arr: { label: string; value: Dimension }[] = [{ label: '总存栏', value: 'total' }]
    if (hasCategoryData.value) arr.push({ label: '按畜种', value: 'category' })
    if (hasCountryData.value) arr.push({ label: '按地区', value: 'country' })
    return arr
  })

  const dimensionOptions = computed(() => availableDimensions.value)

  // 默认 dimension 切到第一个可用的非 total
  if (availableDimensions.value.length > 1) {
    dimension.value = availableDimensions.value[1].value
  }

  // ── 可选畜种 / 国家列表 ──
  const availableCategories = computed(() => {
    const set = new Set<string>()
    for (const r of props.data.midstream.inventoryByCategory ?? []) set.add(r.category)
    return Array.from(set).sort()
  })
  const availableCountries = computed(() => {
    const set = new Set<string>()
    for (const r of props.data.midstream.inventoryByCountry ?? []) set.add(r.geo)
    return Array.from(set).sort()
  })
  const selectedCategory = ref<string>('')
  const selectedCountry = ref<string>('')

  // 维度变化时重置选择
  import { watch } from 'vue'
  watch(
    dimension,
    (v) => {
      selectedCategory.value =
        v === 'category' && availableCategories.value.length ? availableCategories.value[0] : ''
      selectedCountry.value =
        v === 'country' && availableCountries.value.length ? availableCountries.value[0] : ''
    },
    { immediate: true }
  )

  // ── 是否显示面板 ──
  const hasData = computed(() => {
    if (dimension.value === 'total') return props.data.overview.inventory.length > 0
    if (dimension.value === 'category') return hasCategoryData.value
    if (dimension.value === 'country') return hasCountryData.value
    return false
  })

  // ── 图1：总存栏（与 CountryMidstreamSection 图2 一致）──
  const totalOption = computed(() => {
    // 复用 buildAreaChart
    const { buildAreaChart } = require('@/utils/cattle-global/echarts-builder') as any
    return buildAreaChart(
      props.data.overview.inventory.map((r) => ({ date: r.date, value: r.inventory })),
      '存栏趋势'
    )
  })

  // ── 图2：按畜种堆叠 ──
  const categoryOption = computed(() => {
    const data = props.data.midstream.inventoryByCategory ?? []
    const byDate: Record<string, Record<string, number>> = {}
    for (const r of data) {
      if (!byDate[r.date]) byDate[r.date] = {}
      const cat = tCategory(r.category)
      byDate[r.date][cat] = (byDate[r.date][cat] || 0) + r.head
    }
    const series = Object.entries(byDate)
      .map(([date, categories]) => ({ date, categories }))
      .sort((a, b) => a.date.localeCompare(b.date))
    return buildStackedBarChart(series)
  })

  // ── 图3：按地区堆叠（默认全选 Top10 地区；选中单地区时仅显示该地区）──
  const countryOption = computed(() => {
    const data = props.data.midstream.inventoryByCountry ?? []
    const byDate: Record<string, Record<string, number>> = {}
    for (const r of data) {
      if (!byDate[r.date]) byDate[r.date] = {}
      const geo = r.geo
      byDate[r.date][geo] = (byDate[r.date][geo] || 0) + r.head
    }
    const series = Object.entries(byDate)
      .map(([date, categories]) => ({ date, categories }))
      .sort((a, b) => a.date.localeCompare(b.date))
    return buildStackedBarChart(series)
  })

  const option = computed(() => {
    if (dimension.value === 'total') return totalOption.value
    if (dimension.value === 'category') return categoryOption.value
    if (dimension.value === 'country') return countryOption.value
    return totalOption.value
  })

  const meta = computed(() => {
    return (
      props.data.overview.inventoryMeta || { frequency: '年度', source: '国家统计局', unit: '头' }
    )
  })

  const cardTitle = computed(() => {
    if (dimension.value === 'total') return '存栏趋势'
    if (dimension.value === 'category') return '按畜种细分'
    if (dimension.value === 'country') return '按地区细分'
    return '存栏'
  })
</script>

<style scoped lang="scss">
  .cgv2-cs-inventory-explorer {
    display: flex;
    flex-direction: column;
  }

  .cgv2-cs-inventory-explorer__empty {
    min-height: 360px;
    background: var(--default-box-color);
    border: 1px dashed var(--default-border);
    border-radius: 8px;
  }
</style>
