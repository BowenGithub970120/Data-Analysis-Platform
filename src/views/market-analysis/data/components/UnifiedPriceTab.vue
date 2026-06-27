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
                collapse-tags
                collapse-tags-tooltip
                placeholder="全部"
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
                collapse-tags
                collapse-tags-tooltip
                placeholder="全部"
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
            <ElFormItem label="产地">
              <ElSelect
                v-model="filterForm.origin"
                multiple
                collapse-tags
                collapse-tags-tooltip
                placeholder="全部"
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
                collapse-tags
                collapse-tags-tooltip
                placeholder="全部"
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
            <ElFormItem label="价格类型">
              <ElSelect
                v-model="filterForm.priceType"
                multiple
                collapse-tags
                collapse-tags-tooltip
                placeholder="全部"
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
                collapse-tags
                collapse-tags-tooltip
                placeholder="全部"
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
                collapse-tags
                collapse-tags-tooltip
                placeholder="全部"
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
                collapse-tags
                collapse-tags-tooltip
                placeholder="全部"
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
                collapse-tags
                collapse-tags-tooltip
                placeholder="全部"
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
                start-placeholder="开始日期"
                end-placeholder="结束日期"
                value-format="YYYY-MM-DD"
                style="width: 100%"
              />
            </ElFormItem>
          </ElCol>
        </ElRow>
        <div
          class="filter-actions-bar"
          style="display: flex; justify-content: space-between; align-items: center"
        >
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
          <div class="filter-actions" style="margin-left: auto">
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
          <ElButton type="danger" plain :disabled="!selectedIds.length" @click="onBatchDelete">
            <ArtSvgIcon icon="ri:delete-bin-line" class="mr-1" />
            批量删除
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
        @size-change="loadData"
        @current-change="loadData"
      />
    </div>
  </ElCard>
</template>

<script setup lang="ts">
  import { ref, computed, h } from 'vue'
  import {
    ElTag,
    ElButton,
    ElIcon,
    ElSpace,
    ElForm,
    ElFormItem,
    ElRow,
    ElCol,
    ElSelect,
    ElOption,
    ElDatePicker,
    ElInput
  } from 'element-plus'
  import { Filter } from '@element-plus/icons-vue'
  import { useDark } from '@vueuse/core'
  import ArtTable from '@/components/core/tables/art-table/index.vue'
  import ArtTableHeader from '@/components/core/tables/art-table-header/index.vue'
  import { useMarketPriceTab } from '../composables/useMarketPriceTab'
  import type { MarketPriceRecord } from '@/api/market/market-price'

  const isDark = useDark()
  const showFilters = ref(true)
  const selectedIds = ref<number[]>([])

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

  const handleSelectionChange = (selection: any[]) => {
    selectedIds.value = selection.map((item) => item.id)
  }

  const onBatchDelete = () => {
    handleBatchDelete(selectedIds.value)
  }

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
      label: '分类',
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

  const visibleColumns = computed(() => columnConfigs.value.filter((c: any) => c.visible !== false))
</script>

<style scoped>
  .art-table-card {
    height: 100%;
    display: flex;
    flex-direction: column;
    border: none;
  }

  :deep(.el-card__body) {
    padding: 16px;
    height: 100%;
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .filter-section {
    background-color: var(--el-fill-color-light);
    padding: 16px;
    border-radius: 8px;
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .dark-filter-theme .filter-section {
    background-color: var(--el-bg-color-overlay);
  }

  .filter-row {
    display: flex;
    flex-wrap: wrap;
    gap: 16px;
    align-items: flex-end;
  }

  .filter-item {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }

  .filter-label {
    font-size: 13px;
    color: var(--el-text-color-secondary);
    font-weight: 500;
  }

  .filter-input {
    width: 200px;
  }

  .filter-select {
    width: 160px;
  }

  .filter-date {
    width: 260px !important;
  }

  .filter-actions {
    display: flex;
    gap: 12px;
    margin-left: auto;
  }

  .table-container {
    flex: 1;
    min-height: 0;
    overflow: hidden;
  }

  .pagination-container {
    display: flex;
    justify-content: flex-end;
    padding-top: 16px;
    border-top: 1px solid var(--el-border-color-lighter);
  }

  .text-primary {
    color: var(--el-color-primary);
  }
  .text-danger {
    color: var(--el-color-danger);
  }
  .text-success {
    color: var(--el-color-success);
  }
  .text-info {
    color: var(--el-text-color-secondary);
  }
</style>
