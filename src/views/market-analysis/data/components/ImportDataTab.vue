<template>
  <ElCard class="art-table-card" shadow="never" :class="{ 'dark-filter-theme': isDark }">
    <div class="filter-section">
      <div class="filter-section__header">
        <span class="filter-section__title">
          <ArtSvgIcon icon="ri:filter-3-line" class="filter-section__icon" />
          筛选条件
        </span>
      </div>
      <ElForm label-width="92px" class="filter-form">
        <ElRow :gutter="20">
          <ElCol :span="6">
            <ElFormItem label="数据源">
              <ElSelect v-model="currentSheetName" @change="handleSheetChange">
                <ElOption
                  v-for="sheet in sheetAnalysisList"
                  :key="sheet.sheet_name"
                  :label="displaySheetName(sheet.sheet_name)"
                  :value="sheet.sheet_name"
                >
                  <span>{{ displaySheetName(sheet.sheet_name) }}</span>
                  <span class="sheet-meta"
                    >{{ sheet.data_row_count }}行 · {{ sheet.date_range }}</span
                  >
                </ElOption>
              </ElSelect>
            </ElFormItem>
          </ElCol>

          <ElCol v-for="filter in activeFilterOptions" :key="filter.field" :span="6">
            <ElFormItem :label="filter.label">
              <ElSelect
                v-model="filterForm[filter.field]"
                multiple
                collapse-tags
                collapse-tags-tooltip
                @change="handleFilterChange"
              >
                <ElOption
                  v-for="opt in filter.options"
                  :key="opt"
                  :label="
                    filter.field === 'region_scope'
                      ? opt === 'country'
                        ? '按产地'
                        : '按省份'
                      : opt
                  "
                  :value="opt"
                />
              </ElSelect>
            </ElFormItem>
          </ElCol>

          <!-- 海关 4 段 customs（仅数据源=海关时显示，跟原 6 字段 ElFormItem+ElSelect 设计统一） -->
          <template v-if="currentSheetName === '海关'">
            <ElCol :span="6">
              <ElFormItem label="维度">
                <ElSelect
                  :model-value="customsTab"
                  placeholder="请选择维度"
                  @update:model-value="(v: any) => (customsTab = v)"
                >
                  <ElOption label="全品类总量指标（8位HS编码）" value="total" />
                  <ElOption label="分贸易方式进口数量（8位HS编码）" value="tradeMode" />
                  <ElOption
                    label="牛及细分牛肉大类月度进口金额（4/6位HS编码）"
                    value="category"
                  />
                  <ElOption label="分省份进口明细" value="province" />
                </ElSelect>
              </ElFormItem>
            </ElCol>

            <!-- ① 全品类总量：第三级 = 指标（进口数量/进口金额/进口均价） -->
            <ElCol v-if="customsTab === 'total'" :span="6">
              <ElFormItem label="指标">
                <ElSelect
                  :model-value="customsTotalMetric"
                  placeholder="请选择指标"
                  @update:model-value="(v: any) => (customsTotalMetric = v)"
                >
                  <ElOption
                    v-for="m in CUSTOMS_TOTAL_METRICS"
                    :key="m"
                    :label="m"
                    :value="m"
                  />
                </ElSelect>
              </ElFormItem>
            </ElCol>

            <!-- ② 分贸易方式：第三级 = 8 位 HS 产品（5 选 1） -->
            <ElCol v-else-if="customsTab === 'tradeMode'" :span="6">
              <ElFormItem label="8位HS产品">
                <ElSelect
                  :model-value="customsTradeModeProduct"
                  placeholder="请选择 8 位 HS 产品"
                  @update:model-value="(v: any) => (customsTradeModeProduct = v)"
                >
                  <ElOption
                    v-for="p in CUSTOMS_HS8_PRODUCTS"
                    :key="p"
                    :label="p"
                    :value="p"
                  />
                </ElSelect>
              </ElFormItem>
            </ElCol>

            <!-- ③ 牛及细分牛肉大类：无第三级，固定进口金额 -->
            <ElCol v-else-if="customsTab === 'category'" :span="6">
              <ElFormItem label="指标">
                <span class="customs-static-meta">进口金额（固定）</span>
              </ElFormItem>
            </ElCol>

            <!-- ④ 分省份：第三级 = 8 位 HS 产品（2 选 1）→ 第四级 = 指标（数量/金额） -->
            <ElCol v-else-if="customsTab === 'province'" :span="6">
              <ElFormItem label="8位HS产品">
                <ElSelect
                  :model-value="customsProvinceProduct"
                  placeholder="请选择 8 位 HS 产品"
                  @update:model-value="(v: any) => (customsProvinceProduct = v)"
                >
                  <ElOption
                    v-for="o in PROVINCE_PRODUCT_OPTIONS"
                    :key="o.value"
                    :label="o.label"
                    :value="o.value"
                  />
                </ElSelect>
              </ElFormItem>
            </ElCol>
            <ElCol v-if="customsTab === 'province'" :span="6">
              <ElFormItem label="指标">
                <ElSelect
                  :model-value="customsProvinceMetric"
                  placeholder="请选择指标"
                  @update:model-value="(v: any) => (customsProvinceMetric = v)"
                >
                  <ElOption
                    v-for="m in customsProvinceMetrics"
                    :key="m"
                    :label="m"
                    :value="m"
                  />
                </ElSelect>
              </ElFormItem>
            </ElCol>
          </template>
        </ElRow>
      </ElForm>
    </div>

    <ArtTableHeader v-model:columns="columnConfigs" :loading="loading" @refresh="loadData">
      <template #left>
        <ElSpace wrap>
          <ElButton v-ripple type="primary" @click="uploadDialogVisible = true">
            <ArtSvgIcon icon="ri:upload-2-line" class="mr-1" />上传文件
          </ElButton>
          <ElButton v-ripple type="success" @click="handleExport">
            <ArtSvgIcon icon="ri:download-line" class="mr-1" />导出数据
          </ElButton>
          <ElTag v-if="currentSheet" effect="plain" type="info">
            {{ currentSheet.column_count }}列 · {{ currentSheet.data_row_count }}行
          </ElTag>
          <ElTag v-if="pivotConfig?.columns?.length" effect="plain" type="warning">
            透视列：{{ pivotConfig.label }}
          </ElTag>
        </ElSpace>
      </template>
      <template #right>
        <div class="search-container">
          <ElInput
            v-model="searchKeyword"
            placeholder="搜索字段或地区..."
            clearable
            class="search-input"
            @clear="loadData()"
            @keyup.enter="loadData()"
          >
            <template #prefix><ArtSvgIcon icon="ri:search-line" /></template>
            <template #append><ElButton @click="loadData()">搜索</ElButton></template>
          </ElInput>
        </div>
      </template>
    </ArtTableHeader>

    <div v-if="noteValue" class="metric-hint">
      <ArtSvgIcon icon="ri:information-line" class="hint-icon" />
      <span>{{ noteValue }}</span>
    </div>

    <div v-if="selectedSummaryText" class="pivot-summary">
      <ElText type="info">{{ selectedSummaryText }}</ElText>
    </div>

    <div v-if="currentSheet?.error" class="validation-issues">
      <ElAlert :title="currentSheet.error" type="warning" :closable="false" show-icon />
    </div>

    <div class="table-container">
      <ArtTable
        :data="pivotRows"
        :loading="loading"
        :columns="visibleColumns"
        :show-table-header="false"
        table-layout="auto"
        :pagination="pagination"
        @pagination:current-change="handlePageChange"
        @pagination:size-change="handleSizeChange"
      />
    </div>

    <div class="table-footer-meta">
      <span>单位：{{ footerMeta.unit || '吨' }}</span>
      <span class="meta-sep">·</span>
      <span>频率：{{ footerMeta.frequency || '月度' }}</span>
    </div>

    <ElDialog v-model="uploadDialogVisible" title="上传牛肉进口数据" width="560px" destroy-on-close>
      <ElUpload
        drag
        :auto-upload="false"
        :show-file-list="true"
        :limit="1"
        accept=".xlsx,.xls"
        :on-change="handleSourceFileChange"
        :on-remove="handleSourceFileRemove"
      >
        <ElIcon class="el-icon--upload"><UploadFilled /></ElIcon>
        <div class="el-upload__text">将 Excel 文件拖到此处，或<em>点击上传</em></div>
      </ElUpload>
      <template #footer>
        <ElButton @click="uploadDialogVisible = false">取消</ElButton>
        <ElButton type="info" :loading="analyzing" @click="handleAnalyzeOnly">仅预览结构</ElButton>
        <ElButton type="primary" :loading="saving" @click="handleUploadSubmit">上传并同步</ElButton>
      </template>
    </ElDialog>
  </ElCard>
</template>

<script setup lang="ts">
  import { computed, onMounted, ref, watch } from 'vue'
  import { storeToRefs } from '@/store'
  import { UploadFilled } from '@element-plus/icons-vue'
  import { ElMessage } from '@/utils/element'
  import { useSettingStore } from '@/store/modules/setting'
  import {
    analyzeMarketInsightExcel,
    getMarketInsightHistoryTable,
    uploadMarketInsightSource,
    type MarketInsightSheetAnalysis,
    type MarketInsightHistoryFilterOption,
    type MarketInsightHistoryTableResponse,
    type MarketInsightPivotConfig,
    type MarketInsightPivotRow
  } from '@/api/market/market-insight'

  defineOptions({ name: 'ImportDataTab' })

  type UploadFileLike = { raw?: File | null }
  type FilterForm = Record<string, string[]>
  type AnalyzeResult = Awaited<ReturnType<typeof analyzeMarketInsightExcel>>

  interface ColumnConfig {
    prop: string
    label: string
    visible: boolean
  }

  const settingStore = useSettingStore()
  const { isDark } = storeToRefs(settingStore)

  const loading = ref(false)
  const saving = ref(false)
  const analyzing = ref(false)
  const uploadDialogVisible = ref(false)
  const sourceFile = ref<File | null>(null)
  const searchKeyword = ref('')

  const sheetAnalysisList = ref<MarketInsightSheetAnalysis[]>([])
  const currentSheetName = ref('商务部')
  const filterOptions = ref<MarketInsightHistoryFilterOption[]>([])
  const filterForm = ref<FilterForm>({})
  const noteValue = ref('')
  const footerMeta = ref({ unit: '吨', frequency: '月度' })
  const pagination = ref({ current: 1, size: 20, total: 0 })
  const pivotRows = ref<MarketInsightPivotRow[]>([])
  const pivotConfig = ref<MarketInsightPivotConfig | null>(null)
  const columnConfigs = ref<ColumnConfig[]>([{ prop: 'month', label: '日期', visible: true }])

  const currentSheet = computed(() =>
    sheetAnalysisList.value.find((s) => s.sheet_name === currentSheetName.value)
  )

  /** 数据源下拉显示名映射（value 不变，仅 label 展示） */
  const SHEET_DISPLAY_MAP: Record<string, string> = { 海关: '海关总署' }
  const displaySheetName = (name: string) => SHEET_DISPLAY_MAP[name] || name

  // ── 海关 4 段 customs（仅 currentSheetName==='海关' 时生效）──
  // 第一级：数据源（currentSheetName）
  // 第二级：4 个 customs tab（customsTab）
  // 第三级：按 customsTab 动态（metric / product / 无）
  // 第四级：仅 province tab 下 metric
  const CUSTOMS_HS8_PRODUCTS: string[] = [
    '鲜或冷的带骨牛肉（02012000）',
    '鲜或冷的去骨牛肉（02013000）',
    '冻整头及半头牛肉（02021000）',
    '冻带骨牛肉（02022000）',
    '冻去骨牛肉（02023000）'
  ]
  const CUSTOMS_HS46_CATEGORIES: string[] = [
    '牛（0102）',
    '鲜、冷牛肉（0201）',
    '冻牛肉（0202）',
    '鲜、冷带骨牛肉（020120）'
  ]
  const CUSTOMS_TRADE_MODES: string[] = [
    '一般贸易',
    '保税监管场所进出境货物',
    '海关特殊监管区域物流货物',
    '进料加工贸易',
    '来料加工装配贸易'
  ]
  const CUSTOMS_TOTAL_METRICS = ['进口数量', '进口金额', '进口均价'] as const
  const PROVINCE_PRODUCT_OPTIONS: {
    value: string
    label: string
    fullName: string
    metrics: string[]
  }[] = [
    {
      value: '鲜或冷的带骨牛肉（02012000）',
      label: '鲜或冷的带骨牛肉(02012000)',
      fullName: '鲜或冷的带骨牛肉（02012000）',
      metrics: ['进口数量', '进口金额']
    },
    {
      value: '鲜或冷的去骨牛肉（02013000）',
      label: '鲜或冷的去骨牛肉(02013000)',
      fullName: '鲜或冷的去骨牛肉（02013000）',
      metrics: ['进口数量', '进口金额']
    }
  ]

  const customsTab = ref<'total' | 'tradeMode' | 'category' | 'province'>('total')
  const customsTotalMetric = ref<typeof CUSTOMS_TOTAL_METRICS[number]>('进口数量')
  const customsTradeModeProduct = ref<string>(CUSTOMS_HS8_PRODUCTS[0])
  const customsProvinceProduct = ref<string>('02012000')
  const customsProvinceMetric = ref<string>('进口数量')

  /** 当前分省份选中的产品对应的可允许 metric 列表 */
  const customsProvinceMetrics = computed(
    () =>
      PROVINCE_PRODUCT_OPTIONS.find((o) => o.value === customsProvinceProduct.value)?.metrics || []
  )

  /** 把 customs 4 段 ref 同步成后端 filterForm（product_category / metric_name / region_scope / trade_mode） */
  const syncCustomsFilters = () => {
    const form: FilterForm = {}
    if (customsTab.value === 'total') {
      form.product_category = [...CUSTOMS_HS8_PRODUCTS]
      form.metric_name = [customsTotalMetric.value]
    } else if (customsTab.value === 'tradeMode') {
      form.product_category = [customsTradeModeProduct.value]
      form.metric_name = ['进口数量']
      form.trade_mode = [...CUSTOMS_TRADE_MODES]
    } else if (customsTab.value === 'category') {
      form.product_category = [...CUSTOMS_HS46_CATEGORIES]
      form.metric_name = ['进口金额']
    } else if (customsTab.value === 'province') {
      form.product_category = [customsProvinceProduct.value]
      form.metric_name = [customsProvinceMetric.value]
      form.region_scope = ['province']
    }
    filterForm.value = form
  }

  /** 海关模式：监听 5 个 customs ref，自动重算 filterForm 并重新查询 */
  watch(
    [
      customsTab,
      customsTotalMetric,
      customsTradeModeProduct,
      customsProvinceProduct,
      customsProvinceMetric
    ],
    () => {
      if (currentSheetName.value !== '海关') return
      syncCustomsFilters()
      handleFilterChange()
    }
  )

  /** 切换分省份产品时，若当前 metric 不在新产品的允许列表中，重置到第一个 */
  watch(customsProvinceProduct, (newProduct) => {
    const option = PROVINCE_PRODUCT_OPTIONS.find((o) => o.value === newProduct)
    if (option && !option.metrics.includes(customsProvinceMetric.value)) {
      customsProvinceMetric.value = option.metrics[0]
    }
  })

  /** 海关数据源下，禁用原 6 字段筛选器（customs 4 段替代） */
  const activeFilterOptions = computed(() => {
    if (currentSheetName.value === '海关') return []
    return filterOptions.value
  })

  const selectedSummaryText = computed(() => {
    const parts = activeFilterOptions.value
      .map((filter) => {
        const values = filterForm.value[filter.field] || []
        if (!values.length) return null
        return `${filter.label}：${values.join('、')}`
      })
      .filter(Boolean)
    return parts.join(' ｜ ')
  })

  const visibleColumns = computed(() =>
    columnConfigs.value.map((col) => {
      if (col.prop === 'month') {
        return { prop: 'month', label: '日期', width: 96, fixed: 'left' as const }
      }
      return {
        prop: col.prop,
        label: col.label,
        minWidth: 120,
        formatter: (row: Record<string, string | number | null>) => formatCellValue(row[col.prop])
      }
    })
  )

  const formatCellValue = (value?: string | number | null) => {
    if (value === undefined || value === null || value === '') return '—'
    if (typeof value === 'number') {
      return value.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
    }
    return String(value)
  }

  const buildDefaultFilterForm = (options: MarketInsightHistoryFilterOption[]) => {
    const next: FilterForm = {}
    options.forEach((option) => {
      next[option.field] = option.options.length ? [option.options[0]] : []
    })
    filterForm.value = next
  }

  const getRequestFilters = () => {
    const result: Record<string, string[]> = {}
    Object.entries(filterForm.value).forEach(([key, values]) => {
      if (values.length) result[key] = values
    })
    return result
  }

  const syncColumnConfigs = () => {
    const pivotColumns = pivotConfig.value?.columns || []
    columnConfigs.value = [
      { prop: 'month', label: '日期', visible: true },
      ...pivotColumns.map((column) => ({
        prop: column.key, // pivot_rows 里的行属性名就是 key（如 "巴西"）
        label: column.label,
        visible: true
      }))
    ]
  }

  const applyResponse = (
    data: MarketInsightHistoryTableResponse | null,
    resetSelections = false
  ) => {
    filterOptions.value = data?.filter_options || []
    if (resetSelections) {
      buildDefaultFilterForm(filterOptions.value)
    }
    noteValue.value = data?.note_value || ''
    footerMeta.value = data?.footer_meta || { unit: '吨', frequency: '月度' }
    pagination.value.current = data?.pagination?.current || 1
    pagination.value.size = data?.pagination?.size || 20
    pagination.value.total = data?.pagination?.total || 0
    pivotRows.value = data?.pivot_rows || []
    pivotConfig.value = data?.pivot_config || null
    syncColumnConfigs()
  }

  const loadData = async (resetPage = false, resetSelections = false) => {
    loading.value = true
    try {
      if (resetPage) pagination.value.current = 1
      const result = await getMarketInsightHistoryTable({
        sheet_name: currentSheetName.value,
        page: pagination.value.current,
        page_size: pagination.value.size,
        keyword: searchKeyword.value.trim() || undefined,
        filters: getRequestFilters()
      })
      if (result.error) throw new Error(result.error)
      applyResponse(result.data as MarketInsightHistoryTableResponse | null, resetSelections)
    } catch (error) {
      const message = error instanceof Error ? error.message : '牛肉进口数据加载失败'
      ElMessage.error(message)
    } finally {
      loading.value = false
    }
  }

  const handleSheetChange = async () => {
    filterForm.value = {}
    if (currentSheetName.value === '海关') {
      // 海关模式：走 customs 4 段同步逻辑
      syncCustomsFilters()
      await loadData(true, true)
    } else {
      // 其他数据源：走原 6 字段 buildDefaultFilterForm
      await loadData(true, true)
    }
  }

  const handleFilterChange = async () => {
    await loadData(true)
  }

  const handlePageChange = async (page: number) => {
    pagination.value.current = page
    await loadData(false)
  }

  const handleSizeChange = async (size: number) => {
    pagination.value.size = size
    pagination.value.current = 1
    await loadData(false)
  }

  const handleSourceFileChange = (uploadFile: UploadFileLike) => {
    sourceFile.value = uploadFile.raw || null
  }

  const handleSourceFileRemove = () => {
    sourceFile.value = null
  }

  const getAnalyzeSheets = (result: AnalyzeResult) => result.data?.sheets || []

  const handleAnalyzeOnly = async () => {
    if (!sourceFile.value) {
      ElMessage.warning('请先选择 Excel 文件')
      return
    }
    analyzing.value = true
    try {
      const result = await analyzeMarketInsightExcel(sourceFile.value)
      if (result.error) throw new Error(result.error)
      sheetAnalysisList.value = getAnalyzeSheets(result)
      const firstSheet = sheetAnalysisList.value.find((s) => !s.error) || sheetAnalysisList.value[0]
      if (firstSheet) {
        currentSheetName.value = firstSheet.sheet_name
        await loadData(true, true)
      }
      ElMessage.success('结构解析完成，共 ' + sheetAnalysisList.value.length + ' 个 Sheet')
    } catch (error) {
      const message = error instanceof Error ? error.message : '解析失败'
      ElMessage.error(message)
    } finally {
      analyzing.value = false
    }
  }

  const handleUploadSubmit = async () => {
    if (!sourceFile.value) {
      ElMessage.warning('请先选择 Excel 文件')
      return
    }
    saving.value = true
    try {
      const uploadResult = await uploadMarketInsightSource(sourceFile.value)
      if (uploadResult.error) throw new Error(uploadResult.error)

      const analyzeResult = await analyzeMarketInsightExcel(sourceFile.value)
      sheetAnalysisList.value = getAnalyzeSheets(analyzeResult)
      uploadDialogVisible.value = false
      sourceFile.value = null

      const firstSheet = sheetAnalysisList.value.find((s) => !s.error) || sheetAnalysisList.value[0]
      if (firstSheet) {
        currentSheetName.value = firstSheet.sheet_name
      }
      await loadData(true, true)
      ElMessage.success('上传并同步成功')
    } catch (error) {
      const message = error instanceof Error ? error.message : '文件上传失败'
      ElMessage.error(message)
    } finally {
      saving.value = false
    }
  }

  const handleExport = () => {
    if (!pivotRows.value.length) {
      ElMessage.warning('暂无可导出的数据')
      return
    }
    const headers = ['month', ...(pivotConfig.value?.columns || []).map((item) => item.key)]
    const csv = [headers.join(',')]
      .concat(
        pivotRows.value.map((row) =>
          headers
            .map((key) => {
              const value = row[key]
              const text = value === undefined || value === null ? '' : String(value)
              return `"${text.replaceAll('"', '""')}"`
            })
            .join(',')
        )
      )
      .join('\n')
    const blob = new Blob([`\uFEFF${csv}`], { type: 'text/csv;charset=utf-8;' })
    const link = document.createElement('a')
    link.href = URL.createObjectURL(blob)
    link.download = `牛肉进口数据-${currentSheetName.value}.csv`
    link.click()
    URL.revokeObjectURL(link.href)
  }

  onMounted(async () => {
    const result = await analyzeMarketInsightExcel()
    if (result.error) {
      ElMessage.warning('请先上传 Excel 文件以初始化数据')
      return
    }
    sheetAnalysisList.value = getAnalyzeSheets(result)
    const firstSheet = sheetAnalysisList.value.find((s) => !s.error) || sheetAnalysisList.value[0]
    if (firstSheet) {
      currentSheetName.value = firstSheet.sheet_name
      await loadData(true, true)
    }
  })
</script>

<style scoped lang="scss">
  .filter-section {
    margin-bottom: 16px;
    overflow: hidden;
    background: linear-gradient(135deg, #f5f7fa 0%, #e8eef5 100%);
    border: 1px solid #e4e7ed;
    border-radius: 12px;
    box-shadow: 0 2px 12px rgb(0 0 0 / 6%);
  }

  .filter-section__header {
    display: flex;
    gap: 12px;
    align-items: center;
    padding: 14px 24px;
    background: linear-gradient(135deg, rgb(64 158 255 / 6%) 0%, rgb(64 158 255 / 2%) 100%);
    border-bottom: 1px solid rgb(64 158 255 / 10%);
  }

  .filter-section__title {
    display: inline-flex;
    gap: 6px;
    align-items: center;
    font-size: 14px;
    font-weight: 600;
    color: #303133;
    letter-spacing: 0.02em;
  }

  .filter-section__icon {
    font-size: 16px;
    color: var(--el-color-primary);
  }

  .filter-form {
    padding: 20px 24px 16px;

    :deep(.el-form-item) {
      margin-bottom: 18px;
    }

    :deep(.el-form-item__label) {
      font-weight: 500;
      color: #303133;
    }
  }

  // 海关 4 段 customs：跟原 6 字段共用 ElFormItem 排版，仅一个静态 label 提示
  .customs-static-meta {
    display: inline-flex;
    align-items: center;
    width: 100%;
    height: 32px;
    padding: 0 12px;
    font-size: 13px;
    color: #606266;
    background: #f5f7fa;
    border: 1px solid #e4e7ed;
    border-radius: 4px;
  }

  .metric-hint {
    display: flex;
    gap: 6px;
    align-items: center;
    padding: 6px 12px;
    margin: 8px 0 12px;
    font-size: 13px;
    color: var(--el-text-color-secondary, var(--art-gray-600));
    background: var(--el-color-info-light-9, #f4f4f5);
    border-radius: 6px;
  }

  .pivot-summary {
    margin-bottom: 12px;
  }

  .validation-issues {
    margin-bottom: 12px;
  }

  .art-table-card {
    display: flex;
    flex-direction: column;
    height: 100%;

    :deep(.el-card__body) {
      display: flex;
      flex: 1;
      flex-direction: column;
      min-height: 0;
      overflow: hidden;
    }
  }

  .table-container {
    flex: 1;
    min-height: 0;
    overflow: hidden;

    :deep(.art-table) {
      height: 100%;
    }
  }

  .table-footer-meta {
    display: flex;
    gap: 6px;
    align-items: center;
    margin-top: 10px;
    font-size: 12px;
    color: var(--el-text-color-placeholder, var(--art-gray-500));
  }

  .meta-sep {
    opacity: 0.5;
  }

  .search-input {
    width: 280px;
  }

  .sheet-meta {
    margin-left: 8px;
    font-size: 11px;
    color: var(--el-text-color-placeholder, var(--art-gray-500));
  }

  :deep(.el-select) {
    width: 100%;

    // 长文本选项截断（海关 HS 产品名等）
    .el-select__selected-item {
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
  }
</style>
