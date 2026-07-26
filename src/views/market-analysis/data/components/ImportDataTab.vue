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
                  :label="sheet.sheet_name"
                  :value="sheet.sheet_name"
                >
                  <span>{{ sheet.sheet_name }}</span>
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

          <!-- 海关总署 4 段 customs：统一走后端 schema -->
          <template v-if="currentSourceSchema?.selector_mode === 'customs_blocks'">
            <ElCol :span="6">
              <ElFormItem label="维度">
                <ElSelect
                  :model-value="customsBlockKey"
                  placeholder="请选择维度"
                  @update:model-value="handleCustomsBlockChange"
                >
                  <ElOption
                    v-for="block in customsBlocks"
                    :key="block.key"
                    :label="block.label"
                    :value="block.key"
                  />
                </ElSelect>
              </ElFormItem>
            </ElCol>
            <ElCol v-for="field in currentCustomsFields" :key="field.field" :span="6">
              <ElFormItem :label="field.label">
                <ElSelect
                  v-if="field.control !== 'static'"
                  :model-value="customsFieldSelections[field.field]"
                  :placeholder="`请选择${field.label}`"
                  @update:model-value="(v: any) => handleCustomsFieldChange(field, v)"
                >
                  <ElOption
                    v-for="opt in resolveCustomsFieldOptions(field)"
                    :key="opt.value"
                    :label="opt.label"
                    :value="opt.value"
                  />
                </ElSelect>
                <span v-else class="customs-static-meta">{{ field.static_text }}</span>
              </ElFormItem>
            </ElCol>
          </template>
        </ElRow>
      </ElForm>
    </div>

    <ArtTableHeader v-model:columns="columnConfigs" :loading="loading" @refresh="loadData">
      <template #left>
        <ElSpace wrap>
          <AuthButton
            v-ripple
            type="primary"
            page-auth-mark="market-analysis:market-data"
            action="upload"
            @click="uploadDialogVisible = true"
          >
            <ArtSvgIcon icon="ri:upload-2-line" class="mr-1" />上传文件
          </AuthButton>
          <AuthButton
            v-ripple
            type="success"
            page-auth-mark="market-analysis:market-data"
            action="export"
            @click="handleExport"
          >
            <ArtSvgIcon icon="ri:download-line" class="mr-1" />导出数据
          </AuthButton>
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
  import AuthButton from '@/components/AuthButton.vue'
  import { useSettingStore } from '@/store/modules/setting'
  import {
    analyzeMarketInsightExcel,
    getMarketInsightFeatureColumnSchema,
    getMarketInsightHistoryTable,
    uploadMarketInsightSource,
    type MarketInsightCustomsBlockSchema,
    type MarketInsightFeatureSchemaResponse,
    type MarketInsightFeatureSourceSchema,
    type MarketInsightSheetAnalysis,
    type MarketInsightHistoryFilterOption,
    type MarketInsightHistoryTableResponse,
    type MarketInsightPivotConfig,
    type MarketInsightPivotRow,
    type MarketInsightSelectorFieldSchema,
    type MarketInsightSelectorOption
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

  const featureSchema = ref<MarketInsightFeatureSchemaResponse | null>(null)
  const customsBlockKey = ref('')
  const customsFieldSelections = ref<Record<string, string>>({})

  const currentSourceSchema = computed<MarketInsightFeatureSourceSchema | null>(
    () =>
      featureSchema.value?.sources.find((item) => item.sheet_name === currentSheetName.value) ||
      null
  )
  const customsBlocks = computed<MarketInsightCustomsBlockSchema[]>(() =>
    currentSourceSchema.value?.selector_mode === 'customs_blocks'
      ? currentSourceSchema.value.customs_blocks || []
      : []
  )
  const currentCustomsBlock = computed<MarketInsightCustomsBlockSchema | null>(
    () => customsBlocks.value.find((block) => block.key === customsBlockKey.value) || null
  )
  const currentCustomsFields = computed<MarketInsightSelectorFieldSchema[]>(
    () => currentCustomsBlock.value?.fields || []
  )

  const resolveCustomsFieldOptions = (
    field: MarketInsightSelectorFieldSchema,
    selections: Record<string, string> = customsFieldSelections.value
  ): MarketInsightSelectorOption[] => {
    if (field.control === 'static') return []
    if (field.depends_on) {
      const parentValue = selections[field.depends_on] || ''
      return field.option_map?.[parentValue] || []
    }
    return field.options || []
  }

  const initializeCustomsState = (preferredBlockKey?: string) => {
    const blocks = customsBlocks.value
    if (!blocks.length) {
      customsBlockKey.value = ''
      customsFieldSelections.value = {}
      return
    }
    const nextBlockKey =
      (preferredBlockKey &&
        blocks.some((item) => item.key === preferredBlockKey) &&
        preferredBlockKey) ||
      (blocks.some((item) => item.key === customsBlockKey.value)
        ? customsBlockKey.value
        : blocks[0].key)
    customsBlockKey.value = nextBlockKey
    const block = blocks.find((item) => item.key === nextBlockKey) || blocks[0]
    const previousSelections = { ...customsFieldSelections.value }
    const nextSelections: Record<string, string> = {}
    block.fields.forEach((field) => {
      if (field.control === 'static') return
      const options = resolveCustomsFieldOptions(field, nextSelections)
      const optionValues = options.map((item) => item.value)
      let nextValue = previousSelections[field.field] || ''
      if (!nextValue || !optionValues.includes(nextValue)) {
        nextValue =
          (field.default_value &&
            optionValues.includes(field.default_value) &&
            field.default_value) ||
          optionValues[0] ||
          ''
      }
      if (nextValue) nextSelections[field.field] = nextValue
    })
    customsFieldSelections.value = nextSelections
  }

  const syncCustomsFilters = () => {
    const block = currentCustomsBlock.value
    if (!block) {
      filterForm.value = {}
      return
    }
    const form: FilterForm = { ...(block.base_filters || {}) }
    block.fields.forEach((field) => {
      if (field.control === 'static') return
      const selectedValue = customsFieldSelections.value[field.field]
      if (selectedValue) {
        form[field.field] = [selectedValue]
      }
    })
    filterForm.value = form
  }

  const activeFilterOptions = computed(() =>
    currentSourceSchema.value?.selector_mode === 'customs_blocks' ? [] : filterOptions.value
  )

  const selectedSummaryText = computed(() => {
    if (currentSourceSchema.value?.selector_mode === 'customs_blocks') {
      const block = currentCustomsBlock.value
      if (!block) return ''
      const parts = [`维度：${block.label}`]
      block.fields.forEach((field) => {
        if (field.control === 'static') {
          if (field.static_text) parts.push(`${field.label}：${field.static_text}`)
          return
        }
        const selectedValue = customsFieldSelections.value[field.field]
        if (!selectedValue) return
        const option = resolveCustomsFieldOptions(field).find(
          (item) => item.value === selectedValue
        )
        parts.push(`${field.label}：${option?.label || selectedValue}`)
      })
      return parts.join(' ｜ ')
    }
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
        return {
          prop: 'month',
          label: '日期',
          width: 110,
          fixed: 'left' as const,
          formatter: (row: Record<string, string | number | null>) => {
            const val = row[col.prop]
            if (!val) return '—'
            // 如果是商务部数据，后端返回的是 YYYY-MM-DD，直接显示
            // 如果是其他数据，后端返回的是 YYYY-MM，直接显示
            return String(val)
          }
        }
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
    if (resetSelections && currentSourceSchema.value?.selector_mode !== 'customs_blocks') {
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

  const loadFeatureSchema = async () => {
    const result = await getMarketInsightFeatureColumnSchema()
    if (result.error) return
    featureSchema.value = result.data
    if (currentSourceSchema.value?.selector_mode === 'customs_blocks') {
      initializeCustomsState()
      syncCustomsFilters()
    }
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
    if (currentSourceSchema.value?.selector_mode === 'customs_blocks') {
      initializeCustomsState()
      syncCustomsFilters()
      await loadData(true, false)
    } else {
      await loadData(true, true)
    }
  }

  const handleCustomsBlockChange = async (value: string) => {
    customsBlockKey.value = value
    initializeCustomsState(value)
    syncCustomsFilters()
    await handleFilterChange()
  }

  const handleCustomsFieldChange = async (
    field: MarketInsightSelectorFieldSchema,
    value: string
  ) => {
    customsFieldSelections.value = {
      ...customsFieldSelections.value,
      [field.field]: String(value || '')
    }
    initializeCustomsState(customsBlockKey.value)
    syncCustomsFilters()
    await handleFilterChange()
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
        if (currentSourceSchema.value?.selector_mode === 'customs_blocks') {
          initializeCustomsState()
          syncCustomsFilters()
          await loadData(true, false)
        } else {
          await loadData(true, true)
        }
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
      await loadFeatureSchema()
      uploadDialogVisible.value = false
      sourceFile.value = null

      const firstSheet = sheetAnalysisList.value.find((s) => !s.error) || sheetAnalysisList.value[0]
      if (firstSheet) {
        currentSheetName.value = firstSheet.sheet_name
      }
      if (currentSourceSchema.value?.selector_mode === 'customs_blocks') {
        initializeCustomsState()
        syncCustomsFilters()
        await loadData(true, false)
      } else {
        await loadData(true, true)
      }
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
    await loadFeatureSchema()
    sheetAnalysisList.value = getAnalyzeSheets(result)
    const firstSheet = sheetAnalysisList.value.find((s) => !s.error) || sheetAnalysisList.value[0]
    if (firstSheet) {
      currentSheetName.value = firstSheet.sheet_name
      if (currentSourceSchema.value?.selector_mode === 'customs_blocks') {
        initializeCustomsState()
        syncCustomsFilters()
        await loadData(true, false)
      } else {
        await loadData(true, true)
      }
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
    box-shadow: var(--shadow-sm);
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

  // 海关总署 4 段 customs：跟原 6 字段共用 ElFormItem 排版，仅一个静态 label 提示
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

    // 长文本选项截断（海关总署 HS 产品名等）
    .el-select__selected-item {
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
  }

  // 暗色模式 - 筛选区域
  html.dark & {
    .filter-section {
      background: linear-gradient(135deg, #1f2937 0%, #111827 100%);
      border-color: var(--default-border);
      box-shadow: var(--shadow-lg);
    }

    .filter-section__header {
      background: linear-gradient(135deg, rgb(96 165 250 / 8%) 0%, rgb(96 165 250 / 2%) 100%);
      border-bottom-color: rgb(148 163 184 / 12%);
    }

    .filter-section__title {
      color: #e5e7eb;
    }

    .filter-form {
      :deep(.el-form-item__label) {
        color: #e5e7eb;
      }

      :deep(.el-select .el-input__wrapper) {
        background: rgb(15 23 42 / 75%);
        border-color: rgb(148 163 184 / 18%);
      }
    }

    .customs-static-meta {
      color: #d1d5db;
      background: rgb(31 41 55 / 60%);
      border-color: rgb(148 163 184 / 18%);
    }
  }
</style>
