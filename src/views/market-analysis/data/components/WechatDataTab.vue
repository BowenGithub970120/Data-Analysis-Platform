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
      <ElForm :model="filterForm" label-width="70px" class="filter-form">
        <ElRow :gutter="20">
          <ElCol :span="6">
            <ElFormItem label="数据来源">
              <ElSelectV2
                v-model="(filterForm as any).sources"
                :options="sourceOptions"
                placeholder="请选择"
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
            <ElFormItem label="部位">
              <ElSelectV2
                v-model="(filterForm as any).categories"
                :options="categoryOptions"
                placeholder="请选择"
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
            <ElFormItem label="产地">
              <ElSelectV2
                v-model="(filterForm as any).origins"
                :options="originOptions"
                placeholder="请选择"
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
            <ElFormItem label="厂号">
              <ElSelectV2
                v-model="(filterForm as any).factories"
                :options="factoryOptions"
                placeholder="请选择"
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
        </ElRow>
        <ElRow :gutter="20">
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
              v-for="field in activeFilterTags"
              :key="field.key"
              type="info"
              size="small"
              closable
              @close="clearField(field.key)"
            >
              {{ field.label }}: {{ field.count }} 项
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
        </ElSpace>
      </template>
      <template #right>
        <div class="search-container">
          <ElInput
            v-model="searchKeyword"
            placeholder="搜索产品名称、产地..."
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
        @pagination:current-change="handlePageChange"
        @pagination:size-change="handleSizeChange"
        @sort-change="handleSortChange"
      />
    </div>
  </ElCard>
</template>

<script setup lang="ts">
  // @ts-nocheck
  import { ref, computed } from 'vue'
  import dayjs from 'dayjs'
  import { useDataTab, type ColumnConfig } from '../composables/useDataTab'

  defineOptions({ name: 'WechatDataTab' })

  // ---- 数据接口 ----
  interface WechatPriceData {
    id: number
    source_miniapp: string
    product_name: string
    product_category: string
    origin: string
    part: string
    price: number | null
    price_unit: string
    price_type: string
    quantity: string
    quantity_unit: string
    published_date: string
    article_url: string
    article_title: string
    created_at: string
    feeding_mode: string
    spec: string
    warehouse: string
    brand: string
    remark: string
  }

  interface QueryParams {
    page: number
    page_size: number
    keyword?: string
    sources?: string
    categories?: string
    origins?: string
    factories?: string
    date_from?: string
    date_to?: string
    sort_by?: string
    sort_order?: string
  }

  // ---- API 调用（Mock，后续接后端） ----
  async function getWechatProducts(
    params: QueryParams
  ): Promise<{ data: WechatPriceData[]; total: number }> {
    const { authFetch } = await import('@/utils/http/auth-fetch')
    const query = new URLSearchParams()
    query.set('page', String(params.page))
    query.set('page_size', String(params.page_size))
    if (params.keyword) query.set('keyword', params.keyword)
    if (params.sources) query.set('sources', params.sources)
    if (params.categories) query.set('categories', params.categories)
    if (params.origins) query.set('origins', params.origins)
    if (params.factories) query.set('factories', params.factories)
    if (params.date_from) query.set('date_from', params.date_from)
    if (params.date_to) query.set('date_to', params.date_to)
    if (params.sort_by) query.set('sort_by', params.sort_by)
    if (params.sort_order) query.set('sort_order', params.sort_order)

    const res = await authFetch(`/api/v1/crawler/process/wechat-prices?${query}`)
    if (!res.ok) throw new Error('获取数据失败')
    const json = await res.json()
    return { data: json.data?.list ?? [], total: json.data?.total ?? 0 }
  }

  // ---- 筛选表单 ----
  const filterFormDefaults = () => ({
    sources: [] as string[],
    categories: [] as string[],
    origins: [] as string[],
    factories: [] as string[],
    updateDateRange: null as [string, string] | null
  })

  const sourceOptions = ref([
    { label: '酷快', value: 'cokuai' },
    { label: '阿巴圭', value: 'abagui' }
  ])
  const categoryOptions = ref<{ label: string; value: string }[]>([])
  const originOptions = ref<{ label: string; value: string }[]>([])
  const factoryOptions = ref<{ label: string; value: string }[]>([])

  // ---- 列配置 ----
  const initialColumnConfigs: ColumnConfig[] = [
    { prop: 'index', label: '序号', visible: true },
    { prop: 'source_miniapp', label: '数据来源', visible: true },
    { prop: 'product_category_fixed', label: '产品分类', visible: true },
    { prop: 'product_category', label: '部位', visible: true },
    { prop: 'origin', label: '产地', visible: true },
    { prop: 'part', label: '厂号', visible: true },
    { prop: 'price', label: '价格(元/吨)', visible: true },
    { prop: 'currency', label: '货币类型', visible: true },
    { prop: 'quantity', label: '数量', visible: true },
    { prop: 'feeding_mode', label: '饲养方式', visible: false },
    { prop: 'spec', label: '规格', visible: false },
    { prop: 'warehouse', label: '仓库', visible: false },
    { prop: 'brand', label: '品牌', visible: false },
    { prop: 'remark', label: '备注', visible: false },
    { prop: 'published_date', label: '发布时间', visible: true }
  ]

  const sourceNameMap: Record<string, string> = {
    cokuai: '酷快',
    abagui: '阿巴圭'
  }

  // 每个小程序的显示配置（新增小程序只加这里）
  const miniappDisplay: Record<string, { category: string; currency: string; priceMul: number }> = {
    cokuai: { category: '牛产品', currency: 'RMB', priceMul: 1000 },
    abagui: { category: '自动', currency: 'RMB', priceMul: 1 }
  }

  const sortFieldMap: Record<string, string> = {
    index: '',
    source_miniapp: 'source_miniapp',
    product_category_fixed: '',
    product_category: 'product_category',
    origin: 'origin',
    part: 'part',
    price: 'price',
    currency: '',
    quantity: 'quantity',
    feeding_mode: 'feeding_mode',
    spec: 'spec',
    warehouse: 'warehouse',
    brand: 'brand',
    remark: 'remark',
    published_date: 'published_date'
  }

  // ---- 查询参数构建 ----
  const buildQueryParams = (
    page: number,
    pageSize: number,
    form: ReturnType<typeof filterFormDefaults>,
    keyword: string,
    sort: { prop: string; order: string }
  ): QueryParams => ({
    page,
    page_size: pageSize,
    keyword: keyword || undefined,
    sources: form.sources.length > 0 ? form.sources.join(',') : undefined,
    categories: form.categories.length > 0 ? form.categories.join(',') : undefined,
    origins: form.origins.length > 0 ? form.origins.join(',') : undefined,
    factories: form.factories.length > 0 ? form.factories.join(',') : undefined,
    date_from: form.updateDateRange?.[0],
    date_to: form.updateDateRange?.[1],
    sort_by: sort.prop ? (sortFieldMap[sort.prop] ?? sort.prop) : undefined,
    sort_order:
      sort.order === 'ascending' ? 'asc' : sort.order === 'descending' ? 'desc' : undefined
  })

  // ---- 自定义格式化 ----
  const customFormatters: Record<string, (row: WechatPriceData, helpers: any) => any> = {
    source_miniapp: (row: WechatPriceData) =>
      sourceNameMap[row.source_miniapp] || row.source_miniapp || '-',
    product_category_fixed: (row: WechatPriceData) => {
      // 阿巴圭: product_category 存的是部位(position)，从部位反推产品分类
      if (row.source_miniapp === 'abagui') {
        const pos = (row as any).product_category || ''
        if (pos.includes('羊')) return '羊产品'
        if (pos.includes('猪')) return '猪产品'
        return '牛产品'
      }
      return miniappDisplay[row.source_miniapp]?.category || '—'
    },
    price: (row: WechatPriceData) => {
      if (row.price === null || row.price === undefined) return '-'
      const mul = miniappDisplay[row.source_miniapp]?.priceMul || 1
      return (row.price * mul).toLocaleString()
    },
    currency: (row: WechatPriceData) => miniappDisplay[row.source_miniapp]?.currency || '—',
    quantity: (row: WechatPriceData) => {
      if (!row.quantity) return '-'
      return `${row.quantity} ${row.quantity_unit || ''}`
    },
    published_date: (row: WechatPriceData) => {
      return row.published_date ? dayjs(row.published_date).format('YYYY-MM-DD') : '-'
    },
    feeding_mode: (row: WechatPriceData) => row.feeding_mode || '-',
    spec: (row: WechatPriceData) => row.spec || '-',
    warehouse: (row: WechatPriceData) => row.warehouse || '-',
    brand: (row: WechatPriceData) => row.brand || '-',
    remark: (row: WechatPriceData) => row.remark || '-'
  }

  // ---- 筛选选项标签 ----
  const activeFilterTags = computed(() => {
    const tags: { key: string; label: string; count: number }[] = []
    if (filterForm.value.sources.length > 0) {
      tags.push({ key: 'sources', label: '数据来源', count: filterForm.value.sources.length })
    }
    if (filterForm.value.categories.length > 0) {
      tags.push({ key: 'categories', label: '部位', count: filterForm.value.categories.length })
    }
    if (filterForm.value.origins.length > 0) {
      tags.push({ key: 'origins', label: '产地', count: filterForm.value.origins.length })
    }
    if (filterForm.value.factories.length > 0) {
      tags.push({ key: 'factories', label: '厂号', count: filterForm.value.factories.length })
    }
    if (filterForm.value.updateDateRange) {
      tags.push({ key: 'updateDateRange', label: '更新时间', count: 1 })
    }
    return tags
  })

  // Active filter count for header badge
  const activeFilterCount = computed(() => activeFilterTags.value.length)

  // 加载筛选选项
  async function loadFilterOptions() {
    const { authFetch } = await import('@/utils/http/auth-fetch')
    const res = await authFetch('/api/v1/crawler/process/wechat-prices/distinct')
    if (!res.ok) return
    const json = await res.json()
    const data = json.data || {}
    categoryOptions.value = (data.categories || []).map((v: string) => ({ label: v, value: v }))
    originOptions.value = (data.origins || []).map((v: string) => ({ label: v, value: v }))
    factoryOptions.value = (data.factories || []).map((v: string) => ({ label: v, value: v }))
  }

  // ---- useDataTab ----
  const {
    loading,
    searchKeyword,
    showFilters,
    sortConfig,
    filterForm,
    columnConfigs,
    pagination,
    isDark,
    paginatedData,
    visibleColumns,
    loadData,
    handleSearch,
    applyFilters,
    resetFilters,
    clearField,
    handlePageChange,
    handleSizeChange,
    handleSortChange,
    onMountedHook
  } = useDataTab<WechatPriceData, ReturnType<typeof filterFormDefaults>, QueryParams>({
    apiGetList: getWechatProducts as any,
    apiBuildParams: buildQueryParams as any,
    filterFormDefaults,
    columnConfigs: initialColumnConfigs,
    exportFileName: '小程序价格数据',
    filterOptionsMap: {
      sources: 'sources',
      categories: 'categories',
      origins: 'origins',
      factories: 'factories'
    },
    filterLabelMap: {
      sources: '数据来源',
      categories: '部位',
      origins: '产地',
      factories: '厂号'
    },
    customFormatters,
    sortFieldMap,
    useSelectAll: false,
    hasExportPermission: ref(false),
    hasEditPermission: ref(false),
    exportMapper: (row: WechatPriceData, index: number) => {
      const cfg = miniappDisplay[row.source_miniapp] || {
        category: '—',
        currency: '—',
        priceMul: 1
      }
      return {
        序号: index + 1,
        数据来源: sourceNameMap[row.source_miniapp] || row.source_miniapp,
        产品分类: cfg.category,
        部位: row.product_category || '-',
        产地: row.origin || '-',
        厂号: row.part || '-',
        '价格(元/吨)': row.price ? Math.round(row.price * cfg.priceMul) : '-',
        货币类型: cfg.currency,
        数量: row.quantity ? `${row.quantity} ${row.quantity_unit || ''}` : '-',
        饲养方式: row.feeding_mode || '-',
        规格: row.spec || '-',
        仓库: row.warehouse || '-',
        品牌: row.brand || '-',
        备注: row.remark || '-',
        发布时间: row.published_date ? dayjs(row.published_date).format('YYYY-MM-DD') : '-'
      }
    }
  })

  onMountedHook()
  loadFilterOptions()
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

    :deep(.el-select-v2) {
      width: 100%;
    }

    :deep(.el-select-v2__wrapper) {
      border: 1px solid #dcdfe6;
      border-radius: 6px;
      box-shadow: 0 1px 4px rgb(0 0 0 / 4%);
      transition: all 0.25s ease;
    }

    :deep(.el-select-v2__wrapper:hover) {
      border-color: #a0cfff;
      box-shadow: 0 2px 8px rgb(64 158 255 / 8%);
    }

    :deep(.el-select-v2.is-focus .el-select-v2__wrapper) {
      border-color: #409eff;
      box-shadow: 0 0 0 3px rgb(64 158 255 / 10%);
    }

    :deep(.el-select-v2__selected-item) {
      padding: 0 6px;
      font-size: 12px;
      color: #fff;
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

    .filter-actions-bar {
      border-top-color: rgb(255 255 255 / 6%);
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
  }
</style>
