<template>
  <ChainSection
    chain="balance-sheet"
    :title="title"
    :icon="countryIcon"
    :open="open"
    @update:open="onToggle"
  >
    <!-- 商品切换 Tab -->
    <CommodityTabs
      :active-commodity="activeCommodity"
      :has-cattle="hasCattle"
      :is-u-s-a="isUSA"
      :is-china="isChina"
      @update:active-commodity="activeCommodity = $event"
    />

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
    <BalanceSheetTable
      v-else-if="isBalanceSheetTab"
      :table-rows="tableRows"
      :years="years"
      :active-commodity="activeCommodity"
      @open-sparkline-modal="openSparklineModal"
    />

    <!-- USDA 市场价格 Tab（仅美国） -->
    <USDAMarketPriceTable
      v-if="activeCommodity === 'usda_market'"
      :country-id="props.countryCode"
    />

    <!-- 成本收益 Tab（仅中国） -->
    <CostBenefitTable v-if="activeCommodity === 'cost_benefit'" :country-code="props.countryCode" />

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
  import { computed, ref } from 'vue'
  import type { CountryBalanceSheet } from '@/types/cattle-global'
  import ChainSection from '../charts/ChainSection.vue'
  import CommodityTabs from './CommodityTabs.vue'
  import BalanceSheetTable from './BalanceSheetTable.vue'
  import USDAMarketPriceTable from './USDAMarketPriceTable.vue'
  import CostBenefitTable from './CostBenefitTable.vue'
  import { useBalanceSheetData } from './useBalanceSheetData'
  import type { CommodityTab } from './useBalanceSheetData'
  import { useBalanceSheetModal } from './useBalanceSheetModal'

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
    countryCode: '',
    filteredYears: () => []
  })

  const emit = defineEmits<{
    'update:open': [v: boolean]
  }>()

  // ━━━ 商品切换 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  const activeCommodity = ref<CommodityTab>('beef')

  // ━━━ 派生状态 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  /** 是否为美国（国家码统一为 ISO 大写，与 global-target-countries 契约一致） */
  const isUSA = computed(() => props.countryCode === 'US')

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
    const records =
      activeCommodity.value === 'beef' ? (props.data.beef ?? []) : (props.data.cattle ?? [])
    return records.length === 0
  })

  /** 是否有活牛数据 */
  const hasCattle = computed(() => (props.data?.cattle ?? []).length > 0)

  // ━━━ 数据预处理（composable） ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  const { years, tableRows } = useBalanceSheetData(
    () => ({
      data: props.data,
      countryCode: props.countryCode,
      filteredYears: props.filteredYears
    }),
    () => activeCommodity.value
  )

  // ━━━ Modal（composable） ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  const {
    modalVisible,
    modalTitle,
    chartRef,
    openSparklineModal,
    initModalChart,
    closeModal,
    downloadModalImage,
    downloadModalCSV
  } = useBalanceSheetModal(() => props.title, years)

  // ━━━ 事件 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  function onToggle() {
    emit('update:open', !props.open)
  }
</script>

<style scoped lang="scss">
  // ━━━ 加载态 / 无数据 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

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

  // ━━━ 响应式 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  @media (width <= 767.98px) {
    // 小屏下 Modal 全屏
    :deep(.el-dialog) {
      width: 95vw !important;
    }
  }
</style>
