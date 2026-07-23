<!--
  AgridataBeefSection — EU 牛肉价格段（Agridata 周度数据）

  展示欧盟成员国牛肉价格数据，自取数据（不依赖 store/aggregator）：
    - 图表1：活牛价格折线图 — 按 member_state_name 分组，展示 price（€/100kg）
    - 图表2：胴体价格折线图 — 同上

  数据源：GET /data/agridata/agridata_beef_prices
  三态：loading / error / empty（空数组或提取后无数据）
-->
<template>
  <ChainSection
    chain="beef-price"
    title="EU 牛肉价格（Agridata 周度）"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => emit('update:open', v)"
  >
    <!-- 加载中：骨架屏 -->
    <template v-if="loading">
      <div class="abf-skeleton"><el-skeleton :rows="4" animated /></div>
      <div class="abf-skeleton"><el-skeleton :rows="4" animated /></div>
    </template>

    <!-- 加载出错 -->
    <div v-else-if="error" class="abf-error">
      <el-empty description="Agridata 牛肉价格数据加载失败">
        <el-button type="primary" @click="fetchData">重试</el-button>
      </el-empty>
    </div>

    <!-- 数据为空 -->
    <div v-else-if="isEmpty" class="abf-empty">
      <el-empty description="Agridata 牛肉价格暂无数据" />
    </div>

    <!-- 数据内容 -->
    <template v-else>
      <ChartTableCard
        v-if="livePriceOption"
        title="EU 活牛价格（Young bulls）"
        :meta="livePriceMeta"
        :option="livePriceOption"
        height="360px"
      />
      <ChartTableCard
        v-if="carcassPriceOption"
        title="EU 胴体价格"
        :meta="carcassPriceMeta"
        :option="carcassPriceOption"
        height="360px"
      />
    </template>
  </ChainSection>
</template>

<script setup lang="ts">
  /**
   * AgridataBeefSection — EU 牛肉价格段
   *
   * 自取数据模式：组件 mounted 时直接调用 getAgridataBeefPricesAll() 获取全量数据，
   * 不依赖 Pinia store / country-aggregator 流程。
   *
   * 使用 extractAgridataLivePrices / extractAgridataCarcassPrices 处理原始数据，
   * 输出 PriceSeries[] 后通过 buildMultiLineChart 生成 ECharts option。
   */
  defineOptions({ name: 'AgridataBeefSection' })

  import { ref, computed, onMounted } from 'vue'
  import type { PriceSeries } from '@/types/cattle-global'
  import ChainSection from '../../components/charts/ChainSection.vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import { buildMultiLineChart } from '@/utils/cattle-global/echarts-builder'
  import { getAgridataBeefPricesAll } from '@/api/market/agridata-eu'
  import {
    extractAgridataLivePrices,
    extractAgridataCarcassPrices
  } from '../../utils/extractors-agridata'

  // ── Props ──

  const props = defineProps<{
    /** 段折叠状态 */
    open: boolean
    /** 国家 ID（仅 europe 时渲染内容） */
    countryId?: string
  }>()

  const emit = defineEmits<{
    'update:open': [v: boolean]
  }>()

  // ── 状态 ──

  const loading = ref(false)
  const error = ref<string | null>(null)
  const livePrices = ref<PriceSeries[]>([])
  const carcassPrices = ref<PriceSeries[]>([])

  // ── 数据获取 ──

  /**
   * 自取 Agridata 牛肉价格全量数据，提取活牛和胴体价格。
   *
   * 仅 europe 国家才触发数据拉取，避免其他国家产生不必要的网络请求。
   */
  async function fetchData(): Promise<void> {
    if (props.countryId !== 'europe') return

    loading.value = true
    error.value = null
    livePrices.value = []
    carcassPrices.value = []

    try {
      const allRows = await getAgridataBeefPricesAll({}, /* maxPages */ 8)
      if (allRows.length === 0) {
        // 空数据不视为错误，走空态
        loading.value = false
        return
      }

      livePrices.value = extractAgridataLivePrices(allRows)
      carcassPrices.value = extractAgridataCarcassPrices(allRows)
    } catch (e: any) {
      error.value = e?.message ?? 'Agridata 数据加载失败'
    } finally {
      loading.value = false
    }
  }

  // ── 空态判断 ──

  /** 非加载、非错误，但两条数据都为空 */
  const isEmpty = computed(
    () =>
      !loading.value &&
      !error.value &&
      livePrices.value.length === 0 &&
      carcassPrices.value.length === 0
  )

  // ── 图表 1：活牛价格多折线图 ──

  const livePriceMeta = {
    frequency: '周度',
    source: 'Agridata EU',
    unit: '€/100Kg'
  }

  const livePriceOption = computed(() => {
    if (livePrices.value.length === 0) return null
    return buildMultiLineChart(livePrices.value, 'EU 活牛价格（Young bulls）', {
      frequency: '周度',
      source: 'Agridata EU',
      unit: '€/100Kg'
    })
  })

  // ── 图表 2：胴体价格多折线图 ──

  const carcassPriceMeta = {
    frequency: '周度',
    source: 'Agridata EU',
    unit: '€/100Kg'
  }

  const carcassPriceOption = computed(() => {
    if (carcassPrices.value.length === 0) return null
    return buildMultiLineChart(carcassPrices.value, 'EU 胴体价格', {
      frequency: '周度',
      source: 'Agridata EU',
      unit: '€/100Kg'
    })
  })

  // ── 图表数量 ──

  const chartCount = computed(() => {
    let n = 0
    if (livePriceOption.value) n++
    if (carcassPriceOption.value) n++
    return n
  })

  // ── 生命周期 ──

  onMounted(() => {
    fetchData()
  })
</script>

<style scoped lang="scss">
  .abf-skeleton {
    padding: 16px;
    background: var(--default-box-color);
    border-radius: 8px;
  }

  .abf-error,
  .abf-empty {
    grid-column: 1 / -1;
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 300px;
    padding: 24px;
  }
</style>
