<!--
  ChinaBeefSection — 中国专属 4 段公式表

  上方：4 段切换 Tab(理论产能循环 / 多余淘汰测算 / 期末存栏 / 牛肉供需测算)
  下方：1 个大表(对应 C:\Users\Scarcity\Desktop\projects\BalanceTable.vue 风格)

  数据源: data.chinaTable.{theoreticalCycle/excessCulling/endingInventory/supplyDemand}
  数据特点:
    - 每行带 isCalculated 标记(公式计算 / 输入参数)
    - 每行带 formula 文案(用户点击行可看公式)

  年份范围配置: 见 <script setup> 中 CHINA_BEEF_YEARS 常量（前端唯一真相来源）
-->
<template>
  <ChainSection
    chain="china"
    title="中国牛肉供需平衡表"
    :open="open"
    @update:open="(v) => $emit('update:open', v)"
  >
    <div class="cgv2-china-beef">
      <!-- 配置面板（可折叠） -->
      <div v-if="showConfig" class="cgv2-china-beef__config-panel">
        <!-- 理论淘汰比率 -->
        <div class="config-section">
          <h4>理论淘汰比率 (THEORETICAL_CULL_RATES)</h4>
          <div class="config-table-scroll">
            <table class="config-table">
              <thead>
                <tr>
                  <th>比率</th>
                  <th v-for="year in configYears" :key="year"
                    >{{ year }}{{ isForecastYear(year) ? 'E' : '' }}</th
                  >
                </tr>
              </thead>
              <tbody>
                <tr v-for="(rateData, rateName) in localTheoreticalCullRates" :key="rateName">
                  <td class="config-label">
                    <span class="config-label__name">{{ RATE_LABELS[rateName] || rateName }}</span>
                    <span v-if="RATE_FORMULAS[rateName]" class="config-label__formula">{{
                      RATE_FORMULAS[rateName]
                    }}</span>
                  </td>
                  <td v-for="year in configYears" :key="year">
                    <input
                      type="number"
                      step="0.1"
                      min="0"
                      max="100"
                      :value="rateData[year] != null ? (rateData[year] * 100).toFixed(1) : ''"
                      class="config-input"
                      @input="
                        (e: Event) =>
                          updateRate(
                            rateName,
                            year,
                            parseFloat((e.target as HTMLInputElement).value)
                          )
                      "
                    />
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <!-- 胴体重（kg/头） -->
        <div class="config-section">
          <h4>胴体重（kg/头）</h4>
          <div class="config-table-scroll">
            <table class="config-table">
              <thead>
                <tr>
                  <th>参数</th>
                  <th v-for="year in configYears" :key="year"
                    >{{ year }}{{ isForecastYear(year) ? 'E' : '' }}</th
                  >
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td class="config-label">
                    <span class="config-label__name">胴体重</span>
                    <span class="config-label__formula">总屠宰量千头 × 胴体重 / 1000</span>
                  </td>
                  <td v-for="year in configYears" :key="year">
                    <input
                      type="number"
                      step="0.1"
                      min="0"
                      :value="localCarcassWeights[year]"
                      class="config-input"
                      @input="
                        (e: Event) =>
                          updateCarcassWeight(
                            year,
                            parseFloat((e.target as HTMLInputElement).value)
                          )
                      "
                    />
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <!-- 预测增长率（2027-2029E，%） -->
        <div class="config-section">
          <h4>预测增长率（2027-2029E，%）</h4>
          <div class="config-table-scroll">
            <table class="config-table">
              <thead>
                <tr>
                  <th>指标</th>
                  <th v-for="year in FORECAST_YEARS" :key="year">{{ year }}E</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(label, key) in GROWTH_LABELS" :key="key">
                  <td class="config-label">
                    <span class="config-label__name">{{ label }}</span>
                  </td>
                  <td v-for="year in FORECAST_YEARS" :key="year">
                    <input
                      v-model.number="localForecastGrowthRates[key][year]"
                      type="number"
                      step="0.1"
                      class="config-input"
                    />
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <!-- 操作按钮 -->
        <div class="config-actions">
          <button class="config-btn config-btn--apply" @click="applyConfig">应用</button>
          <button class="config-btn config-btn--reset" @click="resetConfig">重置</button>
        </div>
      </div>

      <!-- 4 段切换 Tab + 数据范围筛选器 + 参数设置按钮 -->
      <div class="cgv2-china-beef__tab-row">
        <div class="cgv2-china-beef__tabs">
          <button
            v-for="tab in tabsWithCount"
            :key="tab.key"
            class="cgv2-china-beef__tab"
            :class="{ 'cgv2-china-beef__tab--active': activeTab === tab.key }"
            @click.stop="activeTab = tab.key"
          >
            {{ tab.label }}
            <span v-if="tab.key !== 'costBenefit'" class="cgv2-china-beef__count"
              >{{ tab.rowCount }} 行</span
            >
          </button>
        </div>
        <div class="cgv2-china-beef__filter-row">
          <span class="cgv2-china-beef__filter-hint">数据范围：</span>
          <el-radio-group
            :model-value="selectedPeriod"
            size="small"
            @update:model-value="(v: any) => $emit('update:selectedPeriod', v as string)"
          >
            <el-radio-button v-for="opt in periodOptions" :key="opt.value" :value="opt.value">
              {{ opt.label }}
            </el-radio-button>
          </el-radio-group>
        </div>
        <button class="cgv2-china-beef__config-toggle" @click="showConfig = !showConfig">
          ⚙ 参数设置 {{ showConfig ? '收起' : '展开' }}
        </button>
      </div>

      <!-- 成本收益 Tab（第 5 个 tab，独立组件） -->
      <CostBenefitTable
        v-if="activeTab === 'costBenefit'"
        country-code="CHN"
        :filtered-years="filteredYears && filteredYears.length > 0 ? filteredYears : undefined"
      />

      <!-- 公式表（4 个公式 Tab） -->
      <div v-if="activeTab !== 'costBenefit'" class="cgv2-china-beef__table-scroll">
        <table class="cgv2-china-beef__table">
          <thead>
            <tr>
              <th>指标</th>
              <th v-for="year in years" :key="year"
                >{{ year }}{{ isForecastYear(year) ? 'E' : '' }}</th
              >
              <th class="cgv2-china-beef__sparkline-col">趋势</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(row, idx) in activeRows" :key="`${row.label}-${idx}`">
              <td class="cgv2-china-beef__label">
                <span
                  class="indicator-dot"
                  :class="row.isCalculated ? 'calculated' : 'input'"
                ></span>
                <span
                  :title="row.isCalculated ? row.formula : ''"
                  :class="{ 'sub-metric': row.isPercent }"
                  >{{ row.label }}</span
                >
              </td>
              <td v-for="year in years" :key="year" :class="{ 'percent-cell': row.isPercent }">
                {{ formatValue(row.data?.[year], row.isPercent) }}
              </td>
              <td class="cgv2-china-beef__sparkline-col">
                <SparklineBar
                  :data="getSparklineData(row)"
                  @click="openSparklineModal(row.label, getSparklineData(row), row.isPercent)"
                />
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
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
   * ChinaBeefSection — 中国 4 段公式表
   *
   * 设计要点：
   *   - 4 段切换：理论产能循环 / 多余淘汰测算 / 期末存栏 / 牛肉供需测算
   *   - 每行带 isCalculated 标记（公式/输入），点击 formula 可查看
   *   - 数据由后端 china_beef_calculator.py 实时计算
   *   - 复刻 projects/BalanceTable.vue 的视觉风格但集成到本项目
   *
   * 年份配置：
   *   - CHINA_BEEF_YEARS 常量定义前端展示年份范围（唯一真相来源）
   *   - years computed 以后端 API 返回为数据源，以 CHINA_BEEF_YEARS 为准做过滤和排序
   */
  defineOptions({ name: 'ChinaBeefSection' })

  import { ref, computed, onMounted } from 'vue'
  import ChainSection from '../charts/ChainSection.vue'
  import SparklineBar from './SparklineBar.vue'
  import CostBenefitTable from './CostBenefitTable.vue'
  import type { ChinaTableRow, PricePoint } from '@/types/cattle-global'
  import { createRawApi } from '@/utils/http/api-base'
  import { API_PREFIX } from '@/config/app.config'
  import { useCattleGlobalStore } from '@/store/modules/cattle-global'
  import { echarts } from '@/plugins/echarts'
  import { buildAreaChart } from '@/utils/cattle-global/echarts-builder'

  /** 中国牛肉平衡表配置 API（与 cattle-global.ts 一致的 createRawApi 模式） */
  const configApi = createRawApi(API_PREFIX.CATTLE_GLOBAL)

  /** 中国牛肉供需平衡表年份范围配置（前端唯一真相来源） */
  const CHINA_BEEF_YEARS = [
    '2010',
    '2011',
    '2012',
    '2013',
    '2014',
    '2015',
    '2016',
    '2017',
    '2018',
    '2019',
    '2020',
    '2021',
    '2022',
    '2023',
    '2024',
    '2025',
    '2026',
    '2027',
    '2028',
    '2029'
  ] as const

  const props = defineProps<{
    data: any
    open: boolean
    /** 从 GlobalDashboard 传入的年份筛选列表；为空/undefined 时显示全部年份 */
    filteredYears?: string[]
    /** 当前选中的数据范围周期值 */
    selectedPeriod?: 'all' | '5y' | '10y' | '15y' | '20y'
    /** 数据范围选项列表 */
    periodOptions?: { label: string; value: string }[]
  }>()
  defineEmits<{
    'update:open': [v: boolean]
    'update:selectedPeriod': [v: string]
  }>()

  type TabKey =
    | 'theoreticalCycle'
    | 'excessCulling'
    | 'endingInventory'
    | 'supplyDemand'
    | 'costBenefit'

  const tabs: { key: TabKey; label: string; rowCount: number }[] = [
    { key: 'theoreticalCycle', label: '理论产能循环', rowCount: 0 },
    { key: 'excessCulling', label: '多余淘汰测算', rowCount: 0 },
    { key: 'endingInventory', label: '期末存栏', rowCount: 0 },
    { key: 'supplyDemand', label: '牛肉供需测算', rowCount: 0 },
    { key: 'costBenefit', label: '国内散养肉牛成本收益', rowCount: 0 }
  ]

  const activeTab = ref<TabKey>('supplyDemand')

  // ── 配置面板状态 ──
  const showConfig = ref(false)

  /** 配置年份列表（与 CHINA_BEEF_YEARS 保持一致） */
  const configYears: readonly string[] = CHINA_BEEF_YEARS

  /** 本地编辑副本 */
  const localTheoreticalCullRates = ref<Record<string, Record<string, number>>>({})
  /** 原始快照（用于重置） */
  const originalTheoreticalCullRates = ref<Record<string, Record<string, number>>>({})

  /** 胴体重本地编辑副本 */
  const localCarcassWeights = ref<Record<string, number>>({})
  /** 胴体重原始快照（用于重置） */
  const originalCarcassWeights = ref<Record<string, number>>({})

  /** 预测增长率本地编辑副本 */
  const localForecastGrowthRates = ref<Record<string, Record<string, number>>>({})
  /** 预测增长率原始快照（用于重置） */
  const originalForecastGrowthRates = ref<Record<string, Record<string, number>>>({})

  /** 比率中文标签（与表格指标名称一致） */
  const RATE_LABELS: Record<string, string> = {
    // 理论淘汰比率（7 行）— 与表格中对应指标名称一致
    NORMAL_CULL_RATE: '直接淘汰量',
    CALF_RATE: '理论新生犊牛（奶用母牛）',
    HEIFER_RATE: '小母牛（补充奶用母牛存栏）',
    BULL_RATE: '小公牛（转为育肥公牛存栏）',
    DAIRY_CULL_RATE: '理论奶用母牛淘汰',
    BEEF_CULL_RATE: '理论肉用母牛淘汰',
    FATTENING_OUT_RATE: '理论育肥公牛出栏'
  }

  /** 预测增长率中文标签（与后端 FORECAST_GROWTH_RATES key 一一对应） */
  const GROWTH_LABELS: Record<string, string> = {
    beg_stocks: '期初存栏',
    dairy_cow_beg: '期初奶用母牛存栏',
    beef_cow_beg: '期初肉用母牛存栏',
    calf_crop: '实际新生犊牛量',
    total_slaughter: '总屠宰量千头',
    carcass_weight: '胴体重',
    loss: '损失量'
  }

  /** 预测增长率涉及的预测年份 */
  const FORECAST_YEARS = ['2027', '2028', '2029'] as const

  /** 配置面板每行的小字公式提示（展示该比率如何作用于计算） */
  const RATE_FORMULAS: Record<string, string> = {
    NORMAL_CULL_RATE: '理论新生犊牛（奶用母牛） × 10%',
    CALF_RATE: '期初奶用母牛存栏 × 55%',
    HEIFER_RATE: '（新生犊牛 - 直接淘汰量）× 50%',
    BULL_RATE: '（新生犊牛 - 直接淘汰量）× 50%',
    DAIRY_CULL_RATE: '期初奶用母牛存栏 × 20%',
    BEEF_CULL_RATE: '期初肉用母牛存栏 × 25%',
    FATTENING_OUT_RATE: '期初育肥公牛存栏 × 65%'
  }

  /** 从后端拉取配置参数 */
  async function fetchConfig(): Promise<void> {
    try {
      const data = await configApi.get<{
        theoreticalCullRates: Record<string, Record<string, number>>
        carcassWeights: Record<string, number>
        forecastGrowthRates: Record<string, Record<string, number>>
      }>('/china/config')
      localTheoreticalCullRates.value = JSON.parse(JSON.stringify(data.theoreticalCullRates))
      originalTheoreticalCullRates.value = JSON.parse(JSON.stringify(data.theoreticalCullRates))
      localCarcassWeights.value = JSON.parse(JSON.stringify(data.carcassWeights))
      originalCarcassWeights.value = JSON.parse(JSON.stringify(data.carcassWeights))
      localForecastGrowthRates.value = JSON.parse(JSON.stringify(data.forecastGrowthRates))
      originalForecastGrowthRates.value = JSON.parse(JSON.stringify(data.forecastGrowthRates))
    } catch (err) {
      console.error('[ChinaBeefSection] fetchConfig failed:', err)
    }
  }

  /** 更新单个比率值（输入为百分比显示值 0-100，内部存储为 0-1 小数） */
  function updateRate(rateName: string, year: string, displayValue: number): void {
    if (isNaN(displayValue) || displayValue < 0 || displayValue > 100) return
    if (!localTheoreticalCullRates.value[rateName]) return
    localTheoreticalCullRates.value[rateName][year] = displayValue / 100
  }

  /** 更新单个年份胴体重值 */
  function updateCarcassWeight(year: string, value: number): void {
    if (isNaN(value) || value < 0) return
    localCarcassWeights.value[year] = value
  }

  /** 应用配置：提交到后端并触发数据刷新 */
  async function applyConfig(): Promise<void> {
    try {
      await configApi.put('/china/config', {
        theoreticalCullRates: localTheoreticalCullRates.value,
        carcassWeights: localCarcassWeights.value,
        forecastGrowthRates: localForecastGrowthRates.value
      })
      // 更新原始快照为当前值（"应用"后当前值成为新的基线）
      originalTheoreticalCullRates.value = JSON.parse(
        JSON.stringify(localTheoreticalCullRates.value)
      )
      originalCarcassWeights.value = JSON.parse(JSON.stringify(localCarcassWeights.value))
      originalForecastGrowthRates.value = JSON.parse(JSON.stringify(localForecastGrowthRates.value))
      // 强制重新加载 global tab 数据以反映新配置
      const store = useCattleGlobalStore()
      await store.loadTabData('global-supply-demand', { force: true })
    } catch (err) {
      console.error('[ChinaBeefSection] applyConfig failed:', err)
    }
  }

  /** 重置：恢复到上次从后端拉取的值 */
  function resetConfig(): void {
    localTheoreticalCullRates.value = JSON.parse(JSON.stringify(originalTheoreticalCullRates.value))
    localCarcassWeights.value = JSON.parse(JSON.stringify(originalCarcassWeights.value))
    localForecastGrowthRates.value = JSON.parse(JSON.stringify(originalForecastGrowthRates.value))
  }

  /** 是否有未保存的配置变更 */
  const hasConfigChanges = computed(() => {
    const ratesChanged =
      JSON.stringify(localTheoreticalCullRates.value) !==
      JSON.stringify(originalTheoreticalCullRates.value)
    const weightsChanged =
      JSON.stringify(localCarcassWeights.value) !== JSON.stringify(originalCarcassWeights.value)
    const growthChanged =
      JSON.stringify(localForecastGrowthRates.value) !==
      JSON.stringify(originalForecastGrowthRates.value)
    return ratesChanged || weightsChanged || growthChanged
  })

  onMounted(() => {
    fetchConfig()
  })

  const chinaTable = computed(() => props.data?.chinaTable)

  /** 判断给定年份是否为预测年份（当前年及之后都需要显示 E 后缀） */
  function isForecastYear(year: string): boolean {
    const numericYear = parseInt(year, 10)
    const currentYear = new Date().getFullYear()
    return !isNaN(numericYear) && numericYear >= currentYear
  }

  /** 获取行的迷你图数据（年份顺序取值，过滤 null/undefined） */
  function getSparklineData(row: ChinaTableRow): number[] {
    const data = row?.data ?? {}
    return years.value.map((y) => {
      const v = data[y]
      return typeof v === 'number' ? v : 0
    })
  }

  const years = computed<string[]>(() => {
    const apiYears: string[] = chinaTable.value?.years ?? []
    if (apiYears.length === 0) return []

    // 以 CHINA_BEEF_YEARS 为基准排序，只保留后端也存在的年份
    const baseYears = CHINA_BEEF_YEARS.filter((y) => apiYears.includes(y))

    // 如果 GlobalDashboard 传入了 filteredYears，进一步过滤
    if (props.filteredYears && props.filteredYears.length > 0) {
      return baseYears.filter((y) => props.filteredYears!.includes(y))
    }

    return baseYears
  })

  const activeRows = computed<ChinaTableRow[]>(() => {
    return (chinaTable.value?.[activeTab.value] ?? []) as ChinaTableRow[]
  })

  // 给 tabs 加 rowCount（costBenefit 没有公式数据行）
  const tabsWithCount = computed(() =>
    tabs.map((t) => ({
      ...t,
      rowCount: t.key === 'costBenefit' ? 0 : (chinaTable.value?.[t.key] ?? []).length
    }))
  )

  function formatValue(value: number | undefined, isPercent: boolean): string {
    if (value == null) return '—'
    if (isPercent) return `${(value * 100).toFixed(2)}%`
    const isNeg = value < 0
    const abs = Math.abs(value)
    const fixed = abs.toFixed(2)
    const cleaned = fixed.includes('.') ? fixed.replace(/\.?0+$/, '') : fixed
    const [intPart, decPart] = cleaned.split('.')
    const withSep = intPart.replace(/\B(?=(\d{3})+(?!\d))/g, ',')
    const result = decPart ? `${withSep}.${decPart}` : withSep
    return isNeg ? `-${result}` : result
  }

  // ━━━ Modal 状态（迷你图点击放大） ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  const modalVisible = ref(false)
  const modalTitle = ref('')
  const modalUnit = ref('千吨')
  const modalData = ref<PricePoint[]>([])
  const chartRef = ref<HTMLDivElement | null>(null)
  let chartInstance: echarts.ECharts | null = null

  /**
   * 打开 Sparkline Modal：构建 PricePoint[] 格式数据
   * @param label  指标名
   * @param data   数值数组（全部年份）
   * @param isPercent 是否百分比指标
   */
  function openSparklineModal(label: string, data: number[], isPercent: boolean) {
    if (data.length === 0) return

    modalTitle.value = `中国牛肉供需平衡表 ${label}`
    modalUnit.value = isPercent ? '%' : '千吨'

    // 构建 PricePoint[] 格式（date 用年份）
    modalData.value = data.map((v, i) => ({
      date: String(years.value[i] ?? ''),
      value: v
    }))

    modalVisible.value = true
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
  .cgv2-china-beef {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .cgv2-china-beef__tab-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding-bottom: 4px;
    border-bottom: 1px solid var(--default-border);
  }

  .cgv2-china-beef__tabs {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
  }

  .cgv2-china-beef__tab {
    display: inline-flex;
    gap: 6px;
    align-items: center;
    padding: 6px 12px;
    font-size: 13px;
    color: var(--text-secondary);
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

  .cgv2-china-beef__count {
    font-size: 11px;
    color: var(--text-muted);
  }

  .cgv2-china-beef__table-scroll {
    overflow-x: auto;
  }

  .cgv2-china-beef__table {
    width: 100%;
    font-size: 12px;
    border-collapse: collapse;
  }

  .cgv2-china-beef__table th,
  .cgv2-china-beef__table td {
    padding: 6px 10px;
    border-bottom: 1px solid var(--default-border);
  }

  .cgv2-china-beef__table th {
    font-weight: 600;
    color: var(--regular-text);
    text-align: right;
    white-space: nowrap;
    background: var(--bg-secondary, #f5f7fa);
  }

  .cgv2-china-beef__table th:first-child {
    min-width: 280px;
    text-align: left;
  }

  .cgv2-china-beef__sparkline-col {
    width: 88px;
    min-width: 88px;
    text-align: center;
    vertical-align: middle;
  }

  .cgv2-china-beef__table td {
    font-variant-numeric: tabular-nums;
    text-align: right;
    white-space: nowrap;
  }

  .cgv2-china-beef__label {
    display: flex;
    flex-direction: column;
    gap: 2px;
    text-align: left !important;
  }

  .sub-metric {
    padding-left: 2em;
  }

  .indicator-dot {
    display: inline-block;
    width: 6px;
    height: 6px;
    margin-right: 4px;
    vertical-align: middle;
    border-radius: 50%;

    &.calculated {
      background: var(--art-primary, #5b8def);
    }

    &.input {
      background: var(--text-muted, #999);
    }
  }

  .formula-cell {
    display: none; /* 公式注释默认隐藏，通过 label hover 的 title 属性展示 */
    margin: 2px 0 0 14px;
    font-family: ui-monospace, SFMono-Regular, monospace;
    font-size: 10px;
    color: var(--text-muted);
  }

  .percent-cell {
    color: var(--art-warning, #f59e0b);
  }

  // ── 配置面板样式 ──
  .cgv2-china-beef__config-toggle {
    flex-shrink: 0;
    padding: 4px 10px;
    font-size: 12px;
    color: var(--text-secondary);
    cursor: pointer;
    background: var(--bg-secondary, #f5f7fa);
    border: 1px solid var(--default-border);
    border-radius: 4px;

    &:hover {
      color: var(--art-primary, #5b8def);
    }
  }

  .cgv2-china-beef__filter-row {
    display: flex;
    flex-shrink: 0;
    gap: 8px;
    align-items: center;
    margin-right: 12px;
    margin-left: auto;
  }

  .cgv2-china-beef__filter-hint {
    font-size: 12px;
    color: var(--text-muted);
    white-space: nowrap;
  }

  .cgv2-china-beef__config-panel {
    display: flex;
    flex-direction: column;
    gap: 16px;
    padding: 12px;
    background: var(--bg-secondary, #f5f7fa);
    border: 1px solid var(--default-border);
    border-radius: 6px;
  }

  .config-section {
    h4 {
      margin: 0 0 8px;
      font-size: 13px;
      font-weight: 600;
    }
  }

  .config-table-scroll {
    overflow-x: auto;
  }

  .config-table {
    width: 100%;
    font-size: 11px;
    border-collapse: collapse;

    th,
    td {
      padding: 3px 6px;
      text-align: center;
      border: 1px solid var(--default-border);
    }

    th {
      font-weight: 600;
      white-space: nowrap;
      background: var(--bg-primary, #fff);
    }
  }

  .config-label {
    min-width: 140px;
    font-weight: 500;
    text-align: left !important;
    white-space: nowrap;

    &__name {
      display: block;
      font-size: 11px;
      line-height: 1.3;
    }

    &__formula {
      display: block;
      margin-top: 1px;
      font-size: 9px;
      font-weight: 400;
      line-height: 1.3;
      color: var(--text-muted, #999);
    }
  }

  .config-input {
    width: 58px;
    padding: 2px 4px;
    font-size: 11px;
    font-variant-numeric: tabular-nums;
    text-align: center;
    background: var(--bg-primary, #fff);
    border: 1px solid var(--default-border);
    border-radius: 3px;

    &:focus {
      border-color: var(--art-primary, #5b8def);
      outline: none;
    }
  }

  .config-actions {
    display: flex;
    gap: 8px;
    justify-content: flex-end;
  }

  .config-btn {
    padding: 6px 16px;
    font-size: 12px;
    cursor: pointer;
    border: none;
    border-radius: 4px;

    &--apply {
      color: #fff;
      background: var(--art-primary, #5b8def);
    }

    &--reset {
      color: var(--text-secondary);
      background: var(--bg-primary, #fff);
      border: 1px solid var(--default-border);
    }
  }
</style>
