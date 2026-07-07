<template>
  <div class="bh-results__badges">
    <span class="bh-results__badge" :class="hasEvalData ? 'badge-success' : 'badge-waiting'">
      {{ hasEvalData ? '数据就绪' : '等待回测/导入' }}
    </span>
    <span v-if="latestFailureReason" class="bh-results__badge badge-waiting">
      失败原因：{{ latestFailureReason }}
    </span>
    <el-button v-if="hasEvalData" size="small" type="primary" @click="emit('go-to-paper-trade')">
      <i class="ri-exchange-dollar-line"></i> 创建模拟账户
    </el-button>
    <el-button v-if="hasEvalData" size="small" type="warning" @click="emit('deploy-to-live')">
      <i class="ri-rocket-line"></i> 部署到实盘
    </el-button>
    <el-button
      v-if="hasEvalData"
      size="small"
      text
      type="primary"
      @click="emit('open-factor-workspace')"
    >
      <i class="ri-flash-light-line"></i> → AlphaLens / ens / 因子研究
    </el-button>
    <el-button v-if="hasEvalData" size="small" text type="primary" @click="emit('show-compare')">
      <i class="ri-git-branch-line"></i> 回测对比
    </el-button>
    <el-button
      v-if="hasEvalData"
      size="small"
      text
      type="success"
      @click="emit('add-to-compare')"
    >
      <i class="ri-add-circle-line"></i> 加入对比
    </el-button>
    <el-button
      v-if="hasEvalData"
      size="small"
      text
      type="primary"
      @click="emit('export-eval-data')"
    >
      <i class="ri-download-line"></i> 导出评价数据
    </el-button>
    <el-button
      v-if="hasEvalData"
      size="small"
      text
      type="primary"
      @click="emit('export-performance-report')"
    >
      <i class="ri-file-chart-line"></i> 导出绩效分析
    </el-button>
    <el-button
      v-if="hasAnyResult"
      size="small"
      text
      type="primary"
      @click="emit('export-full-analysis-report')"
    >
      <i class="ri-file-download-line"></i> 导出 JSON
    </el-button>
    <el-dropdown v-if="hasAnyResult" @command="(format) => emit('export-remote-report', format)">
      <el-button size="small" text type="primary">
        <i class="ri-file-chart-line"></i> 导出报告
      </el-button>
      <template #dropdown>
        <el-dropdown-menu>
          <el-dropdown-item command="html">HTML 报告</el-dropdown-item>
          <el-dropdown-item command="excel">Excel 报告</el-dropdown-item>
          <el-dropdown-item command="pdf">PDF 报告</el-dropdown-item>
        </el-dropdown-menu>
      </template>
    </el-dropdown>
  </div>
</template>

<script setup lang="ts">
  defineProps<{
    hasEvalData: boolean
    latestFailureReason: string | null
    hasAnyResult: boolean
  }>()

  const emit = defineEmits<{
    'go-to-paper-trade': []
    'deploy-to-live': []
    'open-factor-workspace': []
    'show-compare': []
    'add-to-compare': []
    'export-eval-data': []
    'export-performance-report': []
    'export-full-analysis-report': []
    'export-remote-report': [format: string]
  }>()
</script>
