<!--
  BrazilLiveCattleSection — 巴西上游活牛与原材料段
  从原 BrazilDownstream 移入：D1(CEPEA活牛价+IPEA双轴)/D2(CEPEA多指标,BRL/USD切换)/D6(B3活牛期货)
-->
<template>
  <ChainSection
    chain="live-cattle"
    title="S2 养殖"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <!-- D1：CEPEA 活牛价格 + IPEA 牛肉批发价指数 双轴图 -->
    <ChartTableCard
      v-if="chart6DualOption"
      title="活牛价格（Boi Gordo）"
      :option="chart6DualOption"
      :meta="{
        frequency: '日度/月度',
        source: 'CEPEA / IPEA',
        unit: 'BRL/arroba + 指数',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      height="360px"
    />
    <!-- D2：CEPEA 多指标（BRL/USD 切换） -->
    <ChartTableCard
      v-if="cepeaPriceOption"
      title="活牛价格"
      :option="cepeaPriceOption"
      :meta="{
        frequency: '日度',
        source: 'CEPEA',
        unit:
          cepeaUnit === 'BRL'
            ? 'BRL/arroba'
            : cepeaUnit === 'USD'
              ? 'USD/arroba'
              : 'BRL/arroba + USD/arroba',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      height="360px"
    >
      <template #actions>
        <el-radio-group v-model="cepeaUnit" size="small">
          <el-radio-button value="BRL">BRL</el-radio-button>
          <el-radio-button value="USD">USD</el-radio-button>
          <el-radio-button value="both">双单位</el-radio-button>
        </el-radio-group>
      </template>
    </ChartTableCard>
    <!-- D6：B3 活牛期货 -->
    <ChartTableCard
      v-if="chart8Option"
      :title="chart8Title"
      :option="chart8Option"
      :meta="{
        frequency: '日度',
        source: 'B3',
        unit: 'BRL/arroba',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      height="420px"
    >
      <template v-if="b3MonthOptions.length" #actions>
        <el-select
          v-model="b3SelectedMonth"
          size="small"
          placeholder="选择月份"
          style="width: 110px"
          clearable
        >
          <el-option
            v-for="m in b3MonthOptions"
            :key="m.monthCode"
            :label="m.label"
            :value="m.monthCode"
          />
        </el-select>
      </template>
    </ChartTableCard>
    <!-- D6 matrix：价差矩阵热力图（对角线=当日价格，下三角=近月−远月价差；点击格子弹出价差走势） -->
    <div
      v-if="matrixOption"
      class="brazil-live__matrix-card"
      style="
        padding: 1rem 1.25rem;
        background: var(--color-background-primary);
        border: 0.5px solid var(--color-border-tertiary);
        border-radius: var(--border-radius-lg);
      "
    >
      <div
        style="
          display: flex;
          align-items: center;
          justify-content: space-between;
          margin-bottom: 8px;
        "
      >
        <div style="display: flex; gap: 12px; align-items: center">
          <span style="font-size: 14px; font-weight: 500">价差矩阵</span>
          <el-button size="small" link type="primary" @click="openSpreadDialog">
            价差分析
          </el-button>
        </div>
        <el-select
          v-if="b3MatrixDates.length"
          v-model="b3MatrixDate"
          size="small"
          placeholder="选择日期"
          style="width: 140px"
        >
          <el-option v-for="d in b3MatrixDates" :key="d" :label="d" :value="d" />
        </el-select>
      </div>
      <div ref="matrixChartRef" class="brazil-live__matrix-chart" style="height: 380px"></div>
      <p style="margin: 8px 0 0; font-size: 12px; color: var(--color-text-tertiary)">
        对角线 = 各月合约当日价格；下三角 = 近月 − 远月价差（红=近月升水，绿=近月贴水）。
        点击价差格子可查看该两月合约价差历史走势。已到期月份合约（如 26 年 1-6
        月）当日无报价，不显示。
      </p>
    </div>
    <!-- 价差分析弹窗：两月合约价差走势 -->
    <el-dialog
      v-model="spreadDialogVisible"
      title="两月合约价差分析"
      width="720px"
      destroy-on-close
      append-to-body
    >
      <div style="display: flex; gap: 12px; align-items: center; margin-bottom: 12px">
        <span style="font-size: 13px; color: var(--color-text-secondary)">合约 A</span>
        <el-select v-model="spreadMonthA" size="small" style="width: 120px" placeholder="选择月份">
          <el-option
            v-for="m in b3MonthOptions"
            :key="m.monthCode"
            :label="m.label"
            :value="m.monthCode"
          />
        </el-select>
        <span style="font-size: 13px; color: var(--color-text-secondary)">合约 B</span>
        <el-select v-model="spreadMonthB" size="small" style="width: 120px" placeholder="选择月份">
          <el-option
            v-for="m in b3MonthOptions"
            :key="m.monthCode"
            :label="m.label"
            :value="m.monthCode"
          />
        </el-select>
      </div>
      <div
        v-if="spreadOption"
        ref="spreadChartRef"
        class="brazil-live__spread-chart"
        style="height: 380px"
      ></div>
      <el-empty v-else description="请选择两个不同月份的合约" :image-size="60" />
    </el-dialog>
    <!-- D9：期现结构图 — 同日期、近月→连1→…连11 共 12 个合约按到期顺序连成曲线 + 现货基准线 -->
    <ChartTableCard
      v-if="b3TsOption"
      title="期现结构"
      :option="b3TsOption"
      :meta="{
        frequency: '日度（交易日快照）',
        source: 'B3 + CEPEA Boi Gordo',
        unit: 'BRL/arroba',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      height="420px"
    >
      <template #title-extra>
        <div class="selector-inline">
          <span class="selector-label">日期：</span>
          <el-select v-model="b3TsDate" size="small" style="width: 150px" placeholder="选择交易日">
            <el-option v-for="d in b3MatrixDates" :key="d" :label="d" :value="d" />
          </el-select>
        </div>
      </template>
    </ChartTableCard>
    <!-- D10：价格季节性图 — 选定合约按日历月聚合均值 -->
    <ChartTableCard
      v-if="b3SeasonOption"
      title="价格季节性"
      :option="b3SeasonOption"
      :meta="{
        frequency: '日历月均价（多年聚合）',
        source: 'B3',
        unit: 'BRL/arroba',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      height="380px"
    >
      <template #title-extra>
        <div class="selector-inline">
          <span class="selector-label">合约：</span>
          <el-select
            v-model="b3SeasonContract"
            size="small"
            style="width: 130px"
            placeholder="选择合约"
          >
            <el-option
              v-for="m in b3SeasonOptions"
              :key="m.monthCode"
              :label="m.label"
              :value="m.monthCode"
            />
          </el-select>
        </div>
      </template>
    </ChartTableCard>
    <!-- D7：B3 牛肉上市企业股价 K 线图 -->
    <ChartTableCard
      v-if="beefStockKlineOption"
      title="牛肉企业股价（B3 上市）"
      :option="beefStockKlineOption"
      :meta="{
        frequency: '日度',
        source: 'Yahoo Finance / B3',
        unit: 'BRL',
        updateFrequency: '每日（交易日），滞后1天'
      }"
      height="420px"
    >
      <template #title-extra>
        <div class="selector-inline">
          <span class="selector-label">企业：</span>
          <el-select
            v-model="selectedStockSymbol"
            size="small"
            style="width: 120px"
            @change="onStockSymbolChange"
          >
            <el-option
              v-for="sym in availableStockSymbols"
              :key="sym"
              :label="BEEF_STOCK_NAMES[sym] || sym"
              :value="sym"
            />
          </el-select>
        </div>
      </template>
    </ChartTableCard>
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'BrazilLiveCattleSection' })

  import { ref, computed, nextTick, onMounted, onBeforeUnmount, watch } from 'vue'
  import type { BrazilAggregatedData } from '@/types/cattle-global'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import {
    buildMultiLineChart,
    buildCandlestickChart,
    buildB3ContinuousChart,
    buildB3ContinuousDualChart,
    buildFuturesMatrixHeatmap,
    buildFuturesSpreadChart,
    buildB3TermStructureChart,
    buildSeasonalityChart,
    getFuturesMatrixDates
  } from '@/utils/cattle-global/echarts-builder'
  import { echarts } from '@/plugins/echarts'
  import { makeTooltipFormatter, formatXAxisDate } from '@/utils/cattle-global/date-format'
  import { getTableData } from '@/api/market/cattle-global'

  // ── B3 牛肉企业股价 ──
  interface BeefStockRow {
    date: string
    symbol: string
    symbol_name: string
    open: number | null
    high: number | null
    low: number | null
    close: number | null
    volume: number | null
  }

  const BEEF_STOCK_NAMES: Record<string, string> = {
    'JBSS3.SA': 'JBS',
    'MBRF3.SA': 'MBRF (ex-Marfrig)',
    'BEEF3.SA': 'Minerva'
  }

  const beefStocksLoading = ref(false)
  const beefStocksError = ref<string | null>(null)
  const beefStocksData = ref<BeefStockRow[]>([])
  const selectedStockSymbol = ref<string>('')
  // 用户是否手动选过企业；未选过时按“数据最新”自动选默认，
  // 避免默认退市代码 JBSS3.SA（库内仅到 2025-08）导致图表显示陈旧数据
  const userSelectedStock = ref<boolean>(false)

  async function fetchBeefStocks() {
    beefStocksLoading.value = true
    beefStocksError.value = null
    try {
      const result = await getTableData('brazil', 'b3_beef_stocks', 1, 50000)
      const cols = result.columns ?? []
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const idx = (name: string) => cols.findIndex((c: any) => c.name === name)
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      beefStocksData.value = (result.rows ?? []).map((row: any[]) => ({
        date: row[idx('date')] ?? '',
        symbol: row[idx('symbol')] ?? '',
        symbol_name: row[idx('symbol_name')] ?? '',
        open: row[idx('open')],
        high: row[idx('high')],
        low: row[idx('low')],
        close: row[idx('close')],
        volume: row[idx('volume')]
      }))
      // 首次加载（用户未手动选择）时，自动选中“数据最新”的企业代码，
      // 避免默认 JBSS3.SA（已退市，库内仅到 2025-08）导致图表显示陈旧数据
      if (!userSelectedStock.value && beefStocksData.value.length) {
        const bySymMax = new Map<string, string>()
        for (const r of beefStocksData.value) {
          if (!r.date) continue
          const cur = bySymMax.get(r.symbol)
          if (!cur || r.date > cur) bySymMax.set(r.symbol, r.date)
        }
        let best = ''
        let bestDate = ''
        for (const [s, d] of bySymMax) {
          if (d > bestDate) {
            bestDate = d
            best = s
          }
        }
        if (best) selectedStockSymbol.value = best
      }
    } catch (e: unknown) {
      beefStocksError.value = e instanceof Error ? e.message : '获取 B3 牛肉企业股价失败'
    } finally {
      beefStocksLoading.value = false
    }
  }

  function onStockSymbolChange(val: string) {
    selectedStockSymbol.value = val
    userSelectedStock.value = true
  }

  const availableStockSymbols = computed(() => {
    const symbols = [...new Set(beefStocksData.value.map((r) => r.symbol))]
    return symbols.length > 0 ? symbols : Object.keys(BEEF_STOCK_NAMES)
  })

  const beefStockKlineOption = computed(() => {
    if (!beefStocksData.value.length) return null
    const filtered = beefStocksData.value
      .filter((r) => r.symbol === selectedStockSymbol.value && r.date)
      .sort((a, b) => a.date.localeCompare(b.date))
    if (!filtered.length) return null

    const dates = filtered.map((r) => r.date)
    const ohlc: [number, number, number, number][] = filtered.map((r) => [
      r.open ?? 0,
      r.close ?? 0,
      r.low ?? 0,
      r.high ?? 0
    ])
    const volumes = filtered.map((r) => r.volume ?? 0)
    const closes = filtered.map((r) => r.close ?? null)

    return {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' },
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any[]) => {
          if (!params.length) return ''
          const date = params[0].axisValue
          const item = filtered.find((r) => r.date === date)
          if (!item) return date
          const fmt = (v: number | null) => (v != null ? v.toFixed(2) : '-')
          return (
            `<strong>${date}</strong><br/>` +
            `<span style="color:#e74c3c">●</span> 开盘: <strong>${fmt(item.open)}</strong><br/>` +
            `<span style="color:#27ae60">●</span> 收盘: <strong>${fmt(item.close)}</strong><br/>` +
            `<span style="color:#f39c12">●</span> 最高: <strong>${fmt(item.high)}</strong><br/>` +
            `<span style="color:#3498db">●</span> 最低: <strong>${fmt(item.low)}</strong><br/>` +
            `成交量: <strong>${item.volume != null ? (item.volume / 1e6).toFixed(2) + 'M' : '-'}</strong>`
          )
        }
      },
      legend: { data: ['K线', '收盘价', '成交量'], bottom: 0, textStyle: { fontSize: 11 } },
      xAxis: {
        type: 'category',
        data: dates,
        axisLabel: { fontSize: 11, formatter: (v: string) => (v.length > 10 ? v.slice(0, 10) : v) },
        boundaryGap: true
      },
      yAxis: [
        {
          type: 'value',
          name: 'BRL',
          scale: true,
          axisLabel: { fontSize: 11, formatter: (v: number) => v.toFixed(2) }
        },
        {
          type: 'value',
          name: '成交量',
          scale: true,
          axisLabel: { fontSize: 11, formatter: (v: number) => (v / 1e6).toFixed(0) + 'M' },
          splitLine: { show: false }
        }
      ],
      dataZoom: [
        { type: 'slider', start: 60, end: 100, bottom: 30, height: 16 },
        { type: 'inside', start: 60, end: 100 }
      ],
      series: [
        {
          name: 'K线',
          type: 'candlestick',
          data: ohlc,
          itemStyle: {
            color: '#e74c3c',
            color0: '#27ae60',
            borderColor: '#e74c3c',
            borderColor0: '#27ae60'
          }
        },
        {
          name: '收盘价',
          type: 'line',
          data: closes,
          smooth: true,
          symbol: 'none',
          lineStyle: { width: 1, color: '#95a5a6', type: 'dashed' },
          yAxisIndex: 0
        },
        {
          name: '成交量',
          type: 'bar',
          data: volumes,
          yAxisIndex: 1,
          itemStyle: { color: 'rgba(91,143,249,0.3)' }
        }
      ],
      grid: { top: 20, right: 60, bottom: 60, left: 60, containLabel: true }
    }
  })

  onMounted(() => {
    fetchBeefStocks()
  })

  const props = defineProps<{
    data: BrazilAggregatedData | null
    open: boolean
  }>()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  // CEPEA 指标名 → 中文名称映射（模块级常量）
  const ZH_NAMES: Record<string, string> = {
    'Boi Gordo CEPEA/ESALQ': '育肥牛价格（CEPEA/ESALQ）',
    'Boi Gordo SP A Prazo': '育肥牛远期价（圣保罗州）',
    'Bezerro MS Preço': '犊牛价格（南马托格罗索州）',
    'Bezerro SP': '犊牛价格（圣保罗州）'
  }

  const b3SelectedMonth = ref<string>('')
  const cepeaUnit = ref<'BRL' | 'USD' | 'both'>('BRL')

  // 月份下拉：标准月份合约（monthNum>0）+ 连续合约 BGIc1（monthNum=0）。
  // 连续合约作为独立「连续」可选项保留在列表中（2026-09-05 用户要求可在下拉框选中 BGIc1）。
  const b3MonthOptions = computed(() => {
    const d = props.data
    if (!d || !d.b3ContinuousByMonth?.length) return []
    return d.b3ContinuousByMonth.filter((m) => m.monthNum >= 0)
  })

  const b3SelectedContinuous = computed(() => {
    const d = props.data
    if (!d || !d.b3ContinuousByMonth?.length) return null
    if (b3SelectedMonth.value) {
      return d.b3ContinuousByMonth.find((m) => m.monthCode === b3SelectedMonth.value) || null
    }
    // 默认显示主力连续合约（BGIc1，自动换月）；若无则取第一个标准月份
    return d.b3ContinuousByMonth[0] || null
  })

  // D1：CEPEA 活牛价格 + IPEA 牛肉批发价指数 双轴
  const chart6DualOption = computed(() => {
    const d = props.data
    if (!d) return null
    const cepeaData = d.cepeaIpeaDual.cepea || []
    const ipeaData = d.cepeaIpeaDual.ipea || []
    if (!cepeaData.length && !ipeaData.length) return null

    const sortedCepea = [...cepeaData].sort((a, b) => a.date.localeCompare(b.date))
    const cepeaDates = sortedCepea.map((p) => p.date)
    const ipeaMap = new Map(ipeaData.map((p) => [p.date, p.value]))
    const ipeaAligned: (number | null)[] = cepeaDates.map((dt) => {
      if (ipeaMap.has(dt)) return ipeaMap.get(dt)!
      const monthKey = dt.slice(0, 7)
      for (const [k, v] of ipeaMap) {
        if (k.startsWith(monthKey)) return v
      }
      return null
    })

    return {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' },
        formatter: makeTooltipFormatter(cepeaDates)
      },
      legend: {
        data: ['活牛价格', '批发价指数'],
        bottom: 0,
        type: 'scroll',
        textStyle: { fontSize: 11 }
      },
      xAxis: {
        type: 'category',
        data: cepeaDates,
        axisLabel: {
          rotate: cepeaDates.length > 30 ? 45 : 0,
          formatter: (value: string) => formatXAxisDate(value, cepeaDates)
        }
      },
      yAxis: [
        {
          type: 'value',
          name: '雷亚尔/阿罗巴',
          axisLabel: {
            formatter: (v: number) => v.toLocaleString('zh-CN', { maximumFractionDigits: 0 })
          }
        },
        {
          type: 'value',
          name: '指数',
          axisLabel: {
            formatter: (v: number) => v.toLocaleString('zh-CN', { maximumFractionDigits: 2 })
          }
        }
      ],
      series: [
        {
          name: '活牛价格',
          type: 'line',
          data: sortedCepea.map((p) => p.value),
          smooth: true,
          connectNulls: true,
          symbol: 'none',
          areaStyle: { opacity: 0.1, color: '#5B8FF9' },
          lineStyle: { width: 2, color: '#5B8FF9' }
        },
        {
          name: '批发价指数',
          type: 'line',
          yAxisIndex: 1,
          data: ipeaAligned,
          smooth: true,
          connectNulls: false,
          symbol: 'none',
          lineStyle: { width: 2, color: '#F6903D', type: 'dashed' }
        }
      ],
      grid: { top: 40, right: 80, bottom: 60, left: 60, containLabel: true },
      dataZoom: [
        { type: 'slider', start: 0, end: 100, bottom: 30, height: 16 },
        { type: 'inside', start: 0, end: 100 }
      ]
    }
  })

  // D2：CEPEA 多指标（BRL/USD/Both 按 cepeaUnit 切换）
  const cepeaPriceOption = computed(() => {
    const d = props.data
    if (!d) return null

    if (cepeaUnit.value === 'both') {
      const brlSeries = d.cepeaMultiPriceBrl
      const usdSeries = d.cepeaMultiPriceUsd
      if (!brlSeries.length || !usdSeries.length) return null

      // 以 BRL 第一个指标的日期为主轴
      const brlData0 = brlSeries[0]?.data ?? []
      if (!brlData0.length) return null
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const allDates = brlData0.map((p: any) => p.date)

      // 构建 series：遍历四个指标，每个指标 BRL+USD 两条线，同名（共享图例项）
      const legendData: string[] = []
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const seriesList: any[] = []

      for (let i = 0; i < brlSeries.length; i++) {
        const brlItem = brlSeries[i]
        const usdItem = usdSeries[i]
        if (!brlItem || !usdItem) continue
        const zhName = ZH_NAMES[brlItem.name] || brlItem.name
        legendData.push(zhName)

        // BRL 线
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const brlMap = new Map(brlItem.data.map((p: any) => [p.date, p.value]))
        const brlData = allDates.map((dt: string) => brlMap.get(dt) ?? null)
        seriesList.push({
          name: zhName,
          type: 'line',
          data: brlData,
          smooth: true,
          connectNulls: true,
          symbol: 'none',
          yAxisIndex: 0,
          lineStyle: { width: 2, color: '#5B8FF9' },
          areaStyle: { opacity: 0.05, color: '#5B8FF9' }
        })

        // USD 线（同名，共享图例）
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const usdMap = new Map(usdItem.data.map((p: any) => [p.date, p.value]))
        const usdData = allDates.map((dt: string) => usdMap.get(dt) ?? null)
        seriesList.push({
          name: zhName,
          type: 'line',
          data: usdData,
          smooth: true,
          connectNulls: true,
          symbol: 'none',
          yAxisIndex: 1,
          lineStyle: { width: 2, color: '#F6903D', type: 'dashed' }
        })
      }

      return {
        tooltip: {
          trigger: 'axis',
          axisPointer: { type: 'cross' },
          formatter: makeTooltipFormatter(allDates)
        },
        legend: {
          data: legendData,
          bottom: 0,
          type: 'scroll',
          textStyle: { fontSize: 11 }
        },
        xAxis: {
          type: 'category',
          data: allDates,
          axisLabel: {
            rotate: allDates.length > 30 ? 45 : 0,
            formatter: (value: string) => formatXAxisDate(value, allDates)
          }
        },
        yAxis: [
          {
            type: 'value',
            name: '雷亚尔/阿罗巴',
            axisLabel: {
              formatter: (v: number) => v.toLocaleString('zh-CN', { maximumFractionDigits: 0 })
            }
          },
          {
            type: 'value',
            name: '美元/阿罗巴',
            axisLabel: {
              formatter: (v: number) => v.toLocaleString('zh-CN', { maximumFractionDigits: 2 })
            }
          }
        ],
        series: seriesList,
        grid: { top: 40, right: 80, bottom: 60, left: 60, containLabel: true },
        dataZoom: [
          { type: 'slider', start: 0, end: 100, bottom: 30, height: 16 },
          { type: 'inside', start: 0, end: 100 }
        ]
      }
    }

    const dataSource = cepeaUnit.value === 'BRL' ? d.cepeaMultiPriceBrl : d.cepeaMultiPriceUsd
    if (!dataSource.length) return null
    const unitLabel = cepeaUnit.value === 'BRL' ? 'BRL/arroba' : 'USD/arroba'
    return buildMultiLineChart(dataSource, `活牛价格（${unitLabel}）`, {
      frequency: '日度',
      source: 'CEPEA',
      unit: unitLabel
    })
  })

  // D6：B3 活牛期货
  const chart8Title = computed(() => {
    if (b3SelectedContinuous.value) return `活牛期货 — ${b3SelectedContinuous.value.label}连续合约`
    return '活牛期货'
  })

  const chart8Option = computed(() => {
    const d = props.data
    if (!d) return null
    const byMonth = d.b3ContinuousByMonth || []
    const sel = b3SelectedContinuous.value
    // 连续视图（选中 BGIc1 或 BGImc）：叠加两条连续线（BGIc1 + BGImc），
    // 构成本节"活牛期货两条线"；两条都可用时优先双线对比，否则退回单 K 线。
    if (sel && sel.monthNum === 0 && sel.ohlc.length) {
      const bgic1 = byMonth.find((m) => m.monthCode === 'BGIc1')
      const bgimc = byMonth.find((m) => m.monthCode === 'BGImc')
      if (bgic1 && bgimc && bgic1.ohlc.length && bgimc.ohlc.length) {
        return buildB3ContinuousDualChart(
          bgic1,
          bgimc,
          {
            frequency: '日度',
            source: 'B3（BGIc1=Investing.com 连续 / BGImc=rb3 近月拼接）',
            unit: 'BRL/arroba',
            updateFrequency: '每日（交易日）'
          },
          'BRL/arroba'
        )
      }
      // 仅一条连续合约可用 → 单 K 线
      return buildB3ContinuousChart(
        sel,
        {
          frequency: '日度',
          source: 'B3',
          unit: 'BRL/arroba',
          updateFrequency: '每日（交易日）'
        },
        'BRL/arroba',
        '合约数'
      )
    }
    if (sel && sel.ohlc.length) {
      // 具体月份合约：单 K 线
      return buildB3ContinuousChart(
        sel,
        {
          frequency: '日度',
          source: 'B3',
          unit: 'BRL/arroba',
          updateFrequency: '每日（交易日）'
        },
        'BRL/arroba',
        '合约数'
      )
    }
    if (d.b3Futures.length) {
      return buildCandlestickChart(
        d.b3Futures,
        undefined,
        {
          frequency: '日度',
          source: 'B3',
          unit: 'BRL',
          updateFrequency: '每日（交易日），滞后1天'
        },
        'BRL',
        '合约'
      )
    }
    return null
  })

  // ── D6 matrix：价差矩阵热力图 ──
  const b3MatrixDates = computed(() => getFuturesMatrixDates(b3MonthOptions.value, 120))
  const b3MatrixDate = ref<string>('')
  const matrixOption = computed(() => {
    const months = b3MonthOptions.value
    if (!months.length || !b3MatrixDate.value) return null
    return buildFuturesMatrixHeatmap(
      months,
      b3MatrixDate.value,
      {
        frequency: '日度',
        source: 'B3',
        unit: 'BRL/arroba',
        updateFrequency: '每日（交易日），滞后1天'
      },
      'BRL/arroba'
    )
  })
  // 矩阵默认取"当日活跃合约数最多"的交易日（矩阵最饱满；最新日期可能只有少数远月合约在交易）
  watch(
    b3MatrixDates,
    () => {
      if (b3MatrixDate.value || !b3MatrixDates.value.length) return
      const months = b3MonthOptions.value
      let best = b3MatrixDates.value[0]
      let bestCount = -1
      for (const d of b3MatrixDates.value) {
        const cnt = months.filter(
          (m) => m.monthNum > 0 && m.ohlc.some((pt) => pt.date === d)
        ).length
        if (cnt > bestCount) {
          bestCount = cnt
          best = d
        }
      }
      b3MatrixDate.value = best
    },
    { immediate: true }
  )
  // 矩阵标签（供点击事件解析行列，与 matrixOption 内部排序一致：monthNum 升序）
  const matrixLabels = computed(() => {
    if (!b3MatrixDate.value) return []
    return b3MonthOptions.value
      .filter((m) => m.monthNum > 0 && m.ohlc.some((d) => d.date === b3MatrixDate.value))
      .sort((a, b) => a.monthNum - b.monthNum)
      .map((m) => m.label)
  })
  // 矩阵手动渲染 + 点击格子 → 弹出两月价差走势
  const matrixChartRef = ref<HTMLDivElement | null>(null)
  let matrixChartInstance: echarts.ECharts | null = null
  watch(
    [matrixOption, b3MatrixDate],
    async () => {
      if (!matrixOption.value) return
      await nextTick()
      if (!matrixChartRef.value) return
      if (!matrixChartInstance) {
        matrixChartInstance = echarts.init(matrixChartRef.value)
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        matrixChartInstance.on('click', (params: any) => {
          if (!params || !Array.isArray(params.data)) return
          const x = params.data[0]
          const y = params.data[1]
          if (x === y || y <= x) return // 仅下三角（近月 − 远月）可点
          const labels = matrixLabels.value
          if (!labels || x >= labels.length || y >= labels.length) return
          const opts = b3MonthOptions.value
          const nearGroup = opts.find((m) => m.label === labels[y])
          const farGroup = opts.find((m) => m.label === labels[x])
          if (!nearGroup || !farGroup) return
          spreadMonthA.value = nearGroup.monthCode
          spreadMonthB.value = farGroup.monthCode
          spreadDialogVisible.value = true
        })
      }
      matrixChartInstance.setOption(matrixOption.value, true)
      matrixChartInstance.resize()
    },
    { immediate: true }
  )
  onBeforeUnmount(() => {
    matrixChartInstance?.dispose()
    matrixChartInstance = null
  })

  // ── D6b：两月合约价差分析弹窗 ──
  const spreadDialogVisible = ref(false)
  const spreadMonthA = ref<string>('')
  const spreadMonthB = ref<string>('')

  function openSpreadDialog() {
    const opts = b3MonthOptions.value
    if (opts.length >= 2) {
      spreadMonthA.value = spreadMonthA.value || opts[0].monthCode
      spreadMonthB.value = spreadMonthB.value || opts[1].monthCode
    }
    spreadDialogVisible.value = true
  }

  const spreadMonthAOpt = computed(() => {
    const opts = b3MonthOptions.value
    if (!spreadMonthA.value && opts.length) return opts[0] ?? null
    return opts.find((m) => m.monthCode === spreadMonthA.value) ?? null
  })
  const spreadMonthBOpt = computed(() => {
    const opts = b3MonthOptions.value
    if (!spreadMonthB.value && opts.length > 1) return opts[1] ?? null
    return opts.find((m) => m.monthCode === spreadMonthB.value) ?? null
  })
  const spreadOption = computed(() => {
    const a = spreadMonthAOpt.value
    const b = spreadMonthBOpt.value
    if (!a || !b || a.monthCode === b.monthCode) return null
    return buildFuturesSpreadChart(
      a,
      b,
      {
        frequency: '日度',
        source: 'B3',
        unit: 'BRL/arroba',
        updateFrequency: '每日（交易日），滞后1天'
      },
      'BRL/arroba'
    )
  })
  // 弹窗内手动渲染价差图
  const spreadChartRef = ref<HTMLDivElement | null>(null)
  let spreadChartInstance: echarts.ECharts | null = null
  watch(
    [spreadDialogVisible, spreadOption, spreadMonthA, spreadMonthB],
    async () => {
      if (!spreadDialogVisible.value || !spreadOption.value) return
      await nextTick()
      if (!spreadChartRef.value) return
      if (!spreadChartInstance) {
        spreadChartInstance = echarts.init(spreadChartRef.value)
      }
      spreadChartInstance.setOption(spreadOption.value, true)
      spreadChartInstance.resize()
    },
    { immediate: true }
  )
  onBeforeUnmount(() => {
    spreadChartInstance?.dispose()
    spreadChartInstance = null
  })

  // ── D9：期现结构图 ──
  // 横轴固定 12 个连续交割月合约（近月→最远，按真实到期顺序）：09合约、10合约、11合约、12合约、01合约…
  // 每个合约取 selectedDate 当日价；当日无成交则取 ≤date 最近交易日收盘价（仍无数据则 null）。
  // 叠加 CEPEA Boi Gordo 现货基准线。切换 = 交易日（复用 b3MatrixDates）。
  const b3TsDate = ref<string>('')
  const b3TsOption = computed(() => {
    const d = props.data
    if (!d || !b3TsDate.value) return null
    const date = b3TsDate.value
    const MONTH_LETTERS = ['F', 'G', 'H', 'J', 'K', 'M', 'N', 'Q', 'U', 'V', 'X', 'Z']
    const groups = (d.b3ContractGroups || []).filter((g) =>
      /^BGI[FGHJKMNQUVXZ]\d\d$/.test(g.monthCode)
    )
    if (!groups.length) return null
    const matOf = (sym: string): number => {
      const letter = sym.charAt(3)
      const yy = parseInt(sym.slice(4, 6), 10)
      const month = MONTH_LETTERS.indexOf(letter) + 1
      return (2000 + yy) * 12 + month
    }
    // 近月 = 在 selectedDate 或之前有数据、且未到期（到期月 ≥ selectedDate 所在月）的合约中到期最早者
    const dy = parseInt(date.slice(0, 4), 10)
    const dm = parseInt(date.slice(5, 7), 10)
    const dateMaturity = dy * 12 + dm
    let near: number | null = null
    for (const g of groups) {
      if (!g.ohlc.some((o) => o.date <= date)) continue
      const m = matOf(g.monthCode)
      if (m < dateMaturity) continue // 跳过已到期（历史）合约
      if (near === null || m < near) near = m
    }
    if (near === null) return null
    const items: { label: string; close: number | null }[] = []
    for (let i = 0; i < 12; i++) {
      const mat = near + i
      const m = mat % 12
      const year = m === 0 ? Math.floor(mat / 12) - 1 : Math.floor(mat / 12)
      const month = m === 0 ? 12 : m
      const letter = MONTH_LETTERS[month - 1]
      const yy = year - 2000
      const sym = `BGI${letter}${String(yy).padStart(2, '0')}`
      const g = groups.find((x) => x.monthCode === sym)
      let close: number | null = null
      if (g) {
        const pts = g.ohlc
          .filter((o) => o.date <= date)
          .sort((a, b) => b.date.localeCompare(a.date))
        if (pts.length && pts[0].close != null) close = pts[0].close
      }
      items.push({ label: `${String(month).padStart(2, '0')}合约`, close })
    }
    // 现货基准（CEPEA Boi Gordo，精确匹配或取 ≤date 最近）
    let spot: number | null = null
    const spotData = d.cepeaBoiGordo?.[0]?.data || []
    const exact = spotData.find((p) => p.date === date)
    if (exact) spot = exact.value
    else {
      const prev = spotData
        .filter((p) => p.date <= date)
        .sort((a, b) => b.date.localeCompare(a.date))[0]
      if (prev) spot = prev.value
    }
    return buildB3TermStructureChart(items, spot, {
      frequency: '日度（交易日快照）',
      source: 'B3 + CEPEA Boi Gordo',
      unit: 'BRL/arroba',
      updateFrequency: '每日（交易日），滞后1天'
    })
  })
  watch(
    b3MatrixDates,
    (dates) => {
      if (b3TsDate.value || !dates || !dates.length) return
      b3TsDate.value = dates[0]
    },
    { immediate: true }
  )

  // ── D10：价格季节性图 ──
  // 仅取 12 个单月合约（monthNum>0，排除 BGImc/BGIc1）。选定「同月连续合约」（如 9月合约）的历史
  // 逐日收盘价按自然年拆分成多条线，每条线 = 一个年份，X = 日历月 1…12月，叠加对比季节性。
  const b3SeasonOptions = computed(() => {
    const d = props.data
    if (!d || !d.b3ContinuousByMonth?.length) return []
    return d.b3ContinuousByMonth.filter((m) => m.monthNum > 0)
  })
  const b3SeasonContract = ref<string>('')
  const b3SeasonOption = computed(() => {
    const d = props.data
    if (!d || !b3SeasonContract.value) return null
    const grp = (d.b3ContinuousByMonth || []).find((m) => m.monthCode === b3SeasonContract.value)
    if (!grp || !grp.ohlc.length) return null
    // 按自然年分桶：year -> { month(1-12) -> {sum,n} }
    const byYear = new Map<string, Record<number, { sum: number; n: number }>>()
    for (const o of grp.ohlc) {
      const yr = o.date.slice(0, 4)
      const mm = Number(o.date.slice(5, 7))
      if (!byYear.has(yr)) byYear.set(yr, {})
      const cells = byYear.get(yr)!
      if (!cells[mm]) cells[mm] = { sum: 0, n: 0 }
      if (o.close != null) {
        cells[mm].sum += o.close
        cells[mm].n++
      }
    }
    const years = [...byYear.keys()].sort() // 升序：旧→新，新线画在最上层
    const series = years.map((yr) => {
      const cells = byYear.get(yr)!
      const data: (number | null)[] = []
      for (let m = 1; m <= 12; m++) {
        const c = cells[m]
        data.push(c && c.n ? c.sum / c.n : null)
      }
      return { name: `${yr}年`, data }
    })
    if (!series.length) return null
    return buildSeasonalityChart(series, {
      frequency: '按自然年拆分（每根线=一个年份，X=日历月）',
      source: 'B3',
      unit: 'BRL/arroba',
      updateFrequency: '每日（交易日），滞后1天'
    })
  })
  watch(
    () => props.data,
    (d) => {
      if (!d) return
      if (!b3SeasonContract.value) {
        const opts = (d.b3ContinuousByMonth || []).filter((m) => m.monthNum > 0)
        if (opts.length) {
          // 默认活跃月 = 最新数据日期最大者
          let best = opts[0]
          let bestDate = ''
          for (const m of opts) {
            for (const o of m.ohlc) {
              if (o.date > bestDate) {
                bestDate = o.date
                best = m
              }
            }
          }
          b3SeasonContract.value = best.monthCode
        }
      }
    },
    { immediate: true }
  )

  const chartCount = computed(() => {
    let n = 0
    if (chart6DualOption.value) n++
    if (cepeaPriceOption.value) n++
    if (chart8Option.value) n++
    if (b3TsOption.value) n++
    if (b3SeasonOption.value) n++
    if (beefStockKlineOption.value) n++
    return n
  })

  defineExpose({
    initB3DefaultMonth(data: BrazilAggregatedData | null) {
      if (!data) return
      const all = data.b3ContinuousByMonth ?? []
      // 默认落地「连续视图」：优先 BGImc（近月拼接连续），其次 BGIc1（Investing.com 连续），
      // 二者并存时主图显示两条连续线（活牛期货=两条线）；均无则退回「数据末端最新」的月份合约。
      const bgimc = all.find((m) => m.monthCode === 'BGImc')
      const bgic1 = all.find((m) => m.monthCode === 'BGIc1')
      if (bgimc && bgimc.ohlc.length) {
        b3SelectedMonth.value = 'BGImc'
        return
      }
      if (bgic1 && bgic1.ohlc.length) {
        b3SelectedMonth.value = 'BGIc1'
        return
      }
      const months = all.filter((m) => m.monthNum > 0)
      if (months.length > 0) {
        let best = months[0]
        let bestLast = best.ohlc.length ? best.ohlc[best.ohlc.length - 1].date : ''
        for (const m of months) {
          const last = m.ohlc.length ? m.ohlc[m.ohlc.length - 1].date : ''
          if (last > bestLast) {
            bestLast = last
            best = m
          }
        }
        b3SelectedMonth.value = best.monthCode
      }
    }
  })
</script>
