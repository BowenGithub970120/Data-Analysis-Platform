<template>
  <ChainSection
    chain="balance-sheet"
    :title="title"
    :icon="countryIcon"
    :open="open"
    @update:open="onToggle"
  >
    <!-- 商品切换 Tab -->
    <div v-if="hasCattle" class="bs-commodity-tabs">
      <button
        class="bs-commodity-tab"
        :class="{ 'bs-commodity-tab--active': activeCommodity === 'beef' }"
        @click="activeCommodity = 'beef'"
      >
        牛肉及小牛肉
      </button>
      <button
        class="bs-commodity-tab"
        :class="{ 'bs-commodity-tab--active': activeCommodity === 'cattle' }"
        @click="activeCommodity = 'cattle'"
      >
        活牛及小牛
      </button>
      <button
        v-if="isUSA"
        class="bs-commodity-tab"
        :class="{ 'bs-commodity-tab--active': activeCommodity === 'usda_market' }"
        @click="activeCommodity = 'usda_market'"
      >
        USDA 市场价格
      </button>
      <button
        v-if="isChina"
        class="bs-commodity-tab"
        :class="{ 'bs-commodity-tab--active': activeCommodity === 'cost_benefit' }"
        @click="activeCommodity = 'cost_benefit'"
      >
        成本收益
      </button>
    </div>
    <!-- 加载态 -->
    <div v-if="loading" class="bs-loading">
      <span class="cgv2-spinner" /> 正在加载 {{ data?.country?.name ?? '国家' }} 供需平衡表…
    </div>

    <!-- 已配置但无数据 -->
    <div v-else-if="hasNoData" class="bs-warn">
      <strong>DB 暂无该国 PS&D 数据</strong>
      <p class="bs-hint">
        请到
        <a href="/system/crawler-console" target="_blank" rel="noreferrer"
          >/system/crawler-console</a
        >
        菜单的 Cattle Global → USDA PS&D 卡片手动触发拉取。
      </p>
    </div>

    <!-- 大表：行=指标，列=年份（升序） -->
    <div v-else-if="isBalanceSheetTab" class="bs-table-wrap">
      <table class="bs-table">
        <thead>
          <tr>
            <th class="bs-table__row-header">指标</th>
            <th
              v-for="year in years"
              :key="year"
              :class="{ 'bs-table__th--forecast': isForecastYear(year) }"
            >
              {{ year }}{{ isForecastYear(year) ? 'E' : '' }}
            </th>
            <th class="bs-table__sparkline-col">趋势</th>
          </tr>
        </thead>
        <tbody>
          <template v-for="(row, idx) in tableRows" :key="idx">
            <!-- 分隔行 -->
            <tr v-if="row.isSeparator" class="bs-table__separator">
              <td :colspan="years.length + 2">
                <hr />
              </td>
            </tr>
            <!-- 数据行（含 YoY 行） -->
            <tr
              v-else
              :class="{
                'bs-table__yoy': row.isYoy,
                'bs-table__validation': row.isValidation,
                'bs-table__row--section': row.isSectionHeader
              }"
            >
              <td
                class="bs-table__row-header"
                :class="{ 'bs-table__row-header--indent': row.indent }"
              >
                {{ row.label }}
              </td>
              <td
                v-for="year in years"
                :key="year"
                :class="{
                  'bs-table__cell--forecast': isForecastYear(year),
                  'bs-yoy--up': row.isYoy && isYoyUp(row.data[year]),
                  'bs-yoy--down': row.isYoy && isYoyDown(row.data[year]),
                  'bs-yoy--flat': row.isYoy && isYoyFlat(row.data[year]),
                  'bs-validation--pass': row.isValidation && row.data[year] === '✓',
                  'bs-validation--fail': row.isValidation && row.data[year] === '✗'
                }"
              >
                {{ formatCell(row.data[year], row.isPercent, row.isYoy) }}
              </td>
              <td class="bs-table__sparkline-col">
                <SparklineBar
                  v-if="row.hasSparkline && !row.isYoy"
                  :data="row.sparklineData ?? []"
                  @click="openSparklineModal(row.label, row.sparklineData ?? [], row.isPercent)"
                />
              </td>
            </tr>
          </template>
        </tbody>
      </table>
      <!-- 数据来源说明 -->
      <p class="bs-table__legend">
        数据来源: USDA FAS PS&D | 单位: {{ activeCommodity === 'beef' ? '千吨 (CWE)' : '千头' }} |
        预测年份带 E 标记 | 恒等式: production + beginning_stocks + imports = domestic_consumption +
        exports + ending_stocks
      </p>
    </div>

    <!-- USDA 市场价格 Tab（仅美国） -->
    <USDAMarketPriceTable
      v-if="activeCommodity === 'usda_market'"
      :country-id="props.countryCode"
    />

    <!-- 成本收益 Tab（仅中国） -->
    <CostBenefitTable v-if="activeCommodity === 'cost_benefit'" :country-code="props.countryCode" />

    <!-- Modal: 完整折线图 -->
    <el-dialog
      v-model="modalVisible"
      :title="modalTitle"
      width="800px"
      :close-on-click-modal="true"
      :destroy-on-close="true"
      @opened="initModalChart"
    >
      <div ref="chartRef" style="width: 100%; height: 400px"></div>
    </el-dialog>
  </ChainSection>
</template>

<script setup lang="ts">
  /**
   * BalanceSheetSection
   * ==================
   * 单国供需平衡表大表视图（2026 v3 改造）
   *
   * v3 变更：从 4 段 ECharts 折线图 + 底部派生表 → 1 张大表
   * 行 = 指标（供给侧 → 需求侧 → 库存 → 派生 → 校验）
   * 列 = 年份（升序，旧→新），预测年带 E 后缀
   *
   * 派生指标全部前端实时计算：
   *   - 自给率 / 进口依存度 / 出口占比 / 库存消费比
   *   - YoY 同比（产量/进口/消费/期末库存/出口）
   *   - 恒等式校验
   *
   * 总供给 = 期初库存 + 产量 + 进口量（前端计算）
   * 总需求 = 国内消费 + 出口量（前端计算）
   */
  import { computed, nextTick, ref } from 'vue'
  import type {
    BeefBalanceRecord,
    CattleBalanceRecord,
    CountryBalanceSheet,
    PricePoint
  } from '@/types/cattle-global'
  import {
    calcIndicators,
    calcYoy,
    validateBalance,
    yoyColor
  } from '@/utils/cattle-global/balance-sheet-calculator'
  import { buildAreaChart } from '@/utils/cattle-global/echarts-builder'
  import { echarts } from '@/plugins/echarts'
  import ChainSection from '../charts/ChainSection.vue'
  import SparklineBar from './SparklineBar.vue'
  import USDAMarketPriceTable from './USDAMarketPriceTable.vue'
  import CostBenefitTable from './CostBenefitTable.vue'

  // ━━━ 内部类型 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  interface TableRow {
    label: string
    isSeparator: boolean
    isYoy: boolean
    isValidation: boolean
    isSectionHeader: boolean
    isPercent: boolean
    hasSparkline: boolean
    indent?: boolean
    data: Record<number, number | string | null>
    sparklineData?: number[]
  }

  // ━━━ Props / Emits ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  interface Props {
    data: CountryBalanceSheet | null
    loading: boolean
    open: boolean
    countryIcon?: string
    title: string
    countryCode?: string
    /** 从 GlobalDashboard 传入的年份筛选列表；为空/undefined 时显示全部年份 */
    filteredYears?: number[]
  }

  const props = withDefaults(defineProps<Props>(), {
    countryIcon: '🌍',
    countryCode: ''
  })

  const emit = defineEmits<{
    'update:open': [v: boolean]
  }>()

  // ━━━ 数据预处理 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  /** 商品切换: beef=牛肉 / cattle=活牛 / usda_market=USDA 市场价格 / cost_benefit=成本收益 */
  const activeCommodity = ref<'beef' | 'cattle' | 'usda_market' | 'cost_benefit'>('beef')

  /** 是否为美国 */
  const isUSA = computed(() => props.countryCode === 'usa')

  /** 是否为中国 */
  const isChina = computed(() => {
    const code = props.countryCode?.toLowerCase()
    return code === 'chn' || code === 'china' || code === 'ch' || code === 'cn'
  })

  /** 是否为供需平衡表 Tab（非 USDA / 非成本收益） */
  const isBalanceSheetTab = computed(
    () => activeCommodity.value === 'beef' || activeCommodity.value === 'cattle'
  )

  /** DB 无数据(当前商品为空) */
  const hasNoData = computed(() => {
    if (!props.data) return false
    const records = activeCommodity.value === 'beef' ? props.data.beef : (props.data.cattle ?? [])
    return records.length === 0
  })

  /** 是否有活牛数据 */
  const hasCattle = computed(() => (props.data?.cattle ?? []).length > 0)

  /** 活牛数据 */
  const cattleData = computed<CattleBalanceRecord[]>(() => props.data?.cattle ?? [])

  /** 活牛大表行 */
  const cattleRows = computed<TableRow[]>(() => {
    const rows: TableRow[] = []
    if (!cattleData.value.length) return rows

    const sorted: CattleBalanceRecord[] = [...cattleData.value].sort((a, b) => a.year - b.year)
    const yrList = sorted.map((r) => r.year)

    // ── 期初库存 ──
    rows.push(makeCattleRow('期初库存', sorted, 'beginning_stocks', yrList))
    rows.push(makeCattleRow('　奶牛-母牛', sorted, 'animal_numbers', yrList, true))
    rows.push(makeCattleRow('　肉牛-母牛', sorted, 'beef_cows', yrList, true))
    rows.push(makeSeparator())

    // ── 供给 ──
    rows.push(makeCattleRow('新生牛犊', sorted, 'production', yrList))
    rows.push(makeCattleRow('进口量', sorted, 'imports', yrList))
    rows.push(makeCattleRow('总供应量', sorted, 'total_supply', yrList))
    rows.push(makeSeparator())

    // ── 消耗 ──
    rows.push(makeCattleRow('出口量', sorted, 'exports', yrList))
    rows.push(makeCattleRow('屠宰量合计', sorted, 'slaughter_total', yrList))
    rows.push(makeCattleRow('　母牛屠宰', sorted, 'cow_slaughter', yrList, true))
    rows.push(makeCattleRow('　小牛屠宰', sorted, 'calf_slaughter', yrList, true))
    rows.push(
      makeCattleComputedRow(
        '　育肥公牛及其他',
        sorted,
        (r) => (r.slaughter_total || 0) - (r.cow_slaughter || 0) - (r.calf_slaughter || 0),
        yrList,
        true
      )
    )
    rows.push(makeCattleRow('损失量', sorted, 'losses', yrList))
    rows.push(makeSeparator())

    // ── 期末库存 ──
    rows.push(makeCattleRow('期末库存', sorted, 'ending_stocks', yrList))
    rows.push(makeSeparator())

    // 恒等式校验
    rows.push({
      label: '恒等式校验',
      isSeparator: false,
      isYoy: false,
      isValidation: true,
      isSectionHeader: false,
      isPercent: false,
      hasSparkline: false,
      data: Object.fromEntries(
        yrList.map((y) => {
          const r = sorted.find((s) => s.year === y)
          if (!r) return [y, '—']
          const supply = (r.beginning_stocks || 0) + (r.production || 0) + (r.imports || 0)
          const demand =
            (r.exports || 0) + (r.slaughter_total || 0) + (r.losses || 0) + (r.ending_stocks || 0)
          return [y, Math.abs(supply - demand) < 1 ? '✓' : '✗']
        })
      )
    })

    return rows
  })

  function makeCattleRow(
    label: string,
    sorted: CattleBalanceRecord[],
    field: keyof CattleBalanceRecord,
    years: number[],
    indent = false
  ): TableRow {
    return {
      label,
      indent,
      isSeparator: false,
      isYoy: false,
      isValidation: false,
      isSectionHeader: false,
      isPercent: false,
      hasSparkline: true,
      data: Object.fromEntries(
        years.map((y) => {
          const rec = sorted.find((r) => r.year === y)
          const v = rec?.[field]
          return [y, typeof v === 'number' ? v : null]
        })
      ),
      sparklineData: years.map((y) => {
        const rec = sorted.find((r) => r.year === y)
        const v = rec?.[field]
        return typeof v === 'number' ? v : 0
      })
    }
  }

  function makeCattleComputedRow(
    label: string,
    sorted: CattleBalanceRecord[],
    fn: (r: CattleBalanceRecord) => number,
    years: number[],
    indent = false
  ): TableRow {
    const data: Record<number, number> = {}
    const spark: number[] = []
    for (const r of sorted) {
      const v = fn(r)
      data[r.year] = v
      spark.push(v)
    }
    return {
      label,
      isSeparator: false,
      isYoy: false,
      isValidation: false,
      isSectionHeader: false,
      isPercent: false,
      hasSparkline: true,
      data,
      sparklineData: spark,
      indent
    }
  }

  function makeSeparator(): TableRow {
    return {
      label: '',
      isSeparator: true,
      isYoy: false,
      isValidation: false,
      isSectionHeader: false,
      isPercent: false,
      hasSparkline: false,
      data: {}
    }
  }

  /** 按年升序 */
  const sortedBeef = computed<BeefBalanceRecord[]>(() => {
    if (!props.data) return []
    const records = activeCommodity.value === 'beef' ? props.data.beef : []
    return [...records].sort((a, b) => a.year - b.year)
  })

  /** 升序年份列表 */
  const years = computed<number[]>(() => {
    let baseYears: number[]
    if (activeCommodity.value === 'cattle') {
      const sorted: CattleBalanceRecord[] = [...cattleData.value].sort((a, b) => a.year - b.year)
      baseYears = sorted.map((r) => r.year)
    } else {
      baseYears = sortedBeef.value.map((r) => r.year)
    }

    // 如果 GlobalDashboard 传入了 filteredYears，取交集
    if (props.filteredYears && props.filteredYears.length > 0) {
      const filterSet = new Set(props.filteredYears)
      return baseYears.filter((y) => filterSet.has(y))
    }

    return baseYears
  })

  /** 预测年份：当前年及之后都加 E 后缀 */
  const forecastYears = computed<Set<number>>(() => {
    const currentYear = new Date().getFullYear()
    const s = new Set<number>()
    for (const r of sortedBeef.value) {
      if (r.year >= currentYear) s.add(r.year)
    }
    for (const r of cattleData.value) {
      if (r.year >= currentYear) s.add(r.year)
    }
    return s
  })

  function isForecastYear(year: number): boolean {
    return forecastYears.value.has(year)
  }

  /** 派生指标(升序) */
  const indicators = computed(() => calcIndicators(sortedBeef.value))

  /** YoY 同比(升序) */
  const yoyList = computed(() => calcYoy(sortedBeef.value))

  /** 恒等式校验(升序) */
  const validationList = computed(() => {
    if (!props.data) return []
    return validateBalance(props.data.country.code, sortedBeef.value)
  })

  // ━━━ 辅助：安全取值 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  function val(rec: BeefBalanceRecord | undefined, field: keyof BeefBalanceRecord): number {
    if (!rec) return 0
    const v = rec[field]
    return typeof v === 'number' ? v : 0
  }

  // ━━━ 构建大表行 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  /** 构建数值映射: year → value */
  function yearMap(getter: (rec: BeefBalanceRecord) => number): Record<number, number> {
    const map: Record<number, number> = {}
    for (const rec of sortedBeef.value) {
      map[rec.year] = getter(rec)
    }
    return map
  }

  /** 构建总供给映射 */
  const totalSupplyMap = computed<Record<number, number>>(() => {
    const map: Record<number, number> = {}
    for (const rec of sortedBeef.value) {
      map[rec.year] = val(rec, 'beginning_stocks') + val(rec, 'production') + val(rec, 'imports')
    }
    return map
  })

  /** 构建总需求映射 */
  const totalDemandMap = computed<Record<number, number>>(() => {
    const map: Record<number, number> = {}
    for (const rec of sortedBeef.value) {
      map[rec.year] = val(rec, 'domestic_consumption') + val(rec, 'exports')
    }
    return map
  })

  /** 构建 YoY 数据映射 */
  function yoyMap(yoyField: keyof ReturnType<typeof calcYoy>[0]): Record<number, number | null> {
    const map: Record<number, number | null> = {}
    for (const y of yoyList.value) {
      const v = y[yoyField]
      map[y.year] = typeof v === 'number' ? v : null
    }
    return map
  }

  /** 构建派生指标映射 */
  function indicatorMap(field: keyof ReturnType<typeof calcIndicators>[0]): Record<number, number> {
    const map: Record<number, number> = {}
    for (const ind of indicators.value) {
      const v = ind[field]
      map[ind.year] = typeof v === 'number' ? v : 0
    }
    return map
  }

  /** 构建校验映射 */
  const validationMap = computed<Record<number, boolean>>(() => {
    const map: Record<number, boolean> = {}
    for (const v of validationList.value) {
      map[v.year] = v.valid
    }
    return map
  })

  const tableRows = computed<TableRow[]>(() => {
    if (activeCommodity.value === 'cattle') return cattleRows.value
    // 牛肉表格行(原有逻辑)
    const rows: TableRow[] = []

    // ── 供给侧 ──
    rows.push({
      label: '期初库存',
      isSeparator: false,
      isYoy: false,
      isValidation: false,
      isSectionHeader: false,
      isPercent: false,
      hasSparkline: true,
      data: yearMap((r) => val(r, 'beginning_stocks')),
      sparklineData: sortedBeef.value.map((r) => val(r, 'beginning_stocks'))
    })

    rows.push({
      label: '产量',
      isSeparator: false,
      isYoy: false,
      isValidation: false,
      isSectionHeader: false,
      isPercent: false,
      hasSparkline: true,
      data: yearMap((r) => val(r, 'production')),
      sparklineData: sortedBeef.value.map((r) => val(r, 'production'))
    })
    // 产量 YoY
    rows.push({
      label: '产量 YoY%',
      isSeparator: false,
      isYoy: true,
      isValidation: false,
      isSectionHeader: false,
      isPercent: true,
      hasSparkline: false,
      data: yoyMap('production_yoy')
    })

    rows.push({
      label: '进口量',
      isSeparator: false,
      isYoy: false,
      isValidation: false,
      isSectionHeader: false,
      isPercent: false,
      hasSparkline: true,
      data: yearMap((r) => val(r, 'imports')),
      sparklineData: sortedBeef.value.map((r) => val(r, 'imports'))
    })
    // 进口量 YoY
    rows.push({
      label: '进口量 YoY%',
      isSeparator: false,
      isYoy: true,
      isValidation: false,
      isSectionHeader: false,
      isPercent: true,
      hasSparkline: false,
      data: yoyMap('imports_yoy')
    })

    // 供给侧分隔线
    rows.push({
      label: '',
      isSeparator: true,
      isYoy: false,
      isValidation: false,
      isSectionHeader: false,
      isPercent: false,
      hasSparkline: false,
      data: {}
    })

    // 总供给（计算值）
    rows.push({
      label: '总供给',
      isSeparator: false,
      isYoy: false,
      isValidation: false,
      isSectionHeader: false,
      isPercent: false,
      hasSparkline: true,
      data: { ...totalSupplyMap.value },
      sparklineData: Object.values(totalSupplyMap.value)
    })

    // 供给侧 → 需求侧 分隔线
    rows.push({
      label: '',
      isSeparator: true,
      isYoy: false,
      isValidation: false,
      isSectionHeader: false,
      isPercent: false,
      hasSparkline: false,
      data: {}
    })

    // ── 需求侧 ──
    rows.push({
      label: '国内消费',
      isSeparator: false,
      isYoy: false,
      isValidation: false,
      isSectionHeader: false,
      isPercent: false,
      hasSparkline: true,
      data: yearMap((r) => val(r, 'domestic_consumption')),
      sparklineData: sortedBeef.value.map((r) => val(r, 'domestic_consumption'))
    })
    // 国内消费 YoY
    rows.push({
      label: '国内消费 YoY%',
      isSeparator: false,
      isYoy: true,
      isValidation: false,
      isSectionHeader: false,
      isPercent: true,
      hasSparkline: false,
      data: yoyMap('domestic_consumption_yoy')
    })

    rows.push({
      label: '出口量',
      isSeparator: false,
      isYoy: false,
      isValidation: false,
      isSectionHeader: false,
      isPercent: false,
      hasSparkline: true,
      data: yearMap((r) => val(r, 'exports')),
      sparklineData: sortedBeef.value.map((r) => val(r, 'exports'))
    })
    // 出口量 YoY
    rows.push({
      label: '出口量 YoY%',
      isSeparator: false,
      isYoy: true,
      isValidation: false,
      isSectionHeader: false,
      isPercent: true,
      hasSparkline: false,
      data: yoyMap('exports_yoy')
    })

    // 需求侧分隔线
    rows.push({
      label: '',
      isSeparator: true,
      isYoy: false,
      isValidation: false,
      isSectionHeader: false,
      isPercent: false,
      hasSparkline: false,
      data: {}
    })

    // 总需求（计算值）
    rows.push({
      label: '总需求',
      isSeparator: false,
      isYoy: false,
      isValidation: false,
      isSectionHeader: false,
      isPercent: false,
      hasSparkline: true,
      data: { ...totalDemandMap.value },
      sparklineData: Object.values(totalDemandMap.value)
    })

    // 需求侧 → 库存 分隔线
    rows.push({
      label: '',
      isSeparator: true,
      isYoy: false,
      isValidation: false,
      isSectionHeader: false,
      isPercent: false,
      hasSparkline: false,
      data: {}
    })

    // ── 库存 ──
    rows.push({
      label: '期末库存',
      isSeparator: false,
      isYoy: false,
      isValidation: false,
      isSectionHeader: false,
      isPercent: false,
      hasSparkline: true,
      data: yearMap((r) => val(r, 'ending_stocks')),
      sparklineData: sortedBeef.value.map((r) => val(r, 'ending_stocks'))
    })
    // 期末库存 YoY
    rows.push({
      label: '期末库存 YoY%',
      isSeparator: false,
      isYoy: true,
      isValidation: false,
      isSectionHeader: false,
      isPercent: true,
      hasSparkline: false,
      data: yoyMap('ending_stocks_yoy')
    })

    // 库存 → 派生 分隔线
    rows.push({
      label: '',
      isSeparator: true,
      isYoy: false,
      isValidation: false,
      isSectionHeader: false,
      isPercent: false,
      hasSparkline: false,
      data: {}
    })

    // ── 派生指标 ──
    rows.push({
      label: '自给率(%)',
      isSeparator: false,
      isYoy: false,
      isValidation: false,
      isSectionHeader: false,
      isPercent: true,
      hasSparkline: true,
      data: indicatorMap('self_sufficiency'),
      sparklineData: indicators.value.map((ind) => ind.self_sufficiency)
    })

    rows.push({
      label: '进口依存度(%)',
      isSeparator: false,
      isYoy: false,
      isValidation: false,
      isSectionHeader: false,
      isPercent: true,
      hasSparkline: true,
      data: indicatorMap('import_dependency'),
      sparklineData: indicators.value.map((ind) => ind.import_dependency)
    })

    rows.push({
      label: '出口占比(%)',
      isSeparator: false,
      isYoy: false,
      isValidation: false,
      isSectionHeader: false,
      isPercent: true,
      hasSparkline: true,
      data: indicatorMap('export_ratio'),
      sparklineData: indicators.value.map((ind) => ind.export_ratio)
    })

    rows.push({
      label: '库存消费比(%)',
      isSeparator: false,
      isYoy: false,
      isValidation: false,
      isSectionHeader: false,
      isPercent: true,
      hasSparkline: true,
      data: indicatorMap('stock_to_consumption'),
      sparklineData: indicators.value.map((ind) => ind.stock_to_consumption)
    })

    // 派生 → 校验 分隔线
    rows.push({
      label: '',
      isSeparator: true,
      isYoy: false,
      isValidation: false,
      isSectionHeader: false,
      isPercent: false,
      hasSparkline: false,
      data: {}
    })

    // ── 恒等式校验 ──
    rows.push({
      label: '恒等式校验',
      isSeparator: false,
      isYoy: false,
      isValidation: true,
      isSectionHeader: false,
      isPercent: false,
      hasSparkline: false,
      data: Object.fromEntries(years.value.map((y) => [y, validationMap.value[y] ? '✓' : '✗']))
    })

    return rows
  })

  // ━━━ 格式化 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  /** 格式化单元格 */
  function formatCell(
    value: number | string | null | undefined,
    isPercent: boolean,
    isYoy: boolean
  ): string {
    if (value == null) return '—'

    // 校验符号（✓/✗）直接返回
    if (typeof value === 'string') return value

    if (isYoy) {
      // YoY: 带符号 +1位小数
      const sign = value > 0 ? '+' : ''
      return `${sign}${value.toFixed(1)}`
    }

    if (isPercent) {
      // 百分比: 1位小数
      return value.toFixed(1)
    }

    // 整数（千吨）: 千分位分隔
    return Math.round(value).toLocaleString('en-US')
  }

  // ━━━ YoY 颜色判断 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  function isYoyUp(value: number | string | null | undefined): boolean {
    if (value == null || typeof value === 'string') return false
    return yoyColor(value) === 'up'
  }

  function isYoyDown(value: number | string | null | undefined): boolean {
    if (value == null || typeof value === 'string') return false
    return yoyColor(value) === 'down'
  }

  function isYoyFlat(value: number | string | null | undefined): boolean {
    if (value == null || typeof value === 'string') return false
    return yoyColor(value) === 'flat'
  }

  // ━━━ 事件 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  function onToggle() {
    emit('update:open', !props.open)
  }

  // ━━━ Modal 状态 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  const modalVisible = ref(false)
  const modalTitle = ref('')
  const modalUnit = ref('千吨')
  const modalData = ref<PricePoint[]>([])
  const chartRef = ref<HTMLDivElement | null>(null)
  let chartInstance: echarts.ECharts | null = null

  /**
   * 打开 Sparkline Modal：构建 PricePoint[] 格式数据
   * @param label  指标名（如「产量」）
   * @param data   数值数组（全部年份）
   * @param isPercent 是否百分比指标
   */
  function openSparklineModal(label: string, data: number[], isPercent: boolean) {
    if (data.length === 0) return

    modalTitle.value = `${props.title} ${label}`
    modalUnit.value = isPercent ? '%' : '千吨'

    // 构建 PricePoint[] 格式（date 用年份）
    modalData.value = data.map((v, i) => ({
      date: String(years.value[i] ?? ''),
      value: v
    }))

    modalVisible.value = true
    // 图表初始化由 @opened 事件触发（在 nextTick 之后）
  }

  /**
   * 初始化 Modal 中的 ECharts 实例
   * 由 el-dialog 的 @opened 事件触发（确保 DOM 已渲染）
   */
  function initModalChart() {
    if (!chartRef.value) return

    if (chartInstance) {
      chartInstance.dispose()
    }

    chartInstance = echarts.init(chartRef.value)
    const option = buildAreaChart(modalData.value, modalTitle.value, undefined, {
      frequency: '年度',
      source: 'USDA FAS PS&D',
      unit: modalUnit.value
    })
    chartInstance.setOption(option)
  }

  /**
   * 关闭 Modal 并销毁 ECharts 实例
   */
  function closeModal() {
    modalVisible.value = false
    if (chartInstance) {
      chartInstance.dispose()
      chartInstance = null
    }
  }
</script>

<style scoped lang="scss">
  // ━━━ 加载态 / 无数据 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  .bs-commodity-tabs {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    padding: 0 16px 4px;
    border-bottom: 1px solid var(--default-border, #e2e8f0);
  }

  .bs-commodity-tab {
    display: inline-flex;
    align-items: center;
    padding: 6px 12px;
    font-size: 13px;
    color: var(--text-secondary, #64748b);
    cursor: pointer;
    background: transparent;
    border: none;
    border-bottom: 2px solid transparent;
    transition: all 0.15s;

    &:hover {
      color: var(--art-primary, #5b8def);
    }

    &--active {
      font-weight: 600;
      color: var(--art-primary, #5b8def);
      border-bottom-color: var(--art-primary, #5b8def);
    }
  }

  .bs-loading,
  .bs-warn {
    padding: 24px 32px;
    font-size: 13px;
    color: var(--text-muted, #94a3b8);
    text-align: center;

    strong {
      display: block;
      margin-bottom: 8px;
      font-size: 14px;
      color: var(--art-warning, #f59e0b);
    }
  }

  .bs-hint {
    max-width: 560px;
    margin: 8px auto 0;
    line-height: 1.6;
    color: var(--text-secondary, #64748b);

    a {
      color: var(--art-primary, #5b8def);
      text-decoration: underline;
    }

    code {
      padding: 1px 6px;
      font-family: 'JetBrains Mono', monospace;
      font-size: 12px;
      color: var(--text-primary, #1e293b);
      background: var(--art-gray-200, #f1f5f9);
      border-radius: 4px;
    }
  }

  // ━━━ 大表容器 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  .bs-table-wrap {
    padding: 16px;
    overflow-x: auto;
  }

  .bs-table {
    width: 100%;
    font-size: 12px;
    font-variant-numeric: tabular-nums;
    border-collapse: collapse;

    th,
    td {
      padding: 6px 10px;
      border-bottom: 1px solid var(--default-border, #e2e8ee);
    }

    th {
      position: sticky;
      top: 0;
      z-index: 1;
      font-weight: 600;
      color: var(--regular-text, var(--text-primary));
      text-align: right;
      white-space: nowrap;
      background: var(--bg-secondary, #f5f7fa);
    }

    td {
      text-align: right;
      white-space: nowrap;
    }
  }

  // ━━━ 行表头 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  .bs-table__row-header {
    position: sticky;
    left: 0;
    z-index: 1;
    min-width: 120px;
    font-weight: 600;
    color: var(--regular-text, var(--text-primary));
    text-align: left !important;
    background: var(--default-box-color, #fff);

    &--indent {
      padding-left: 22px;
      font-size: 11px;
      font-weight: 400;
      color: var(--text-secondary, #64748b);
    }
  }

  // ━━━ 预测年 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  .bs-table__th--forecast {
    font-style: italic;
    color: var(--text-muted, #64748b);
  }

  .bs-table__cell--forecast {
    font-style: italic;
    color: var(--text-muted, #64748b);
  }

  // ━━━ 分隔行 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  .bs-table__separator {
    td {
      padding: 0;
      border-bottom: 2px solid var(--default-border, #e2e8ee);

      hr {
        margin: 0;
        border: none;
      }
    }
  }

  // ━━━ 校验行 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  .bs-table__validation {
    td {
      font-size: 11px;
      color: var(--text-muted, #94a3b8);
    }
  }

  // 校验结果颜色
  .bs-validation--pass {
    font-weight: 700;
    color: #16a34a !important;
  }

  .bs-validation--fail {
    font-weight: 700;
    color: #dc2626 !important;
  }

  // ━━━ 迷你图列 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  .bs-table__sparkline-col {
    width: 80px;
    text-align: center !important;
  }

  // ━━━ YoY 行 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  .bs-table__yoy {
    td {
      font-size: 11px;
      color: var(--text-secondary, #64748b);
    }

    .bs-table__row-header {
      padding-left: 2em;
    }
  }

  // YoY 颜色
  .bs-yoy--up {
    color: #16a34a !important;
  }

  .bs-yoy--down {
    color: #dc2626 !important;
  }

  .bs-yoy--flat {
    color: var(--text-muted, #64748b) !important;
  }

  // ━━━ 图例 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  .bs-table__legend {
    margin: 8px 0 0;
    font-size: 11px;
    line-height: 1.5;
    color: var(--text-muted, #94a3b8);
  }

  // ━━━ 暗色模式适配 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  .dark {
    .bs-table {
      th {
        color: var(--regular-text, var(--text-primary));
        background: var(--bg-secondary, #1e293b);
        border-bottom-color: var(--default-border, #334155);
      }

      td {
        border-bottom-color: var(--default-border, #334155);
      }
    }

    .bs-table__row-header {
      color: var(--regular-text, var(--text-primary));
      background: var(--default-box-color, #0f172a);

      &--indent {
        color: var(--text-secondary, #94a3b8);
      }
    }

    .bs-table__separator td {
      border-bottom-color: var(--default-border, #475569);
    }

    .bs-table__th--forecast,
    .bs-table__cell--forecast {
      color: var(--text-muted, #64748b);
    }

    .bs-yoy--flat {
      color: var(--text-muted, #94a3b8) !important;
    }
  }

  // ━━━ 响应式 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  @media (width <= 767.98px) {
    .bs-table-wrap {
      padding: 8px;
    }

    .bs-table {
      font-size: 11px;

      th,
      td {
        padding: 4px 6px;
      }
    }

    .bs-table__row-header {
      min-width: 90px;
    }

    .bs-table__sparkline-col {
      width: 60px;
    }

    .bs-table__legend {
      font-size: 10px;
    }

    // 小屏下 Modal 全屏
    :deep(.el-dialog) {
      width: 95vw !important;
    }
  }

  // ━━━ Spinner ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  .cgv2-spinner {
    display: inline-block;
    width: 14px;
    height: 14px;
    margin-right: 8px;
    vertical-align: middle;
    border: 2px solid var(--default-border, #e2e8f0);
    border-top-color: var(--art-primary, #5b8def);
    border-radius: 50%;
    animation: cgv2-spin 0.8s linear infinite;
  }

  @keyframes cgv2-spin {
    to {
      transform: rotate(360deg);
    }
  }
</style>
