<template>
  <div class="code-generator-page bg-bg-secondary text-text-primary p-6">
    <!-- 页面标题 -->
    <div class="mb-6">
      <h1 class="text-2xl font-bold mb-2">代码生成器</h1>
      <p class="text-text-muted text-sm">基于数据库表结构自动生成 FastAPI / Vue 代码</p>
    </div>

    <!-- 步骤指示器 -->
    <el-steps :active="currentStep" finish-status="success" class="mb-6">
      <el-step title="选择表" description="从数据库选择" />
      <el-step title="配置字段" description="设置字段属性" />
      <el-step title="预览生成" description="确认代码内容" />
      <el-step title="下载代码" description="获取生成结果" />
    </el-steps>

    <!-- 主内容区 -->
    <div class="glass-card p-6">
      <!-- Step 1: 选择表 -->
      <div v-show="currentStep === 0">
        <TableSelector @select="handleTableSelect" />
      </div>

      <!-- Step 2: 配置字段 -->
      <div v-show="currentStep === 1">
        <FieldConfig
          v-if="selectedTable"
          :table-name="selectedTable.table_name"
          :columns="columns"
          :class-name="className"
          @update="handleFieldUpdate"
          @back="currentStep = 0"
          @next="handleConfigNext"
        />
      </div>

      <!-- Step 3: 预览代码 -->
      <div v-show="currentStep === 2">
        <CodePreview
          v-if="selectedTable"
          :table-name="selectedTable.table_name"
          :template-type="templateType"
          @back="currentStep = 1"
          @next="handlePreviewNext"
        />
      </div>

      <!-- Step 4: 完成 -->
      <div v-show="currentStep === 3">
        <el-result icon="success" title="代码生成成功" sub-title="请在生成的目录下查看完整代码">
          <template #extra>
            <el-button type="primary" @click="handleReset">继续生成</el-button>
            <el-button @click="handleDownload">下载代码包</el-button>
          </template>
        </el-result>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ref, computed } from 'vue'
  import { ElMessage } from '@/utils/element'
  import TableSelector from './components/TableSelector.vue'
  import FieldConfig from './components/FieldConfig.vue'
  import CodePreview from './components/CodePreview.vue'
  import type { TableInfo, ColumnInfo } from '@/api/system/code-generator'

  defineOptions({ name: 'CodeGenerator' })

  // 状态
  const currentStep = ref(0)
  const selectedTable = ref<TableInfo | null>(null)
  const columns = ref<ColumnInfo[]>([])
  const templateType = ref<'fastapi' | 'vue'>('fastapi')

  // 计算类名
  const className = computed(() => {
    if (!selectedTable.value) return ''
    return selectedTable.value.table_name
      .split('_')
      .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
      .join('')
  })

  // 选择表
  function handleTableSelect(table: TableInfo) {
    selectedTable.value = table
    currentStep.value = 1
  }

  // 字段更新
  function handleFieldUpdate(newColumns: ColumnInfo[]) {
    columns.value = newColumns
  }

  // 配置下一步
  function handleConfigNext(config: { columns: ColumnInfo[]; templateType: 'fastapi' | 'vue' }) {
    columns.value = config.columns
    templateType.value = config.templateType
    currentStep.value = 2
  }

  // 预览下一步
  function handlePreviewNext() {
    currentStep.value = 3
  }

  // 重置
  function handleReset() {
    currentStep.value = 0
    selectedTable.value = null
    columns.value = []
  }

  // 下载
  async function handleDownload() {
    ElMessage.info('下载功能开发中...')
  }
</script>
