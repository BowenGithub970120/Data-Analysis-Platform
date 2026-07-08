<template>
  <div class="argentina-dashboard">
    <!-- 加载中骨架屏 -->
    <div v-if="state.loading" class="argentina-dashboard__loading">
      <el-skeleton :rows="8" animated />
    </div>

    <!-- 加载出错 -->
    <div v-else-if="state.error" class="argentina-dashboard__error">
      <EmptyState
        type="error"
        :title="state.error"
        description="数据加载失败，请稍后重试"
        action-text="重试"
        @action="loadData"
      />
    </div>

    <!-- 数据为空 -->
    <div v-else-if="!hasAnyChart" class="argentina-dashboard__empty">
      <EmptyState type="empty" title="暂无数据" description="阿根廷产业数据暂不可用" />
    </div>

    <!-- 数据内容 -->
    <template v-else>
      <!-- ========== 上游 — 国际基准与贸易 ========== -->
      <ChainSection
        chain="upstream"
        title="上游 — 国际基准与贸易"
        :count="upstreamChartCount"
        :open="chainOpen.upstream"
        @update:open="(v: boolean) => (chainOpen.upstream = v)"
      >
        <ChartTableCard
          v-if="faoPriceUsdOption"
          title="FAO 牛肉生产者价格 (USD/tonne)"
          :meta="{ frequency: '年度', source: 'FAO', unit: 'USD/tonne' }"
          :option="faoPriceUsdOption"
          height="360px"
        />
        <ChartTableCard
          v-if="faoPricePpiOption"
          title="FAO 牛肉生产者价格指数 (PPI)"
          :meta="{ frequency: '年度', source: 'FAO', unit: 'PPI (2014-2016=100)' }"
          :option="faoPricePpiOption"
          height="360px"
        />
        <ChartTableCard
          v-if="comtradeExportOption"
          title="阿根廷牛肉相关品类出口金额"
          :meta="{ frequency: '年度', source: 'UN Comtrade', unit: 'USD' }"
          :option="comtradeExportOption"
          height="360px"
        />
        <ChartTableCard
          v-if="comtradeImportOption"
          title="阿根廷牛肉相关品类进口金额"
          :meta="{ frequency: '年度', source: 'UN Comtrade', unit: 'USD' }"
          :option="comtradeImportOption"
          height="360px"
        />
        <ChartTableCard
          v-if="comtradeNetTradeOption"
          title="阿根廷牛肉贸易差额 (净出口)"
          :meta="{ frequency: '年度', source: 'UN Comtrade', unit: 'USD' }"
          :option="comtradeNetTradeOption"
          height="360px"
        />
      </ChainSection>

      <!-- ========== 中游 — 屠宰、生产与行业综合 ========== -->
      <ChainSection
        chain="midstream"
        title="中游 — 屠宰、生产与行业综合"
        :count="midstreamChartCount"
        :open="chainOpen.midstream"
        @update:open="(v: boolean) => (chainOpen.midstream = v)"
      >
        <ChartTableCard
          v-if="b1Option"
          title="全国屠宰量 + 产量 + 胴体重"
          :meta="{ frequency: '月度', source: 'MAGyP', unit: '头 / 千吨 / kg' }"
          :option="b1Option"
          height="380px"
        />
        <ChartTableCard
          v-if="b2Option"
          :title="b2Title"
          :meta="b2Meta"
          :option="b2Option"
          height="360px"
        >
          <template #actions>
            <el-radio-group v-model="slaughterMode" size="small">
              <el-radio-button value="absolute">绝对值</el-radio-button>
              <el-radio-button value="share">占比</el-radio-button>
            </el-radio-group>
          </template>
        </ChartTableCard>
        <ChartTableCard
          v-if="b3Option"
          title="平均胴体重历史"
          :meta="{ frequency: '月度', source: 'IPCVA', unit: 'kg/头' }"
          :option="b3Option"
          height="300px"
        />
        <ChartTableCard
          v-if="b4Option"
          title="牛肉产量"
          :meta="{ frequency: '月度', source: 'IPCVA', unit: '吨' }"
          :option="b4Option"
          height="300px"
        />
        <ChartTableCard
          v-if="b5Option"
          title="母牛占比趋势"
          :meta="{ frequency: '月度', source: 'MAGyP', unit: '%' }"
          :option="b5Option"
          height="300px"
        />
        <ChartTableCard
          v-if="b6Option"
          title="表观消费量 + 人均消费"
          :meta="{ frequency: '月度', source: 'MAGyP', unit: '千吨 / kg/人' }"
          :option="b6Option"
          height="380px"
        />
        <!-- B7 KPI 卡片 -->
        <div v-if="b7Kpis.length" class="argentina-dashboard__kpi-row">
          <div
            v-for="kpi in b7Kpis"
            :key="kpi.label"
            class="argentina-dashboard__kpi-card"
          >
            <span class="argentina-dashboard__kpi-label">{{ kpi.label }}</span>
            <span class="argentina-dashboard__kpi-value">{{ kpi.value }}</span>
            <span class="argentina-dashboard__kpi-unit">{{ kpi.unit }}</span>
            <span
              v-if="kpi.yoy !== null"
              class="argentina-dashboard__kpi-yoy"
              :class="kpi.trend"
            >
              {{ kpi.yoyLabel }}
            </span>
          </div>
        </div>
        <ChartTableCard
          v-if="b8Option"
          title="年度价格指数"
          :meta="{ frequency: '年度', source: 'MAGyP', unit: '指数' }"
          :option="b8Option"
          height="380px"
        />
      </ChainSection>

      <!-- ========== 下游 — 国内价格 ========== -->
      <ChainSection
        chain="downstream"
        title="下游 — 国内价格"
        :count="downstreamChartCount"
        :open="chainOpen.downstream"
        @update:open="(v: boolean) => (chainOpen.downstream = v)"
      >
        <ChartTableCard
          v-if="c1Option"
          title="公牛价 Novillos ARS+USD"
          :meta="{ frequency: '月度', source: 'MAGyP', unit: 'ARS/kg / USD/kg' }"
          :option="c1Option"
          height="380px"
        />
        <ChartTableCard
          v-if="c2Option"
          title="屠钩价格(日度)"
          :meta="{ frequency: '日度', source: 'IPCVA', unit: 'ARS/kg' }"
          :option="c2Option"
          height="380px"
        >
          <template #actions>
            <el-select
              v-model="c2SelectedSeries"
              multiple
              collapse-tags
              collapse-tags-tooltip
              size="small"
              placeholder="选择品类"
              style="width: 220px"
              @change="buildC2Chart"
            >
              <el-option
                v-for="s in c2AvailableSeries"
                :key="s"
                :label="GANCHO_LABELS[s] || s"
                :value="s"
              />
            </el-select>
          </template>
        </ChartTableCard>
        <ChartTableCard
          v-if="c3Option"
          :title="c3Title"
          :meta="{ frequency: '日度', source: 'IPCVA', unit: 'ARS/kg' }"
          :option="c3Option"
          height="380px"
        >
          <template #actions>
            <el-radio-group v-model="c3Tab" size="small" @change="buildC3Chart">
              <el-radio-button value="weight">按重量</el-radio-button>
              <el-radio-button value="origin">按产地</el-radio-button>
              <el-radio-button value="intl">国际参照</el-radio-button>
            </el-radio-group>
          </template>
        </ChartTableCard>
        <ChartTableCard
          v-if="c4Option"
          title="零售部位价格(月度)"
          :meta="{ frequency: '月度', source: 'IPCVA', unit: 'ARS/kg' }"
          :option="c4Option"
          height="380px"
        >
          <template #actions>
            <el-select
              v-model="c4SelectedSeries"
              multiple
              collapse-tags
              collapse-tags-tooltip
              size="small"
              placeholder="选择部位"
              style="width: 220px"
              @change="buildC4Chart"
            >
              <el-option
                v-for="s in c4AvailableSeries"
                :key="s"
                :label="CONSUMER_LABELS[s] || s"
                :value="s"
              />
            </el-select>
          </template>
        </ChartTableCard>
        <ChartTableCard
          v-if="c5Option"
          title="南共市牛价对比"
          :meta="{ frequency: '月度', source: 'MAGyP', unit: 'USD/kg' }"
          :option="c5Option"
          height="380px"
        />
        <ChartTableCard
          v-if="c6Option"
          title="国际牛价对比"
          :meta="{ frequency: '月度', source: 'MAGyP', unit: 'USD/kg' }"
          :option="c6Option"
          height="380px"
        />
      </ChainSection>

      <!-- ========== 出口快照 (默认折叠) ========== -->
      <ChainSection
        chain="downstream"
        title="出口快照"
        :count="exportChartCount"
        :open="chainOpen.export"
        @update:open="(v: boolean) => (chainOpen.export = v)"
      >
        <ChartTableCard
          v-if="d1Option"
          title="牛肉出口目的国 TOP20"
          :meta="{ frequency: '年度', source: 'SENASA', unit: '吨' }"
          :option="d1Option"
          height="500px"
        />
        <ChartTableCard
          v-if="d2Option"
          title="出口品类月度分布"
          :meta="{ frequency: '月度', source: 'SENASA', unit: '吨' }"
          :option="d2Option"
          height="400px"
        />
        <ChartTableCard
          v-if="d3Option"
          title="出口品类 2017→2018 对比"
          :meta="{ frequency: '年度', source: 'SENASA', unit: '吨' }"
          :option="d3Option"
          height="360px"
        />
        <ChartTableCard
          v-if="d4Option"
          title="乳制品出口目的国"
          :meta="{ frequency: '年度', source: 'SENASA', unit: '吨' }"
          :option="d4Option"
          height="400px"
        />
      </ChainSection>
    </template>
  </div>
</template>

<script setup lang="ts">
/**
 * ArgentinaDashboard — 阿根廷专属产业仪表盘 (v1.0)
 *
 * 布局：
 *   上游（国际基准与贸易）：A1 FAO USD价格 / A2 FAO PPI / A3 COMTRADE出口 / A4 COMTRADE进口 / A5 贸易差额
 *   中游（屠宰、生产与行业综合）：B1 屠宰+产量+胴体 / B2 性别年龄屠宰 / B3 胴体重 / B4 牛肉产量 / B5 母牛占比 / B6 消费量+人均 / B7 KPI / B8 月度价格指数
 *   下游（国内价格）：C1 Novillos ARS+USD / C2 屠钩价格 / C3 活体价格 / C4 零售部位 / C5 南共市对比 / C6 国际对比
 *   出口快照（默认折叠）：D1 目的国TOP20 / D2 品类月度 / D3 2017-2018 / D4 乳制品
 *
 * 三态铁律：loading → 骨架屏 / error → EmptyState + 重试 / empty → EmptyState
 */
defineOptions({ name: 'ArgentinaDashboard' })

import { ref, reactive, computed, onMounted } from 'vue'
import type { DataLoadState, PriceSeries, ChartMeta } from '@/types/cattle-global'
import { getTableData } from '@/api/market/cattle-global'
import ChainSection from './charts/ChainSection.vue'
import ChartTableCard from '../../_shared/ChartTableCard.vue'
import EmptyState from '../../_shared/EmptyState.vue'
import {
  buildMultiLineChart,
  buildStackedLineChart,
  buildDualAxisLineChart,
  buildAreaChart,
  buildBarChart,
  buildGroupedBarChart,
  buildSimpleLineChart,
} from '@/utils/cattle-global/echarts-builder-brazil'

// ── 类型 ──

interface ArgentinaDashboardData {
  // 上游
  faoPriceUsd: PriceSeries[]
  faoPricePpi: PriceSeries[]
  comtradeExport: PriceSeries[]
  comtradeImport: PriceSeries[]
  comtradeNetTrade: { name: string; data: { date: string; value: number }[] }[]
  // 中游
  industryIndicators: Record<string, any[]>
  slaughterData: Record<string, any[]>
  avgWeightData: { date: string; value: number }[]
  productionData: { date: string; value: number }[]
  monthlySummaryData: Record<string, any[]>
  // 下游
  ipcvaGanchoData: Record<string, any[]>
  ipcvaPieData: Record<string, any[]>
  ipcvaConsumerData: Record<string, any[]>
  mercosurPriceData: Record<string, any[]>
  intlPriceData: Record<string, any[]>
  // 出口快照
  carnePaisData: Record<string, any[]>
  carneRubroMesData: Record<string, any[]>
  crnsEspecieData: Record<string, any[]>
  lacteosPaisData: Record<string, any[]>
}

interface KpiCard {
  label: string
  value: string
  unit: string
  yoy: number | null
  yoyLabel: string | null
  trend: 'up' | 'down' | 'flat'
}

// ── 状态 ──

const state = reactive<DataLoadState<ArgentinaDashboardData>>({
  data: null,
  loading: false,
  error: null,
  emptyReason: null,
})

const chainOpen = reactive({
  upstream: true,
  midstream: true,
  downstream: false,
  export: false,
})

const slaughterMode = ref<'absolute' | 'share'>('absolute')
const c2SelectedSeries = ref<string[]>(['novillo', 'vaca', 'vaquillona', 'exportacion_manufactura_480kg', 'consumo_420_440kg'])
const c2AvailableSeries = ref<string[]>([])
const c3Tab = ref<'weight' | 'origin' | 'intl'>('weight')
const c4SelectedSeries = ref<string[]>(['asado', 'lomo', 'nalga', 'bife_angosto', 'pollo_entero'])
const c4AvailableSeries = ref<string[]>([])

// ── 数据加载 ──

const API_SOURCE = 'argentina'

async function fetchTable(table: string, maxPages = 4): Promise<any[]> {
  const pageSize = 500
  let page = 1
  let allRows: any[][] = []
  let total = 0
  let cols: string[] = []

  do {
    const result = await getTableData(API_SOURCE, table, page, pageSize)
    cols = result.columns.map((c: any) => c.name)
    allRows = allRows.concat(result.rows)
    total = result.total
    page++
  } while (allRows.length < total && allRows.length > 0 && page <= maxPages)

  return allRows.map((row: any[]) => {
    const obj: Record<string, any> = {}
    cols.forEach((col: string, i: number) => { obj[col] = row[i] })
    return obj
  })
}

async function loadData(): Promise<void> {
  state.loading = true
  state.error = null
  try {
    const data: ArgentinaDashboardData = {
      faoPriceUsd: [],
      faoPricePpi: [],
      comtradeExport: [],
      comtradeImport: [],
      comtradeNetTrade: [],
      industryIndicators: {},
      slaughterData: {},
      avgWeightData: [],
      productionData: [],
      monthlySummaryData: {},
      ipcvaGanchoData: {},
      ipcvaPieData: {},
      ipcvaConsumerData: {},
      mercosurPriceData: {},
      intlPriceData: {},
      carnePaisData: {},
      carneRubroMesData: {},
      crnsEspecieData: {},
      lacteosPaisData: {},
    }

    // 并行加载阿根廷DB的表
    const tables = [
      'magyp_industry_indicators',
      'magyp_cattle_slaughter',
      'magyp_monthly_summary',
      'magyp_mercosur_price',
      'magyp_international_price',
      'ipcva_avg_weights',
      'ipcva_production',
      'ipcva_precios_gancho',
      'ipcva_precios_pie',
      'ipcva_consumer_prices',
      'senasa_carne_pais',
      'senasa_carne_rubro_mes',
      'senasa_crns_operaci_n_por_especie',
      'senasa_lacteos_pais',
    ]

    const results = await Promise.allSettled(tables.map(t => fetchTable(t)))

    tables.forEach((table, idx) => {
      const result = results[idx]
      if (result.status === 'rejected') return
      const rows = result.value
      if (!rows.length) return

      switch (table) {
        case 'magyp_industry_indicators':
          data.industryIndicators = rowsToRecord(rows, 'period')
          break
        case 'magyp_cattle_slaughter':
          data.slaughterData = rowsToRecord(rows, 'period')
          break
        case 'magyp_monthly_summary':
          data.monthlySummaryData = rowsToRecord(rows, 'Periodo')
          break
        case 'magyp_mercosur_price':
          data.mercosurPriceData = rowsToRecord(rows, 'period')
          break
        case 'magyp_international_price':
          data.intlPriceData = rowsToRecord(rows, 'period')
          break
        case 'ipcva_avg_weights':
          data.avgWeightData = rows
            .filter((r: any) => r.peso_promedio !== null && r.peso_promedio !== undefined)
            .map((r: any) => ({ date: String(r.period || ''), value: Number(r.peso_promedio) }))
          break
        case 'ipcva_production':
          data.productionData = rows
            .filter((r: any) => r.variacion_produccion !== null && r.variacion_produccion !== undefined)
            .map((r: any) => ({ date: String(r.period || ''), value: Number(r.variacion_produccion) }))
          break
        case 'ipcva_precios_gancho':
          data.ipcvaGanchoData = rowsToRecord(rows, 'date')
          break
        case 'ipcva_precios_pie':
          data.ipcvaPieData = rowsToRecord(rows, 'date')
          break
        case 'ipcva_consumer_prices':
          data.ipcvaConsumerData = rowsToRecord(rows, 'period')
          break
        case 'senasa_carne_pais':
          data.carnePaisData = rowsToRecord(rows, 'rubro')
          break
        case 'senasa_carne_rubro_mes':
          data.carneRubroMesData = rowsToRecord(rows, 'period')
          break
        case 'senasa_crns_operaci_n_por_especie':
          data.crnsEspecieData = rowsToRecord(rows, 'period')
          break
        case 'senasa_lacteos_pais':
          data.lacteosPaisData = rowsToRecord(rows, 'rubro')
          break
      }
    })

    // 加载跨国数据源
    await loadCrossSourceData(data)

    state.data = data
  } catch (e: any) {
    state.error = e?.message || '数据加载失败'
    state.data = null
  } finally {
    state.loading = false
  }
}

// ── 辅助函数 ──

/** 将行数组转为 { period: { col1: [v1,v2,...], col2: [...] } } 结构 */
function rowsToRecord(rows: any[], timeKey: string): Record<string, any[]> {
  const result: Record<string, number[]> = {}
  const metaCols = new Set(['id', 'row_hash', 'period', 'year', 'month', 'crawled_at', 'date', 'crawled_time', 'Periodo', 'total_ton'])

  // 先收集所有业务列名
  const allKeys = new Set<string>()
  for (const row of rows) {
    for (const key of Object.keys(row)) {
      if (!metaCols.has(key)) allKeys.add(key)
    }
  }

  for (const key of allKeys) {
    const arr: number[] = []
    for (const row of rows) {
      const v = row[key]
      arr.push(v === null || v === undefined || v === '' ? NaN : Number(v))
    }
    result[key] = arr
  }
  // 也存储时间列
  (result as any)[timeKey] = rows.map(r => String(r[timeKey] || ''))
  return result
}

/** 从 Record 构建 PriceSeries 数组（按时间列过滤非NaN，支持翻译映射） */
function buildPriceSeries(
  data: Record<string, number[]>,
  timeKey: string,
  seriesKeys: string[],
  labelMap?: Record<string, string>
): PriceSeries[] {
  const timeArrRaw: any[] = data[timeKey] || []
  const timeArr: string[] = timeArrRaw.map((t: any) => String(t || ''))
  return seriesKeys
    .filter(key => data[key] !== undefined)
    .map(key => ({
      name: labelMap?.[key] || key,
      data: timeArr.map((t, i) => ({ date: t, value: data[key][i] })).filter(p => !isNaN(p.value)),
      unit: '',
    }))
    .filter(s => s.data.length > 0)
}

// ── 列名中英文翻译映射 ──

/** 屠宰分类翻译 */
const SLAUGHTER_LABELS: Record<string, string> = {
  'Vaquillonas': '青年母牛',
  'Vacas': '母牛',
  'MEJ': '肉用幼牛',
  'Novillitos': '小阉公牛',
  'Novillos': '阉公牛',
  'Toros': '公牛',
}

/** IPCVA 屠钩价格翻译 */
const GANCHO_LABELS: Record<string, string> = {
  'novillo': '阉公牛',
  'vaca': '母牛',
  'vaquillona': '青年母牛',
  'exportacion_manufactura_480kg': '出口加工(480kg)',
  'consumo_420_440kg': '消费(420-440kg)',
  'abasto_170_230': '供应(170-230kg)',
  'buey_a_japón_300_420': '日本阉牛(300-420kg)',
  'san_pablo': '圣保罗',
  'rs_porto_alegre': '阿雷格里港',
  'ms_campo_grande': '大坎普',
  'wagyu_a5_tokyo': '和牛A5(东京)',
  'especial': '特选',
  'novillo_1': '阉公牛(1)',
  'especial_a_buena': '特选-优',
  'manufactura': '加工品',
  'vaca_a_ee_uu': '母牛(出口美国)',
  'vaca_sp': '母牛(圣保罗)',
  'vaca_rs': '母牛(阿雷格里港)',
  'vaca_ms': '母牛(大坎普)',
  'especiales': '特选品',
  'manufactura_alta': '高级加工品',
  'expor_480': '出口(480kg)',
}

/** IPCVA 活体价格翻译 */
const PIE_LABELS: Record<string, string> = {
  '390_430': '390-430kg',
  '431_460': '431-460kg',
  '461_490': '461-490kg',
  '491_520': '491-520kg',
  '520_plus': '520kg以上',
  'novillo_de_exportación': '出口阉公牛',
  'novillo_sp': '阉公牛(圣保罗)',
  'novillo_rs': '阉公牛(阿雷格里港)',
  'novillo_ms': '阉公牛(大坎普)',
  'novillo_mg': '阉公牛(米纳斯吉拉斯)',
  'can_novillo': '加拿大阉公牛',
  'vaquillona': '青年母牛',
  'us_novillo_choice': '美国阉公牛(Choice)',
  'vaquillona_choice': '青年母牛(Choice)',
  'py_novillo_gordo': '巴拉圭肥阉公牛',
  'especiales': '特选品',
  'uy_campo_480': '乌拉圭(480kg)',
  'especiales_1': '特选品(1)',
  'vaca_sp': '母牛(圣保罗)',
  'vaca_rs': '母牛(阿雷格里港)',
  'vaca_ms': '母牛(大坎普)',
  'vaca_mg': '母牛(米纳斯吉拉斯)',
  'vaca': '母牛',
  'vaca_gorda': '肥母牛',
  'especiales_2': '特选品(2)',
  'gordas': '肥牛',
  'vaquillonas_310': '青年母牛(310kg)',
}

/** IPCVA 零售部位翻译 */
const CONSUMER_LABELS: Record<string, string> = {
  'asado': '烤肋排',
  'paleta': '肩肉',
  'carne_picada': '绞肉',
  'nalga': '臀肉',
  'cuadril': '腰肉',
  'bife_angosto': '窄牛排',
  'hamburguesas': '汉堡肉',
  'pollo_entero': '整鸡',
  'bife_ancho': '宽牛排',
  'bola_de_lomo': '腰圆肉',
  'carnaza_com_n': '普通碎肉',
  'cuadrada': '方肉',
  'falda': '腹肉',
  'hamburguesas_caseras': '自制汉堡肉',
  'hamburguesas_cong_4u': '冷冻汉堡(4个装)',
  'lomo': '里脊',
  'osobuco': '牛膝',
  'peceto': '后腿肉',
  'pechito_de_cerdo': '猪胸肉',
  'picada_com_n': '普通绞肉',
  'picada_especial': '特级绞肉',
  'roast_beef': '烤牛肉',
  'tapa_de_nalga': '臀肉盖',
  'vac_o': '母牛肉',
  'colita_de_cuadril': '腰肉尾',
  'matambre': '腹肉薄片',
  'tapa_de_asado': '烤肋盖',
  'tortuguita': '小龟肉',
}

/** 从 price/multi-series 数据构建单系列折线 */
function buildSingleSeries(data: { date: string; value: number }[], name: string): PriceSeries[] {
  if (!data.length) return []
  return [{ name, data, unit: '' }]
}

// ── 跨国数据加载 (FAO + COMTRADE) ──

async function loadCrossSourceData(data: ArgentinaDashboardData): Promise<void> {
  try {
    // FAO Prices
    const faoRows = await fetchTableFromSource('fao', 'fao_prices', 'area', 'Argentina')
    if (faoRows.length) {
      data.faoPriceUsd = buildFaoPriceSeries(faoRows, 'Producer Price (USD/tonne)')
      data.faoPricePpi = buildFaoPriceSeries(faoRows, 'Producer Price Index (2014-2016 = 100)')
    }
  } catch { /* 忽略 */ }

  try {
    // COMTRADE
    const comtradeRows = await fetchTableFromSource('comtrade', 'comtrade_trade', 'reporter_name', '阿根廷')
    if (comtradeRows.length) {
      const { exp, imp, net } = buildComtradeSeries(comtradeRows)
      data.comtradeExport = exp
      data.comtradeImport = imp
      data.comtradeNetTrade = net
    }
  } catch { /* 忽略 */ }
}

async function fetchTableFromSource(source: string, table: string, filterCol: string, filterVal: string): Promise<any[]> {
  try {
    const pageSize = 500
    let page = 1
    let allRows: any[][] = []
    let total = 0
    let cols: string[] = []

    do {
      const result = await getTableData(source, table, page, pageSize)
      cols = result.columns.map((c: any) => c.name)
      allRows = allRows.concat(result.rows)
      total = result.total
      page++
    } while (allRows.length < total && allRows.length > 0 && page <= 4)

    return allRows
      .map((row: any[]) => {
        const obj: Record<string, any> = {}
        cols.forEach((col: string, i: number) => { obj[col] = row[i] })
        return obj
      })
      .filter((r: any) => String(r[filterCol] || '') === filterVal)
  } catch {
    return []
  }
}

function buildFaoPriceSeries(rows: any[], element: string): PriceSeries[] {
  const filtered = rows.filter((r: any) => r.element === element)
  const itemMap = new Map<string, { date: string; value: number }[]>()
  for (const r of filtered) {
    if (r.value === null || r.value === undefined) continue
    const item = String(r.item || '')
    const year = String(r.year || '')
    if (!itemMap.has(item)) itemMap.set(item, [])
    itemMap.get(item)!.push({ date: year, value: Number(r.value) })
  }
  return Array.from(itemMap.entries()).map(([name, data]) => ({
    name: translateFaoItem(name),
    data: data.sort((a, b) => a.date.localeCompare(b.date)),
    unit: '',
  }))
}

/** COMTRADE HS 编码/品类名中英翻译 */
function translateComtradeItem(name: string): string {
  const map: Record<string, string> = {
    '0201': '鲜冷牛肉(0201)',
    '0202': '冻牛肉(0202)',
    '0203': '鲜冷冻猪肉(0203)',
    '0204': '鲜冷冻羊肉(0204)',
    '0205': '鲜冷冻马驴骡肉(0205)',
    '0206': '食用牛猪羊杂碎(0206)',
    '0207': '鲜冷冻禽肉(0207)',
    '0208': '其他鲜冷冻肉及杂碎(0208)',
    '0209': '未炼脂肪(0209)',
    '0210': '干熏盐腌肉及杂碎(0210)',
    '1602': '其他制作或保藏的肉(1602)',
    'Meat of bovine animals, fresh or chilled': '鲜冷牛肉',
    'Meat of bovine animals, frozen': '冻牛肉',
    'Meat of swine, fresh, chilled or frozen': '鲜冷冻猪肉',
    'Meat of sheep or goats, fresh, chilled or frozen': '鲜冷冻羊肉',
    'Edible offal of bovine animals, swine, sheep, goats, horses, asses, mules or hinnies, fresh, chilled or frozen': '食用杂碎(鲜冷冻)',
    'Meat and edible offal of poultry, fresh, chilled or frozen': '禽肉及杂碎(鲜冷冻)',
    'Meat and edible meat offal, salted, in brine, dried or smoked; edible flours and meals of meat or meat offal': '干熏盐腌肉及食用肉粉',
    'Other prepared or preserved meat, meat offal or blood': '其他制作或保藏的肉',
    'Bovine meat': '牛肉',
    'Pig meat': '猪肉',
    'Sheep and goat meat': '羊肉',
    'Poultry meat': '禽肉',
    'Horse meat': '马肉',
  }
  return map[name] || name
}

/** FAO 产品名中英翻译 */
function translateFaoItem(name: string): string {
  const map: Record<string, string> = {
    'Meat of cattle with the bone, fresh or chilled': '带骨牛肉(鲜冷)',
    'Meat of cattle with the bone, fresh or chilled (biological)': '带骨牛肉(鲜冷,有机)',
    'Meat of cattle, boneless (beef & veal)': '去骨牛肉',
    'Meat, Total': '肉类总计',
    'Raw milk of cattle': '生牛乳',
    'Meat of pig with the bone, fresh or chilled': '带骨猪肉(鲜冷)',
    'Meat of pig with the bone, fresh or chilled (biological)': '带骨猪肉(鲜冷,有机)',
    'Meat of chickens, fresh or chilled': '鸡肉(鲜冷)',
    'Meat of chickens, fresh or chilled (biological)': '鸡肉(鲜冷,有机)',
    'Meat of sheep, fresh or chilled': '羊肉(鲜冷)',
    'Meat of sheep, fresh or chilled (biological)': '羊肉(鲜冷,有机)',
    'Meat of goat, fresh or chilled (biological)': '山羊肉(鲜冷,有机)',
    'Meat of rabbits and hares, fresh or chilled': '兔肉(鲜冷)',
    'Meat of rabbits and hares, fresh or chilled (biological)': '兔肉(鲜冷,有机)',
    'Horse meat, fresh or chilled': '马肉(鲜冷)',
    'Horse meat, fresh or chilled (biological)': '马肉(鲜冷,有机)',
  }
  return map[name] || name
}

function buildComtradeSeries(rows: any[]): {
  exp: PriceSeries[]
  imp: PriceSeries[]
  net: { name: string; data: { date: string; value: number }[] }[]
} {
  const expMap = new Map<string, { date: string; value: number }[]>()
  const impMap = new Map<string, { date: string; value: number }[]>()
  const netMap = new Map<string, number>()

  for (const r of rows) {
    const year = String(r.year || '')
    const hsName = String(r.hs_name || r.hs_code || '')
    const val = Number(r.trade_value_usd || 0)
    const flow = String(r.flow || '')

    if (flow === 'X' || flow === 'Export') {
      if (!expMap.has(hsName)) expMap.set(hsName, [])
      expMap.get(hsName)!.push({ date: year, value: val })
      netMap.set(year, (netMap.get(year) || 0) + val)
    } else if (flow === 'M' || flow === 'Import') {
      if (!impMap.has(hsName)) impMap.set(hsName, [])
      impMap.get(hsName)!.push({ date: year, value: val })
      netMap.set(year, (netMap.get(year) || 0) - val)
    }
  }

  const exp = Array.from(expMap.entries()).map(([name, data]) => ({
    name: translateComtradeItem(name),
    data: data.sort((a, b) => a.date.localeCompare(b.date)),
    unit: 'USD',
  }))
  const imp = Array.from(impMap.entries()).map(([name, data]) => ({
    name: translateComtradeItem(name),
    data: data.sort((a, b) => a.date.localeCompare(b.date)),
    unit: 'USD',
  }))
  const net = Array.from(netMap.entries())
    .map(([date, value]) => ({ date, value }))
    .sort((a, b) => a.date.localeCompare(b.date))

  return { exp, imp, net: [{ name: '贸易差额', data: net }] }
}

// ── 图表 Option 计算属性 ──

// A1: FAO USD价格
const faoPriceUsdOption = computed(() => {
  if (!state.data?.faoPriceUsd.length) return null
  return buildMultiLineChart(state.data.faoPriceUsd, '', { frequency: '年度', source: 'FAO', unit: 'USD/tonne' })
})

// A2: FAO PPI
const faoPricePpiOption = computed(() => {
  if (!state.data?.faoPricePpi.length) return null
  return buildMultiLineChart(state.data.faoPricePpi, '', { frequency: '年度', source: 'FAO', unit: 'PPI (2014-2016=100)' })
})

// A3: COMTRADE 出口
const comtradeExportOption = computed(() => {
  if (!state.data?.comtradeExport.length) return null
  return buildStackedLineChart(state.data.comtradeExport, '', { frequency: '年度', source: 'UN Comtrade', unit: 'USD' })
})

// A4: COMTRADE 进口
const comtradeImportOption = computed(() => {
  if (!state.data?.comtradeImport.length) return null
  return buildStackedLineChart(state.data.comtradeImport, '', { frequency: '年度', source: 'UN Comtrade', unit: 'USD' })
})

// A5: COMTRADE 贸易差额
const comtradeNetTradeOption = computed(() => {
  if (!state.data?.comtradeNetTrade.length || !state.data.comtradeNetTrade[0]?.data.length) return null
  return buildAreaChart(
    state.data.comtradeNetTrade[0].data,
    '',
    undefined,
    { frequency: '年度', source: 'UN Comtrade', unit: 'USD' }
  )
})

// B1: 屠宰量+产量+胴体重 (双Y轴)
const b1Option = computed(() => {
  const d = state.data
  if (!d) return null
  const ind = d.industryIndicators
  const timeArrRaw: any[] = ind['period'] || []
  const timeArr: string[] = timeArrRaw.map((t: any) => String(t || ''))
  const faena = ind['TRANSFORMACIÓN / Faena Total País (Cabezas)'] || []
  const prod = ind['TRANSFORMACIÓN / Producción    (en miles de toneladas res con hueso)'] || []
  const peso = ind['TRANSFORMACIÓN / Peso promedio Res'] || []

  const validIdx = timeArr.map((_, i) => i).filter(i => !isNaN(faena[i]) || !isNaN(prod[i]) || !isNaN(peso[i]))
  if (!validIdx.length) return null

  const leftSeries: PriceSeries = {
    name: '屠宰量(头)',
    data: validIdx.map(i => ({ date: timeArr[i], value: faena[i] })).filter(p => !isNaN(p.value)),
    unit: '头',
  }
  const rightSeries1: PriceSeries = {
    name: '产量(千吨)',
    data: validIdx.map(i => ({ date: timeArr[i], value: prod[i] })).filter(p => !isNaN(p.value)),
    unit: '千吨',
  }
  const rightSeries2: PriceSeries = {
    name: '胴体重(kg)',
    data: validIdx.map(i => ({ date: timeArr[i], value: peso[i] })).filter(p => !isNaN(p.value)),
    unit: 'kg',
  }

  // 双Y轴只支持2个series，这里合并右轴2个
  return buildDualAxisLineChart(
    leftSeries.data,
    rightSeries1.data,
    '屠宰量(头)',
    '产量(千吨)',
    undefined,
    undefined,
    '头',
    '千吨',
    { frequency: '月度', source: 'MAGyP', unit: '头 / 千吨 / kg' }
  )
})

// B2: 屠宰量按性别年龄
const b2Title = computed(() => slaughterMode.value === 'share' ? '屠宰量按性别年龄分类（占比）' : '屠宰量按性别年龄分类（绝对值）')
const b2Meta = computed<ChartMeta>(() => ({
  frequency: '月度',
  source: 'MAGyP',
  unit: slaughterMode.value === 'share' ? '%' : '头',
}))

const b2Option = computed(() => {
  const d = state.data
  if (!d) return null
  const sd = d.slaughterData
  const timeArr = sd['period'] || []
  const categories = ['Vaquillonas', 'Vacas', 'MEJ', 'Novillitos', 'Novillos', 'Toros']
  const series = buildPriceSeries(sd, 'period', categories, SLAUGHTER_LABELS)

  if (!series.length) return null

  if (slaughterMode.value === 'share') {
    // 计算占比
    const shareSeries = series.map(s => {
      const shareData = s.data.map((p, i) => {
        const total = series.reduce((sum, ss) => sum + (ss.data[i]?.value || 0), 0)
        return { date: p.date, value: total > 0 ? (p.value / total) * 100 : 0 }
      })
      return { ...s, data: shareData }
    })
    return buildStackedLineChart(shareSeries, b2Title.value, b2Meta.value, 0, 100)
  }
  return buildStackedLineChart(series, b2Title.value, b2Meta.value)
})

// B3: 胴体重
const b3Option = computed(() => {
  if (!state.data?.avgWeightData.length) return null
  return buildSimpleLineChart(
    state.data.avgWeightData,
    '平均胴体重',
    { frequency: '月度', source: 'IPCVA', unit: 'kg/头' }
  )
})

// B4: 牛肉产量
const b4Option = computed(() => {
  if (!state.data?.productionData.length) return null
  return buildSimpleLineChart(
    state.data.productionData,
    '牛肉产量',
    { frequency: '月度', source: 'IPCVA', unit: '吨' }
  )
})

// B5: 母牛占比
const b5Option = computed(() => {
  const d = state.data
  if (!d) return null
  const ind = d.industryIndicators
  const timeArrRaw: any[] = ind['period'] || []
  const timeArr: string[] = timeArrRaw.map((t: any) => String(t || ''))
  const hembras = ind['TRANSFORMACIÓN / % Hembras'] || []
  const points: { date: string; value: number }[] = timeArr
    .map((t, i) => ({ date: t, value: hembras[i] }))
    .filter(p => !isNaN(p.value))
  if (!points.length) return null
  return buildSimpleLineChart(points, '母牛占比', { frequency: '月度', source: 'MAGyP', unit: '%' })
})

// B6: 消费量+人均
const b6Option = computed(() => {
  const d = state.data
  if (!d) return null
  const ind = d.industryIndicators
  const timeArrRaw: any[] = ind['period'] || []
  const timeArr: string[] = timeArrRaw.map((t: any) => String(t || ''))
  const consumo = ind['CONSUMO / Consumo Total Aparente (en miles de tn r/c/h)'] || []
  const perCapita = ind['CONSUMO / Consumo por Habitante (Kgs / habitante / año)'] || []

  const validIdx = timeArr.map((_, i) => i).filter(i => !isNaN(consumo[i]) || !isNaN(perCapita[i]))
  if (!validIdx.length) return null

  const leftSeries: PriceSeries = {
    name: '消费量(千吨)',
    data: validIdx.map(i => ({ date: timeArr[i], value: consumo[i] })).filter(p => !isNaN(p.value)),
    unit: '千吨',
  }
  const rightSeries: PriceSeries = {
    name: '人均(kg/人)',
    data: validIdx.map(i => ({ date: timeArr[i], value: perCapita[i] })).filter(p => !isNaN(p.value)),
    unit: 'kg/人',
  }

  return buildDualAxisLineChart(
    leftSeries.data,
    rightSeries.data,
    '消费量(千吨)',
    '人均(kg/人)',
    undefined,
    undefined,
    '千吨',
    'kg/人',
    { frequency: '月度', source: 'MAGyP', unit: '千吨 / kg/人' }
  )
})

// B7: KPI 卡片
const b7Kpis = computed<KpiCard[]>(() => {
  const d = state.data
  if (!d) return []
  const ind = d.industryIndicators
  const timeArr = ind['period'] || []
  if (!timeArr.length) return []

  // 取最新一条有效数据
  const getLast = (col: number[]): { value: number; prev: number } => {
    let last = NaN, prev = NaN
    for (let i = col.length - 1; i >= 0; i--) {
      if (!isNaN(col[i])) {
        if (isNaN(last)) { last = col[i]; continue }
        if (isNaN(prev)) { prev = col[i]; break }
      }
    }
    return { value: last, prev }
  }

  const hembras = getLast(ind['TRANSFORMACIÓN / % Hembras'] || [])
  const perCapita = getLast(ind['CONSUMO / Consumo por Habitante (Kgs / habitante / año)'] || [])
  const exportPrecio = getLast(ind['NOVILLOS / Precio (Kg Vivo en Dólares)'] || [])
  const exportVol = getLast(ind['EXPORTACIÓN / Volumen exportado (miles de tn res con hueso)'] || [])

  function makeKpi(label: string, v: { value: number; prev: number }, unit: string): KpiCard {
    let yoy: number | null = null
    let yoyLabel: string | null = null
    let trend: 'up' | 'down' | 'flat' = 'flat'
    if (!isNaN(v.value) && !isNaN(v.prev) && v.prev !== 0) {
      yoy = ((v.value - v.prev) / Math.abs(v.prev)) * 100
      yoyLabel = (yoy >= 0 ? '+' : '') + yoy.toFixed(1) + '%'
      trend = yoy > 0 ? 'up' : yoy < 0 ? 'down' : 'flat'
    }
    return {
      label,
      value: isNaN(v.value) ? 'N/A' : v.value.toFixed(v.value < 10 ? 2 : 0),
      unit,
      yoy,
      yoyLabel,
      trend,
    }
  }

  return [
    makeKpi('母牛占比', hembras, '%'),
    makeKpi('人均消费', perCapita, 'kg/人'),
    makeKpi('出口价(USD)', exportPrecio, 'USD/kg'),
    makeKpi('出口量', exportVol, '千吨'),
  ].filter(k => k.value !== 'N/A')
})

// B8: 月度价格指数
const b8Option = computed(() => {
  const d = state.data
  if (!d) return null
  const ms = d.monthlySummaryData
  const keys = ['IGMAG', 'Novillos', 'Novillitos', 'Vacas', 'Vaquillonas', 'Toros', 'MEJ']
  const series = buildPriceSeries(ms, 'Periodo', keys, {
    'IGMAG': 'MAG价格指数',
    'Novillos': '阉公牛',
    'Novillitos': '小阉公牛',
    'Vacas': '母牛',
    'Vaquillonas': '青年母牛',
    'Toros': '公牛',
    'MEJ': '肉用幼牛',
  })
  if (!series.length) return null
  return buildMultiLineChart(series, '年度价格指数', { frequency: '年度', source: 'MAGyP', unit: '指数' })
})

// C1: Novillos ARS+USD 双Y轴
const c1Option = computed(() => {
  const d = state.data
  if (!d) return null
  const ind = d.industryIndicators
  const timeArrRaw: any[] = ind['period'] || []
  const timeArr: string[] = timeArrRaw.map((t: any) => String(t || ''))
  const ars = ind['NOVILLOS / Precio (KgVivo en Pesos)'] || []
  const usd = ind['NOVILLOS / Precio (Kg Vivo en Dólares)'] || []

  const validIdx = timeArr.map((_, i) => i).filter(i => !isNaN(ars[i]) || !isNaN(usd[i]))
  if (!validIdx.length) return null

  const arsPoints = validIdx.map(i => ({ date: timeArr[i], value: ars[i] })).filter(p => !isNaN(p.value))
  const usdPoints = validIdx.map(i => ({ date: timeArr[i], value: usd[i] })).filter(p => !isNaN(p.value))

  return buildDualAxisLineChart(
    arsPoints,
    usdPoints,
    'ARS/kg',
    'USD/kg',
    undefined,
    undefined,
    'ARS/kg',
    'USD/kg',
    { frequency: '月度', source: 'MAGyP', unit: 'ARS/kg / USD/kg' }
  )
})

// C2: 屠钩价格
function buildC2Chart(): void {
  // 由 select change 触发，c2Option 是 computed 会自动更新
}

const c2Option = computed(() => {
  const d = state.data
  if (!d) return null
  const gd = d.ipcvaGanchoData
  const allKeys = Object.keys(gd).filter(k => k !== 'date' && !k.startsWith('id') && !k.startsWith('row_') && !k.startsWith('crawled'))
  c2AvailableSeries.value = allKeys

  const selected = c2SelectedSeries.value.filter(s => allKeys.includes(s))
  if (!selected.length) return null

  const series = buildPriceSeries(gd, 'date', selected, GANCHO_LABELS)
  if (!series.length) return null
  return buildMultiLineChart(series, '屠钩价格', { frequency: '日度', source: 'IPCVA', unit: 'ARS/kg' })
})

// C3: 活体价格
function buildC3Chart(): void {
  // tab 切换触发
}

const c3Title = computed(() => {
  const labels: Record<string, string> = { weight: '活体价格 — 按重量', origin: '活体价格 — 按产地', intl: '活体价格 — 国际参照' }
  return labels[c3Tab.value] || '活体价格'
})

const c3Option = computed(() => {
  const d = state.data
  if (!d) return null
  const pd = d.ipcvaPieData
  const allKeys = Object.keys(pd).filter(k => k !== 'date' && !k.startsWith('id') && !k.startsWith('row_') && !k.startsWith('crawled'))

  // 分组
  const weightKeys = allKeys.filter(k => /kg|kilo|peso|liviano|pesado/i.test(k))
  const originKeys = allKeys.filter(k => /provincia|buenos|cordoba|santa_fe|entre_rios|la_pampa/i.test(k))
  const intlKeys = allKeys.filter(k => /uruguay|paraguay|brasil|chile|eeuu/i.test(k))

  let keys: string[]
  switch (c3Tab.value) {
    case 'weight': keys = weightKeys.length ? weightKeys : allKeys.slice(0, 5); break
    case 'origin': keys = originKeys.length ? originKeys : allKeys.slice(5, 13); break
    case 'intl': keys = intlKeys.length ? intlKeys : allKeys.slice(13, 18); break
  }

  const series = buildPriceSeries(pd, 'date', keys.slice(0, 8), PIE_LABELS)
  if (!series.length) return null
  return buildMultiLineChart(series, c3Title.value, { frequency: '日度', source: 'IPCVA', unit: 'ARS/kg' })
})

// C4: 零售部位价格
function buildC4Chart(): void {
  // select change 触发
}

const c4Option = computed(() => {
  const d = state.data
  if (!d) return null
  const cd = d.ipcvaConsumerData
  const allKeys = Object.keys(cd).filter(k => k !== 'period' && !k.startsWith('id') && !k.startsWith('row_') && !k.startsWith('crawled'))
  c4AvailableSeries.value = allKeys

  const selected = c4SelectedSeries.value.filter(s => allKeys.includes(s))
  if (!selected.length) return null

  const series = buildPriceSeries(cd, 'period', selected, CONSUMER_LABELS)
    // 过滤2005年后数据
    .map(s => ({
      ...s,
      data: s.data.filter(p => p.date >= '2005'),
    }))
    .filter(s => s.data.length > 0)

  if (!series.length) return null
  return buildMultiLineChart(series, '零售部位价格', { frequency: '月度', source: 'IPCVA', unit: 'ARS/kg' })
})

// C5: 南共市对比
const c5Option = computed(() => {
  const d = state.data
  if (!d) return null
  const mp = d.mercosurPriceData
  const keys = Object.keys(mp).filter(k => k !== 'period' && !k.startsWith('id') && !k.startsWith('row_') && !k.startsWith('crawled'))
  const series = buildPriceSeries(mp, 'period', keys, {
    'Argentina': '阿根廷',
    'Brasil - SP (San Pablo)': '巴西(圣保罗)',
    'Brasil - MT (Rondonópolis)': '巴西(龙多诺波利斯)',
    'Brasil - MS (Três Lagoas)': '巴西(特里斯拉瓜斯)',
    'Uruguay': '乌拉圭',
    'Paraguay': '巴拉圭',
  })
  if (!series.length) return null
  return buildMultiLineChart(series, '南共市牛价对比', { frequency: '月度', source: 'MAGyP', unit: 'USD/kg' })
})

// C6: 国际对比
const c6Option = computed(() => {
  const d = state.data
  if (!d) return null
  const ip = d.intlPriceData
  const keys = Object.keys(ip).filter(k => k !== 'period' && !k.startsWith('id') && !k.startsWith('row_') && !k.startsWith('crawled'))
  const series = buildPriceSeries(ip, 'period', keys, {
    'EE.UU / Novillo Choice': '美国阉公牛(Choice)',
    'EE.UU / Vaquillona Choice': '美国青年母牛(Choice)',
    'Canadá / Novillo': '加拿大阉公牛',
    'Canadá / Vaquillona': '加拿大青年母牛',
    'Australia / Novillo (1)': '澳大利亚阉公牛(1)',
    'Australia / Novillo (2)': '澳大利亚阉公牛(2)',
  })
  if (!series.length) return null
  return buildMultiLineChart(series, '国际牛价对比', { frequency: '月度', source: 'MAGyP', unit: 'USD/kg' })
})

// D1: 出口目的国 TOP20
const d1Option = computed(() => {
  const d = state.data
  if (!d) return null
  const cp = d.carnePaisData
  const rubroArr = cp['rubro'] || []
  const totalTon = cp['total_ton'] || []
  const items = rubroArr
    .map((name, i) => ({ name: String(name), value: Number(totalTon[i]) || 0 }))
    .filter(item => !isNaN(item.value) && item.value > 0)
    .sort((a, b) => b.value - a.value)
    .slice(0, 20)
  if (!items.length) return null
  return buildBarChart(
    items.map(item => item.name),
    items.map(item => item.value),
    '出口目的国 TOP20',
    '吨',
    { frequency: '年度', source: 'SENASA', unit: '吨' }
  )
})

// D2: 出口品类月度分布
const RUBRO_LABELS: Record<string, string> = {
  'Carnes Frescas': '鲜牛肉',
  'Menudencias y Víscer': '内脏及下水',
  'Cueros y Pieles': '皮革及毛皮',
  'Harinas Animales': '动物饲料粉',
  'Leches': '乳品',
  'Otros Lácteos': '其他乳制品',
  'Quesos': '奶酪',
  'Cortes Hilton': '希尔顿切块',
  'Grasas y Aceites': '油脂',
  'Demás Comestibles': '其他食用品',
  'Cuota 481': '481配额',
}

const d2Option = computed(() => {
  const d = state.data
  if (!d) return null
  const crm = d.carneRubroMesData
  const keys = Object.keys(crm).filter(k => k !== 'period' && !k.startsWith('id') && !k.startsWith('row_') && !k.startsWith('crawled'))
  const series = buildPriceSeries(crm, 'period', keys, RUBRO_LABELS)
  if (!series.length) return null
  return buildStackedLineChart(series, '出口品类月度分布', { frequency: '月度', source: 'SENASA', unit: '吨' })
})

// D3: 2017→2018 对比
const d3Option = computed(() => {
  const d = state.data
  if (!d) return null
  const ce = d.crnsEspecieData
  const allKeys = Object.keys(ce).filter(k => k !== 'period' && !k.startsWith('id') && !k.startsWith('row_') && !k.startsWith('crawled'))

  // 找 year_2017 和 year_2018 列
  const y2017Keys = allKeys.filter(k => k.includes('2017'))
  const y2018Keys = allKeys.filter(k => k.includes('2018'))
  if (!y2017Keys.length || !y2018Keys.length) return null

  // 取第一行数据
  const categories: string[] = []
  const values2017: number[] = []
  const values2018: number[] = []

  // 使用所有共同的指标名
  const commonKeys = y2017Keys.filter(k => {
    const base = k.replace('2017', '')
    return y2018Keys.some(k2 => k2.replace('2018', '') === base)
  })

  for (const k17 of commonKeys) {
    const base = k17.replace('2017', '')
    const k18 = y2018Keys.find(k => k.replace('2018', '') === base) || k17.replace('2017', '2018')
    categories.push(base.replace(/[_ ]+/g, ' ').trim())
    values2017.push(Number(ce[k17]?.[0]) || 0)
    values2018.push(Number(ce[k18]?.[0]) || 0)
  }

  if (!categories.length) return null
  return buildGroupedBarChart(
    categories,
    [
      { name: '2017', data: values2017 },
      { name: '2018', data: values2018 },
    ],
    '出口品类 2017→2018 对比',
    '吨',
    { frequency: '年度', source: 'SENASA', unit: '吨' }
  )
})

// D4: 乳制品出口
const d4Option = computed(() => {
  const d = state.data
  if (!d) return null
  const lp = d.lacteosPaisData
  const rubroArr = lp['rubro'] || []
  const tonArr = lp['total_ton'] || []
  const items = rubroArr
    .map((name, i) => ({ name: String(name), value: Number(tonArr[i]) || 0 }))
    .filter(item => !isNaN(item.value) && item.value > 0)
    .sort((a, b) => b.value - a.value)
  if (!items.length) return null
  return buildBarChart(
    items.map(item => item.name),
    items.map(item => item.value),
    '乳制品出口目的国',
    '吨',
    { frequency: '年度', source: 'SENASA', unit: '吨' }
  )
})

// ── 是否有任意图表有数据 ──

const hasAnyChart = computed(() => {
  const d = state.data
  if (!d) return false
  return (
    d.faoPriceUsd.length > 0 ||
    d.faoPricePpi.length > 0 ||
    d.comtradeExport.length > 0 ||
    d.comtradeImport.length > 0 ||
    d.comtradeNetTrade.length > 0 ||
    Object.keys(d.industryIndicators).length > 1 ||
    Object.keys(d.slaughterData).length > 1 ||
    d.avgWeightData.length > 0 ||
    d.productionData.length > 0 ||
    Object.keys(d.monthlySummaryData).length > 1 ||
    Object.keys(d.ipcvaGanchoData).length > 1 ||
    Object.keys(d.ipcvaPieData).length > 1 ||
    Object.keys(d.ipcvaConsumerData).length > 1 ||
    Object.keys(d.mercosurPriceData).length > 1 ||
    Object.keys(d.intlPriceData).length > 1 ||
    Object.keys(d.carnePaisData).length > 1 ||
    Object.keys(d.carneRubroMesData).length > 1 ||
    Object.keys(d.crnsEspecieData).length > 1 ||
    Object.keys(d.lacteosPaisData).length > 1
  )
})

const upstreamChartCount = computed(() => {
  let n = 0
  if (faoPriceUsdOption.value) n++
  if (faoPricePpiOption.value) n++
  if (comtradeExportOption.value) n++
  if (comtradeImportOption.value) n++
  if (comtradeNetTradeOption.value) n++
  return n
})

const midstreamChartCount = computed(() => {
  let n = 0
  if (b1Option.value) n++
  if (b2Option.value) n++
  if (b3Option.value) n++
  if (b4Option.value) n++
  if (b5Option.value) n++
  if (b6Option.value) n++
  if (b7Kpis.value.length) n++
  if (b8Option.value) n++
  return n
})

const downstreamChartCount = computed(() => {
  let n = 0
  if (c1Option.value) n++
  if (c2Option.value) n++
  if (c3Option.value) n++
  if (c4Option.value) n++
  if (c5Option.value) n++
  if (c6Option.value) n++
  return n
})

const exportChartCount = computed(() => {
  let n = 0
  if (d1Option.value) n++
  if (d2Option.value) n++
  if (d3Option.value) n++
  if (d4Option.value) n++
  return n
})

// ── 挂载 ──

onMounted(() => {
  loadData()
})
</script>

<style lang="scss" scoped>
.argentina-dashboard {
  display: flex;
  flex-direction: column;
  gap: 16px;
  width: 100%;
}

.argentina-dashboard__loading {
  padding: 24px;
  background: var(--default-box-color, #fff);
  border-radius: var(--radius-lg, 12px);
}

.argentina-dashboard__error,
.argentina-dashboard__empty {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 400px;
  padding: 24px;
  background: var(--default-box-color, #fff);
  border-radius: var(--radius-lg, 12px);
}

.argentina-dashboard__kpi-row {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 16px;
}

.argentina-dashboard__kpi-card {
  padding: 16px;
  background: var(--default-box-color, #fff);
  border-radius: var(--radius-md, 8px);
  border: 1px solid var(--border-color-light, #ebeef5);
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.argentina-dashboard__kpi-label {
  font-size: 12px;
  color: var(--text-secondary, #909399);
}

.argentina-dashboard__kpi-value {
  font-size: 24px;
  font-weight: 700;
  color: var(--text-primary, #303133);
  font-variant-numeric: tabular-nums;
}

.argentina-dashboard__kpi-unit {
  font-size: 12px;
  color: var(--text-muted, #c0c4cc);
}

.argentina-dashboard__kpi-yoy {
  font-size: 12px;
  font-weight: 500;

  &.up { color: var(--art-error, #e74c3c); }
  &.down { color: var(--art-success, #27ae60); }
  &.flat { color: var(--text-muted, #c0c4cc); }
}

@media (max-width: 767.98px) {
  .argentina-dashboard {
    gap: 12px;
  }
  .argentina-dashboard__kpi-row {
    grid-template-columns: repeat(2, 1fr);
  }
}
</style>
