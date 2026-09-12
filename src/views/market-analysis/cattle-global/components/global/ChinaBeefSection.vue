<!--
  ChinaBeefSection — 中国专属 4 段公式表

  上方：4 段切换 Tab(理论产能循环 / 多余淘汰测算 / 期末存栏 / 牛肉供需测算)
  下方：1 个大表(对应 projects/BalanceTable.vue 风格)

  数据源: data.chinaTable.{theoreticalCycle/excessCulling/endingInventory/supplyDemand}
  数据特点:
    - 每行带 isCalculated 标记(公式计算 / 输入参数)
    - 每行带 formula 文案(用户点击行可看公式)

  年份范围配置: 见 CHINA_BEEF_YEARS 常量（前端唯一真相来源）

  拆分说明:
    - 配置面板 → ChinaBeefConfigPanel.vue
    - 配置逻辑 → useChinaBeefConfig.ts
    - 数据处理 → useChinaBeefData.ts
    - 公式表 → ChinaBeefFormulaTable.vue
    - Modal 逻辑 → useChinaBeefModal.ts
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
      <ChinaBeefConfigPanel
        v-if="showConfig"
        :config-years="configYears"
        :local-theoretical-cull-rates="localTheoreticalCullRates"
        :local-carcass-weights="localCarcassWeights"
        :local-forecast-growth-rates="localForecastGrowthRates"
        :is-forecast-year="isForecastYear"
        @update:rate="updateRate"
        @update:carcass-weight="updateCarcassWeight"
        @apply="applyConfig"
        @reset="resetConfig"
      />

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

      <!-- 加载中状态 -->
      <div v-if="dataLoading && activeTab !== 'costBenefit'" class="cgv2-china-beef__empty">
        <span class="cgv2-china-beef__empty-text">正在加载数据...</span>
      </div>

      <!-- 无数据状态 -->
      <div v-else-if="noData && activeTab !== 'costBenefit'" class="cgv2-china-beef__empty">
        <span class="cgv2-china-beef__empty-text">暂无中国供需平衡表数据</span>
      </div>

      <!-- 公式表（4 个公式 Tab） -->
      <ChinaBeefFormulaTable
        v-else-if="activeTab !== 'costBenefit'"
        :years="years"
        :rows="activeRows"
        :is-forecast-year="isForecastYear"
        @sparkline-click="openSparklineModal"
      />
    </div>
    <!-- Modal: 完整折线图（dataZoom 轴控 + 导出 PNG/CSV） -->
    <el-dialog
      v-model="modalVisible"
      :title="modalTitle"
      width="800px"
      :close-on-click-modal="true"
      :destroy-on-close="true"
      @opened="initModalChart"
      @close="closeModal"
    >
      <div ref="chartRef" style="width: 100%; height: 400px"></div>
      <template #footer>
        <el-button size="small" @click="downloadModalImage">
          <i class="ri:image-line" style="margin-right: 4px" />下载图片
        </el-button>
        <el-button size="small" @click="downloadModalCSV">
          <i class="ri:file-excel-2-line" style="margin-right: 4px" />下载数据(CSV)
        </el-button>
        <el-button type="primary" size="small" @click="modalVisible = false">关闭</el-button>
      </template>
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

  import { ref, computed, onMounted, watch } from 'vue'
  import ChainSection from '../charts/ChainSection.vue'
  import CostBenefitTable from './CostBenefitTable.vue'
  import ChinaBeefConfigPanel from './ChinaBeefConfigPanel.vue'
  import ChinaBeefFormulaTable from './ChinaBeefFormulaTable.vue'
  import { useChinaBeefConfig } from './useChinaBeefConfig'
  import { useChinaBeefModal } from './useChinaBeefModal'
  import {
    CHINA_BEEF_YEARS,
    isForecastYear,
    useChinaBeefData,
    type TabKey
  } from './useChinaBeefData'

  const props = defineProps<{
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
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

  const activeTab = ref<TabKey>('supplyDemand')
  const showConfig = ref(false)

  /** 配置年份列表（与 CHINA_BEEF_YEARS 保持一致） */
  const configYears: readonly string[] = CHINA_BEEF_YEARS

  // ── 配置 composable ──
  const {
    localTheoreticalCullRates,
    localCarcassWeights,
    localForecastGrowthRates,
    fetchConfig,
    updateRate,
    updateCarcassWeight,
    applyConfig,
    resetConfig
  } = useChinaBeefConfig()

  onMounted(() => {
    fetchConfig()
  })

  // ── 数据处理 composable ──
  const chinaTable = computed(() => props.data?.chinaTable ?? null)

  /** 数据加载状态：data 为 null/undefined 且 chinaTable 为空时视为加载中 */
  const dataLoading = ref(true)

  /** 监听 data 变化以更新加载状态 */
  watch(
    () => props.data,
    (newVal) => {
      if (newVal != null) {
        dataLoading.value = false
      }
    },
    { immediate: true }
  )

  const filteredYearsRef = computed(() => props.filteredYears)

  const { years, activeRows, tabsWithCount } = useChinaBeefData({
    chinaTable,
    activeTab,
    filteredYears: filteredYearsRef
  })

  /** 是否有数据可展示 */
  const _hasData = computed(() => {
    return years.value.length > 0 && activeRows.value.length > 0
  })

  /** 是否完全无数据（非加载中） */
  const noData = computed(() => {
    return !dataLoading.value && chinaTable.value === null
  })

  // ── Modal composable ──
  const {
    modalVisible,
    modalTitle,
    chartRef,
    openSparklineModal,
    initModalChart,
    closeModal,
    downloadModalImage,
    downloadModalCSV
  } = useChinaBeefModal(years)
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

  // ── 配置面板相关样式 ──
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

  // ── 空态 / 加载态 ──
  .cgv2-china-beef__empty {
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 48px 16px;
  }

  .cgv2-china-beef__empty-text {
    font-size: 14px;
    color: var(--text-secondary, #7987a1);
  }
</style>
