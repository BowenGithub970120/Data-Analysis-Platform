<template>
  <ElCard class="art-table-card" shadow="never" :class="{ 'dark-filter-theme': isDark }">
    <!-- 筛选区 -->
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
          <ElCol :span="6">
            <ElFormItem label="因子名称">
              <ElSelect
                v-model="filterForm.factorName"
                multiple
                filterable
                :max-collapse-tags="2"
                collapse-tags
                collapse-tags-tooltip
                placeholder="请选择因子名称"
                clearable
                style="width: 100%"
              >
                <ElOption
                  v-for="item in distinctOptions?.macroFactorName || []"
                  :key="item"
                  :label="item || '-'"
                  :value="item"
                />
              </ElSelect>
            </ElFormItem>
          </ElCol>
          <ElCol :span="6">
            <ElFormItem label="分类路径">
              <ElSelect
                v-model="filterForm.categoryPath"
                multiple
                filterable
                :max-collapse-tags="2"
                collapse-tags
                collapse-tags-tooltip
                placeholder="请选择分类路径"
                clearable
                style="width: 100%"
              >
                <ElOption
                  v-for="item in distinctOptions?.macroCategoryPath || []"
                  :key="item"
                  :label="item || '-'"
                  :value="item"
                />
              </ElSelect>
            </ElFormItem>
          </ElCol>
          <ElCol :span="6">
            <ElFormItem label="产品分类">
              <ElSelect
                v-model="filterForm.productCategory"
                multiple
                filterable
                :max-collapse-tags="2"
                collapse-tags
                collapse-tags-tooltip
                placeholder="请选择产品分类"
                clearable
                style="width: 100%"
              >
                <ElOption
                  v-for="item in distinctOptions?.macroProductCategory || []"
                  :key="item"
                  :label="item || '-'"
                  :value="item"
                />
              </ElSelect>
            </ElFormItem>
          </ElCol>
          <ElCol :span="6">
            <ElFormItem label="单位">
              <ElSelect
                v-model="filterForm.unit"
                multiple
                filterable
                :max-collapse-tags="2"
                collapse-tags
                collapse-tags-tooltip
                placeholder="请选择单位"
                clearable
                style="width: 100%"
              >
                <ElOption
                  v-for="item in distinctOptions?.macroUnit || []"
                  :key="item"
                  :label="item || '-'"
                  :value="item"
                />
              </ElSelect>
            </ElFormItem>
          </ElCol>
          <ElCol :span="6">
            <ElFormItem label="价格类型">
              <ElSelect
                v-model="filterForm.priceType"
                multiple
                filterable
                :max-collapse-tags="2"
                collapse-tags
                collapse-tags-tooltip
                placeholder="请选择价格类型"
                clearable
                style="width: 100%"
              >
                <ElOption
                  v-for="item in distinctOptions?.macroPriceType || []"
                  :key="item"
                  :label="item || '-'"
                  :value="item"
                />
              </ElSelect>
            </ElFormItem>
          </ElCol>
          <ElCol :span="6">
            <ElFormItem label="日期范围">
              <ElDatePicker
                v-model="filterForm.dateRange"
                type="daterange"
                range-separator="至"
                start-placeholder="开始"
                end-placeholder="结束"
                value-format="YYYY-MM-DD"
                style="width: 100%"
              />
            </ElFormItem>
          </ElCol>
        </ElRow>
        <div class="filter-actions-bar">
          <div class="filter-tags">
            <ElTag
              v-if="filterForm.factorName.length > 0"
              type="info"
              size="small"
              closable
              @close="filterForm.factorName = []"
            >
              因子名称: {{ filterForm.factorName.length }} 项
            </ElTag>
            <ElTag
              v-if="filterForm.categoryPath.length > 0"
              type="info"
              size="small"
              closable
              @close="filterForm.categoryPath = []"
            >
              分类路径: {{ filterForm.categoryPath.length }} 项
            </ElTag>
            <ElTag
              v-if="filterForm.productCategory.length > 0"
              type="info"
              size="small"
              closable
              @close="filterForm.productCategory = []"
            >
              产品分类: {{ filterForm.productCategory.length }} 项
            </ElTag>
            <ElTag
              v-if="filterForm.unit.length > 0"
              type="info"
              size="small"
              closable
              @close="filterForm.unit = []"
            >
              单位: {{ filterForm.unit.length }} 项
            </ElTag>
            <ElTag
              v-if="filterForm.priceType.length > 0"
              type="info"
              size="small"
              closable
              @close="filterForm.priceType = []"
            >
              价格类型: {{ filterForm.priceType.length }} 项
            </ElTag>
            <ElTag
              v-if="filterForm.dateRange"
              type="info"
              size="small"
              closable
              @close="filterForm.dateRange = null"
            >
              日期范围: {{ filterForm.dateRange[0] }} ~ {{ filterForm.dateRange[1] }}
            </ElTag>
          </div>
          <div class="filter-actions">
            <ElButton v-ripple size="small" @click="resetFilters">
              <ArtSvgIcon icon="ri:refresh-line" class="mr-1" />重置
            </ElButton>
            <ElButton v-ripple type="primary" size="small" @click="loadData">
              <ArtSvgIcon icon="ri:search-line" class="mr-1" />筛选
            </ElButton>
          </div>
        </div>
      </ElForm>
    </div>

    <!-- 表格头部 -->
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
          <ElButton v-if="selectedIds.length > 0" v-ripple type="danger" @click="onBatchDelete">
            <ArtSvgIcon icon="ri:delete-bin-line" class="mr-1" />
            删除选中 ({{ selectedIds.length }})
          </ElButton>
        </ElSpace>
      </template>
      <template #right>
        <div class="search-container">
          <ElInput
            v-model="filterForm.keyword"
            placeholder="搜索因子名称/分类..."
            clearable
            class="search-input"
            @clear="loadData"
            @keyup.enter="loadData"
          >
            <template #prefix>
              <ArtSvgIcon icon="ri:search-line" />
            </template>
            <template #append>
              <ElButton @click="loadData">搜索</ElButton>
            </template>
          </ElInput>
        </div>
      </template>
    </ArtTableHeader>

    <!-- 数据表格 -->
    <div class="table-container">
      <ArtTable
        :data="data"
        :loading="loading"
        :columns="visibleColumns as any"
        :show-table-header="false"
        table-layout="auto"
        :pagination="tablePagination"
        :pagination-options="{ pageSizes: [10, 20, 50, 100] }"
        @selection-change="handleSelectionChange"
        @pagination:current-change="handleCurrentChange"
        @pagination:size-change="handleSizeChange"
        @sort-change="handleSortChange"
      />
    </div>
  </ElCard>
</template>

<script setup lang="ts">
  import { ref, computed, h, onMounted } from 'vue'
  import {
    ElTag,
    ElButton,
    ElSpace,
    ElForm,
    ElFormItem,
    ElRow,
    ElCol,
    ElSelect,
    ElOption,
    ElDatePicker,
    ElInput,
    ElCard,
    ElMessage
  } from 'element-plus'
  import dayjs from 'dayjs'
  import { useButtonPermission } from '@/composables'
  import ArtTable from '@/components/core/tables/art-table/index.vue'
  import ArtTableHeader from '@/components/core/tables/art-table-header/index.vue'
  import { useMooketMacroTab } from '../composables/useMooketMacroTab'
  import type { MacroDataRecord } from '@/api/market/macro-data'
  import { useSettingStore } from '@/store/modules/setting'

  const settingStore = useSettingStore()
  const isDark = computed(() => settingStore.isDark)
  const showFilters = ref(true)
  const selectedIds = ref<number[]>([])

  const { hasPermission } = useButtonPermission()
  const hasExportPermission = computed(() => hasPermission('market-data:export'))

  const {
    loading,
    data,
    total,
    filterForm,
    pagination,
    distinctOptions,
    loadData,
    handleSortChange,
    handleDelete,
    handleBatchDelete,
    resetFilters
  } = useMooketMacroTab()

  const activeFilterCount = computed(() => {
    let count = 0
    if (filterForm.factorName.length > 0) count++
    if (filterForm.categoryPath.length > 0) count++
    if (filterForm.productCategory.length > 0) count++
    if (filterForm.unit.length > 0) count++
    if (filterForm.priceType.length > 0) count++
    if (filterForm.dateRange) count++
    return count
  })

  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const handleSelectionChange = (selection: any[]) => {
    selectedIds.value = selection.map((item) => item.id)
  }

  const onBatchDelete = () => {
    handleBatchDelete(selectedIds.value)
  }

  const handleSizeChange = (size: number) => {
    pagination.pageSize = size
    pagination.page = 1
    loadData()
  }

  const handleCurrentChange = (page: number) => {
    pagination.page = page
    loadData()
  }

  // ArtTable 内部分页期望 { current, size, total } 结构，映射自 composable 分页状态
  const tablePagination = computed(() => ({
    current: pagination.page,
    size: pagination.pageSize,
    total: total.value
  }))

  // ---- 导出功能 ----
  const exportMapper = (row: MacroDataRecord) => ({
    日期: row.date || '-',
    因子名称: row.factor_name || '-',
    数值: row.metric_value ?? '-',
    单位: row.unit || '-',
    分类路径: row.category_path || '-',
    频率: row.price_type || '-',
    来源: row.source || '牧集'
  })

  const handleExport = () => {
    if (!data.value.length) {
      ElMessage.warning('没有可导出的数据')
      return
    }
    const exportData = data.value.map(exportMapper)
    const headers = Object.keys(exportData[0])
    const csvContent = [
      headers.join(','),
      ...exportData.map((row) =>
        headers
          .map((h) => `"${String((row as Record<string, unknown>)[h] ?? '').replace(/"/g, '""')}"`)
          .join(',')
      )
    ].join('\n')
    const blob = new Blob(['\uFEFF' + csvContent], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `宏观数据_${dayjs().format('YYYYMMDD_HHmmss')}.csv`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    URL.revokeObjectURL(url)
    ElMessage.success(`导出成功，共 ${exportData.length} 条`)
  }

  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const columnConfigs = ref<any[]>([
    { prop: 'selection', type: 'selection', width: 50, fixed: 'left' },
    {
      prop: 'date',
      label: '日期',
      sortable: 'custom',
      width: 120,
      formatter: (row: MacroDataRecord) => row.date || '-'
    },
    {
      prop: 'factor_name',
      label: '因子名称',
      minWidth: 180,
      showOverflowTooltip: true,
      formatter: (row: MacroDataRecord) => row.factor_name || '-'
    },
    {
      prop: 'metric_value',
      label: '数值',
      width: 120,
      align: 'right',
      formatter: (row: MacroDataRecord) => {
        if (row.metric_value === null || row.metric_value === undefined) return '-'
        return row.metric_value
      }
    },
    {
      prop: 'unit',
      label: '单位',
      width: 100,
      formatter: (row: MacroDataRecord) => row.unit || '-'
    },
    {
      prop: 'category_path',
      label: '分类路径',
      minWidth: 200,
      showOverflowTooltip: true,
      formatter: (row: MacroDataRecord) => row.category_path || '-'
    },
    {
      prop: 'price_type',
      label: '频率',
      width: 100,
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
      formatter: (row: any) => row.price_type || '-'
    },
    {
      prop: 'source',
      label: '来源',
      width: 120,
      formatter: (row: MacroDataRecord) => row.source || '牧集'
    },
    {
      prop: 'actions',
      label: '操作',
      width: 100,
      fixed: 'right',
      align: 'center',
      formatter: (row: MacroDataRecord) => {
        return h(
          ElButton,
          {
            type: 'danger',
            link: true,
            size: 'small',
            onClick: () => handleDelete(row.id)
          },
          () => '删除'
        )
      }
    }
  ])

  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const visibleColumns = computed(() => columnConfigs.value.filter((c: any) => c.visible !== false))

  onMounted(() => {
    // loadDistinctOptions and loadData are already called in useMooketMacroTab's onMounted
  })
</script>

<style lang="scss" scoped>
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

    :deep(.el-select .el-input__wrapper) {
      border: 1px solid #dcdfe6;
      border-radius: 6px;
      box-shadow: var(--shadow-xs);
      transition: all 0.25s ease;
    }

    :deep(.el-select .el-input__wrapper:hover) {
      border-color: #a0cfff;
      box-shadow: 0 2px 8px var(--art-primary);
    }

    :deep(.el-select.is-focus .el-input__wrapper) {
      border-color: #409eff;
      box-shadow: 0 0 0 3px var(--art-primary);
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

      :deep(.el-select .el-input__wrapper) {
        background: rgb(15 23 42 / 75%);
        border-color: rgb(148 163 184 / 18%);
      }
    }

    .filter-actions-bar {
      border-top-color: rgb(255 255 255 / 6%);
    }
  }
</style>
