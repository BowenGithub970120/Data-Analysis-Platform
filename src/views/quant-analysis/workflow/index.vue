<template>
  <div class="workflow-page quant-page art-full-height animate-slide-up">
    <!-- 页头 -->
    <PageHeader v-bind="header" :stats="workflowStats">
      <template #actions>
        <AuthButton explain type="primary" action="save" @click="saveCurrentWorkflow">
          <i class="ri-save-line"></i> 保存
        </AuthButton>
        <AuthButton
          explain
          :loading="isValidating"
          action="validate"
          @click="validateCurrentWorkflow"
        >
          <i class="ri-shield-check-line"></i> 校验
        </AuthButton>
        <AuthButton
          explain
          type="success"
          :loading="store.loading || isRunning"
          :disabled="isRunning"
          action="run"
          @click="runCurrentWorkflow"
        >
          <i class="ri-play-line"></i> 运行
        </AuthButton>
        <AuthButton
          v-if="isRunning"
          explain
          type="danger"
          size="default"
          action="stop"
          @click="cancelRun"
        >
          <i class="ri-stop-circle-line"></i> 停止
        </AuthButton>
        <AuthButton
          explain
          type="warning"
          :disabled="!canSendToExperiment"
          action="send-to-experiment"
          @click="sendToExperiment"
        >
          <i class="ri-test-tube-line"></i> 发送到实验管道
        </AuthButton>
        <el-button @click="showRunHistory = true"> <i class="ri-history-line"></i> 历史 </el-button>
        <el-dropdown trigger="click">
          <el-button> <i class="ri-more-fill"></i> 更多 </el-button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item v-auth.explain="'quant:workflow:copy'" @click="copyCurrentWorkflow">
                <i class="ri-file-copy-line"></i> 复制工作流
              </el-dropdown-item>
              <el-dropdown-item
                v-auth.explain="'quant:workflow:save'"
                @click="saveCurrentAsTemplate"
              >
                <i class="ri-archive-line"></i> 保存为模板
              </el-dropdown-item>
              <el-dropdown-item @click="loadTemplates">
                <i class="ri-folder-open-line"></i> 从模板创建
              </el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
        <el-button v-auth.explain="'quant:workflow:clear'" @click="clearCanvas">
          <i class="ri-delete-bin-line"></i> 清空
        </el-button>
      </template>
    </PageHeader>

    <!-- 主体：三栏布局 -->
    <div class="wf-main">
      <!-- 左侧：节点面板 -->
      <WorkflowNodePanel
        v-model:expanded-groups="expandedGroups"
        :node-groups="nodeGroups"
        @drag-start="onDragStart"
      />

      <!-- 中间：VueFlow 画布 -->
      <VueFlow
        v-model:nodes="store.flowNodes"
        v-model:edges="store.flowEdges"
        class="wf-canvas"
        :default-edge-options="{ animated: true }"
        :node-class="nodeClassFn"
        fit-view-on-init
        @drop="onDrop"
        @dragover.prevent="onDragOver"
        @node-click="onNodeClick"
        @connect="onConnectHandler"
      >
        <Background pattern-color="#aaa" :gap="20" />
        <Controls />
        <MiniMap />
      </VueFlow>

      <!-- 右侧：配置面板 -->
      <WorkflowConfigPanel
        v-model:selected-flow-node="selectedFlowNode"
        :get-node-params="getNodeParams"
        :get-node-port-info="getNodePortInfo"
        :get-port-type-label="getPortTypeLabel"
        @remove-selected-node="removeSelectedNode"
      />
    </div>

    <!-- 底部工具栏 -->
    <WorkflowToolbar
      :node-count="store.flowNodes.length"
      :edge-count="store.flowEdges.length"
      :queue-status="queueStatus"
      :is-running="isRunning"
      :run-progress-percent="runProgressPercent"
      :run-progress-text="runProgressText"
      :last-run-status="lastRunStatus"
      :last-run-error="lastRunError"
      :is-validating="isValidating"
      :store-loading="store.loading"
      @validate="validateCurrentWorkflow"
      @save="saveCurrentWorkflow"
      @cancel-run="cancelRun"
      @run="runCurrentWorkflow"
      @view-last-run-output="viewLastRunOutput"
    />

    <!-- 运行历史抽屉 -->
    <WorkflowHistoryDrawer
      v-model:show-run-history="showRunHistory"
      v-model:history-tab="historyTab"
      v-model:log-level-filter="logLevelFilter"
      :workflow-list="store.workflowList"
      :current-workflow-id="store.currentWorkflow?.id"
      :history-runs="historyRuns"
      :workflow-logs="workflowLogs"
      :current-run-id="currentRunId"
      :helpers="historyHelpers"
      @load-workflow="loadWorkflow"
      @copy-workflow="copyWorkflowById"
      @view-run-output="viewRunOutput"
      @view-run-result="viewRunResult"
    />

    <!-- 校验结果对话框 -->
    <WorkflowValidateDialog v-model="showValidateDialog" :validate-result="validateResult" />

    <!-- 模板对话框 -->
    <WorkflowTemplateDialog
      :show-save-dialog="showTemplateDialog"
      :show-list-dialog="showTemplateList"
      :template-name="templateName"
      :template-desc="templateDesc"
      :template-list="templateList"
      @update:show-save-dialog="showTemplateDialog = $event"
      @update:show-list-dialog="showTemplateList = $event"
      @update:template-name="templateName = $event"
      @update:template-desc="templateDesc = $event"
      @save="doSaveTemplate"
      @create-from-template="
        (tpl: Record<string, unknown>) => createFromTemplate(tpl as unknown as WorkflowTemplate)
      "
    />

    <!-- 节点输出抽屉 -->
    <WorkflowNodeOutputDrawer
      v-model:node-output-drawer-visible="nodeOutputDrawerVisible"
      :node-output-data="nodeOutputData"
      :node-output-items="nodeOutputItems"
      :is-object-output="isObjectOutput"
      :flatten-output="flattenOutput"
      :format-output-value="formatOutputValue"
      :format-json-output="formatJsonOutput"
    />
  </div>
</template>

<script setup lang="ts">
  import { quantPageHeaderProps } from '@/views/quant-analysis/page-config'
  const header = quantPageHeaderProps('workflow')
  // VueFlow CSS 必须在 <script setup> 顶部导入
  import '@vue-flow/core/dist/style.css'
  import '@vue-flow/core/dist/theme-default.css'
  import '@vue-flow/controls/dist/style.css'
  import '@vue-flow/minimap/dist/style.css'

  import { computed, onMounted, onBeforeUnmount } from 'vue'
  import { VueFlow } from '@vue-flow/core'
  import { Background } from '@vue-flow/background'
  import { Controls } from '@vue-flow/controls'
  import { MiniMap } from '@vue-flow/minimap'
  import { useQuantWorkflowStore } from '@/store/modules/quant-workflow'
  import PageHeader from '../components/PageHeader.vue'
  import { ElMessageBox } from '@/utils/element'
  import { onBeforeRouteLeave } from 'vue-router'
  import { useWorkflowRunner } from './composables/useWorkflowRunner'
  import type { WorkflowTemplate } from './types'
  import { useWorkflowHistory } from './composables/useWorkflowHistory'
  import { useWorkflowCanvas } from './composables/useWorkflowCanvas'
  import { useWorkflowActions } from './composables/useWorkflowActions'
  import { useWorkflowExperiment } from './composables/useWorkflowExperiment'
  import WorkflowValidateDialog from './components/WorkflowValidateDialog.vue'
  import WorkflowTemplateDialog from './components/WorkflowTemplateDialog.vue'
  import WorkflowNodePanel from './components/WorkflowNodePanel.vue'
  import WorkflowConfigPanel from './components/WorkflowConfigPanel.vue'
  import WorkflowToolbar from './components/WorkflowToolbar.vue'
  import WorkflowHistoryDrawer from './components/WorkflowHistoryDrawer.vue'
  import WorkflowNodeOutputDrawer from './components/WorkflowNodeOutputDrawer.vue'

  defineOptions({ name: 'QuantWorkflow' })

  // ── Store ──
  const store = useQuantWorkflowStore()

  const workflowStats = computed(() => [
    { label: '节点', value: store.flowNodes.length },
    { label: '连接', value: store.flowEdges.length }
  ])

  // ── Composables: Canvas ──
  const {
    onConnectHandler,
    getNodePortInfo,
    getPortTypeLabel,
    getNodeParams,
    nodeGroups,
    expandedGroups,
    selectedFlowNode,
    onNodeClick,
    removeSelectedNode,
    onDragStart,
    onDragOver,
    onDrop,
    clearCanvas,
    saveCurrentWorkflow,
    validateResult,
    showValidateDialog,
    isValidating,
    validateCurrentWorkflow,
    handleKeydown,
    handleBeforeUnload,
    nodeOutputDrawerVisible,
    nodeOutputData,
    nodeOutputItems,
    isObjectOutput,
    flattenOutput,
    formatOutputValue,
    formatJsonOutput,
    viewRunOutput,
    viewLastRunOutput,
    renderNodeOutputCharts
  } = useWorkflowCanvas()

  // ── Composables: Runner ──
  const {
    isRunning,
    lastRunStatus,
    lastRunError,
    runProgressPercent,
    runProgressText,
    currentRunId,
    queueStatus,
    runCurrentWorkflow,
    cancelRun,
    nodeClassFn,
    fetchQueueStatus,
    cleanup: cleanupRunner
  } = useWorkflowRunner()

  // ── Composables: History ──
  const {
    showRunHistory,
    historyTab,
    workflowRuns: historyRuns,
    workflowLogs,
    logLevelFilter,
    runStatusType,
    runStatusDisplayLabel,
    runStatusTagType,
    runStatusLabel,
    viewRunResult,
    logLevelTagType,
    loadWorkflow,
    formatQuantTime
  } = useWorkflowHistory({
    currentRunId,
    nodeOutputData,
    nodeOutputDrawerVisible,
    renderNodeOutputCharts
  })

  const historyHelpers = {
    runStatusTagType,
    runStatusLabel,
    runStatusType,
    runStatusDisplayLabel,
    logLevelTagType,
    formatQuantTime
  }

  const actions = useWorkflowActions()
  const showTemplateDialog = actions.showTemplateDialog
  const templateName = actions.templateName
  const templateDesc = actions.templateDesc
  const templateList = actions.templateList
  const showTemplateList = actions.showTemplateList
  const copyCurrentWorkflow = actions.copyCurrentWorkflow
  const copyWorkflowById = actions.copyWorkflowById
  const saveCurrentAsTemplate = actions.saveCurrentAsTemplate
  const doSaveTemplate = actions.doSaveTemplate
  const loadTemplates = actions.loadTemplates
  const createFromTemplate = actions.createFromTemplate

  const { canSendToExperiment, sendToExperiment } = useWorkflowExperiment()

  onBeforeRouteLeave((_to, _from, next) => {
    if (store.isDirty) {
      ElMessageBox.confirm('工作流有未保存的更改，确定要离开吗？', '提示', {
        confirmButtonText: '离开',
        cancelButtonText: '留下',
        type: 'warning'
      })
        .then(() => next())
        .catch(() => next(false))
    } else {
      next()
    }
  })

  // ── 生命周期 ──
  onMounted(async () => {
    await store.fetchWorkflows()
    await store.loadNodeTypes()
    if (store.currentWorkflow) {
      store.loadFromWorkflow()
    }
    window.addEventListener('keydown', handleKeydown)
    window.addEventListener('beforeunload', handleBeforeUnload)
    fetchQueueStatus()
  })

  onBeforeUnmount(() => {
    window.removeEventListener('keydown', handleKeydown)
    window.removeEventListener('beforeunload', handleBeforeUnload)
    cleanupRunner()
  })
</script>

<style lang="scss" scoped>
  @use '../quant-common' as *;

  .wf-main {
    display: grid;
    flex: 1;
    grid-template-columns: 220px 1fr 280px;
    gap: 12px;
    min-height: 0;
  }

  /* VueFlow 画布容器 */
  .wf-canvas {
    min-height: 400px;
    overflow: hidden;
    background: var(--quant-surface-1);
    border: 1px solid var(--quant-border-soft);
    border-radius: 12px;
  }

  /* ── 节点运行状态可视化 ── */
  :deep(.vue-flow__node.running) {
    .vue-flow__node-content,
    & > div:first-child {
      box-shadow: 0 0 8px 2px var(--art-primary);
      animation: wf-pulse 1.5s infinite;
    }
  }

  :deep(.vue-flow__node.completed) {
    .vue-flow__node-content,
    & > div:first-child {
      border-color: var(--el-color-success) !important;
      box-shadow: 0 0 6px 1px var(--art-success);
    }
  }

  :deep(.vue-flow__node.error) {
    .vue-flow__node-content,
    & > div:first-child {
      border-color: var(--el-color-danger) !important;
      box-shadow: 0 0 6px 1px var(--art-error);
    }
  }

  @keyframes wf-pulse {
    0%,
    100% {
      opacity: 1;
    }

    50% {
      opacity: 0.7;
    }
  }

  @media (max-width: ($breakpoint-lg - 1px)) {
    .wf-main {
      grid-template-columns: 180px 1fr 240px;
    }
  }

  @media (max-width: ($breakpoint-md - 1px)) {
    .wf-main {
      grid-template-rows: auto 1fr auto;
      grid-template-columns: 1fr;
    }
  }
</style>
