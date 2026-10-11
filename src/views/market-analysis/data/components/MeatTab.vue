<template>
  <ElCard class="art-table-card" shadow="never" :class="{ 'dark-filter-theme': isDark }">
    <!-- 高级筛选 -->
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
            <ArtSvgIcon icon="ri:download-line" class="mr-1" />导出数据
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
            placeholder="搜索国家、产品名称..."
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
        :pagination="paginationState"
        @selection-change="handleSelectionChange"
        @pagination:current-change="handlePageChange"
        @pagination:size-change="handleSizeChange"
      />
    </div>
  </ElCard>
</template>

<script setup lang="ts">
  // 审计#9批次3: 类型错误已修复
  import { ref, reactive, computed, onMounted } from 'vue'
  import { useButtonPermission } from '@/composables'
  import { useSettingStore } from '@/store/modules/setting'
  import { ElMessage, ElMessageBox } from '@/utils/element'
  import ArtSvgIcon from '@/components/core/base/art-svg-icon/index.vue'
  import {
    getMeatMonitorEnterprises,
    getMeatMonitorFilterOptions,
    deleteMeatMonitorEnterprises
  } from '@/api/beef/beef-cattle'

  defineOptions({ name: 'MeatTab' })

  const settingStore = useSettingStore()
  const isDark = computed(() => settingStore.isDark)

  // ── 本地类型 ────────────────────────────────────────────────────────────────
  interface MonitorEnterprise {
    id?: number | string
    source?: string
    status?: string
    old_status?: string
    enterprise_name?: string
    register_no?: string
    country?: string
    product_types?: string
    product_category?: string
    note?: string
    [key: string]: unknown
  }

  // ── 权限 ────────────────────────────────────────────────────────────────────
  const { hasPermission } = useButtonPermission()
  const hasEditPermission = computed(
    () => hasPermission('market-data:edit') || hasPermission('market-data:delete')
  )
  const hasExportPermission = computed(() => hasPermission('market-data:export'))

  // ── 状态 ────────────────────────────────────────────────────────────────────
  const loading = ref(false)
  const showFilters = ref(false)
  const searchKeyword = ref('')
  const selectedRows = ref<MonitorEnterprise[]>([])
  const allData = ref<MonitorEnterprise[]>([])
  const lastUpdate = ref('-')

  // ── 列配置（仅定义元数据，最终渲染列由 visibleColumns computed 组装）───────
  const columnConfigs = ref([
    { prop: 'selection', label: '选择', visible: true },
    { prop: 'index', label: '序号', visible: true },
    { prop: 'country', label: '国家和地区', visible: true },
    { prop: 'product_category', label: '产品分类', visible: true },
    { prop: 'product_types', label: '产品名称', visible: true },
    { prop: 'old_status', label: '原状态', visible: true },
    { prop: 'status', label: '新状态', visible: true },
    { prop: 'note', label: '备注', visible: true }
  ])

  // ── 组装 ArtTable 渲染列（对齐 useDataTab 的 visibleColumns 模式）─────────
  const visibleColumns = computed(() =>
    columnConfigs.value
      .filter((c) => c.visible)
      .map((col) => {
        if (col.prop === 'selection') return { type: 'selection' as const, width: 55 }
        if (col.prop === 'index') return { type: 'globalIndex' as const, label: '序号', width: 60 }

        // country 列需要 enterprise_name 回退（对齐旧 customs-database）
        const specialFormatters: Record<string, (row: MonitorEnterprise) => string> = {
          country: (row) => row.country || row.enterprise_name || '-'
        }

        if (specialFormatters[col.prop]) {
          return {
            prop: col.prop,
            label: col.label,
            minWidth: 120,
            formatter: (row: Record<string, unknown>) =>
              specialFormatters[col.prop](row as unknown as MonitorEnterprise)
          }
        }

        return {
          prop: col.prop,
          label: col.label,
          minWidth: 120,
          formatter: (row: Record<string, unknown>) => {
            const value = (row as Record<string, unknown>)[col.prop]
            return value === null || value === undefined || value === '' ? '-' : String(value)
          }
        }
      })
  )

  // ── 筛选字段 ───────────────────────────────────────────────────────────────
  const filterOptions = reactive<Record<string, string[]>>({
    country: [],
    product_category: [],
    product_types: [],
    status: [],
    note: []
  })

  const filterForm = reactive<Record<string, string[]>>({
    country: [],
    product_category: [],
    product_types: [],
    status: [],
    note: []
  })

  const activeFilterFields = computed(() => [
    {
      key: 'country',
      label: '国家',
      optionsForSelect: computed(() => filterOptions.country.map((v) => ({ label: v, value: v })))
    },
    {
      key: 'product_category',
      label: '产品分类',
      optionsForSelect: computed(() =>
        filterOptions.product_category.map((v) => ({ label: v, value: v }))
      )
    },
    {
      key: 'product_types',
      label: '产品名称',
      optionsForSelect: computed(() =>
        filterOptions.product_types.map((v) => ({ label: v, value: v }))
      )
    },
    {
      key: 'status',
      label: '状态',
      optionsForSelect: computed(() => filterOptions.status.map((v) => ({ label: v, value: v })))
    },
    {
      key: 'note',
      label: '备注',
      optionsForSelect: computed(() => filterOptions.note.map((v) => ({ label: v, value: v })))
    }
  ])

  // ── 分页 ───────────────────────────────────────────────────────────────────
  const paginationState = reactive({
    current: 1,
    size: 50,
    total: 0,
    pageSizes: [20, 50, 100, 200]
  })

  // Active filter count for header badge
  const activeFilterCount = computed(() => {
    let count = 0
    for (const [_key, values] of Object.entries(filterForm)) {
      if (values.length > 0) count++
    }
    return count
  })

  // ── 数据处理 ───────────────────────────────────────────────────────────────
  const filteredData = computed(() => {
    let data = allData.value

    if (searchKeyword.value) {
      const kw = searchKeyword.value.toLowerCase()
      data = data.filter(
        (e) =>
          (e.country || '').toLowerCase().includes(kw) ||
          (e.enterprise_name || '').toLowerCase().includes(kw) ||
          (e.product_types || '').toLowerCase().includes(kw) ||
          (e.note || '').toLowerCase().includes(kw)
      )
    }

    for (const [key, values] of Object.entries(filterForm)) {
      if (!values.length) continue
      data = data.filter((e) => {
        if (key === 'country') {
          const country = e.country || e.enterprise_name || ''
          return values.includes(country)
        }
        return values.includes((e as Record<string, string>)[key] || '')
      })
    }

    return data
  })

  const paginatedData = computed(() => {
    const start = (paginationState.current - 1) * paginationState.size
    return filteredData.value.slice(start, start + paginationState.size)
  })

  // ── 加载数据 ───────────────────────────────────────────────────────────────
  async function loadData() {
    loading.value = true
    try {
      const [dataRes, filterRes] = await Promise.all([
        getMeatMonitorEnterprises(),
        getMeatMonitorFilterOptions()
      ])

      if (dataRes.code === 200) {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const d = (dataRes.data as Record<string, any>) || {}
        allData.value = d.enterprises || []
        lastUpdate.value = d.stats?.last_update || '-'
      }

      if (filterRes.code === 200) {
        const f = (filterRes.data as Record<string, string[]>) || {}
        Object.assign(filterOptions, {
          country: f.country || [],
          product_category: f.product_category || [],
          product_types: f.product_types || [],
          status: f.status || [],
          note: f.note || []
        })
      }

      paginationState.total = filteredData.value.length
    } catch (e: unknown) {
      ElMessage.error((e as Error)?.message || '加载数据失败')
    } finally {
      loading.value = false
    }
  }

  // ── 事件处理 ───────────────────────────────────────────────────────────────
  function handleSearch() {
    paginationState.current = 1
  }

  function applyFilters() {
    paginationState.current = 1
  }

  function clearField(key: string) {
    filterForm[key] = []
  }

  function resetFilters() {
    for (const key of Object.keys(filterForm)) {
      filterForm[key] = []
    }
    paginationState.current = 1
  }

  function handleSelectionChange(rows: unknown[]) {
    selectedRows.value = rows as MonitorEnterprise[]
  }

  function handlePageChange(page: number) {
    paginationState.current = page
  }

  function handleSizeChange(size: number) {
    paginationState.size = size
    paginationState.current = 1
  }

  function handleExport() {
    const rows = filteredData.value
    if (!rows.length) {
      ElMessage.warning('当前没有可导出的数据')
      return
    }
    const headers = ['序号', '国家和地区', '产品分类', '产品名称', '原状态', '新状态', '备注']
    const csvRows = rows.map((row, i) =>
      [
        String(i + 1),
        row.country || row.enterprise_name || '-',
        row.product_category || '-',
        row.product_types || '-',
        row.old_status || '-',
        row.status || '-',
        row.note || '-'
      ]
        .map((v) =>
          v.includes(',') || v.includes('"') || v.includes('\n') ? `"${v.replace(/"/g, '""')}"` : v
        )
        .join(',')
    )
    const csv = '\uFEFF' + [headers.join(','), ...csvRows].join('\n')
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `输华肉类产品名单_${new Date().toISOString().slice(0, 10)}.csv`
    a.click()
    URL.revokeObjectURL(url)
    ElMessage.success(`导出成功，共 ${rows.length} 条`)
  }

  async function handleBatchDelete() {
    if (!selectedRows.value.length) return
    try {
      await ElMessageBox.confirm(
        `确定删除选中的 ${selectedRows.value.length} 条记录？此操作不可撤销。`,
        '批量删除',
        { confirmButtonText: '确认删除', cancelButtonText: '取消', type: 'warning' }
      )
      const ids = selectedRows.value
        .map((r) => r.id)
        .filter((v): v is number | string => v !== undefined && v !== null)
      const res = await deleteMeatMonitorEnterprises(ids)
      if (res.code === 200) {
        ElMessage.success('删除成功')
        selectedRows.value = []
        await loadData()
      } else {
        ElMessage.error(res.message || '删除失败')
      }
    } catch (error: unknown) {
      console.error('[MeatTab->res] error:', error)
      // user cancelled
    }
  }

  onMounted(() => {
    loadData()
  })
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

  .table-container {
    flex: 1;
    min-height: 0;
    overflow: hidden;

    :deep(.art-table) {
      height: 100%;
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

      :deep(.el-select-v2__wrapper),
      :deep(.el-input__wrapper) {
        background: rgb(15 23 42 / 75%);
        border-color: rgb(148 163 184 / 18%);
      }
    }

    .filter-actions-bar {
      border-top-color: rgb(255 255 255 / 6%);
    }
  }
</style>
