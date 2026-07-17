<template>
  <div v-if="embedded" class="cgv2-cs-trade">
    <!-- 卡片 1：进出口贸易流 -->
    <ChartTableCard
      v-if="data.trade.mixed.length > 0"
      title="进出口贸易流"
      :option="mixedOption"
      :meta="tradeMixedMetaNz"
      :loading="loading"
      height="360px"
    />
    <!-- 卡片 2：出口目的地分布（仅在有本地贸易伙伴表的国家显示；无数据不显示空状态） -->
    <ChartTableCard
      v-if="data.trade.partners.length > 0"
      :title="partnersTitle"
      :option="partnersOption"
      :meta="tradePartnersMetaNz"
      :loading="loading"
      height="360px"
    />
    <!-- 卡片 3：净出口额 -->
    <ChartTableCard
      v-if="data.trade.netTrade.length > 0"
      title="净出口额"
      :option="netTradeOption"
      :meta="tradeNetTradeMetaNz"
      :loading="loading"
      height="360px"
    />
    <!-- 卡片 4：出口月度演变（按品类 USD 千） -->
    <ChartTableCard
      v-if="data.extended.exportEvolucion.length > 0"
      title="出口月度演变"
      :option="evolucionOption"
      :meta="UY_EVO_META"
      :loading="loading"
      height="360px"
    />
    <!-- CP5: 乌拉圭专属 3 张（出口按大洲/产品/出口商） -->
    <ChartTableCard
      v-if="data.extended.exportByMercado.length > 0"
      title="出口按大洲"
      :option="mercadoOption"
      :meta="UY_META"
      :loading="loading"
      height="360px"
    />
    <ChartTableCard
      v-if="data.extended.exportByProducto.length > 0"
      title="出口按产品"
      :option="productoOption"
      :meta="UY_META"
      :loading="loading"
      height="400px"
    />
    <ChartTableCard
      v-if="data.extended.exportByExporter.length > 0"
      title="出口商 Top 15"
      :option="exporterOption"
      :meta="UY_META"
      :loading="loading"
      height="400px"
    />
    <!-- AUS 专属：出口按 HS 码（年度堆叠） -->
    <ChartTableCard
      v-if="data.extended.ausExportByHsCode.length > 0"
      title="出口按品类"
      :option="ausExportByHsCodeOption"
      :meta="AUS_META"
      :loading="loading"
      height="400px"
    />
  </div>
  <ChainSection
    v-else
    chain="downstream"
    :title="chainTitle || '贸易 · 出口流向'"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <div class="cgv2-cs-trade">
      <!-- 卡片 1：进出口贸易流 -->
      <ChartTableCard
        v-if="data.trade.mixed.length > 0"
        title="进出口贸易流"
        :option="mixedOption"
        :meta="tradeMixedMetaNz"
        :loading="loading"
        height="360px"
      />
      <!-- 卡片 2：出口目的地分布（仅在有本地贸易伙伴表的国家显示；无数据不显示空状态） -->
      <ChartTableCard
        v-if="data.trade.partners.length > 0"
        :title="partnersTitle"
        :option="partnersOption"
        :meta="tradePartnersMetaNz"
        :loading="loading"
        height="360px"
      />
      <!-- 卡片 3：净出口额 -->
      <ChartTableCard
        v-if="data.trade.netTrade.length > 0"
        title="净出口额"
        :option="netTradeOption"
        :meta="tradeNetTradeMetaNz"
        :loading="loading"
        height="360px"
      />
      <!-- 卡片 4：出口月度演变（按品类 USD 千） -->
      <ChartTableCard
        v-if="data.extended.exportEvolucion.length > 0"
        title="出口月度演变"
        :option="evolucionOption"
        :meta="UY_EVO_META"
        :loading="loading"
        height="360px"
      />
      <!-- CP5: 乌拉圭专属 3 张（出口按大洲/产品/出口商） -->
      <ChartTableCard
        v-if="data.extended.exportByMercado.length > 0"
        title="出口按大洲"
        :option="mercadoOption"
        :meta="UY_META"
        :loading="loading"
        height="360px"
      />
      <ChartTableCard
        v-if="data.extended.exportByProducto.length > 0"
        title="出口按产品"
        :option="productoOption"
        :meta="UY_META"
        :loading="loading"
        height="400px"
      />
      <ChartTableCard
        v-if="data.extended.exportByExporter.length > 0"
        title="出口商 Top 15"
        :option="exporterOption"
        :meta="UY_META"
        :loading="loading"
        height="400px"
      />
      <!-- AUS 专属：出口按 HS 码（年度堆叠） -->
      <ChartTableCard
        v-if="data.extended.ausExportByHsCode.length > 0"
        title="出口按品类"
        :option="ausExportByHsCodeOption"
        :meta="AUS_META"
        :loading="loading"
        height="400px"
      />
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  /**
   * CountryTradeSection — 出口快照段
   * 基础 3 张 + 乌拉圭专属 4 张（出口按大洲/产品/出口商 + 月度演变）
   * 改动：≥1 条即渲染；出口目的地/大洲/品类中文化
   */
  defineOptions({ name: 'CountryTradeSection' })

  import { computed } from 'vue'
  import type { CountrySectionProps } from './country-section-types'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import {
    buildMultiLineChart,
    buildTreemapChart,
    buildDivergingBarChart,
    buildStackedBarChart,
    buildGlobalBarOption
  } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<
    CountrySectionProps & { open: boolean; topN?: number; chainTitle?: string; embedded?: boolean }
  >()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  // 翻译表（comtrade / inac_exportacion_destino / senasa / inac_exportacion_mercados）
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
  const SENASA_RUBRO_MAP: Record<string, string> = {
    Cortes: '切块',
    Menudencias: '内脏',
    Carnes_Procesadas: '加工肉',
    'Animales Vivos': '活体动物',
    Despojos: '杂碎'
  }
  const MERCADO_MAP: Record<string, string> = {
    AFRICA: '非洲',
    ASIA: '亚洲',
    MERCOSUR: '南方共同市场',
    OCEANIA: '大洋洲',
    'RESTO DE AMERICA': '美洲其他',
    'RESTO DE EUROPA': '欧洲其他',
    'UNION EUROPEA': '欧盟',
    USMCA: '美墨加协定区'
  }
  const PRODUCTO_MAP: Record<string, string> = {
    // ── n1 层级 ──
    'Carne bovina': '牛肉',
    'Producto carnico bovino': '牛肉产品',
    // ── n2 层级 ──
    Refrigerada: '冷藏',
    // ── n3 层级 ──
    Congelada: '冷冻',
    Congelado: '冷冻',
    Enfriada: '冷鲜',
    'Cocido-congelado': '熟制冷冻',
    Conserva: '罐装',
    'Humedad controlada': '控湿',
    // ── n4 层级 ──
    'Canal, media canal, cuarto compensado, cuarto combinado con hueso': '胴体/半胴体/四分体(带骨)',
    'Canal, media canal, cuarto compensado, cuarto combinado sin hueso': '胴体/半胴体/四分体(去骨)',
    'Carnes chicas': '小块肉',
    'Cuarto o corte del delantero con hueso': '前部四分体/切块(带骨)',
    'Cuarto o corte del delantero sin hueso': '前部四分体/切块(去骨)',
    'Cuarto o corte del trasero con hueso': '后部四分体/切块(带骨)',
    'Cuarto o corte del trasero sin hueso': '后部四分体/切块(去骨)',
    Generico: '通用',
    'Otras carnes con hueso': '其他带骨肉',
    'Otras carnes sin hueso': '其他去骨肉',
    // ── 通用 ──
    Menudencias: '内脏',
    Despojos: '杂碎',
    Otros: '其他'
  }
  const tCountry = (n: string) => COUNTRY_NAME_MAP[n] || SENASA_RUBRO_MAP[n] || PRODUCTO_MAP[n] || n
  const tMercado = (n: string) => MERCADO_MAP[n] || n

  // 乌拉圭元数据
  const UY_META = { frequency: '月度', source: 'INAC', unit: 'USD 百万' }
  const UY_EVO_META = { frequency: '月度', source: 'INAC', unit: 'USD 千' }
  // URU 出口商/产品名较长 → 2 倍高（图例 1 行 + 堆叠系列 6-15 条）
  const UY_STACK_META = { frequency: '月度', source: 'INAC', unit: 'USD 百万' }
  // AUS 出口按 HS 码元数据
  const AUS_META = { frequency: '年度', source: 'UN Comtrade', unit: 'USD' }

  // 图1：进出口贸易流
  const mixedOption = computed(() =>
    buildMultiLineChart(
      [
        {
          name: '出口金额',
          data: props.data.trade.mixed.map((r) => ({ date: r.date, value: r.exportValue })),
          unit: 'USD'
        },
        {
          name: '进口金额',
          data: props.data.trade.mixed.map((r) => ({ date: r.date, value: r.importValue })),
          unit: 'USD'
        }
      ],
      '进出口贸易流'
    )
  )
  // 图2：出口目的地
  const partnersOption = computed(() =>
    buildTreemapChart(
      props.data.trade.partners.map((p) => ({ name: tCountry(p.name), value: p.value })),
      '出口目的地分布'
    )
  )
  // 图2 标题：按国家动态化
  const partnersTitle = computed(() => {
    switch (props.countryId) {
      case 'canada':
        return '出口目的国 Top 15（加拿大 2024）'
      case 'usa':
        return '出口目的国 Top 15（美国 2024）'
      case 'brazil':
        return '出口目的国 Top 15（巴西 2024）'
      case 'australia':
        return '出口目的国 Top 15（澳洲 2024）'
      case 'new_zealand':
        return '出口目的国 Top 15（新西兰 2024）'
      case 'europe':
        return '出口目的国 Top 15（EU27 2024）'
      case 'uruguay':
        return '出口目的地分布（乌拉圭 INAC）'
      case 'argentina':
        return '出口品类分布（阿根廷 SENASA）'
      default:
        return '出口目的地分布'
    }
  })
  // 图3：净出口额
  const netTradeOption = computed(() => buildDivergingBarChart(props.data.trade.netTrade))

  // NZ 贸易图表不显示单位（设计决策：无独立价格数据源）
  const isNz = computed(() => props.countryId === 'new_zealand')
  const tradeMixedMetaNz = computed(() => {
    const meta = props.data.trade.mixedMeta
    return isNz.value && meta ? { ...meta, unit: '' } : meta
  })
  const tradePartnersMetaNz = computed(() => {
    const meta = props.data.trade.partnersMeta
    return isNz.value && meta ? { ...meta, unit: '' } : meta
  })
  const tradeNetTradeMetaNz = computed(() => {
    const meta = props.data.trade.netTradeMeta
    return isNz.value && meta ? { ...meta, unit: '' } : meta
  })
  // 图4：出口按大洲
  const mercadoOption = computed(() =>
    buildTreemapChart(
      props.data.extended.exportByMercado.map((p) => ({ name: tMercado(p.name), value: p.value })),
      '出口按大洲'
    )
  )
  // 图5：出口按产品（月度时间序列堆叠）
  const productoOption = computed(() => {
    const data = props.data.extended.exportByProducto
    if (!data.length) return {}
    return buildStackedBarChart(
      data.map((r) => ({
        date: r.date,
        categories: Object.fromEntries(
          Object.entries(r.categories).map(([k, v]) => [tCountry(k), v])
        )
      })),
      { frequency: '月度', source: 'INAC', unit: 'USD 百万' }
    )
  })
  // 图6：出口商 Top 15（月度时间序列堆叠）
  const exporterOption = computed(() => {
    const data = props.data.extended.exportByExporter
    if (!data.length) return {}
    return buildStackedBarChart(
      data.map((r) => ({
        date: r.date,
        categories: Object.fromEntries(
          Object.entries(r.categories).map(([k, v]) => [tCountry(k), v])
        )
      })),
      { frequency: '月度', source: 'INAC', unit: 'USD 百万' }
    )
  })
  // 图7：出口月度演变（堆叠：牛/羊/其他）
  const evolucionOption = computed(() => {
    const byDate: Record<string, Record<string, number>> = {}
    for (const r of props.data.extended.exportEvolucion) {
      byDate[r.date] ||= { 牛: 0, 羊: 0, 其他: 0 }
      byDate[r.date]['牛'] += r.bovinos
      byDate[r.date]['羊'] += r.ovinos
      byDate[r.date]['其他'] += r.otros
    }
    return buildStackedBarChart(
      Object.entries(byDate).map(([date, categories]) => ({ date, categories }))
    )
  })
  // 图8：AUS 出口按 HS 码（年度堆叠，11 类 × 26 年）
  const ausExportByHsCodeOption = computed(() => {
    const data = props.data.extended.ausExportByHsCode
    if (!data.length) return {}
    return buildStackedBarChart(data, AUS_META)
  })

  // 图表数量
  const chartCount = computed(() => {
    let n = 0
    if (props.data.trade.mixed.length > 0) n++
    if (props.data.trade.partners.length > 0) n++
    if (props.data.trade.netTrade.length > 0) n++
    if (props.data.extended.exportEvolucion.length > 0) n++
    if (props.data.extended.exportByMercado.length > 0) n++
    if (props.data.extended.exportByProducto.length > 0) n++
    if (props.data.extended.exportByExporter.length > 0) n++
    if (props.data.extended.ausExportByHsCode.length > 0) n++
    return n
  })
</script>

<style scoped lang="scss">
  .cgv2-cs-trade {
    display: contents;
  }

  .cgv2-cs-trade__empty-cell {
    min-height: 360px;
    background: var(--default-box-color);
    border: 1px dashed var(--default-border);
    border-radius: 8px;
  }
</style>
