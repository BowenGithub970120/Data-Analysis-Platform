<!--
  AustraliaExportComposite — S5 出口（通用 + MLA）

  合并：CountryTradeSection 的子图（贸易流/目的地/净出口/HS码）
       + AustraliaExportsSection（出口目的国 × 肉种类别 + 肉种类别出口趋势）
       + AustraliaYardingsSection（各州/拍卖场交易量 + 趋势）
  在一个 ChainSection 下按顺序放置。
-->
<template>
  <ChainSection
    chain="export"
    title="S5 出口"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => emit('update:open', v)"
  >
    <div style="display: contents">
      <!-- 通用部分：进出口贸易流 -->
      <ChartTableCard
        v-if="data?.trade?.mixed?.length > 0"
        title="进出口贸易流"
        :option="mixedOption"
        :meta="data?.trade?.mixedMeta"
        height="360px"
      />
      <!-- 通用部分：出口目的地 -->
      <ChartTableCard
        v-if="data?.trade?.partners?.length > 0"
        title="出口目的国 Top 15"
        :option="partnersOption"
        :meta="data?.trade?.partnersMeta"
        height="360px"
      />
      <!-- 通用部分：净出口额 -->
      <ChartTableCard
        v-if="data?.trade?.netTrade?.length > 0"
        title="净出口额"
        :option="netTradeOption"
        :meta="data?.trade?.netTradeMeta"
        height="360px"
      />
      <!-- 通用部分：出口按品类 HS 码 -->
      <ChartTableCard
        v-if="data?.extended?.ausExportByHsCode?.length > 0 && ausExportByHsCodeOption"
        title="出口按品类"
        :option="ausExportByHsCodeOption"
        :meta="AUS_META"
        height="400px"
      />

      <!-- ABS 数据：出口价格指数（1989-至今，季度） -->
      <ChartTableCard
        v-if="exportPriceIdxOption"
        title="出口价格指数（1989-至今）"
        :option="exportPriceIdxOption"
        :meta="EXPORT_PRICE_IDX_META"
        height="400px"
      />

      <!-- MLA 部分：出口目的国 × 肉种类别 + 肉种类别出口趋势 -->
      <AustraliaExportsSection v-if="mlaData" :data="mlaData" />

      <!-- MLA 部分：US 进口流向价格 -->
      <ChartTableCard
        v-if="usImportOption"
        title="美国进口流向价格"
        :option="usImportOption"
        :meta="US_IMPORT_META"
        height="360px"
      />

      <!-- MLA 部分：拍卖场交易量 -->
      <AustraliaYardingsSection v-if="mlaData" :data="mlaData" />
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'AustraliaExportComposite' })

  import { computed } from 'vue'
  import type { CountryAggregatedData } from '@/types/cattle-global'
  import type { AustraliaDashboardData } from '@/utils/cattle-global/australia-data'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import AustraliaExportsSection from './AustraliaExportsSection.vue'
  import AustraliaYardingsSection from './AustraliaYardingsSection.vue'
  import {
    buildMultiLineChart,
    buildTreemapChart,
    buildDivergingBarChart,
    buildStackedBarChart
  } from '@/utils/cattle-global/echarts-builder'
  import type { AusPriceIdxItem, PriceSeries, PricePoint } from '@/types/cattle-global'
  import {
    MLA_US_IMPORT_LABELS,
    ABS_PRICE_IDX_LABELS,
    COMTRADE_PARTNER_EN_LABELS
  } from '@/utils/cattle-global/australia-labels'

  const COUNTRY_NAME_MAP: Record<string, string> = {
    ALEMANIA: '德国',
    ANGOLA: '安哥拉',
    'ARABIA SAUDITA': '沙特阿拉伯',
    ARGENTINA: '阿根廷',
    BRASIL: '巴西',
    BÉLGICA: '比利时',
    CANADÁ: '加拿大',
    CHILE: '智利',
    CHINA: '中国',
    COLOMBIA: '哥伦比亚',
    CROACIA: '克罗地亚',
    EGIPTO: '埃及',
    ESPAÑA: '西班牙',
    'ESTADOS UNIDOS': '美国',
    ESTONIA: '爱沙尼亚',
    'FEDERACION RUSA': '俄罗斯',
    FINLANDIA: '芬兰',
    FRANCIA: '法国',
    'GUINEA ECUATORIAL': '赤道几内亚',
    HAITÍ: '海地',
    IRLANDA: '爱尔兰',
    ISRAEL: '以色列',
    ITALIA: '意大利',
    JAPON: '日本',
    'KOREA, REPUBLIC OF': '韩国',
    MEXICO: '墨西哥',
    'PAÍSES BAJOS': '荷兰',
    PANAMA: '巴拿马',
    PARAGUAY: '巴拉圭',
    PERU: '秘鲁',
    POLONIA: '波兰',
    PORTUGAL: '葡萄牙',
    'REINO UNIDO': '英国',
    RUSIA: '俄罗斯',
    SINGAPUR: '新加坡',
    SUIZA: '瑞士',
    TURQUIA: '土耳其',
    URUGUAY: '乌拉圭',
    VIETNAM: '越南'
  }
  const tCountry = (n: string) => COUNTRY_NAME_MAP[n] || COMTRADE_PARTNER_EN_LABELS[n] || n

  const AUS_META = {
    frequency: '年度',
    source: 'UN Comtrade',
    unit: 'USD',
    updateFrequency: '每年（滞后1年）'
  }
  const EXPORT_PRICE_IDX_META = {
    frequency: '季度',
    source: 'ABS',
    unit: '指数',
    updateFrequency: '每季度（ABS 发布后）'
  }
  const US_IMPORT_META = {
    frequency: '周度',
    source: 'MLA',
    unit: '美分/磅',
    updateFrequency: '每周/每月混合（MLA周度+ABS月度）'
  }

  const props = defineProps<{
    data: CountryAggregatedData & { mlaData?: AustraliaDashboardData | null }
    countryId: string
    loading?: boolean
    open: boolean
  }>()

  const emit = defineEmits<{
    'update:open': [v: boolean]
  }>()

  // ── 通用部分：贸易流 / 目的地 / 净出口 / HS码（来自 CountryTradeSection 逻辑）──
  const mixedOption = computed(() =>
    buildMultiLineChart(
      [
        {
          name: '出口金额',
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          data: (props.data?.trade?.mixed || []).map((r: any) => ({
            date: r.date,
            value: r.exportValue
          })),
          unit: 'USD'
        },
        {
          name: '进口金额',
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          data: (props.data?.trade?.mixed || []).map((r: any) => ({
            date: r.date,
            value: r.importValue
          })),
          unit: 'USD'
        }
      ],
      '进出口贸易流'
    )
  )
  const partnersOption = computed(() =>
    buildTreemapChart(
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      (props.data?.trade?.partners || []).map((p: any) => ({
        name: tCountry(p.name),
        value: p.value
      })),
      '出口目的地分布'
    )
  )
  const netTradeOption = computed(() => buildDivergingBarChart(props.data?.trade?.netTrade || []))
  const ausExportByHsCodeOption = computed(() => {
    const d = props.data?.extended?.ausExportByHsCode
    if (!d?.length) return null
    return buildStackedBarChart(d, AUS_META)
  })

  // ── ABS 数据：出口价格指数（多折线图，1989-至今季度）──
  const exportPriceIdxOption = computed(() => {
    const rows = props.data?.extended?.ausExportPriceIdx as AusPriceIdxItem[] | undefined
    if (!rows?.length) return null
    const seriesMap = new Map<string, PricePoint[]>()
    for (const r of rows) {
      const idx = String(r.index || 'Unknown')
      if (!seriesMap.has(idx)) seriesMap.set(idx, [])
      seriesMap.get(idx)!.push({ date: String(r.date), value: Number(r.value) || 0 })
    }
    const series: PriceSeries[] = [...seriesMap.entries()].map(([name, data]) => ({
      name: ABS_PRICE_IDX_LABELS[name] || name,
      data: data.sort((a, b) => a.date.localeCompare(b.date)),
      unit: '指数'
    }))
    return buildMultiLineChart(series, '出口价格指数', EXPORT_PRICE_IDX_META)
  })

  // ── MLA 数据 ──
  const mlaData = computed<AustraliaDashboardData | null>(() => props.data?.mlaData ?? null)

  // ── MLA US 进口流向 ──
  const usImportOption = computed(() => {
    const series = mlaData.value?.usImportSeries
    if (!series?.length) return null
    return buildMultiLineChart(
      series.map((s) => ({
        name: MLA_US_IMPORT_LABELS[s.name] || s.name,
        data: s.data,
        unit: s.unit
      })),
      '美国进口流向价格'
    )
  })

  // ── 图表计数 ──
  const chartCount = computed(() => {
    let n = 0
    if (props.data?.trade?.mixed?.length > 0) n++
    if (props.data?.trade?.partners?.length > 0) n++
    if (props.data?.trade?.netTrade?.length > 0) n++
    if (props.data?.extended?.ausExportByHsCode?.length > 0) n++
    if (exportPriceIdxOption.value) n++
    if (mlaData.value) n += 5 // exports(2) + yardings(3)
    if (mlaData.value?.usImportSeries?.length) n++
    return n
  })
</script>
