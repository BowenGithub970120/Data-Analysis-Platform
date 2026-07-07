<template>
  <el-drawer
    :model-value="showRunHistory"
    title="历史记录"
    size="400px"
    @update:model-value="$emit('update:showRunHistory', $event)"
  >
    <el-tabs
      :model-value="historyTab"
      @update:model-value="$emit('update:historyTab', $event as string)"
    >
      <el-tab-pane label="工作流列表" name="workflows">
        <QuantEmptyState
          v-if="workflowList.length === 0"
          type="history"
          title="暂无工作流记录"
        />
        <div v-else class="wf-history-list">
          <div
            v-for="wf in workflowList"
            :key="wf.id as string"
            class="wf-history-item"
            :class="{ 'is-active': currentWorkflowId === wf.id }"
            @click="$emit('load-workflow', wf)"
          >
            <div class="wf-history-item__header">
              <strong>{{ (wf.name as string) || '未命名工作流' }}</strong>
              <div style="display: flex; gap: 4px; align-items: center">
                <el-tag
                  v-if="wf.status"
                  :type="helpers.runStatusTagType(wf.status as WorkflowRunStatus) as any"
                  size="small"
                >
                  {{ helpers.runStatusLabel(wf.status as WorkflowRunStatus) }}
                </el-tag>
                <el-button
                  size="small"
                  text
                  type="primary"
                  title="复制"
                  @click.stop="$emit('copy-workflow', wf.id as string)"
                >
                  <i class="ri-file-copy-line"></i>
                </el-button>
              </div>
            </div>
            <div class="wf-history-item__meta">
              <span>{{
                helpers.formatQuantTime((wf.updated_at as string) || (wf.created_at as string))
              }}</span>
              <span>{{ (wf.nodes as unknown[])?.length || 0 }} 节点</span>
              <el-button
                v-if="wf.status === 'completed'"
                size="small"
                text
                type="primary"
                @click.stop="$emit('view-run-output', wf.id as string)"
              >
                <i class="ri-eye-line"></i> 查看结果
              </el-button>
            </div>
          </div>
        </div>
      </el-tab-pane>
      <el-tab-pane label="运行记录" name="runs">
        <QuantEmptyState v-if="historyRuns.length === 0" type="history" title="暂无运行记录" />
        <div v-else class="wf-history__runs">
          <div
            v-for="run in historyRuns"
            :key="run.id as string"
            class="wf-history__run-item"
            @click="$emit('view-run-result', run)"
          >
            <div class="wf-history__run-status">
              <el-tag
                :type="helpers.runStatusType(run.status as WorkflowRunStatus) as any"
                size="small"
                >{{ helpers.runStatusDisplayLabel(run.status as WorkflowRunStatus) }}</el-tag
              >
            </div>
            <div class="wf-history__run-info">
              <div class="wf-history__run-time">{{
                (run.started_at as string) || (run.id as string)
              }}</div>
              <div v-if="run.error_msg" class="wf-history__run-error">{{ run.error_msg }}</div>
            </div>
          </div>
        </div>
      </el-tab-pane>
      <el-tab-pane label="运行日志" name="logs">
        <div style="margin-bottom: 8px">
          <el-select
            :model-value="logLevelFilter"
            placeholder="日志级别"
            clearable
            size="small"
            style="width: 120px"
            @update:model-value="$emit('update:logLevelFilter', $event as string)"
          >
            <el-option label="DEBUG" value="DEBUG" />
            <el-option label="INFO" value="INFO" />
            <el-option label="WARNING" value="WARNING" />
            <el-option label="ERROR" value="ERROR" />
          </el-select>
        </div>
        <div v-if="!currentRunId" class="wf-empty-history">
          <i class="ri-file-list-3-line"></i>
          <p>请先选择一次运行记录</p>
        </div>
        <div v-else-if="workflowLogs.length === 0" class="wf-empty-history">
          <i class="ri-inbox-line"></i>
          <p>暂无日志记录</p>
        </div>
        <div v-else class="wf-history__logs">
          <div v-for="(log, idx) in workflowLogs" :key="idx" class="wf-history__log-item">
            <span class="wf-history__log-time">{{
              (log.timestamp as string) || (log.created_at as string) || ''
            }}</span>
            <el-tag :type="helpers.logLevelTagType(log.level as string) as any" size="small">{{
              (log.level as string) || 'INFO'
            }}</el-tag>
            <span class="wf-history__log-msg">{{
              (log.message as string) || (log.msg as string) || JSON.stringify(log)
            }}</span>
          </div>
        </div>
      </el-tab-pane>
    </el-tabs>
  </el-drawer>
</template>

<script setup lang="ts">
  import QuantEmptyState from '@/components/quant-analysis/QuantEmptyState.vue'
  import type { WorkflowRunStatus, WorkflowRun, WorkflowLog } from '../types'

  interface HistoryHelpers {
    runStatusTagType: (status: WorkflowRunStatus) => string
    runStatusLabel: (status: WorkflowRunStatus) => string
    runStatusType: (status: WorkflowRunStatus) => string
    runStatusDisplayLabel: (status: WorkflowRunStatus) => string
    logLevelTagType: (level: string) => string
    formatQuantTime: (time: string) => string
  }

  interface Props {
    showRunHistory: boolean
    historyTab: string
    logLevelFilter: string
    workflowList: Record<string, unknown>[]
    currentWorkflowId: string | undefined
    historyRuns: WorkflowRun[]
    workflowLogs: WorkflowLog[]
    currentRunId: string | null
    helpers: HistoryHelpers
  }

  defineProps<Props>()

  defineEmits<{
    'update:showRunHistory': [value: boolean]
    'update:historyTab': [value: string]
    'update:logLevelFilter': [value: string]
    'load-workflow': [wf: Record<string, unknown>]
    'copy-workflow': [id: string]
    'view-run-output': [id: string]
    'view-run-result': [run: WorkflowRun]
  }>()
</script>

<style lang="scss" scoped>
  @use '../../quant-common' as *;

  .wf-empty-history {
    padding: 40px 0;
    color: var(--quant-text-muted, var(--art-gray-700));
    text-align: center;

    i {
      display: block;
      margin-bottom: 8px;
      font-size: 36px;
      opacity: 0.4;
    }

    p {
      font-size: 13px;
    }
  }

  .wf-history-list {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .wf-history-item {
    padding: 12px;
    cursor: pointer;
    background: var(--quant-surface-1);
    border: 1px solid var(--quant-border-soft);
    border-radius: var(--radius-lg);
    transition: all 0.2s;

    &:hover {
      border-color: var(--el-color-primary, var(--art-primary));
    }

    &.is-active {
      border-color: var(--el-color-primary, var(--art-primary));
      box-shadow: 0 0 0 2px rgba(var(--quant-accent-rgb), 0.2);
    }

    &__header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 6px;
      font-size: 13px;
    }

    &__meta {
      display: flex;
      gap: 12px;
      align-items: center;
      font-size: 12px;
      color: var(--quant-text-muted, var(--art-gray-700));
    }
  }

  .wf-history__runs {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .wf-history__run-item {
    display: flex;
    gap: 8px;
    align-items: flex-start;
    padding: 8px 12px;
    cursor: pointer;
    border-radius: 4px;
    transition: background 0.2s;

    &:hover {
      background: var(--el-fill-color-light);
    }
  }

  .wf-history__run-status {
    flex-shrink: 0;
  }

  .wf-history__run-info {
    flex: 1;
    min-width: 0;
  }

  .wf-history__run-time {
    font-size: 13px;
    color: var(--el-text-color-primary);
  }

  .wf-history__run-error {
    overflow: hidden;
    font-size: 12px;
    color: var(--el-color-danger);
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .wf-history__logs {
    display: flex;
    flex-direction: column;
    max-height: 500px;
    padding: 8px;
    overflow-y: auto;
    font-family: var(--font-mono);
    font-size: 12px;
    background: rgb(0 0 0 / 4%);
    border-radius: 6px;
  }

  .wf-history__log-item {
    display: flex;
    gap: 8px;
    align-items: flex-start;
    padding: 3px 0;
    border-bottom: 1px solid rgb(0 0 0 / 4%);
  }

  .wf-history__log-time {
    flex-shrink: 0;
    font-size: 11px;
    color: var(--quant-text-muted, var(--art-gray-700));
    white-space: nowrap;
  }

  .wf-history__log-msg {
    flex: 1;
    word-break: break-all;
  }
</style>
