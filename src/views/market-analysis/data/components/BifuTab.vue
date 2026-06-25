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
              <ElSelect
                v-model="(filterForm as any)[field.key]"
                :placeholder="`请选择${field.label}`"
                multiple
                filterable
                clearable
                :max-collapse-tags="2"
                collapse-tags
                collapse-tags-tooltip
              >
                <template #header>
                  <div class="select-header">
                    <ElCheckbox
                      :model-value="field.selectAll!.value"
                      :indeterminate="field.indeterminate!.value"
                      @change="field.onToggleAll"
                    >
                      全选 ({{ ((filterForm as any)[field.key] as string[]).length }}/{{
                        field.options.value.length
                      }})
                    </ElCheckbox>
                  </div>
                </template>
                <ElOption
                  v-for="option in field.options.value"
                  :key="option"
                  :label="formatOptionLabel(option)"
                  :value="option"
                />
              </ElSelect>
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
            placeholder="搜索产品名称、产地、部位..."
            clearable
            class="search-input"
            @clear="handleSearch"
            @keyup.enter="handleSearch"
          >
            <template #prefix><ArtSvgIcon icon="ri:search-line" /></template>
            <template #append><ElButton @click="handleSearch">搜索</ElButton></template>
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
  // @ts-nocheck
  import { computed, ref } from 'vue'
  import { useButtonPermission } from '@/hooks'
  import ArtDictTag from '@/components/core/dict/art-dict-tag/index.vue'
  import ArtButtonTable from '@/components/core/forms/art-button-table/index.vue'
  import dayjs from 'dayjs'
  import {
    getBeefoChinaProducts,
    getBeefoChinaAllDistinctValues,
    deleteBeefoChinaProduct,
    batchDeleteBeefoChinaProducts,
    type BeefoChinaProductData,
    type BeefoChinaProductQueryParams
  } from '@/api/beef/beefo-data'
  import { useDataTab, type ColumnConfig, type FormatterHelpers } from '../composables/useDataTab'
  import { DictType } from '@/enums/dictEnum'

  defineOptions({ name: 'BifuTab' })

  const { hasPermission } = useButtonPermission()

  const hasEditPermission = computed(
    () => hasPermission('market-data:edit') || hasPermission('market-data:delete')
  )
  const hasExportPermission = computed(() => hasPermission('market-data:export'))

  // Filter form defaults
  interface BeefoChinaFilterForm {
    supplyTypes: string[]
    locations: string[]
    parts: string[]
    grades: string[]
    factoryNumbers: string[]
    feedingMethods: string[]
    currencyTypes: string[]
    productCategories: string[]
    updateDateRange: [string, string] | null
  }

  const filterFormDefaults = () => ({
    supplyTypes: [] as string[],
    locations: [] as string[],
    parts: [] as string[],
    grades: [] as string[],
    factoryNumbers: [] as string[],
    feedingMethods: [] as string[],
    currencyTypes: [] as string[],
    productCategories: ['牛产品'] as string[],
    updateDateRange: null as [string, string] | null
  })

  // Column configurations (initial config passed to useDataTab)
  const initialColumnConfigs: ColumnConfig[] = [
    { prop: 'selection', label: '选择', visible: true },
    { prop: 'index', label: '序号', visible: true },
    { prop: '供货类型', label: '供货类型', visible: true },
    { prop: '产品分类', label: '产品分类', visible: true },
    { prop: '产地', label: '产地', visible: true },
    { prop: '部位', label: '部位', visible: true },
    { prop: '价格', label: '价格', visible: true },
    { prop: '货币类型', label: '货币类型', visible: true },
    { prop: '等级', label: '等级', visible: true },
    { prop: '更新时间', label: '更新时间', visible: true },
    { prop: '厂号', label: '厂号', visible: true },
    { prop: '饲养方式', label: '饲养方式', visible: true },
    { prop: 'operation', label: '操作', visible: true }
  ]

  // Select-all state refs (needed for ElSelect with checkbox)
  const supplyTypeSelectAll = ref(false)
  const supplyTypeIndeterminate = ref(false)
  const locationSelectAll = ref(false)
  const locationIndeterminate = ref(false)
  const partSelectAll = ref(false)
  const partIndeterminate = ref(false)
  const gradeSelectAll = ref(false)
  const gradeIndeterminate = ref(false)
  const factoryNumberSelectAll = ref(false)
  const factoryNumberIndeterminate = ref(false)
  const feedingMethodSelectAll = ref(false)
  const feedingMethodIndeterminate = ref(false)
  const currencyTypeSelectAll = ref(false)
  const currencyTypeIndeterminate = ref(false)
  const productCategorySelectAll = ref(false)
  const productCategoryIndeterminate = ref(false)

  // Custom formatters
  const customFormatters: Record<
    string,
    (row: BeefoChinaProductData, helpers: FormatterHelpers) => string | ReturnType<typeof h>
  > = {
    供货类型: (row, { h }) => {
      if (!row.供货类型) return '-'
      return h(ArtDictTag, {
        dictType: DictType.SUPPLY_TYPE,
        value: row.供货类型,
        size: 'small',
        emptyText: row.供货类型
      })
    },
    价格: (row) => {
      return row.价格 ? row.价格.toFixed(2) : '-'
    },
    更新时间: (row, { dayjs }) => {
      return row.更新时间 ? dayjs(row.更新时间).format('YYYY-MM-DD') : '-'
    },
    等级: (row) => {
      return row.等级 || '-'
    },
    饲养方式: (row, { h }) => {
      if (!row.饲养方式) return '-'
      return h(ArtDictTag, {
        dictType: DictType.FEEDING_MODE,
        value: row.饲养方式,
        size: 'small',
        emptyText: row.饲养方式
      })
    },
    // 产品分类：API 无此字段，统一显示为"牛产品"（颜色从后端字典读取）
    产品分类: (_row, { h }) => {
      return h(ArtDictTag, {
        dictType: DictType.PRODUCT_CATEGORY,
        value: '牛产品',
        size: 'small',
        emptyText: '牛产品'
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
    厂号: (row) => {
      return row.厂号 || '-'
    },
    operation: (row, { h, ArtButtonTable }) => {
      if (!hasEditPermission.value) {
        return h('span', { style: { color: '#909399', fontSize: '12px' } }, '无权限')
      }
      return h('div', { class: 'flex items-center' }, [
        h(ArtButtonTable, {
          type: 'delete',
          permission: '',
          onClick: () => handleDelete(row)
        })
      ])
    }
  }

  // Build query params
  const buildQueryParams = (
    page: number,
    pageSize: number,
    filterForm: BeefoChinaFilterForm,
    searchKeyword: string,
    sortConfig: { prop?: string; order?: string }
  ): BeefoChinaProductQueryParams => {
    const pf = (values: string[]) => (values.length === 0 ? undefined : values.join(','))
    return {
      page,
      pageSize,
      keyword: searchKeyword || undefined,
      supplyType: pf(filterForm.supplyTypes),
      productCategory: pf(filterForm.productCategories),
      location: pf(filterForm.locations),
      part: pf(filterForm.parts),
      grade: pf(filterForm.grades),
      factoryNumber: pf(filterForm.factoryNumbers),
      feedingMethod: pf(filterForm.feedingMethods),
      currencyType: pf(filterForm.currencyTypes),
      dateFrom: filterForm.updateDateRange?.[0],
      dateTo: filterForm.updateDateRange?.[1],
      sortBy: sortConfig.prop || undefined,
      sortOrder:
        sortConfig.order === 'ascending'
          ? 'asc'
          : sortConfig.order === 'descending'
            ? 'desc'
            : undefined
    }
  }

  // Filter options mapping
  const filterOptionsMap: Record<string, string> = {
    supplyTypes: 'supplyTypes',
    locations: 'locations',
    parts: 'parts',
    grades: 'grades',
    factoryNumbers: 'factoryNumbers',
    feedingMethods: 'feedingMethods',
    currencyTypes: 'currencyTypes',
    productCategories: 'productCategories'
  }

  // Filter label mapping
  const filterLabelMap: Record<string, string> = {
    supplyTypes: '供货类型',
    locations: '产地',
    parts: '部位',
    grades: '等级',
    factoryNumbers: '厂号',
    feedingMethods: '饲养方式',
    currencyTypes: '货币类型',
    productCategories: '产品分类'
  }

  // Export mapper
  const exportMapper = (row: BeefoChinaProductData, index: number) => ({
    序号: index + 1,
    供货类型: row.供货类型 || '-',
    产品分类: '牛产品',
    产地: row.产地 || '-',
    部位: row.部位 || '-',
    价格: row.价格 ?? '-',
    货币类型: row.货币类型 || '-',
    等级: row.等级 || '-',
    厂号: row.厂号 || '-',
    饲养方式: row.饲养方式 || '-',
    更新时间: row.更新时间 ? dayjs(row.更新时间).format('YYYY-MM-DD') : '-'
  })

  // Use the composable
  const {
    loading,
    searchKeyword,
    tableData,
    totalCount,
    showFilters,
    selectedRows,
    sortConfig,
    filterForm,
    columnConfigs,
    pagination,
    isDark,
    paginatedData,
    visibleColumns,
    activeFilterFields,
    loadData,
    loadOptions,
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
    registerSelectAll,
    formatOptionLabel,
    onMountedHook
  } = useDataTab<
    BeefoChinaProductData,
    ReturnType<typeof filterFormDefaults>,
    BeefoChinaProductQueryParams
  >({
    apiGetList: getBeefoChinaProducts as any,
    apiBuildParams: buildQueryParams as any,
    apiGetDistinctValues: getBeefoChinaAllDistinctValues as any,
    apiBatchDelete: batchDeleteBeefoChinaProducts as any,
    apiDelete: deleteBeefoChinaProduct as any,
    filterFormDefaults,
    columnConfigs: initialColumnConfigs,
    exportFileName: '必孚数据',
    filterOptionsMap,
    filterLabelMap,
    dictSortMap: {
      supplyTypes: 'supplyTypes',
      locations: 'locations',
      productCategories: 'productCategories',
      feedingMethods: 'feedingMethods',
      currencyTypes: 'currencyTypes',
      grades: 'grades'
    },
    customFormatters,
    useSelectAll: true,
    hasEditPermission: hasEditPermission as any,
    hasExportPermission: hasExportPermission as any,
    exportMapper
  })

  // Register select-all state for each filter field
  registerSelectAll('supplyTypes', supplyTypeSelectAll, supplyTypeIndeterminate)
  registerSelectAll('locations', locationSelectAll, locationIndeterminate)
  registerSelectAll('parts', partSelectAll, partIndeterminate)
  registerSelectAll('grades', gradeSelectAll, gradeIndeterminate)
  registerSelectAll('factoryNumbers', factoryNumberSelectAll, factoryNumberIndeterminate)
  registerSelectAll('feedingMethods', feedingMethodSelectAll, feedingMethodIndeterminate)
  registerSelectAll('currencyTypes', currencyTypeSelectAll, currencyTypeIndeterminate)
  registerSelectAll('productCategories', productCategorySelectAll, productCategoryIndeterminate)

  // Active filter count for header badge
  const activeFilterCount = computed(() => {
    let count = 0
    for (const field of activeFilterFields.value) {
      const val = (filterForm.value as any)[field.key]
      if (Array.isArray(val) && val.length > 0) count++
    }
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

  .search-container {
    display: flex;
    gap: 12px;
    align-items: center;
  }

  .table-container {
    flex: 1;
    min-height: 0;
    overflow: hidden;

    :deep(.art-table) {
      height: 100%;
    }
  }

  .filter-section {
    margin-bottom: 20px;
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

    :deep(.el-select) {
      width: 100%;

      .el-select__wrapper {
        border: 1px solid #dcdfe6;
        border-radius: 6px;
        box-shadow: 0 1px 4px rgb(0 0 0 / 4%);
        transition: all 0.25s ease;

        &:hover {
          border-color: #a0cfff;
          box-shadow: 0 2px 8px rgb(64 158 255 / 8%);
        }

        &.is-focused {
          border-color: #409eff;
          box-shadow: 0 0 0 3px rgb(64 158 255 / 10%);
        }
      }

      .el-tag {
        padding: 0 6px;
        font-size: 12px;
        font-weight: 500;
        color: white;
        background: linear-gradient(135deg, #409eff 0%, #66b1ff 100%);
        border: none;
        border-radius: 4px;

        .el-tag__close {
          color: white;
          background: rgb(255 255 255 / 20%);
          border-radius: 50%;

          &:hover {
            background: rgb(255 255 255 / 30%);
          }
        }
      }
    }

    :deep(.el-select-dropdown) {
      border-radius: 8px;
      box-shadow: 0 4px 20px rgb(0 0 0 / 15%);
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

  .select-header {
    padding: 12px 16px;
    background: linear-gradient(135deg, #f5f7fa 0%, #ecf5ff 100%);
    border-bottom: 2px solid #e4e7ed;
  }

  .dark-filter-theme {
    .filter-section {
      background: linear-gradient(135deg, #1f2937 0%, #111827 100%);
      border-color: var(--default-border);
      box-shadow: 0 2px 16px rgb(0 0 0 / 35%);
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
    }

    .filter-actions-bar {
      border-top-color: rgb(255 255 255 / 6%);
    }

    .select-header {
      background: linear-gradient(135deg, rgb(31 41 55 / 96%) 0%, rgb(17 24 39 / 96%) 100%);
      border-color: rgb(148 163 184 / 18%);
    }
  }
</style>
