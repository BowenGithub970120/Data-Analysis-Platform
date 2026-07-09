<template>
  <div class="brazil-dashboard">
    <!-- 加载中骨架屏 -->
    <div v-if="state.loading" class="brazil-dashboard__loading">
      <el-skeleton :rows="8" animated />
    </div>

    <!-- 加载出错 -->
    <div v-else-if="state.error" class="brazil-dashboard__error">
      <EmptyState
        type="error"
        :title="state.error"
        description="数据加载失败，请稍后重试"
        action-text="重试"
        @action="loadData"
      />
    </div>

    <!-- 数据为空 -->
    <div v-else-if="!state.data && !hasAnyChart" class="brazil-dashboard__empty">
      <EmptyState type="empty" title="暂无数据" description="巴西产业数据暂不可用" />
    </div>

    <!-- 数据内容 -->
    <template v-else-if="hasAnyChart">
      <!-- 上游区域 -->
      <ChainSection
        chain="upstream"
        title="上游 — 国际基准与贸易"
        :count="upstreamChartCount"
        :open="chainOpen.upstream"
        icon="⛓"
        @update:open="(v) => (chainOpen.upstream = v)"
      >
        <!-- 图A1：FAO 牛肉产业生产者价格 (USD/tonne) 多折线图 -->
        <ChartTableCard
          title="FAO 牛肉产业生产者价格 (USD/tonne)"
          :meta="{ frequency: '年度', source: 'FAO', unit: 'USD/tonne' }"
          :option="faoPriceUsdOption"
          :loading="false"
          height="360px"
        />

        <!-- 图A2：FAO 牛肉产业生产者价格指数 (PPI) 多折线图 -->
        <ChartTableCard
          title="FAO 牛肉产业生产者价格指数 (PPI)"
          :meta="{ frequency: '年度', source: 'FAO', unit: 'PPI (2014-2016=100)' }"
          :option="faoPricePpiOption"
          :loading="false"
          height="360px"
        />

        <!-- 图A3：巴西牛肉相关品类出口金额 堆积面积图 -->
        <ChartTableCard
          title="巴西牛肉相关品类出口金额"
          :meta="{ frequency: '年度', source: 'UN Comtrade', unit: 'USD' }"
          :option="comtradeBeefExportOption"
          :loading="false"
          height="360px"
        />

        <!-- 图A4：巴西牛肉相关品类进口金额 堆积面积图 -->
        <ChartTableCard
          title="巴西牛肉相关品类进口金额"
          :meta="{ frequency: '年度', source: 'UN Comtrade', unit: 'USD' }"
          :option="comtradeBeefImportOption"
          :loading="false"
          height="360px"
        />

        <!-- 图A5：巴西牛肉贸易差额 (净出口) 面积折线图 -->
        <ChartTableCard
          title="巴西牛肉贸易差额 (净出口)"
          :meta="{ frequency: '年度', source: 'UN Comtrade', unit: 'USD' }"
          :option="comtradeBeefNetTradeOption"
          :loading="false"
          height="360px"
        />
      </ChainSection>

      <!-- 中游区域 -->
      <ChainSection
        chain="midstream"
        title="中游 — 屠宰与生产"
        :count="midstreamChartCount"
        :open="chainOpen.midstream"
        icon="⛓"
        @update:open="(v) => (chainOpen.midstream = v)"
      >
        <!-- 图1a+1d：各州屠宰头数（绝对值/占比切换） -->
        <ChartTableCard
          :title="chart1Title"
          :option="chart1QuantityOption"
          :loading="false"
          :meta="chart1Meta"
          height="360px"
        >
          <template #actions>
            <el-radio-group v-model="slaughterMode.quantity" size="small">
              <el-radio-button value="absolute">绝对值</el-radio-button>
              <el-radio-button value="share">占比</el-radio-button>
            </el-radio-group>
            <el-radio-group
              v-model="slaughterFrequency.quantity"
              size="small"
              style="margin-left: 8px"
            >
              <el-radio-button value="quarterly">季度</el-radio-button>
              <el-radio-button value="halfYear">半年</el-radio-button>
              <el-radio-button value="yearly">年度</el-radio-button>
            </el-radio-group>
          </template>
        </ChartTableCard>

        <!-- 图1b+1e：各州胴体总重量（绝对值/占比切换） -->
        <ChartTableCard
          :title="chart1WeightTitle"
          :option="chart1WeightOption"
          :loading="false"
          :meta="chart1WeightMeta"
          height="360px"
        >
          <template #actions>
            <el-radio-group v-model="slaughterMode.weight" size="small">
              <el-radio-button value="absolute">绝对值</el-radio-button>
              <el-radio-button value="share">占比</el-radio-button>
            </el-radio-group>
            <el-radio-group
              v-model="slaughterFrequency.weight"
              size="small"
              style="margin-left: 8px"
            >
              <el-radio-button value="quarterly">季度</el-radio-button>
              <el-radio-button value="halfYear">半年</el-radio-button>
              <el-radio-button value="yearly">年度</el-radio-button>
            </el-radio-group>
          </template>
        </ChartTableCard>

        <!-- 图1c+1f：各州屠宰场数（绝对值/占比切换） -->
        <ChartTableCard
          :title="chart1UnitsTitle"
          :option="chart1UnitsOption"
          :loading="false"
          :meta="chart1UnitsMeta"
          height="360px"
        >
          <template #actions>
            <el-radio-group v-model="slaughterMode.units" size="small">
              <el-radio-button value="absolute">绝对值</el-radio-button>
              <el-radio-button value="share">占比</el-radio-button>
            </el-radio-group>
            <el-radio-group
              v-model="slaughterFrequency.units"
              size="small"
              style="margin-left: 8px"
            >
              <el-radio-button value="quarterly">季度</el-radio-button>
              <el-radio-button value="halfYear">半年</el-radio-button>
              <el-radio-button value="yearly">年度</el-radio-button>
            </el-radio-group>
          </template>
        </ChartTableCard>

        <!-- 图2：分品类屠宰量（4 品类累计折线） -->
        <ChartTableCard
          title="分品类屠宰量（累计）"
          :option="chart2Option"
          :loading="false"
          :meta="{ frequency: '日度', source: 'IPEA', unit: '千头' }"
          height="360px"
        />

        <!-- 图3：分品类屠宰重量（普通多系列折线） -->
        <ChartTableCard
          title="分品类屠宰重量"
          :option="chart3Option"
          :loading="false"
          :meta="{ frequency: '日度', source: 'IPEA', unit: '千吨' }"
          height="360px"
        />

        <!-- 图4：各品类屠宰均重（普通折线，非累计） -->
        <ChartTableCard
          title="各品类屠宰均重"
          :option="chart4Option"
          :loading="false"
          :meta="{ frequency: '日度', source: 'IPEA', unit: 'kg/头' }"
          height="360px"
        />
      </ChainSection>

      <!-- 下游区域 -->
      <ChainSection
        chain="downstream"
        title="下游 — 价格与期货"
        :count="downstreamChartCount"
        :open="chainOpen.downstream"
        icon="⛓"
        @update:open="(v) => (chainOpen.downstream = v)"
      >
        <!-- 图6：CEPEA 活牛价格（Boi Gordo CEPEA/ESALQ）— 日度 -->
        <ChartTableCard
          title="CEPEA 活牛价格（Boi Gordo CEPEA/ESALQ）"
          :option="chart6Option"
          :loading="false"
          :meta="{ frequency: '日度', source: 'CEPEA', unit: 'BRL/arroba' }"
          height="360px"
        />

        <!-- 图6b：IPEA 牛肉批发价指数 — 月度（独立图表，避免与日度 CEPEA 共享 x 轴被压缩） -->
        <ChartTableCard
          title="IPEA 牛肉批发价指数"
          :option="ipeaBeefIndexOption"
          :loading="false"
          :meta="{ frequency: '月度', source: 'IPEA', unit: '指数' }"
          height="360px"
        />

        <!-- CEPEA Preços：4 个价格指标 BRL/USD 双轴 -->
        <ChartTableCard
          title="CEPEA 牛肉产业价格（BRL/USD 双轴）"
          :option="cepeaPrecosOption"
          :loading="false"
          :meta="{ frequency: '日度', source: 'CEPEA', unit: 'BRL/USD per arroba' }"
          height="420px"
        />

        <!-- CEPEA 犊牛 MS 体重 -->
        <ChartTableCard
          title="CEPEA 犊牛 MS 体重"
          :option="cepeaBezerroPesoOption"
          :loading="false"
          :meta="{ frequency: '日度', source: 'CEPEA', unit: 'kg' }"
          height="360px"
        />

        <!-- 图7：IPEA 牛肉/活牛价比（面积折线图） -->
        <ChartTableCard
          title="IPEA 牛肉/活牛价比（PR 州）"
          :option="chart7Option"
          :loading="false"
          :meta="{ frequency: '日度', source: 'IPEA / DERAL', unit: '指数' }"
          height="360px"
        />

        <!-- 图8：B3 活牛期货（连续合约K线 + 成交量） -->
        <ChartTableCard
          :title="chart8Title"
          :option="chart8Option"
          :loading="false"
          :meta="{ frequency: '日度', source: 'B3', unit: 'BRL/arroba' }"
          height="420px"
        >
          <template v-if="state.data?.b3ContinuousByMonth?.length" #actions>
            <el-select
              v-model="b3SelectedMonth"
              size="small"
              placeholder="选择月份"
              style="width: 110px"
              clearable
            >
              <el-option
                v-for="m in state.data?.b3ContinuousByMonth || []"
                :key="m.monthCode"
                :label="m.label"
                :value="m.monthCode"
              />
            </el-select>
          </template>
        </ChartTableCard>
      </ChainSection>
    </template>

    <!-- 所有区域均无数据 -->
    <div v-else class="brazil-dashboard__empty">
      <EmptyState type="empty" title="暂无数据" description="巴西产业数据暂不可用" />
    </div>
  </div>
</template>

<script setup lang="ts">
  /**
   * BrazilDashboard — 巴西专属产业仪表盘（v2.5）
   *
   * 布局：
   *   上游（国际基准与贸易）：图A1 FAO USD价格 / 图A2 FAO PPI / 图A3 COMTRADE出口 / 图A4 COMTRADE进口 / 图A5 贸易差额
   *   中游（屠宰与生产）：图1 各州屠宰量 / 图2 分品类屠宰量+全国 / 图3 屠宰重量 / 图4 屠宰均重
   *   下游（价格与期货）：图6 CEPEA 活牛价格 / 图6b IPEA 牛肉批发价指数（独立月度图） / 图7 牛肉活牛价比 / 图8 B3期货K线
   *
   * 三态铁律：loading → 骨架屏 / error → EmptyState + 重试 / empty → EmptyState
   */
  defineOptions({ name: 'BrazilDashboard' })

  import { ref, reactive, computed, onMounted } from 'vue'
  import type {
    BrazilAggregatedData,
    DataLoadState,
    ChartMeta,
    PriceSeries,
    B3ContractGroup
  } from '@/types/cattle-global'
  import { aggregateBrazilData } from '@/utils/cattle-global/country-aggregator'
  // PR-3 (A2): 静态 import echarts-builder-brazil 子集（7 个函数，体积约为原文件的 1/3）。
  // 由于 BrazilDashboard 整体被 defineAsyncComponent 异步加载，这里的 import 不会进入首屏 chunk；
  // Brazil Tab 激活时才下载。climate / country / industry 页面继续走原 echarts-builder.ts。
  import {
    buildCumulativeLineChart,
    buildStackedLineChart,
    buildMultiLineChart,
    buildDualAxisMultiLineChart,
    buildAreaChart,
    buildCandlestickChart,
    buildB3ContinuousChart,
    buildSimpleLineChart
  } from '@/utils/cattle-global/echarts-builder-brazil'
  import ChainSection from './charts/ChainSection.vue'
  // PR-3 (A5): 直接 import _shared/ChartTableCard，避免走 compat 壳
  import ChartTableCard from '../../_shared/ChartTableCard.vue'
  import EmptyState from '../../_shared/EmptyState.vue'

  // ── 响应式状态 ──

  const state = reactive<DataLoadState<BrazilAggregatedData>>({
    data: null,
    loading: false,
    error: null,
    emptyReason: null
  })

  // C1 (PR-2): 下游 ChainSection 默认折叠，避免初始 17 个 ChartTableCard 同时初始化
  const chainOpen = reactive({
    upstream: true,
    midstream: true,
    downstream: false
  })

  // ── 数据加载 ──

  async function loadData(): Promise<void> {
    state.loading = true
    state.error = null
    state.emptyReason = null
    try {
      state.data = await aggregateBrazilData()
      // 默认选中交易量最大的同月连续合约（拼接后跨年最活跃的）
      if (state.data.b3ContinuousByMonth?.length > 0) {
        let best = state.data.b3ContinuousByMonth[0]
        let bestVol = best.volume.reduce((sum, p) => sum + p.value, 0)
        for (const m of state.data.b3ContinuousByMonth) {
          const vol = m.volume.reduce((sum, p) => sum + p.value, 0)
          if (vol > bestVol) {
            bestVol = vol
            best = m
          }
        }
        b3SelectedMonth.value = best.monthCode
      }
    } catch (e: any) {
      state.error = e?.message || '数据加载失败'
      state.data = null
    } finally {
      state.loading = false
    }
  }

  // ── 是否有任意图表有数据 ──

  const hasAnyChart = computed(() => {
    const d = state.data
    if (!d) return false
    return (
      d.stateSlaughterQuantity.length > 0 ||
      d.stateSlaughterWeight.length > 0 ||
      d.stateSlaughterUnits.length > 0 ||
      d.stateSlaughterQuantityShare.length > 0 ||
      d.stateSlaughterWeightShare.length > 0 ||
      d.stateSlaughterUnitsShare.length > 0 ||
      d.categoryQuantity.length > 0 ||
      d.categoryWeight.length > 0 ||
      d.categoryAvgWeight.length > 0 ||
      d.cepeaIpeaDual.cepea.length > 0 ||
      d.cepeaIpeaDual.ipea.length > 0 ||
      d.cepeaMultiPriceBrl.length > 0 ||
      d.cepeaMultiPriceUsd.length > 0 ||
      d.cepeaBezerroPeso.length > 0 ||
      d.beefCattleRatio.length > 0 ||
      d.b3Futures.length > 0 ||
      d.b3ContractGroups.length > 0 ||
      d.faoPriceUsd.length > 0 ||
      d.faoPricePpi.length > 0 ||
      d.comtradeBeefExport.length > 0 ||
      d.comtradeBeefImport.length > 0 ||
      d.comtradeBeefNetTrade.length > 0
    )
  })

  /** 上游图表数量 */
  const upstreamChartCount = computed(() => {
    let n = 0
    const d = state.data
    if (!d) return 0
    if (d.faoPriceUsd.length > 0) n++
    if (d.faoPricePpi.length > 0) n++
    if (d.comtradeBeefExport.length > 0) n++
    if (d.comtradeBeefImport.length > 0) n++
    if (d.comtradeBeefNetTrade.length > 0) n++
    return n
  })

  /** 中游图表数量 */
  const midstreamChartCount = computed(() => {
    let n = 0
    const d = state.data
    if (!d) return 0
    if (d.stateSlaughterQuantity.length > 0 || d.stateSlaughterQuantityShare.length > 0) n++
    if (d.stateSlaughterWeight.length > 0 || d.stateSlaughterWeightShare.length > 0) n++
    if (d.stateSlaughterUnits.length > 0 || d.stateSlaughterUnitsShare.length > 0) n++
    if (d.categoryQuantity.length > 0) n++
    if (d.categoryWeight.length > 0) n++
    if (d.categoryAvgWeight.length > 0) n++
    return n
  })

  /** 下游图表数量 */
  const downstreamChartCount = computed(() => {
    let n = 0
    const d = state.data
    if (!d) return 0
    if (d.cepeaIpeaDual.cepea.length > 0) n++
    if (d.cepeaIpeaDual.ipea.length > 0) n++
    if (d.cepeaMultiPriceBrl.length > 0 || d.cepeaMultiPriceUsd.length > 0) n++
    if (d.cepeaBezerroPeso.length > 0) n++
    if (d.beefCattleRatio.length > 0) n++
    if (d.b3Futures.length > 0 || d.b3ContractGroups.length > 0) n++
    return n
  })

  // ── 中游屠宰图切换模式 ──

  const slaughterMode = reactive({
    quantity: 'absolute' as 'absolute' | 'share',
    weight: 'absolute' as 'absolute' | 'share',
    units: 'absolute' as 'absolute' | 'share'
  })

  /** 频率切换（每张图独立） */
  const slaughterFrequency = reactive({
    quantity: 'quarterly' as 'quarterly' | 'halfYear' | 'yearly',
    weight: 'quarterly' as 'quarterly' | 'halfYear' | 'yearly',
    units: 'quarterly' as 'quarterly' | 'halfYear' | 'yearly'
  })

  /** B3 同月连续合约月份选择（月份代码 F/G/H/...） */
  const b3SelectedMonth = ref<string>('')

  /** 当前选中的 B3 同月连续合约（拼接 F22-F27 等同月所有年份） */
  const b3SelectedContinuous = computed(() => {
    const d = state.data
    if (!d || !d.b3ContinuousByMonth?.length) return null
    if (b3SelectedMonth.value) {
      return d.b3ContinuousByMonth.find((m) => m.monthCode === b3SelectedMonth.value) || null
    }
    // 默认选交易量最大的月份（最活跃合约的拼接）
    return d.b3ContinuousByMonth[0] || null
  })

  /** 频率标签映射 */
  const frequencyLabels: Record<string, string> = {
    quarterly: '季度',
    halfYear: '半年',
    yearly: '年度'
  }

  // ── 动态标题与 meta 辅助 ──

  // ── 图1a+1d：各州屠宰头数（绝对值 / 占比切换） ──

  const chart1Title = computed(() => {
    const freqLabel = frequencyLabels[slaughterFrequency.quantity]
    const modeLabel = slaughterMode.quantity === 'share' ? '占比' : ''
    return `各州屠宰头数${modeLabel}（堆积） — ${freqLabel}`
  })

  const chart1Meta = computed(() => {
    const freqLabel = frequencyLabels[slaughterFrequency.quantity]
    return {
      frequency: freqLabel,
      source: 'IBGE',
      unit: slaughterMode.quantity === 'share' ? '%' : '头'
    }
  })

  const chart1QuantityOption = computed(() => {
    const d = state.data
    if (!d) return {}
    const isShare = slaughterMode.quantity === 'share'
    const freq = slaughterFrequency.quantity

    let series: PriceSeries[] = []
    if (isShare) {
      if (freq === 'halfYear') series = d.stateSlaughterQuantityHalfYearShare || []
      else if (freq === 'yearly') series = d.stateSlaughterQuantityYearShare || []
      else series = d.stateSlaughterQuantityShare || []
    } else {
      if (freq === 'halfYear') series = d.stateSlaughterQuantityHalfYear || []
      else if (freq === 'yearly') series = d.stateSlaughterQuantityYear || []
      else series = d.stateSlaughterQuantity || []
    }

    if (!series.length) return {}
    const meta: ChartMeta = {
      frequency: frequencyLabels[freq],
      source: 'IBGE',
      unit: isShare ? '%' : '头'
    }
    if (isShare) {
      return buildStackedLineChart(series, chart1Title.value, meta, 0, 100)
    }
    return buildStackedLineChart(series, chart1Title.value, meta)
  })

  // ── 图1b+1e：各州胴体总重量（绝对值 / 占比切换） ──

  const chart1WeightTitle = computed(() => {
    const freqLabel = frequencyLabels[slaughterFrequency.weight]
    const modeLabel = slaughterMode.weight === 'share' ? '占比' : ''
    return `各州胴体总重量${modeLabel}（堆积） — ${freqLabel}`
  })

  const chart1WeightMeta = computed(() => {
    const freqLabel = frequencyLabels[slaughterFrequency.weight]
    return {
      frequency: freqLabel,
      source: 'IBGE',
      unit: slaughterMode.weight === 'share' ? '%' : 'kg'
    }
  })

  const chart1WeightOption = computed(() => {
    const d = state.data
    if (!d) return {}
    const isShare = slaughterMode.weight === 'share'
    const freq = slaughterFrequency.weight

    let series: PriceSeries[] = []
    if (isShare) {
      if (freq === 'halfYear') series = d.stateSlaughterWeightHalfYearShare || []
      else if (freq === 'yearly') series = d.stateSlaughterWeightYearShare || []
      else series = d.stateSlaughterWeightShare || []
    } else {
      if (freq === 'halfYear') series = d.stateSlaughterWeightHalfYear || []
      else if (freq === 'yearly') series = d.stateSlaughterWeightYear || []
      else series = d.stateSlaughterWeight || []
    }

    if (!series.length) return {}
    const meta: ChartMeta = {
      frequency: frequencyLabels[freq],
      source: 'IBGE',
      unit: isShare ? '%' : 'kg'
    }
    if (isShare) {
      return buildStackedLineChart(series, chart1WeightTitle.value, meta, 0, 100)
    }
    return buildStackedLineChart(series, chart1WeightTitle.value, meta)
  })

  // ── 图1c+1f：各州屠宰场数（绝对值 / 占比切换） ──

  const chart1UnitsTitle = computed(() => {
    const freqLabel = frequencyLabels[slaughterFrequency.units]
    const modeLabel = slaughterMode.units === 'share' ? '占比' : ''
    return `各州屠宰场数${modeLabel}（堆积） — ${freqLabel}`
  })

  const chart1UnitsMeta = computed(() => {
    const freqLabel = frequencyLabels[slaughterFrequency.units]
    return {
      frequency: freqLabel,
      source: 'IBGE',
      unit: slaughterMode.units === 'share' ? '%' : '家'
    }
  })

  const chart1UnitsOption = computed(() => {
    const d = state.data
    if (!d) return {}
    const isShare = slaughterMode.units === 'share'
    const freq = slaughterFrequency.units

    let series: PriceSeries[] = []
    if (isShare) {
      if (freq === 'halfYear') series = d.stateSlaughterUnitsHalfYearShare || []
      else if (freq === 'yearly') series = d.stateSlaughterUnitsYearShare || []
      else series = d.stateSlaughterUnitsShare || []
    } else {
      if (freq === 'halfYear') series = d.stateSlaughterUnitsHalfYear || []
      else if (freq === 'yearly') series = d.stateSlaughterUnitsYear || []
      else series = d.stateSlaughterUnits || []
    }

    if (!series.length) return {}
    const meta: ChartMeta = {
      frequency: frequencyLabels[freq],
      source: 'IBGE',
      unit: isShare ? '%' : '家'
    }
    if (isShare) {
      return buildStackedLineChart(series, chart1UnitsTitle.value, meta, 0, 100)
    }
    return buildStackedLineChart(series, chart1UnitsTitle.value, meta)
  })

  // ── 图2：分品类屠宰量（4 品类累计折线） ──

  const chart2Option = computed(() => {
    const d = state.data
    if (!d || !d.categoryQuantity.length) return {}
    return buildCumulativeLineChart(d.categoryQuantity, '分品类屠宰量（累计）', {
      frequency: '日度',
      source: 'IPEA',
      unit: '千头'
    })
  })

  // ── 图3：分品类屠宰重量（普通多系列折线，非累计） ──

  const chart3Option = computed(() => {
    const d = state.data
    if (!d || !d.categoryWeight.length) return {}
    return buildMultiLineChart(d.categoryWeight, '分品类屠宰重量', {
      frequency: '日度',
      source: 'IPEA',
      unit: '千吨'
    })
  })

  // ── 图4：各品类屠宰均重（普通折线，非累计） ──

  const chart4Option = computed(() => {
    const d = state.data
    if (!d || !d.categoryAvgWeight.length) return {}
    return buildMultiLineChart(d.categoryAvgWeight, '各品类屠宰均重', {
      frequency: '日度',
      source: 'IPEA',
      unit: 'kg/头'
    })
  })

  // ── 图A1：FAO 牛肉产业生产者价格 (USD/tonne) 多折线图 ──

  const faoPriceUsdOption = computed(() => {
    const d = state.data
    if (!d || !d.faoPriceUsd?.length) return {}
    return buildMultiLineChart(d.faoPriceUsd, '', {
      frequency: '年度',
      source: 'FAO',
      unit: 'USD/tonne'
    })
  })

  // ── 图A2：FAO 牛肉产业生产者价格指数 (PPI) 多折线图 ──

  const faoPricePpiOption = computed(() => {
    const d = state.data
    if (!d || !d.faoPricePpi?.length) return {}
    return buildMultiLineChart(d.faoPricePpi, '', {
      frequency: '年度',
      source: 'FAO',
      unit: 'PPI (2014-2016=100)'
    })
  })

  // ── 图A3：COMTRADE 出口堆积面积图 ──

  const comtradeBeefExportOption = computed(() => {
    const d = state.data
    if (!d || !d.comtradeBeefExport?.length) return {}
    return buildStackedLineChart(d.comtradeBeefExport, '', {
      frequency: '年度',
      source: 'UN Comtrade',
      unit: 'USD'
    })
  })

  // ── 图A4：COMTRADE 进口堆积面积图 ──

  const comtradeBeefImportOption = computed(() => {
    const d = state.data
    if (!d || !d.comtradeBeefImport?.length) return {}
    return buildStackedLineChart(d.comtradeBeefImport, '', {
      frequency: '年度',
      source: 'UN Comtrade',
      unit: 'USD'
    })
  })

  // ── 图A5：COMTRADE 贸易差额面积折线图 ──

  const comtradeBeefNetTradeOption = computed(() => {
    const d = state.data
    if (!d || !d.comtradeBeefNetTrade?.length) return {}
    // buildAreaChart 接受 PricePoint[]，从 PriceSeries[] 中取首条序列
    const series = d.comtradeBeefNetTrade[0]
    if (!series?.data?.length) return {}
    return buildAreaChart(series.data, '', undefined, {
      frequency: '年度',
      source: 'UN Comtrade',
      unit: 'USD'
    })
  })

  // ── 图6：CEPEA 活牛价格（Boi Gordo CEPEA/ESALQ）— 日度 ──
  // 修复：原图6 把日度 CEPEA 与月度 IPEA 共享 x 轴（buildDualAxisLineChart），
  // IPEA 月度数据点被压到与 CEPEA 日度数据相同的 x 轴长度上，导致 IPEA 折线被压缩、显示不全。
  // 现将 IPEA 拆为独立图表（图6b），图6 仅展示日度 CEPEA。
  const chart6Option = computed(() => {
    const d = state.data
    if (!d || !d.cepeaIpeaDual.cepea.length) return {}
    return buildAreaChart(
      d.cepeaIpeaDual.cepea,
      'CEPEA 活牛价格（Boi Gordo CEPEA/ESALQ）',
      undefined,
      { frequency: '日度', source: 'CEPEA', unit: 'BRL/arroba' }
    )
  })

  // ── 图6b：IPEA 牛肉批发价指数 — 月度（独立折线图） ──
  const ipeaBeefIndexOption = computed(() => {
    const d = state.data
    if (!d || !d.cepeaIpeaDual.ipea.length) return {}
    return buildSimpleLineChart(d.cepeaIpeaDual.ipea, 'IPEA 牛肉批发价指数', {
      frequency: '月度',
      source: 'IPEA',
      unit: '指数'
    })
  })

  // ── CEPEA Preços：4 个价格指标 BRL/USD 双轴 ──

  const cepeaPrecosOption = computed(() => {
    const d = state.data
    if (!d || (!d.cepeaMultiPriceBrl.length && !d.cepeaMultiPriceUsd.length)) return {}
    return buildDualAxisMultiLineChart(
      d.cepeaMultiPriceBrl,
      d.cepeaMultiPriceUsd,
      'CEPEA 牛肉产业价格（BRL/USD 双轴）',
      { frequency: '日度', source: 'CEPEA', unit: 'BRL/USD per arroba' },
      'BRL/arroba',
      'USD/arroba'
    )
  })

  // ── CEPEA 犊牛 MS 体重 ──

  const cepeaBezerroPesoOption = computed(() => {
    const d = state.data
    if (!d || !d.cepeaBezerroPeso.length) return {}
    return buildAreaChart(d.cepeaBezerroPeso, 'CEPEA 犊牛 MS 体重', undefined, {
      frequency: '日度',
      source: 'CEPEA',
      unit: 'kg'
    })
  })

  // ── 图7：IPEA 牛肉/活牛价比（面积折线图） ──

  const chart7Option = computed(() => {
    const d = state.data
    if (!d || !d.beefCattleRatio.length || !d.beefCattleRatio[0]?.data.length) return {}
    const series = d.beefCattleRatio[0]
    return buildAreaChart(series.data, series.name || 'IPEA 牛肉/活牛价比（PR 州）', undefined, {
      frequency: series.frequency || '日度',
      source: series.source || 'IPEA / DERAL',
      unit: series.unit || '指数'
    })
  })

  // ── 图8：B3 活牛期货（同月连续合约K线 + 成交量右轴） ──

  const chart8Title = computed(() => {
    if (b3SelectedContinuous.value) {
      return `B3 活牛期货 — ${b3SelectedContinuous.value.label}连续合约`
    }
    return 'B3 活牛期货'
  })

  const chart8Option = computed(() => {
    const d = state.data
    if (!d) return {}
    // 优先使用同月连续合约图（拼接 F22-F27 等）
    if (b3SelectedContinuous.value && b3SelectedContinuous.value.ohlc.length) {
      return buildB3ContinuousChart(
        b3SelectedContinuous.value,
        { frequency: '日度', source: 'B3', unit: 'BRL/arroba' },
        'BRL/arroba',
        '合约数'
      )
    }
    // 回退到旧的主力合约图
    if (d.b3Futures.length) {
      return buildCandlestickChart(
        d.b3Futures,
        undefined,
        { frequency: '日度', source: 'B3', unit: 'BRL' },
        'BRL',
        '合约'
      )
    }
    return {}
  })

  // ── 挂载时加载 ──

  onMounted(() => {
    loadData()
  })
</script>

<style lang="scss" scoped>
  .brazil-dashboard {
    display: flex;
    flex-direction: column;
    gap: 16px;
    width: 100%;
  }

  .brazil-dashboard__loading {
    padding: 24px;
    background: var(--default-box-color, #fff);
    border-radius: var(--radius-lg, 12px);
  }

  .brazil-dashboard__error,
  .brazil-dashboard__empty {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 400px;
    padding: 24px;
    background: var(--default-box-color, #fff);
    border-radius: var(--radius-lg, 12px);
  }

  @media (max-width: 767.98px) {
    .brazil-dashboard {
      gap: 12px;
    }
  }
</style>
