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
            <ElFormItem label="数据来源">
              <ElSelect
                v-model="filterForm.dataSource"
                multiple
                filterable
                :max-collapse-tags="2"
                collapse-tags
                collapse-tags-tooltip
                placeholder="请选择数据来源"
                clearable
                style="width: 100%"
              >
                <ElOption
                  v-for="item in distinctOptions?.data_source || []"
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
                  v-for="item in distinctOptions?.product_category || []"
                  :key="item"
                  :label="item || '-'"
                  :value="item"
                />
              </ElSelect>
            </ElFormItem>
          </ElCol>
          <ElCol :span="6">
            <ElFormItem label="产品名称">
              <ElSelect
                v-model="filterForm.productName"
                multiple
                filterable
                :max-collapse-tags="2"
                collapse-tags
                collapse-tags-tooltip
                placeholder="请选择产品名称"
                clearable
                style="width: 100%"
              >
                <ElOption
                  v-for="item in distinctOptions?.product_name || []"
                  :key="item"
                  :label="item || '-'"
                  :value="item"
                />
              </ElSelect>
            </ElFormItem>
          </ElCol>
          <ElCol :span="6">
            <ElFormItem label="产地">
              <ElSelect
                v-model="filterForm.origin"
                multiple
                filterable
                :max-collapse-tags="2"
                collapse-tags
                collapse-tags-tooltip
                placeholder="请选择产地"
                clearable
                style="width: 100%"
              >
                <ElOption
                  v-for="item in distinctOptions?.origin || []"
                  :key="item"
                  :label="item || '-'"
                  :value="item"
                />
              </ElSelect>
            </ElFormItem>
          </ElCol>
          <ElCol :span="6">
            <ElFormItem label="供货类型">
              <ElSelect
                v-model="filterForm.supplyType"
                multiple
                filterable
                :max-collapse-tags="2"
                collapse-tags
                collapse-tags-tooltip
                placeholder="请选择供货类型"
                clearable
                style="width: 100%"
              >
                <ElOption
                  v-for="item in distinctOptions?.supply_type || []"
                  :key="item"
                  :label="item || '-'"
                  :value="item"
                />
              </ElSelect>
            </ElFormItem>
          </ElCol>
          <ElCol :span="6">
            <ElFormItem label="饲养方式">
              <ElSelect
                v-model="filterForm.feedingMode"
                multiple
                filterable
                :max-collapse-tags="2"
                collapse-tags
                collapse-tags-tooltip
                placeholder="请选择饲养方式"
                clearable
                style="width: 100%"
              >
                <ElOption
                  v-for="item in distinctOptions?.feeding_mode || []"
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
                  v-for="item in distinctOptions?.price_type || []"
                  :key="item"
                  :label="item || '-'"
                  :value="item"
                />
              </ElSelect>
            </ElFormItem>
          </ElCol>
          <ElCol :span="6">
            <ElFormItem label="厂号">
              <ElSelect
                v-model="filterForm.factoryCode"
                multiple
                filterable
                :max-collapse-tags="2"
                collapse-tags
                collapse-tags-tooltip
                placeholder="请选择厂号"
                clearable
                style="width: 100%"
              >
                <ElOption
                  v-for="item in distinctOptions?.factory_code || []"
                  :key="item"
                  :label="item || '-'"
                  :value="item"
                />
              </ElSelect>
            </ElFormItem>
          </ElCol>
          <ElCol :span="6">
            <ElFormItem label="等级">
              <ElSelect
                v-model="filterForm.grade"
                multiple
                filterable
                :max-collapse-tags="2"
                collapse-tags
                collapse-tags-tooltip
                placeholder="请选择等级"
                clearable
                style="width: 100%"
              >
                <ElOption
                  v-for="item in distinctOptions?.grade || []"
                  :key="item"
                  :label="item || '-'"
                  :value="item"
                />
              </ElSelect>
            </ElFormItem>
          </ElCol>
          <ElCol :span="6">
            <ElFormItem label="规格">
              <ElSelect
                v-model="filterForm.spec"
                multiple
                filterable
                :max-collapse-tags="2"
                collapse-tags
                collapse-tags-tooltip
                placeholder="请选择规格"
                clearable
                style="width: 100%"
              >
                <ElOption
                  v-for="item in distinctOptions?.spec || []"
                  :key="item"
                  :label="item || '-'"
                  :value="item"
                />
              </ElSelect>
            </ElFormItem>
          </ElCol>
          <ElCol :span="6">
            <ElFormItem label="仓库">
              <ElSelect
                v-model="filterForm.warehouse"
                multiple
                filterable
                :max-collapse-tags="2"
                collapse-tags
                collapse-tags-tooltip
                placeholder="请选择仓库"
                clearable
                style="width: 100%"
              >
                <ElOption
                  v-for="item in distinctOptions?.warehouse || []"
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
              v-if="filterForm.dataSource.length > 0"
              type="info"
              size="small"
              closable
              @close="filterForm.dataSource = []"
            >
              数据来源: {{ filterForm.dataSource.length }} 项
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
              v-if="filterForm.origin.length > 0"
              type="info"
              size="small"
              closable
              @close="filterForm.origin = []"
            >
              产地: {{ filterForm.origin.length }} 项
            </ElTag>
            <ElTag
              v-if="filterForm.supplyType.length > 0"
              type="info"
              size="small"
              closable
              @close="filterForm.supplyType = []"
            >
              供货类型: {{ filterForm.supplyType.length }} 项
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
              v-if="filterForm.factoryCode.length > 0"
              type="info"
              size="small"
              closable
              @close="filterForm.factoryCode = []"
            >
              厂号: {{ filterForm.factoryCode.length }} 项
            </ElTag>
            <ElTag
              v-if="filterForm.grade.length > 0"
              type="info"
              size="small"
              closable
              @close="filterForm.grade = []"
            >
              等级: {{ filterForm.grade.length }} 项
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
            placeholder="搜索SKU/厂号/产地/产品名称..."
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

    <!-- 表格主体 -->
    <div class="table-container">
      <ArtTable
        :data="data"
        :loading="loading"
        :columns="visibleColumns as any"
        table-layout="auto"
        @selection-change="handleSelectionChange"
        @sort-change="handleSortChange"
      />
    </div>

    <!-- 分页 -->
    <div class="pagination-container">
      <ElPagination
        v-model:current-page="pagination.page"
        v-model:page-size="pagination.pageSize"
        :total="total"
        :page-sizes="[20, 50, 100, 200]"
        layout="total, sizes, prev, pager, next, jumper"
        @size-change="handleSizeChange"
        @current-change="handleCurrentChange"
      />
    </div>
  </ElCard>
</template>

<script setup lang="ts">
  import { ref, computed, h } from 'vue'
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
    ElMessage
  } from 'element-plus'
  import dayjs from 'dayjs'
  import { useButtonPermission } from '@/hooks'
  import ArtTable from '@/components/core/tables/art-table/index.vue'
  import ArtTableHeader from '@/components/core/tables/art-table-header/index.vue'
  import { useMarketPriceTab } from '../composables/useMarketPriceTab'
  import { getMarketPrices, type MarketPriceRecord } from '@/api/market/market-price'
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
    sortState,
    distinctOptions,
    loadData,
    handleSortChange,
    handleBatchDelete,
    resetFilters
  } = useMarketPriceTab()

  const activeFilterCount = computed(() => {
    let count = 0
    if (filterForm.dataSource.length > 0) count++
    if (filterForm.productCategory.length > 0) count++
    if (filterForm.origin.length > 0) count++
    if (filterForm.supplyType.length > 0) count++
    if (filterForm.priceType.length > 0) count++
    if (filterForm.factoryCode.length > 0) count++
    if (filterForm.grade.length > 0) count++
    if (filterForm.dateRange) count++
    return count
  })

  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const handleSelectionChange = (selection: any[]) => {
    selectedIds.value = selection.map((item) => item.id)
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

  const onBatchDelete = () => {
    handleBatchDelete(selectedIds.value)
  }

  // ---- 导出功能 ----
  const exportMapper = (row: MarketPriceRecord) => ({
    数据来源: row.data_source || '-',
    日期: row.date || '-',
    产品分类: row.product_category || '-',
    产地: row.origin || '-',
    产品名称: row.product_name || '-',
    厂号: row.factory_code || '-',
    供货类型: row.supply_type || '-',
    价格类型: row.price_type || '-',
    价格: row.price != null ? row.price.toFixed(2) : '-',
    货币: row.currency_type || '-',
    等级: row.grade || '-',
    饲养方式: row.feeding_mode || '-',
    规格: row.spec || '-',
    仓库: row.warehouse || '-',
    数量: row.quantity || '-',
    SKU: row.sku_code || '-'
  })

  const handleExport = async () => {
    // 有选中行 → 导出所选数据
    if (selectedIds.value.length > 0) {
      const selectedData = data.value.filter((row) => selectedIds.value.includes(row.id))
      if (!selectedData.length) {
        ElMessage.warning('没有可导出的选中数据')
        return
      }
      exportToCsv(selectedData, selectedData.length)
      return
    }

    // 无选中 → 导出高级筛选后的所有数据（全量获取）
    if (total.value === 0) {
      ElMessage.warning('没有可导出的数据')
      return
    }

    try {
      // 构建与 loadData 相同的查询参数（仅 pageSize 设为 total）
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const params: Record<string, any> = {
        page: 1,
        pageSize: total.value,
        sortBy: sortState.sortBy,
        sortOrder: sortState.sortOrder
      }

      if (filterForm.keyword) params.keyword = filterForm.keyword

      const arrayFields: [string, string[]][] = [
        ['dataSource', filterForm.dataSource],
        ['productCategory', filterForm.productCategory],
        ['origin', filterForm.origin],
        ['feedingMode', filterForm.feedingMode],
        ['productName', filterForm.productName],
        ['factoryCode', filterForm.factoryCode],
        ['supplyType', filterForm.supplyType],
        ['priceType', filterForm.priceType],
        ['currencyType', filterForm.currencyType],
        ['grade', filterForm.grade],
        ['spec', filterForm.spec],
        ['warehouse', filterForm.warehouse]
      ]

      for (const [key, arr] of arrayFields) {
        if (arr.length > 0) params[key] = arr.join(',')
      }

      if (filterForm.dateRange && filterForm.dateRange.length === 2) {
        params.startDate = filterForm.dateRange[0]
        params.endDate = filterForm.dateRange[1]
      }

      const res = await getMarketPrices(params)
      const allData = res.data
      if (!allData.length) {
        ElMessage.warning('当前筛选条件下没有可导出的数据')
        return
      }
      exportToCsv(allData, allData.length)
    } catch (error: unknown) {
      ElMessage.error(error instanceof Error ? error.message : '获取全量数据失败')
    }
  }

  const exportToCsv = (rows: MarketPriceRecord[], count: number) => {
    const exportData = rows.map(exportMapper)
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
    link.download = `综合价格数据_${dayjs().format('YYYYMMDD_HHmmss')}.csv`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    URL.revokeObjectURL(url)
    ElMessage.success(`导出成功，共 ${count} 条`)
  }

  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const columnConfigs = ref<any[]>([
    { prop: 'selection', type: 'selection', width: 50, fixed: 'left' },
    {
      prop: 'data_source',
      label: '数据来源',
      fixed: 'left',
      sortable: 'custom',
      visible: false,
      render: ({ row }: { row: MarketPriceRecord }) => {
        const type = row.data_source === '必孚数据' ? 'warning' : 'success'
        return h(ElTag, { type, size: 'small' }, () => row.data_source)
      }
    },
    {
      prop: 'date',
      label: '日期',
      sortable: 'custom',
      render: ({ row }: { row: MarketPriceRecord }) => row.date || '-'
    },
    {
      prop: 'product_category',
      label: '产品分类',
      sortable: 'custom',
      render: ({ row }: { row: MarketPriceRecord }) => row.product_category || '-'
    },
    {
      prop: 'origin',
      label: '产地',
      sortable: 'custom',
      render: ({ row }: { row: MarketPriceRecord }) => row.origin || '-'
    },
    {
      prop: 'product_name',
      label: '产品名称',
      sortable: 'custom',
      render: ({ row }: { row: MarketPriceRecord }) => row.product_name || '-'
    },
    {
      prop: 'factory_code',
      label: '厂号',
      sortable: 'custom',
      render: ({ row }: { row: MarketPriceRecord }) => row.factory_code || '-'
    },
    {
      prop: 'supply_type',
      label: '供货类型',
      sortable: 'custom',
      render: ({ row }: { row: MarketPriceRecord }) => row.supply_type || '-'
    },
    {
      prop: 'price_type',
      label: '价格类型',
      sortable: 'custom',
      render: ({ row }: { row: MarketPriceRecord }) => row.price_type || '-'
    },
    {
      prop: 'price',
      label: '价格',
      sortable: 'custom',
      render: ({ row }: { row: MarketPriceRecord }) => {
        if (row.price === null || row.price === undefined) return '-'
        return h('span', { class: 'font-bold text-primary' }, row.price.toFixed(2))
      }
    },
    {
      prop: 'currency_type',
      label: '货币',
      sortable: 'custom',
      render: ({ row }: { row: MarketPriceRecord }) => row.currency_type || '-'
    },
    {
      prop: 'grade',
      label: '等级',
      sortable: 'custom',
      render: ({ row }: { row: MarketPriceRecord }) => row.grade || '-'
    },
    {
      prop: 'feeding_mode',
      label: '饲养方式',
      sortable: 'custom',
      render: ({ row }: { row: MarketPriceRecord }) => row.feeding_mode || '-'
    },
    {
      prop: 'spec',
      label: '规格',
      sortable: 'custom',
      visible: false,
      render: ({ row }: { row: MarketPriceRecord }) => row.spec || '-'
    },
    {
      prop: 'warehouse',
      label: '仓库',
      sortable: 'custom',
      visible: false,
      render: ({ row }: { row: MarketPriceRecord }) => row.warehouse || '-'
    },
    {
      prop: 'quantity',
      label: '数量',
      sortable: 'custom',
      visible: false,
      render: ({ row }: { row: MarketPriceRecord }) => row.quantity || '-'
    },
    {
      prop: 'sku_code',
      label: 'SKU',
      sortable: 'custom',
      visible: false,
      render: ({ row }: { row: MarketPriceRecord }) => row.sku_code || '-'
    }
  ])

  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const visibleColumns = computed(() => columnConfigs.value.filter((c: any) => c.visible !== false))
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

  .pagination-container {
    display: flex;
    justify-content: flex-end;
    padding-top: 16px;
    border-top: 1px solid var(--el-border-color-lighter);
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
