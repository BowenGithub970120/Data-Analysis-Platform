<template>
  <div class="base-data-table">
    <ArtTableHeader v-model:columns="columnChecks" :loading="loading" @refresh="getData">
      <template #left>
        <ElSpace wrap>
          <ElInput
            v-model="searchKeyword"
            placeholder="搜索..."
            clearable
            style="width: 200px"
            @clear="handleSearch"
            @keyup.enter="handleSearch"
          >
            <template #prefix>
              <ArtSvgIcon icon="ri:search-line" />
            </template>
          </ElInput>
          <ElButton v-ripple type="primary" plain @click="handleSearch">
            <ArtSvgIcon icon="ri:search-line" class="mr-1" />
            搜索
          </ElButton>
          <ElButton v-ripple v-auth="'data:basedata:add'" type="primary" plain @click="handleAdd"
            >新增</ElButton
          >
          <ElButton
            v-ripple
            v-auth="'data:basedata:export'"
            type="info"
            plain
            @click="handleExport"
          >
            <ArtSvgIcon icon="ri:download-line" class="mr-1" />
            导出数据
          </ElButton>
        </ElSpace>
      </template>
    </ArtTableHeader>

    <ArtTable
      ref="artTableRef"
      :row-key="getRowKey"
      :loading="loading"
      :data="tableData"
      :columns="tableColumns"
      table-layout="auto"
      :pagination="pagination"
      @pagination:size-change="handleSizeChange"
      @pagination:current-change="handleCurrentChange"
    />

    <!-- 编辑对话框 -->
    <ElDialog v-model="dialogVisible" :title="dialogTitle" width="600px" @close="handleDialogClose">
      <ElForm :model="formData" label-width="120px">
        <ElFormItem v-for="col in editableColumns" :key="col.prop" :label="col.label">
          <ElInputNumber
            v-if="col.type === 'number'"
            :model-value="formData[col.prop] as number | null | undefined"
            @update:model-value="(v: number | null | undefined) => formData[col.prop] = v"
            :precision="col.precision ?? 2"
            :controls="true"
            style="width: 100%"
          />
          <ElDatePicker
            v-else-if="col.type === 'date'"
            v-model="formData[col.prop]"
            type="date"
            :format="col.format || 'YYYY-MM-DD'"
            :value-format="col.format || 'YYYY-MM-DD'"
            style="width: 100%"
          />
          <ElDatePicker
            v-else-if="col.type === 'datetime'"
            v-model="formData[col.prop]"
            type="datetime"
            :format="col.format || 'YYYY-MM-DD HH:mm:ss'"
            :value-format="col.format || 'YYYY-MM-DD HH:mm:ss'"
            style="width: 100%"
          />
          <ElInput v-else v-model="formData[col.prop]" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="dialogVisible = false">取消</ElButton>
        <ElButton type="primary" @click="handleDialogConfirm">确定</ElButton>
      </template>
    </ElDialog>

    <!-- 导出对话框 -->
    <ElDialog v-model="exportDialogVisible" title="导出数据" width="500px">
      <ElForm label-width="100px">
        <ElFormItem label="导出格式">
          <ElRadioGroup v-model="exportFormat">
            <ElRadio value="excel">
              <ArtSvgIcon icon="ri:file-excel-2-line" class="mr-1" />
              Excel (.xlsx)
            </ElRadio>
            <ElRadio value="csv">
              <ArtSvgIcon icon="ri:file-text-line" class="mr-1" />
              CSV (.csv)
            </ElRadio>
          </ElRadioGroup>
        </ElFormItem>

        <ElFormItem label="数据范围">
          <ElRadioGroup v-model="exportRange">
            <ElRadio value="all">全部数据 (共 {{ pagination.total }} 条)</ElRadio>
            <ElRadio value="current">当前页数据 (共 {{ tableData.length }} 条)</ElRadio>
          </ElRadioGroup>
        </ElFormItem>
      </ElForm>

      <template #footer>
        <ElButton @click="exportDialogVisible = false">取消</ElButton>
        <ElButton type="primary" @click="handleExportConfirm">
          <ArtSvgIcon icon="ri:download-line" class="mr-1" />
          确认导出
        </ElButton>
      </template>
    </ElDialog>
  </div>
</template>

<script setup lang="tsx">
  import { ref, computed, h } from 'vue'
  import { useTable } from '@/hooks'
  import { fetchBaseData } from '@/api/other/data-center'
  import { authFetch } from '@/utils/http/auth-fetch'
  import { API_PREFIX } from '@/config/app.config'
  import ArtButtonTable from '@/components/core/forms/art-button-table/index.vue'
  import { ElMessageBox, ElMessage } from '@/utils/element'
  import type { ColumnOption } from '@/types'
  import type { Dayjs } from 'dayjs'
  import dayjs from 'dayjs'

  interface BaseColumn {
    prop: string
    label: string
    width?: number | string
    editable?: boolean
    type?: 'text' | 'number' | 'date' | 'datetime'
    precision?: number
    format?: string
  }

  interface TableRow {
    id?: string | number
    key?: string | number
    value?: string | number
    _index?: number
    _originalKey?: string | number
    [key: string]: unknown
  }

  type FormModelValue = string | number | null | undefined

  interface LoadDataParams {
    current?: number
    size?: number
  }

  interface BaseDataApiResponse {
    records?: TableRow[]
    data?: TableRow[]
    total?: number
  }

  interface LoadDataResult {
    records: TableRow[]
    total: number
    current: number
    size: number
  }

  interface Props {
    dataKey: string
    dataType: 'list' | 'dict'
    columns: BaseColumn[]
  }

  const props = defineProps<Props>()

  const artTableRef = ref<unknown>()
  const dialogVisible = ref(false)
  const dialogTitle = ref('新增')
  const formData = ref<Record<string, FormModelValue>>({})
  const editingIndex = ref(-1)
  const exportDialogVisible = ref(false)
  const exportFormat = ref<'excel' | 'csv'>('excel')
  const exportRange = ref<'all' | 'current'>('all')

  const editableColumns = computed<BaseColumn[]>(() => {
    return props.columns.filter(
      (col) => (col.prop !== 'key' && col.prop !== 'value') || col.editable
    )
  })

  const getRowKey = (row: TableRow) => {
    return String(row.id ?? row.key ?? row.value ?? row._index ?? '')
  }

  const searchKeyword = ref('')

  const {
    data: tableData,
    columns: tableColumns,
    columnChecks,
    loading,
    pagination,
    getData,
    handleSizeChange,
    handleCurrentChange
  } = useTable({
    core: {
      apiFn: (params: LoadDataParams) => loadData(params),
      immediate: false, // 优化：延迟加载，只在需要时才加载数据
      apiParams: {
        current: 1,
        size: 20
      },
      columnsFactory: (): ColumnOption<TableRow>[] => [
        { type: 'globalIndex', width: 60, label: '序号' },
        ...props.columns.map((col) => ({
          prop: col.prop,
          label: col.label,
          width: col.width,
          minWidth: col.width || 120,
          formatter: col.editable
            ? (row: TableRow) => {
                const value = row[col.prop]
                let displayValue: string | number = (value as string | number) ?? ''

                // 根据类型格式化显示
                if (col.type === 'number' && typeof value === 'number') {
                  const precision = col.precision ?? 2
                  displayValue = value.toFixed(precision)
                } else if (col.type === 'date' && value) {
                  const format = col.format || 'YYYY-MM-DD'
                  displayValue = dayjs(value as string | number | Date | Dayjs).format(format)
                } else if (col.type === 'datetime' && value) {
                  const format = col.format || 'YYYY-MM-DD HH:mm:ss'
                  displayValue = dayjs(value as string | number | Date | Dayjs).format(format)
                }

                return h('div', { class: 'editable-cell' }, [
                  h('span', String(displayValue)),
                  h('i', { class: 'el-icon-edit edit-icon' })
                ])
              }
            : undefined
        })),
        {
          prop: 'operation',
          label: '操作',
          width: 120,
          formatter: (row: TableRow) =>
            h('div', [
              h(ArtButtonTable, {
                type: 'edit',
                permission: 'data:basedata:edit',
                onClick: () => handleEdit(row, Number(row._index ?? -1))
              }),
              h(ArtButtonTable, {
                type: 'delete',
                permission: 'data:basedata:delete',
                onClick: () => handleDelete(row, Number(row._index ?? -1))
              })
            ])
        }
      ]
    }
  })

  const handleSearch = () => {
    getData()
  }

  async function loadData(params: LoadDataParams): Promise<LoadDataResult> {
    try {
      const { current = 1, size = 20 } = params || {}

      const res = (await fetchBaseData({
        dataKey: props.dataKey,
        current,
        size,
        search: searchKeyword.value
      })) as BaseDataApiResponse | TableRow[] | null

      // 兼容多种响应格式
      let records: TableRow[] = []
      let total = 0

      if (!res) {
        console.error('❌ API 返回空响应')
        ElMessage.error('服务器无响应，请检查后端服务')
        return { records: [], total: 0, current, size }
      }

      if (Array.isArray(res)) {
        records = res
        total = res.length
      } else if (res.records && Array.isArray(res.records)) {
        records = res.records
        total = res.total || res.records.length
      } else if (res.data && Array.isArray(res.data)) {
        records = res.data
        total = res.total || res.data.length
      } else {
        console.error('❌ API 返回数据格式错误:', res)
        ElMessage.error('数据格式错误，请检查后端服务')
        return { records: [], total: 0, current, size }
      }

      let list: TableRow[] = []
      if (props.dataType === 'list') {
        // list 类型（暂不支持，因为新数据库都是表结构）
        list = records.map((item: TableRow, index: number) => ({
          value:
            typeof item.value === 'string' || typeof item.value === 'number'
              ? item.value
              : String(item.value ?? ''),
          _index: (current - 1) * size + index
        }))
      } else {
        // dict 类型 - 直接使用返回的对象
        list = records.map((item: TableRow, index: number) => {
          return {
            ...item,
            _index: (current - 1) * size + index,
            _originalKey: item.id || item.key // 保存原始主键用于编辑和删除
          }
        })
      }

      return {
        records: list,
        total: total,
        current: current,
        size: size
      }
    } catch (error: unknown) {
      console.error('❌ 加载数据失败:', error)
      const message =
        error instanceof Error ? error.message : '加载数据失败，请确保后端服务已启动 (端口 8000)'
      ElMessage.error(message)
      return { records: [], total: 0, current: 1, size: 20 }
    }
  }

  const handleAdd = () => {
    dialogTitle.value = '新增'
    editingIndex.value = -1
    formData.value = {}

    // 初始化表单字段
    props.columns.forEach((col) => {
      if (col.prop !== 'operation') {
        formData.value[col.prop] = col.type === 'number' ? 0 : ''
      }
    })

    dialogVisible.value = true
  }

  const handleEdit = (row: TableRow, _index: number) => {
    dialogTitle.value = '编辑'
    editingIndex.value = Number(row._index ?? -1)
    formData.value = Object.fromEntries(
      Object.entries(row).map(([key, value]) => [
        key,
        typeof value === 'string' || typeof value === 'number' || value == null
          ? value
          : String(value)
      ])
    ) as Record<string, FormModelValue>
    dialogVisible.value = true
  }

  const handleDelete = async (row: TableRow, _index: number) => {
    try {
      await ElMessageBox.confirm('确定要删除该项吗？', '删除确认', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      })
      // 调用删除 API
      const delRes = await authFetch(`${API_PREFIX.BASE_DATA}/delete`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          dataKey: props.dataKey,
          key: props.dataType === 'list' ? row._index : row._originalKey || row.id || row.key
        })
      })
      if (!delRes.ok) {
        const errBody = await delRes.json().catch(() => ({}))
        throw new Error(errBody?.detail || '删除失败')
      }
      ElMessage.success('删除成功')
      await getData()
    } catch (error: unknown) {
      console.error('[base-data-table->errBody] error:', error)
      // 用户取消或删除失败，不做任何操作
    }
  }

  const handleDialogConfirm = async () => {
    try {
      if (props.dataType === 'list') {
        // 列表类型：只需要 value
        const value = formData.value.value
        if (!value) {
          ElMessage.warning('请填写完整信息')
          return
        }

        // 调用新增/编辑 API — 使用后端期望的 key/value 字段
        const response = await authFetch(`${API_PREFIX.BASE_DATA}/save-item`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            dataKey: props.dataKey,
            key: editingIndex.value >= 0 ? String(editingIndex.value) : String(value),
            value: { value: value }
          })
        })

        if (!response.ok) {
          const errBody = await response.json().catch(() => ({}))
          throw new Error(errBody?.detail || '保存失败')
        }
      } else {
        // 字典类型：需要 key 和其他字段
        const key =
          formData.value._originalKey ||
          formData.value.id ||
          formData.value.key ||
          Object.values(formData.value)[0]
        if (!key) {
          ElMessage.warning('请填写完整信息')
          return
        }

        // 构建值对象（包含所有字段，不排除任何字段）
        const valueObj: Record<string, unknown> = {}
        props.columns.forEach((col) => {
          if (col.prop !== 'operation' && formData.value[col.prop] !== undefined) {
            valueObj[col.prop] = formData.value[col.prop]
          }
        })

        // 调用新增/编辑 API
        const response = await authFetch(`${API_PREFIX.BASE_DATA}/save-item`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            dataKey: props.dataKey,
            key: key,
            value: valueObj
          })
        })

        if (!response.ok) {
          const errBody = await response.json().catch(() => ({}))
          throw new Error(errBody?.detail || '保存失败')
        }
      }

      ElMessage.success('保存成功')
      dialogVisible.value = false
      await getData()
    } catch (error: unknown) {
      console.error('保存失败:', error)
      const message = error instanceof Error ? error.message : '保存失败'
      ElMessage.error(message)
    }
  }

  const handleDialogClose = () => {
    formData.value = {}
    editingIndex.value = -1
  }

  const handleExport = () => {
    exportDialogVisible.value = true
  }

  const handleExportConfirm = async () => {
    try {
      const XLSX = await import('xlsx')

      // 确定要导出的数据
      const dataToExport = exportRange.value === 'all' ? tableData.value : tableData.value

      if (dataToExport.length === 0) {
        ElMessage.warning('没有数据可导出')
        return
      }

      // 格式化导出数据
      const exportData = dataToExport.map((item: TableRow, index: number) => {
        const row: Record<string, string | number> = { 序号: index + 1 }
        props.columns.forEach((col) => {
          if (col.prop !== 'operation') {
            row[col.label] = String(item[col.prop] ?? '')
          }
        })
        return row
      })

      // 创建工作表
      const ws = XLSX.utils.json_to_sheet(exportData)
      const wb = XLSX.utils.book_new()
      XLSX.utils.book_append_sheet(wb, ws, '数据')

      // 生成文件名
      const fileName = `${props.dataKey}_${dayjs().format('YYYYMMDD_HHmmss')}`

      // 导出文件
      if (exportFormat.value === 'excel') {
        XLSX.writeFile(wb, `${fileName}.xlsx`)
      } else {
        XLSX.writeFile(wb, `${fileName}.csv`)
      }

      ElMessage.success(`成功导出 ${dataToExport.length} 条数据`)
      exportDialogVisible.value = false
    } catch (error) {
      console.error('导出失败:', error)
      ElMessage.error('导出失败')
    }
  }

  // 优化：只在 dataKey 变化时才重新加载数据
  watch(
    () => props.dataKey,
    () => {
      getData()
    },
    { immediate: true }
  ) // immediate: true 确保首次加载
</script>

<style scoped lang="scss">
  .base-data-table {
    display: flex;
    flex-direction: column;
    height: 100%;

    :deep(.art-table) {
      flex: 1;

      .el-table {
        width: 100% !important;
      }
    }
  }

  .editable-cell {
    display: flex;
    align-items: center;
    justify-content: space-between;
    cursor: pointer;

    &:hover {
      .edit-icon {
        opacity: 1;
      }
    }

    .edit-icon {
      margin-left: 8px;
      color: var(--el-color-primary);
      opacity: 0;
      transition: opacity 0.3s;
    }
  }
</style>
