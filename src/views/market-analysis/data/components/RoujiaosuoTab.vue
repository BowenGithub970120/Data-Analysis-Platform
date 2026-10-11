<template>
  <ElCard class="art-table-card" shadow="never" :class="{ 'dark-filter-theme': isDark }">
    <div v-show="showFilters" class="filter-section">
      <div class="filter-section__header">
        <span class="filter-section__title">
          <ArtSvgIcon icon="ri:filter-3-line" class="filter-section__icon" />
          筛选条件
        </span>
        <ElTag v-if="activeFilterCount > 0" effect="dark" size="small" type="primary">
          {{ activeFilterCount }} 项已选
        </ElTag>
      </div>
      <ElForm :model="filterForm" label-width="88px" class="filter-form">
        <ElRow :gutter="20">
          <ElCol v-for="field in activeFilterFields" :key="field.key" :span="6">
            <ElFormItem :label="field.label">
              <ElSelectV2
                v-model="(filterForm as any)[field.key]"
                :options="field.optionsForSelect?.value || []"
                :placeholder="`请选择${field.label}`"
                multiple
                filterable
                clearable
                :max-collapse-tags="2"
                collapse-tags
                collapse-tags-tooltip
                style="width: 100%"
              />
            </ElFormItem>
          </ElCol>
          <ElCol :span="6">
            <ElFormItem label="更新时间">
              <ElDatePicker
                :model-value="(filterForm as any).updateDateRange"
                type="daterange"
                range-separator="至"
                start-placeholder="开始"
                end-placeholder="结束"
                format="YYYY-MM-DD"
                value-format="YYYY-MM-DD"
                style="width: 100%"
                @update:model-value="(filterForm as any).updateDateRange = $event"
              />
            </ElFormItem>
          </ElCol>
        </ElRow>
        <div class="filter-actions-bar">
          <div class="filter-tags">
            <ElTag
              v-for="field in activeFilterFields"
              v-show="((filterForm as any)[field.key] as string[]).length > 0"
              :key="`tag-${field.key}`"
              type="info"
              size="small"
              closable
              @close="clearField(field.key)"
            >
              {{ field.label }}: {{ ((filterForm as any)[field.key] as string[]).length }} 项
            </ElTag>
            <ElTag
              v-if="(filterForm as any).updateDateRange"
              type="info"
              size="small"
              closable
              @close="(filterForm as any).updateDateRange = null"
            >
              更新时间: {{ (filterForm as any).updateDateRange[0] }} ~
              {{ (filterForm as any).updateDateRange[1] }}
            </ElTag>
          </div>
          <div class="filter-actions">
            <ElButton v-ripple size="small" @click="resetFilters">
              <ArtSvgIcon icon="ri:refresh-line" class="mr-1" />重置
            </ElButton>
            <ElButton v-ripple type="primary" size="small" @click="applyFilters">
              <ArtSvgIcon icon="ri:search-line" class="mr-1" />筛选
            </ElButton>
          </div>
        </div>
      </ElForm>
    </div>

    <ArtTableHeader v-model:columns="columnConfigs" :loading="loading" @refresh="loadData">
      <template #left>
        <ElSpace wrap>
          <ElButton
            v-ripple
            :type="showFilters ? 'primary' : 'default'"
            @click="showFilters = !showFilters"
          >
            <ArtSvgIcon icon="ri:filter-3-line" class="mr-1" />
            {{ showFilters ? '隐藏筛选' : '高级筛选' }}
          </ElButton>
          <ElButton v-if="hasExportPermission" v-ripple type="success" @click="handleExport">
            <ArtSvgIcon icon="ri:download-line" class="mr-1" />
            导出数据
          </ElButton>
          <ElButton
            v-if="hasEditPermission && selectedRows.length > 0"
            v-ripple
            type="danger"
            @click="handleBatchDelete"
          >
            <ArtSvgIcon icon="ri:delete-bin-line" class="mr-1" />
            删除选中 ({{ selectedRows.length }})
          </ElButton>
        </ElSpace>
      </template>
      <template #right>
        <div class="search-container">
          <ElInput
            v-model="searchKeyword"
            placeholder="搜索部位、厂号、产地..."
            clearable
            class="search-input"
            @clear="handleSearch"
            @keyup.enter="handleSearch"
          >
            <template #prefix>
              <ArtSvgIcon icon="ri:search-line" />
            </template>
            <template #append>
              <ElButton @click="handleSearch">搜索</ElButton>
            </template>
          </ElInput>
        </div>
      </template>
    </ArtTableHeader>

    <div class="table-container">
      <ArtTable
        :data="paginatedData"
        :loading="loading"
        :columns="visibleColumns as any"
        :show-table-header="false"
        table-layout="auto"
        :pagination="pagination"
        @selection-change="handleSelectionChange"
        @pagination:current-change="handlePageChange"
        @pagination:size-change="handleSizeChange"
        @sort-change="handleSortChange"
      />
    </div>
  </ElCard>
</template>

<script setup lang="ts">
  // 审计#9批次3: 类型错误已修复
  import { computed } from 'vue'
  import { useButtonPermission } from '@/composables'
  import ArtDictTag from '@/components/core/dict/art-dict-tag/index.vue'
  import dayjs from 'dayjs'
  import {
    getProducts,
    getAllDistinctValues,
    deleteProduct,
    batchDeleteProducts,
    type ProductData,
    type ProductQueryParams
  } from '@/api/market/market-data'
  import { useDataTab, type ColumnConfig, type FormatterHelpers } from '../composables/useDataTab'
  import { DictType } from '@/enums/dictEnum'

  defineOptions({ name: 'RoujiaosuoTab' })

  const { hasPermission } = useButtonPermission()

  const hasEditPermission = computed(() => {
    return hasPermission('market-data:edit') || hasPermission('market-data:delete')
  })

  const hasExportPermission = computed(() => {
    return hasPermission('market-data:export')
  })

  interface ProductFilterForm {
    parts: string[]
    factoryNumbers: string[]
    categories: string[]
    supplyTypes: string[]
    locations: string[]
    warehouses: string[]
    updateDateRange: [string, string] | null
  }

  // Filter form defaults
  const filterFormDefaults = () => ({
    factoryNumbers: [] as string[],
    parts: [] as string[],
    categories: [] as string[],
    supplyTypes: [] as string[],
    locations: [] as string[],
    warehouses: [] as string[],
    updateDateRange: null as [string, string] | null
  })

  // Column configurations (initial config passed to useDataTab)
  const initialColumnConfigs: ColumnConfig[] = [
    { prop: 'selection', label: '选择', visible: true },
    { prop: 'index', label: '序号', visible: true },
    { prop: '厂号', label: '厂号', visible: true },
    { prop: '部位', label: '部位', visible: true },
    { prop: '产品分类', label: '产品分类', visible: true },
    { prop: '供货类型', label: '供货类型', visible: true },
    { prop: '产地', label: '产地', visible: true },
    { prop: '价格_元_吨', label: '价格(元/吨)', visible: true },
    { prop: '数量_吨', label: '数量(吨)', visible: true },
    { prop: '仓库', label: '仓库', visible: true },
    { prop: '更新时间', label: '更新时间', visible: true },
    { prop: '链接', label: '链接', visible: true },
    { prop: 'operation', label: '操作', visible: true }
  ]

  // Sort field mapping
  const sortFieldMap: Record<string, string> = {
    operation: '',
    index: '',
    selection: ''
  }

  // Custom formatters
  const customFormatters: Record<
    string,
    (row: ProductData, helpers: FormatterHelpers) => string | ReturnType<typeof h>
  > = {
    部位: (row: ProductData) => row['产品名称'] || '-',
    产品分类: (row, { h }) => {
      if (!row.产品分类 || row.产品分类 === '-') return '-'
      return h(ArtDictTag, {
        dictType: DictType.PRODUCT_CATEGORY,
        value: row.产品分类,
        size: 'small',
        emptyText: row.产品分类
      })
    },
    供货类型: (row, { h }) => {
      if (!row.供货类型) return '-'
      return h(ArtDictTag, {
        dictType: DictType.SUPPLY_TYPE,
        value: row.供货类型,
        size: 'small',
        emptyText: row.供货类型
      })
    },
    产地: (row, { h }) => {
      if (!row.产地) return '-'
      return h(ArtDictTag, {
        dictType: DictType.ORIGIN,
        value: row.产地,
        size: 'small',
        emptyText: row.产地
      })
    },
    价格_元_吨: (row: ProductData) => {
      return row.价格_元_吨 === null || row.价格_元_吨 === undefined
        ? '-'
        : row.价格_元_吨.toFixed(2)
    },
    数量_吨: (row: ProductData) => {
      return row.数量_吨 === null || row.数量_吨 === undefined ? '-' : row.数量_吨.toFixed(2)
    },
    更新时间: (row, { dayjs }) => {
      return row.更新时间 ? dayjs(row.更新时间).format('YYYY-MM-DD') : '-'
    },
    链接: (row, { h }) => {
      if (!row.链接) return '-'
      return h(
        'a',
        {
          href: row.链接,
          target: '_blank',
          rel: 'noopener noreferrer',
          style: { color: 'var(--el-color-primary)', textDecoration: 'none' }
        },
        '链接'
      )
    },
    operation: (row, { h, ArtButtonTable }) => {
      if (!hasEditPermission.value) {
        return h('span', { style: { color: '#909399', fontSize: '12px' } }, '无权限')
      }
      return h('div', { class: 'flex items-center' }, [
        h(ArtButtonTable, {
          type: 'delete',
          permission: 'market-data:delete',
          onClick: () => handleDelete(row)
        })
      ])
    }
  }

  // Build query params
  const buildQueryParams = (
    page: number,
    pageSize: number,
    filterForm: ProductFilterForm,
    searchKeyword: string,
    sortConfig: { prop?: string; order?: string }
  ): ProductQueryParams => ({
    page,
    pageSize,
    keyword: searchKeyword || undefined,
    productName: filterForm.parts.length > 0 ? filterForm.parts.join(',') : undefined,
    factoryNumber:
      filterForm.factoryNumbers.length > 0 ? filterForm.factoryNumbers.join(',') : undefined,
    category: filterForm.categories.length > 0 ? filterForm.categories.join(',') : undefined,
    supplyType: filterForm.supplyTypes.length > 0 ? filterForm.supplyTypes.join(',') : undefined,
    location: filterForm.locations.length > 0 ? filterForm.locations.join(',') : undefined,
    warehouse: filterForm.warehouses.length > 0 ? filterForm.warehouses.join(',') : undefined,
    startDate: filterForm.updateDateRange?.[0],
    endDate: filterForm.updateDateRange?.[1],
    sortBy: sortConfig.prop ? (sortFieldMap[sortConfig.prop] ?? sortConfig.prop) : undefined,
    sortOrder:
      sortConfig.order === 'ascending'
        ? 'asc'
        : sortConfig.order === 'descending'
          ? 'desc'
          : undefined
  })

  // Filter options mapping
  const filterOptionsMap: Record<string, string> = {
    factoryNumbers: 'factoryNumbers',
    productNames: 'parts',
    categories: 'categories',
    supplyTypes: 'supplyTypes',
    locations: 'locations',
    warehouses: 'warehouses'
  }

  // Filter label mapping (English key -> Chinese label)
  const filterLabelMap: Record<string, string> = {
    factoryNumbers: '厂号',
    parts: '部位',
    categories: '产品分类',
    supplyTypes: '供货类型',
    locations: '产地',
    warehouses: '仓库'
  }

  // Export mapper
  const exportMapper = (row: ProductData, index: number) => ({
    序号: index + 1,
    厂号: row.厂号 || '-',
    部位: row['产品名称'] || '-',
    产品分类: row.产品分类 || '-',
    供货类型: row.供货类型 || '-',
    产地: row.产地 || '-',
    价格_元_吨: row.价格_元_吨 ?? '-',
    数量_吨: row.数量_吨 ?? '-',
    仓库: row.仓库 || '-',
    更新时间: row.更新时间 ? dayjs(row.更新时间).format('YYYY-MM-DD') : '-'
  })

  // Build export params for backend export

  interface ExportFilterForm {
    parts?: string[]
    factoryNumbers?: string[]
    categories?: string[]
    supplyTypes?: string[]
    locations?: string[]
    warehouses?: string[]
  }

  interface ExportSortConfig {
    prop?: string
    order?: string
  }

  const buildExportParams = (
    filterForm: ExportFilterForm,
    searchKeyword: string,
    sortConfig: ExportSortConfig,
    selectedIds?: number[]
  ) => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const params: Record<string, any> = {}

    // 选中行 ID（用于导出选中行）
    if (selectedIds && selectedIds.length > 0) {
      params.ids = selectedIds
    }

    // 搜索关键词
    if (searchKeyword) {
      params.keyword = searchKeyword
    }

    // 筛选条件
    if ((filterForm.parts?.length ?? 0) > 0) {
      params.productName = filterForm.parts!.join(',')
    }
    if ((filterForm.factoryNumbers?.length ?? 0) > 0) {
      params.factoryNumber = filterForm.factoryNumbers!.join(',')
    }
    if ((filterForm.categories?.length ?? 0) > 0) {
      params.category = filterForm.categories!.join(',')
    }
    if ((filterForm.supplyTypes?.length ?? 0) > 0) {
      params.supplyType = filterForm.supplyTypes!.join(',')
    }
    if ((filterForm.locations?.length ?? 0) > 0) {
      params.location = filterForm.locations!.join(',')
    }
    if ((filterForm.warehouses?.length ?? 0) > 0) {
      params.warehouse = filterForm.warehouses!.join(',')
    }

    // 排序
    if (sortConfig.prop) {
      params.sortBy = sortFieldMap[sortConfig.prop] ?? sortConfig.prop
      params.sortOrder = sortConfig.order === 'ascending' ? 'asc' : 'desc'
    }

    return params
  }

  // Use the composable
  const {
    loading,
    searchKeyword,
    showFilters,
    selectedRows,
    filterForm,
    columnConfigs,
    pagination,
    isDark,
    paginatedData,
    visibleColumns,
    activeFilterFields,
    loadData,
    handleSearch,
    applyFilters,
    resetFilters,
    clearField,
    handlePageChange,
    handleSizeChange,
    handleSortChange,
    handleSelectionChange,
    handleDelete,
    handleBatchDelete,
    handleExport,
    onMountedHook
  } = useDataTab<ProductData, ReturnType<typeof filterFormDefaults>, ProductQueryParams>({
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 配置插槽函数赋值（鸭子类型边界）
    apiGetList: getProducts as any,
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    apiBuildParams: buildQueryParams as any,
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 配置插槽函数赋值（鸭子类型边界）
    apiGetDistinctValues: getAllDistinctValues as any,
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    apiBatchDelete: batchDeleteProducts as any,
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    apiDelete: deleteProduct as any,
    filterFormDefaults,
    columnConfigs: initialColumnConfigs,
    exportFileName: '肉交所数据',
    filterOptionsMap,
    filterLabelMap,
    dictSortMap: {
      categories: 'productCategories',
      supplyTypes: 'supplyTypes',
      locations: 'locations'
    },
    customFormatters,
    sortFieldMap,
    useSelectAll: false,
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    hasEditPermission: hasEditPermission as any,
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    hasExportPermission: hasExportPermission as any,
    exportMapper,
    apiBuildExportParams: buildExportParams
  })

  // Active filter count for header badge
  const activeFilterCount = computed(() => {
    let count = 0
    for (const field of activeFilterFields.value) {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态表单/对象键访问（运行时 schema 未知）
      const val = (filterForm.value as any)[field.key]
      if (Array.isArray(val) && val.length > 0) count++
    }
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    if ((filterForm.value as any).updateDateRange) count++
    return count
  })

  // Lifecycle
  onMountedHook()
</script>

<style scoped lang="scss">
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

  .filter-section {
    margin-bottom: 20px;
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

    :deep(.el-select-v2) {
      width: 100%;
    }

    :deep(.el-select-v2__wrapper) {
      border: 1px solid #dcdfe6;
      border-radius: 6px;
      box-shadow: var(--shadow-xs);
      transition: all 0.25s ease;
    }

    :deep(.el-select-v2__wrapper:hover) {
      border-color: #a0cfff;
      box-shadow: 0 2px 8px var(--art-primary);
    }

    :deep(.el-select-v2.is-focus .el-select-v2__wrapper) {
      border-color: #409eff;
      box-shadow: 0 0 0 3px var(--art-primary);
    }

    :deep(.el-select-v2__selected-item) {
      padding: 0 6px;
      font-size: 12px;
      color: var(--text-inverse);
      background: linear-gradient(135deg, #409eff 0%, #66b1ff 100%);
      border-radius: 4px;
    }

    :deep(.el-date-editor) {
      width: 100%;
    }
  }

  .filter-actions-bar {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    align-items: center;
    justify-content: space-between;
    padding-top: 4px;
    border-top: 1px dashed rgb(0 0 0 / 6%);
  }

  .filter-tags {
    display: flex;
    flex: 1;
    flex-wrap: wrap;
    gap: 6px;
  }

  .filter-actions {
    display: flex;
    flex-shrink: 0;
    gap: 8px;
  }

  .search-container {
    display: flex;
    gap: 12px;
    align-items: center;
  }

  .search-input {
    min-width: 280px;
    max-width: 100%;
  }

  .table-container {
    flex: 1;
    min-height: 0;
    overflow: hidden;

    :deep(.art-table) {
      height: 100%;
    }
  }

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

      :deep(.el-select-v2__wrapper) {
        background: rgb(15 23 42 / 75%);
        border-color: rgb(148 163 184 / 18%);
      }
    }

    .filter-actions-bar {
      border-top-color: rgb(255 255 255 / 6%);
    }
  }
</style>
