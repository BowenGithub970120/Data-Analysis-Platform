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
            <ElFormItem label="产品分类">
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
            <ElFormItem label="发布时间">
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
          <ElButton v-if="hasExportPermission" v-ripple type="success" @click="handleExport">
            <ArtSvgIcon icon="ri:download-line" class="mr-1" />
            导出数据
          </ElButton>
          <ElButton v-ripple type="success" @click="openUploadDialog">
            <ArtSvgIcon icon="ri:upload-2-line" class="mr-1" />
            上传数据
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
        @selection-change="handleSelectionChange"
        @pagination:current-change="handlePageChange"
        @pagination:size-change="handleSizeChange"
        @sort-change="handleSortChange"
      />
    </div>
  </ElCard>

  <!-- 上传 Excel 导入数据 -->
  <ElDialog
    v-model="uploadDialogVisible"
    title="上传 Excel 导入数据"
    width="520px"
    :close-on-click-modal="false"
    align-center
    destroy-on-close
  >
    <ElForm label-width="90px">
      <ElFormItem label="数据来源">
        <ElSelectV2
          v-model="uploadSource"
          :options="uploadSourceOptions"
          placeholder="可选，缺省时使用 Excel 中已存在的「数据来源/来源/source_miniapp」列"
          clearable
          filterable
          style="width: 100%"
        />
      </ElFormItem>
      <ElFormItem label="Excel 文件">
        <ElUpload
          ref="uploadRef"
          :auto-upload="false"
          accept=".xlsx,.xls"
          :limit="1"
          :on-change="handleFileSelected"
          :on-exceed="handleFileExceed"
          drag
        >
          <div class="el-upload__text">
            <ArtSvgIcon icon="ri:upload-cloud-2-line" class="upload-icon" />
            <div>将文件拖到此处，或<em>点击上传</em></div>
            <div class="upload-hint">支持 .xlsx / .xls，最大 20MB</div>
          </div>
        </ElUpload>
      </ElFormItem>
      <ElFormItem label="说明">
        <div class="upload-tip">
          ① 第一行必须为表头（列名）；<br />
          ② 按列名匹配数据库字段（支持中英文/常用别名），缺失列留空；<br />
          ③ 重复数据将自动跳过。
        </div>
      </ElFormItem>
    </ElForm>
    <template #footer>
      <ElButton @click="uploadDialogVisible = false">取消</ElButton>
      <ElButton
        type="primary"
        :loading="uploadLoading"
        :disabled="!uploadFile"
        @click="submitUpload"
      >
        <ArtSvgIcon icon="ri:check-line" class="mr-1" />
        开始导入
      </ElButton>
    </template>
  </ElDialog>
</template>

<script setup lang="ts">
  // 审计#9批次3: 类型错误已修复
  import { ref, computed } from 'vue'
  import dayjs from 'dayjs'
  import { useButtonPermission } from '@/composables'
  import { useDataTab, type ColumnConfig } from '../composables/useDataTab'
  import { API_PREFIX } from '@/config/app.config'

  defineOptions({ name: 'WechatOATab' })

  const { hasPermission } = useButtonPermission()
  const hasExportPermission = computed(() => hasPermission('market-data:export'))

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
    currency: string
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

  // ---- API 调用 ----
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

    const res = await authFetch(`${API_PREFIX.CRAWLER_PROCESS}/wechat-oa-prices?${query}`)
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

  const sourceOptions = ref<{ label: string; value: string }[]>([])
  const categoryOptions = ref<{ label: string; value: string }[]>([])
  const originOptions = ref<{ label: string; value: string }[]>([])
  const factoryOptions = ref<{ label: string; value: string }[]>([])

  // ---- 列配置（按 Excel 实际列对应） ----
  // 日期放在数据来源后面
  const initialColumnConfigs: ColumnConfig[] = [
    { prop: 'selection', label: '', visible: true },
    { prop: 'index', label: '序号', visible: true },
    { prop: 'source_miniapp', label: '数据来源', visible: true },
    { prop: 'published_date', label: '日期', visible: true },
    { prop: 'product_category', label: '产品分类', visible: true },
    { prop: 'product_name', label: '产品名称', visible: true },
    { prop: 'origin', label: '产地', visible: true },
    { prop: 'part', label: '厂号', visible: true },
    { prop: 'feeding_mode', label: '饲养方式', visible: true },
    { prop: 'spec', label: '规格', visible: true },
    { prop: 'price_type', label: '供货类型', visible: true },
    { prop: 'price', label: '价格(元/吨)', visible: true },
    { prop: 'currency', label: '货币', visible: true },
    { prop: 'warehouse', label: '仓库', visible: true },
    { prop: 'brand', label: '等级', visible: true },
    { prop: 'remark', label: '备注', visible: false }
  ]

  const _sourceNameMap: Record<string, string> = {
    cokuai: '酷快',
    abagui: '阿巴圭'
  }

  const _miniappDisplay: Record<string, { category: string; currency: string; priceMul: number }> =
    {
      cokuai: { category: '牛产品', currency: 'RMB', priceMul: 1000 },
      abagui: { category: '自动', currency: 'RMB', priceMul: 1 }
    }

  const sortFieldMap: Record<string, string> = {
    index: '',
    source_miniapp: 'source_miniapp',
    product_category: 'product_category',
    product_name: 'product_name',
    origin: 'origin',
    part: 'part',
    price: 'price',
    feeding_mode: 'feeding_mode',
    spec: 'spec',
    price_type: 'price_type',
    warehouse: 'warehouse',
    brand: 'brand',
    currency: 'currency',
    remark: 'remark',
    published_date: 'published_date'
  }

  // ---- 查询参数构建 ----
  const buildQueryParams = (
    page: number,
    pageSize: number,
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    form: any,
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

  // ---- 自定义格式化（按 Excel 实际列，直接取 DB 值） ----
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const customFormatters: Record<string, (row: WechatPriceData, helpers: any) => any> = {
    source_miniapp: (row: WechatPriceData) => row.source_miniapp || '-',
    product_category: (row: WechatPriceData) => row.product_category || '-',
    product_name: (row: WechatPriceData) => row.product_name || '-',
    origin: (row: WechatPriceData) => row.origin || '-',
    part: (row: WechatPriceData) => row.part || '-',
    feeding_mode: (row: WechatPriceData) => row.feeding_mode || '-',
    spec: (row: WechatPriceData) => row.spec || '-',
    price_type: (row: WechatPriceData) => row.price_type || '-',
    price: (row: WechatPriceData) => {
      if (row.price === null || row.price === undefined) return '-'
      return row.price.toLocaleString()
    },
    warehouse: (row: WechatPriceData) => row.warehouse || '-',
    currency: (row: WechatPriceData) => row.currency || 'RMB',
    brand: (row: WechatPriceData) => row.brand || '-',
    remark: (row: WechatPriceData) => row.remark || '-',
    published_date: (row: WechatPriceData) => {
      return row.published_date ? dayjs(row.published_date).format('YYYY-MM-DD') : '-'
    }
  }

  // ---- useDataTab ----
  const {
    loading,
    searchKeyword,
    showFilters,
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
    handleSelectionChange,
    handleExport,
    onMountedHook
  } = useDataTab<WechatPriceData, ReturnType<typeof filterFormDefaults>, QueryParams>({
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 配置插槽函数赋值（鸭子类型边界）
    apiGetList: getWechatProducts as any,
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    apiBuildParams: buildQueryParams as any,
    filterFormDefaults,
    columnConfigs: initialColumnConfigs,
    exportFileName: '微信公众号价格数据',
    filterOptionsMap: {
      sources: 'sources',
      categories: 'categories',
      origins: 'origins',
      factories: 'factories'
    },
    filterLabelMap: {
      sources: '数据来源',
      categories: '产品分类',
      origins: '产地',
      factories: '厂号'
    },
    customFormatters,
    sortFieldMap,
    useSelectAll: false,
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    hasExportPermission: hasExportPermission as any,
    hasEditPermission: computed(() => false),
    exportMapper: (row: WechatPriceData, index: number) => ({
      序号: index + 1,
      数据来源: row.source_miniapp || '-',
      产品分类: row.product_category || '-',
      产品名称: row.product_name || '-',
      产地: row.origin || '-',
      厂号: row.part || '-',
      饲养方式: row.feeding_mode || '-',
      规格: row.spec || '-',
      供货类型: row.price_type || '-',
      '价格(元/吨)': row.price ? Math.round(row.price) : '-',
      货币: row.currency || 'RMB',
      仓库: row.warehouse || '-',
      等级: row.brand || '-',
      备注: row.remark || '-',
      日期: row.published_date ? dayjs(row.published_date).format('YYYY-MM-DD') : '-'
    })
  })

  // ---- 筛选选项标签 ----
  const activeFilterTags = computed(() => {
    const tags: { key: string; label: string; count: number }[] = []
    if (filterForm.value.sources.length > 0) {
      tags.push({ key: 'sources', label: '数据来源', count: filterForm.value.sources.length })
    }
    if (filterForm.value.categories.length > 0) {
      tags.push({ key: 'categories', label: '产品分类', count: filterForm.value.categories.length })
    }
    if (filterForm.value.origins.length > 0) {
      tags.push({ key: 'origins', label: '产地', count: filterForm.value.origins.length })
    }
    if (filterForm.value.factories.length > 0) {
      tags.push({ key: 'factories', label: '厂号', count: filterForm.value.factories.length })
    }
    if (filterForm.value.updateDateRange) {
      tags.push({ key: 'updateDateRange', label: '发布时间', count: 1 })
    }
    return tags
  })

  // Active filter count for header badge
  const activeFilterCount = computed(() => activeFilterTags.value.length)

  // ---- 加载筛选选项 ----
  async function loadFilterOptions() {
    const { authFetch } = await import('@/utils/http/auth-fetch')
    const res = await authFetch(`${API_PREFIX.CRAWLER_PROCESS}/wechat-oa-prices/distinct`)
    if (!res.ok) return
    const json = await res.json()
    const data = json.data || {}
    sourceOptions.value = (data.sources || []).map((v: string) => ({ label: v, value: v }))
    categoryOptions.value = (data.categories || []).map((v: string) => ({ label: v, value: v }))
    originOptions.value = (data.origins || []).map((v: string) => ({ label: v, value: v }))
    factoryOptions.value = (data.factories || []).map((v: string) => ({ label: v, value: v }))
  }

  onMountedHook()
  loadFilterOptions()

  // ---- 上传 Excel 导入数据 ----
  const uploadDialogVisible = ref(false)
  const uploadLoading = ref(false)
  const uploadFile = ref<File | null>(null)
  const uploadSource = ref<string>('')
  const uploadSourceOptions = [
    { label: '酷快', value: 'cokuai' },
    { label: '阿巴圭', value: 'abagui' }
  ]

  function openUploadDialog() {
    uploadFile.value = null
    uploadSource.value = ''
    uploadDialogVisible.value = true
  }

  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  function handleFileSelected(uploadFileObj: any) {
    uploadFile.value = uploadFileObj?.raw ?? null
  }

  function handleFileExceed() {
    ElMessage.warning('只能上传一个文件，请先移除已选文件')
  }

  async function submitUpload() {
    if (!uploadFile.value) {
      ElMessage.warning('请先选择 Excel 文件')
      return
    }
    uploadLoading.value = true
    try {
      const { authFetch } = await import('@/utils/http/auth-fetch')
      const form = new FormData()
      form.append('file', uploadFile.value)
      const params = new URLSearchParams()
      if (uploadSource.value) params.set('source', uploadSource.value)

      const url = `${API_PREFIX.CRAWLER_PROCESS}/wechat-oa-prices/import${params.toString() ? '?' + params.toString() : ''}`
      const res = await authFetch(url, {
        method: 'POST',
        body: form
      })

      if (!res.ok) {
        const text = await res.text().catch(() => '')
        throw new Error(text || `HTTP ${res.status}`)
      }

      const json = await res.json()
      const data = json.data ?? json
      const { inserted, skipped, failed, message, errors } = data
      const mapped: string[] = data.mapped_columns || []

      const errorHtml =
        errors && errors.length
          ? `<br/><br/><b>前 ${errors.length} 条错误：</b><br/>${errors
              // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
              .map((e: any) => `第 ${e.row} 行: ${e.error}`)
              .join('<br/>')}`
          : ''
      const mappedHtml = mapped.length ? `<br/><br/><b>已识别列：</b>${mapped.join('、')}` : ''

      await ElMessageBox.alert(
        `<div style="line-height:1.8">
            <b>${message || '导入完成'}</b>${mappedHtml}${errorHtml}
          </div>`,
        '导入结果',
        {
          dangerouslyUseHTMLString: true,
          confirmButtonText: '确定'
        }
      )

      ElMessage.success(`导入完成：新增 ${inserted} 条，跳过 ${skipped} 条，失败 ${failed ?? 0} 条`)

      uploadDialogVisible.value = false
      loadData()
    } catch (err: unknown) {
      console.error('上传导入失败:', err)
      const msg = (err as Error)?.message || String(err)
      ElMessage.error(`导入失败：${msg}`)
    } finally {
      uploadLoading.value = false
    }
  }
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
    padding-top: 12px;
    margin-top: 8px;
    border-top: 1px dashed #e4e7ed;
  }

  .filter-tags {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }

  .filter-actions {
    display: flex;
    gap: 8px;
  }

  .upload-icon {
    font-size: 48px;
    color: var(--el-color-primary);
  }

  .upload-hint {
    margin-top: 6px;
    font-size: 12px;
    color: var(--el-text-color-secondary);
  }

  .upload-tip {
    font-size: 12px;
    line-height: 1.7;
    color: var(--el-text-color-secondary);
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
