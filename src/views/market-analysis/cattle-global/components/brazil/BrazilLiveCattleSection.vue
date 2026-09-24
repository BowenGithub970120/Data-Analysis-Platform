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

  import { computed } from 'vue'
  import type { BrazilAggregatedData } from '@/types/cattle-global'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import { useBrazilBeefStocks, BEEF_STOCK_NAMES } from './useBrazilBeefStocks'
  import { useCepeaPriceCharts } from './useCepeaPriceCharts'
  import { useB3FuturesContracts } from './useB3FuturesContracts'
  import { useB3SpreadMatrix } from './useB3SpreadMatrix'
  import { useB3StructureCharts } from './useB3StructureCharts'

  const props = defineProps<{
    data: BrazilAggregatedData | null
    open: boolean
  }>()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  // ── D7：B3 牛肉企业股价（自带取数） ──
  const { availableStockSymbols, selectedStockSymbol, onStockSymbolChange, beefStockKlineOption } =
    useBrazilBeefStocks()

  // ── D1/D2：CEPEA 活牛价格（双轴 + 多指标单位切换） ──
  const { cepeaUnit, chart6DualOption, cepeaPriceOption } = useCepeaPriceCharts(() => props.data)

  // ── D6：B3 活牛期货（合约下拉 + 主图 + 交易日列表） ──
  const {
    b3MonthOptions,
    b3SelectedMonth,
    b3MatrixDates,
    chart8Title,
    chart8Option,
    initB3DefaultMonth
  } = useB3FuturesContracts(() => props.data)

  // ── D6 matrix / D6b：价差矩阵热力图 + 两月价差弹窗 ──
  const {
    b3MatrixDate,
    matrixOption,
    matrixChartRef,
    spreadDialogVisible,
    spreadMonthA,
    spreadMonthB,
    openSpreadDialog,
    spreadOption,
    spreadChartRef
  } = useB3SpreadMatrix(b3MonthOptions, b3MatrixDates)

  // ── D9/D10：期现结构 + 价格季节性 ──
  const { b3TsDate, b3TsOption, b3SeasonOptions, b3SeasonContract, b3SeasonOption } =
    useB3StructureCharts(() => props.data, b3MatrixDates)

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

  // 对外契约不变：父组件经 ref 调用以初始化 B3 默认合约月
  defineExpose({
    initB3DefaultMonth
  })
</script>
