<template>
  <div class="field-config">
    <!-- 配置头部 -->
    <div class="mb-4 pb-4 border-b border-white/10">
      <h3 class="text-lg font-medium mb-3">
        <Database class="w-5 h-5 inline mr-2 text-primary" />
        {{ tableName }}
      </h3>
      <div class="flex gap-4">
        <el-input v-model="classNameInput" label="类名" placeholder="请输入类名" class="w-48" />
        <el-select v-model="templateTypeInput" placeholder="模板类型" class="w-40">
          <el-option label="FastAPI" value="fastapi" />
          <el-option label="Vue" value="vue" />
        </el-select>
        <el-button @click="handleSync">
          <RefreshCw class="w-4 h-4 mr-1" />
          同步字段
        </el-button>
      </div>
    </div>

    <!-- 字段列表 -->
    <el-table :data="localColumns" border>
      <el-table-column prop="column_name" label="字段名" width="180">
        <template #default="{ row }">
          <span class="font-mono text-sm">{{ row.column_name }}</span>
        </template>
      </el-table-column>
      <el-table-column prop="column_comment" label="说明" width="150">
        <template #default="{ row, $index }">
          <el-input v-model="row.column_comment" size="small" @change="updateColumn($index)" />
        </template>
      </el-table-column>
      <el-table-column prop="column_type" label="类型" width="120">
        <template #default="{ row }">
          <el-tag size="small" type="info">{{ row.column_type }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="前端字段名" width="150">
        <template #default="{ row, $index }">
          <el-input v-model="row.field_name" size="small" @change="updateColumn($index)" />
        </template>
      </el-table-column>
      <el-table-column label="表单类型" width="130">
        <template #default="{ row, $index }">
          <el-select v-model="row.form_type" size="small" @change="updateColumn($index)">
            <el-option label="输入框" value="input" />
            <el-option label="文本域" value="textarea" />
            <el-option label="下拉框" value="select" />
            <el-option label="日期" value="date" />
            <el-option label="日期时间" value="datetime" />
            <el-option label="数字" value="number" />
            <el-option label="开关" value="switch" />
          </el-select>
        </template>
      </el-table-column>
      <el-table-column label="查询类型" width="130">
        <template #default="{ row, $index }">
          <el-select v-model="row.query_type" size="small" @change="updateColumn($index)">
            <el-option label="精确" value="eq" />
            <el-option label="模糊" value="like" />
            <el-option label="范围" value="range" />
            <el-option label="无" value="" />
          </el-select>
        </template>
      </el-table-column>
      <el-table-column label="必填" width="70" align="center">
        <template #default="{ row, $index }">
          <el-checkbox v-model="row.required" @change="updateColumn($index)" />
        </template>
      </el-table-column>
      <el-table-column label="主键" width="70" align="center">
        <template #default="{ row }">
          <el-checkbox v-model="row.pk" disabled />
        </template>
      </el-table-column>
    </el-table>

    <!-- 底部按钮 -->
    <div class="mt-4 flex justify-between">
      <el-button @click="$emit('back')">上一步</el-button>
      <el-button type="primary" @click="handleNext">
        下一步：预览代码
        <ArrowRight class="w-4 h-4 ml-1" />
      </el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ref, watch, onMounted } from 'vue'
  import { Database, RefreshCw, ArrowRight } from 'lucide-vue-next'
  import { getColumnList, syncFields } from '@/api/system/code-generator'
  import type { ColumnInfo } from '@/api/system/code-generator'

  defineOptions({ name: 'FieldConfig' })

  const props = defineProps<{
    tableName: string
    columns: ColumnInfo[]
    className: string
  }>()

  const emit = defineEmits<{
    update: [columns: ColumnInfo[]]
    back: []
    next: [config: { columns: ColumnInfo[]; templateType: 'fastapi' | 'vue' }]
  }>()

  // 状态
  const loading = ref(false)
  const localColumns = ref<ColumnInfo[]>([])
  const classNameInput = ref('')
  const templateTypeInput = ref<'fastapi' | 'vue'>('fastapi')

  // 加载字段
  async function loadColumns() {
    loading.value = true
    try {
      const res = await getColumnList(props.tableName)
      if (res.code === 0 && res.data) {
        localColumns.value = (res.data as ColumnInfo[]).map((col: ColumnInfo) => ({
          ...col,
          field_name: toCamelCase(col.column_name),
          form_type: inferFormType(col.column_type),
          query_type: 'eq',
          required: isRequired(col.is_nullable as boolean | string),
          pk: isPrimaryKey(col.column_key)
        }))
      }
    } catch (e) {
      console.error('加载字段失败:', e)
    } finally {
      loading.value = false
    }
  }

  // 同步字段
  async function handleSync() {
    loading.value = true
    try {
      const res = await syncFields(props.tableName)
      if (res.code === 0 && res.data?.columns) {
        // 合并新字段
        const existingNames = new Set(localColumns.value.map((c: ColumnInfo) => c.column_name))
        const newCols = (res.data.columns as ColumnInfo[])
          .filter((col: ColumnInfo) => !existingNames.has(col.column_name))
          .map((col: ColumnInfo) => ({
            ...col,
            field_name: toCamelCase(col.column_name),
            form_type: inferFormType(col.column_type),
            query_type: 'eq',
            required: isRequired(col.is_nullable as boolean | string),
            pk: isPrimaryKey(col.column_key)
          }))
        localColumns.value = [...localColumns.value, ...newCols]
      }
    } catch (e) {
      console.error('同步字段失败:', e)
    } finally {
      loading.value = false
    }
  }

  // 更新字段
  function updateColumn(_index: number) {
    emit('update', localColumns.value)
  }

  // 下一步
  function handleNext() {
    emit('next', {
      columns: localColumns.value,
      templateType: templateTypeInput.value
    })
  }

  // 推断表单类型
  function inferFormType(columnType: string): string {
    const type = columnType.toLowerCase()
    if (
      type.includes('int') ||
      type.includes('decimal') ||
      type.includes('float') ||
      type.includes('double')
    ) {
      return 'number'
    }
    if (type.includes('date') && !type.includes('time')) return 'date'
    if (type.includes('time') || type.includes('datetime')) return 'datetime'
    if (type.includes('text') || type.includes('blob')) return 'textarea'
    if (type.includes('enum') || type.includes('set')) return 'select'
    return 'input'
  }

  // 判断是否必填
  function isRequired(nullable: boolean | string): boolean {
    return nullable === 'NO' || nullable === false
  }

  // 判断是否主键
  function isPrimaryKey(key: boolean | string | undefined): boolean {
    return key === 'PRI' || key === true
  }

  // 转换为驼峰命名
  function toCamelCase(str: string): string {
    return str
      .split('_')
      .map((p: string, i: number) => (i === 0 ? p : p.charAt(0).toUpperCase() + p.slice(1)))
      .join('')
  }

  // 监听类名变化
  watch(
    () => props.className,
    (val) => {
      classNameInput.value = val
    },
    { immediate: true }
  )

  // 监听外部 columns 变化
  watch(
    () => props.columns,
    (val) => {
      if (val.length > 0 && localColumns.value.length === 0) {
        localColumns.value = val
      }
    }
  )

  onMounted(() => {
    loadColumns()
  })
</script>
