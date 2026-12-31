<template>
  <div class="bh-actions" aria-label="回测结果与下一步操作">
    <el-tooltip
      v-for="action in advanceActions"
      :key="action.command"
      :content="disabledReason"
      :disabled="canAdvance"
      placement="top"
    >
      <span class="bh-actions__tip-wrap">
        <el-button
          size="small"
          :type="action.command === 'go-to-forward' && isPrimary ? 'primary' : undefined"
          :class="{ 'is-action-disabled': !canAdvance }"
          :aria-disabled="!canAdvance"
          @click="onAdvance(action.command)"
        >
          {{ action.label }}
          <i v-if="action.command === 'go-to-forward'" class="ri-arrow-right-line"></i>
        </el-button>
      </span>
    </el-tooltip>

    <el-dropdown v-if="hasAnyResult" trigger="click" @command="onMoreCommand">
      <el-button size="small" text class="bh-actions__more">
        更多 <i class="ri-arrow-down-s-line"></i>
      </el-button>
      <template #dropdown>
        <el-dropdown-menu>
          <div class="bh-dropdown-group" role="presentation">探索与对比</div>
          <el-dropdown-item command="show-compare" :disabled="!hasEvalData"
            >回测对比</el-dropdown-item
          >
          <el-dropdown-item
            command="add-to-compare"
            :disabled="!hasEvalData || isBatch"
            :title="isBatch ? addToCompareHint : undefined"
          >
            加入对比
          </el-dropdown-item>
          <el-dropdown-item command="tearsheet" :disabled="!hasEvalData">
            Tear Sheet
          </el-dropdown-item>
          <el-dropdown-item command="open-factor-workspace" :disabled="!hasEvalData">
            因子研究工作区（AlphaLens / ens）
          </el-dropdown-item>

          <div class="bh-dropdown-group" role="presentation">导出数据</div>
          <el-dropdown-item command="export-eval-data" :disabled="!hasEvalData">
            导出评价数据
          </el-dropdown-item>
          <el-dropdown-item command="export-performance-report" :disabled="!hasEvalData">
            导出绩效分析
          </el-dropdown-item>
          <el-dropdown-item command="export-full-analysis-report">导出完整 JSON</el-dropdown-item>

          <div class="bh-dropdown-group" role="presentation">导出报告</div>
          <el-dropdown-item command="export-html">HTML 报告</el-dropdown-item>
          <el-dropdown-item command="export-excel">Excel 报告</el-dropdown-item>
          <el-dropdown-item command="export-pdf">PDF 报告</el-dropdown-item>
        </el-dropdown-menu>
      </template>
    </el-dropdown>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import { ElMessage } from '@/utils/element'
  import type { GateState } from '../composables/useBacktestGate'

  export type BacktestActionStatus =
    | 'wait'
    | 'cancelled'
    | 'failed'
    | 'pass'
    | 'warn'
    | 'fail'
    | 'batch'

  const props = defineProps<{
    hasEvalData: boolean
    hasAnyResult: boolean
    gate: GateState
    status: BacktestActionStatus
    disabledReason: string
    isBatch: boolean
    batchCount: number
    latestFailureReason: string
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

  type AdvanceAction = 'go-to-forward' | 'go-to-paper-trade' | 'deploy-to-live'

  // 按风险递进排列：前向测试 → 创建模拟账户 → 部署到实盘
  const advanceActions: Array<{ command: AdvanceAction; label: string }> = [
    { command: 'go-to-forward', label: '前向测试' },
    { command: 'go-to-paper-trade', label: '创建模拟账户' },
    { command: 'deploy-to-live', label: '部署到实盘' }
  ]

  const canAdvance = computed(() => !props.disabledReason)
  // PASS 且有净值/收益序列时，仅「前向测试」为全页唯一主色实心按钮
  const isPrimary = computed(() => props.status === 'pass' && props.hasEvalData && canAdvance.value)
  const addToCompareHint = computed(
    () => `批量结果含 ${props.batchCount} 个标的，请先『查看』聚焦单个标的`
  )

  const onAdvance = (command: AdvanceAction) => {
    if (!canAdvance.value) {
      ElMessage.info(props.disabledReason)
      return
    }
    switch (command) {
      case 'go-to-forward':
        emit('go-to-forward')
        break
      case 'go-to-paper-trade':
        emit('go-to-paper-trade')
        break
      case 'deploy-to-live':
        emit('deploy-to-live')
        break
    }
  }

  const evalOnlyCommands = new Set([
    'show-compare',
    'add-to-compare',
    'tearsheet',
    'open-factor-workspace',
    'export-eval-data',
    'export-performance-report'
  ])

  function onMoreCommand(command: string) {
    if (evalOnlyCommands.has(command) && !props.hasEvalData) return
    if (command === 'add-to-compare' && props.isBatch) return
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
    gap: var(--qa-space-3);
    align-items: center;
  }

  .bh-actions__tip-wrap {
    display: inline-flex;
  }

  .is-action-disabled {
    cursor: not-allowed;
    opacity: 0.55;
  }

  .bh-dropdown-group {
    padding: var(--qa-space-2) var(--qa-space-4);
    font-size: var(--qa-font-xs);
    font-weight: 700;
    line-height: 1.4;
    color: var(--qa-text-sub);
    cursor: default;
  }

  .bh-dropdown-group:not(:first-child) {
    margin-top: var(--qa-space-1);
    border-top: 1px solid var(--qa-border);
  }
</style>
