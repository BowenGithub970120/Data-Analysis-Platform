<template>
  <div class="bh-actions">
    <span v-if="latestFailureReason" class="bh-actions__failure">
      失败原因：{{ latestFailureReason }}
    </span>
    <el-button
      type="primary"
      size="small"
      :disabled="!hasEvalData || !gatePass"
      @click="emit('go-to-forward')"
    >
      前向测试 <i class="ri-arrow-right-line"></i>
    </el-button>
    <el-button
      size="small"
      :disabled="!hasEvalData || !gatePass"
      @click="emit('go-to-paper-trade')"
    >
      创建模拟账户
    </el-button>
    <el-button size="small" :disabled="!hasEvalData || !gatePass" @click="emit('deploy-to-live')">
      部署到实盘
    </el-button>
    <el-dropdown v-if="hasAnyResult" @command="onMoreCommand">
      <el-button size="small" text type="primary"
        >更多 <i class="ri-arrow-down-s-line"></i
      ></el-button>
      <template #dropdown>
        <el-dropdown-menu>
          <el-dropdown-item v-if="hasEvalData" command="open-factor-workspace">
            → AlphaLens / ens / 因子研究
          </el-dropdown-item>
          <el-dropdown-item v-if="hasEvalData" command="add-to-compare">加入对比</el-dropdown-item>
          <el-dropdown-item v-if="hasEvalData" command="show-compare">回测对比</el-dropdown-item>
          <el-dropdown-item command="tearsheet">Tear Sheet</el-dropdown-item>
          <el-dropdown-item v-if="hasEvalData" divided command="export-eval-data">
            导出评价数据
          </el-dropdown-item>
          <el-dropdown-item v-if="hasEvalData" command="export-performance-report">
            导出绩效分析
          </el-dropdown-item>
          <el-dropdown-item command="export-full-analysis-report">导出 JSON</el-dropdown-item>
          <el-dropdown-item divided command="export-html">HTML 报告</el-dropdown-item>
          <el-dropdown-item command="export-excel">Excel 报告</el-dropdown-item>
          <el-dropdown-item command="export-pdf">PDF 报告</el-dropdown-item>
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
    gatePass: boolean
  }>()

  const emit = defineEmits<{
    'go-to-forward': []
    'go-to-paper-trade': []
    'deploy-to-live': []
    'open-factor-workspace': []
    'show-compare': []
    'add-to-compare': []
    tearsheet: []
    'export-eval-data': []
    'export-performance-report': []
    'export-full-analysis-report': []
    'export-remote-report': [format: string]
  }>()

  function onMoreCommand(command: string) {
    if (command === 'export-html' || command === 'export-excel' || command === 'export-pdf') {
      emit('export-remote-report', command.replace('export-', ''))
      return
    }
    switch (command) {
      case 'open-factor-workspace':
        emit('open-factor-workspace')
        break
      case 'show-compare':
        emit('show-compare')
        break
      case 'add-to-compare':
        emit('add-to-compare')
        break
      case 'tearsheet':
        emit('tearsheet')
        break
      case 'export-eval-data':
        emit('export-eval-data')
        break
      case 'export-performance-report':
        emit('export-performance-report')
        break
      case 'export-full-analysis-report':
        emit('export-full-analysis-report')
        break
    }
  }
</script>

<style lang="scss" scoped>
  .bh-actions {
    display: flex;
    flex-wrap: wrap;
    gap: var(--qa-space-2);
    align-items: center;
  }

  .bh-actions__failure {
    font-size: 12px;
    color: var(--el-color-danger);
  }
</style>
