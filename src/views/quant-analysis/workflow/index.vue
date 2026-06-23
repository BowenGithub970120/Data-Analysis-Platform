<template>
  <div class="workflow-page quant-page art-full-height animate-slide-up">
    <!-- 页头 -->
    <PageHeader
      :eyebrow="'Workflow Editor'"
      :title="'工作流编辑器'"
      :description="'可视化流程编排工具：拖拽节点构建量化策略工作流，串联数据源、因子、策略、回测与通知节点（Beta 功能\n      · 单策略流程编排 · 完成后可发送至实验管道批量对比）'"
      :stats="workflowStats"
    >
      <template #description-extra>
        <el-tag type="warning" size="small" effect="dark" style="margin-top: 6px">Beta</el-tag>
      </template>
      <template #actions>
        <el-button type="primary" @click="saveCurrentWorkflow">
          <i class="ri-save-line"></i> 保存
        </el-button>
        <el-button :loading="isValidating" @click="validateCurrentWorkflow">
          <i class="ri-shield-check-line"></i> 校验
        </el-button>
        <el-button
          type="success"
          :loading="store.loading || isRunning"
          :disabled="isRunning"
          @click="runCurrentWorkflow"
        >
          <i class="ri-play-line"></i> 运行
        </el-button>
        <el-button v-if="isRunning" type="danger" size="default" @click="cancelRun">
          <i class="ri-stop-circle-line"></i> 停止
        </el-button>
        <el-button type="warning" :disabled="!canSendToExperiment" @click="sendToExperiment">
          <i class="ri-test-tube-line"></i> 发送到实验管道
        </el-button>
        <el-button @click="showRunHistory = true"> <i class="ri-history-line"></i> 历史 </el-button>
        <el-dropdown trigger="click">
          <el-button> <i class="ri-more-fill"></i> 更多 </el-button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item @click="copyCurrentWorkflow">
                <i class="ri-file-copy-line"></i> 复制工作流
              </el-dropdown-item>
              <el-dropdown-item @click="saveCurrentAsTemplate">
                <i class="ri-archive-line"></i> 保存为模板
              </el-dropdown-item>
              <el-dropdown-item @click="loadTemplates">
                <i class="ri-folder-open-line"></i> 从模板创建
              </el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
        <el-button @click="clearCanvas"> <i class="ri-delete-bin-line"></i> 清空 </el-button>
      </template>
    </PageHeader>

    <!-- 主体：三栏布局 -->
    <div class="wf-main">
      <!-- 左侧：节点面板 -->
      <div class="wf-panel glass-card">
        <h3 class="wf-panel__title"><i class="ri-apps-2-line"></i> 节点</h3>
        <el-collapse v-model="expandedGroups">
          <el-collapse-item
            v-for="group in nodeGroups"
            :key="group.key"
            :name="group.key"
            :title="group.label"
          >
            <div
              v-for="node in group.nodes"
              :key="node.type"
              class="wf-node-item"
              draggable="true"
              @dragstart="onDragStart($event, node)"
            >
              <i :class="node.icon"></i>
              <span>{{ node.label }}</span>
            </div>
          </el-collapse-item>
        </el-collapse>
      </div>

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
      <div class="wf-config glass-card">
        <template v-if="selectedFlowNode">
          <h3 class="wf-config__title"><i class="ri-settings-3-line"></i> 节点配置</h3>
          <el-form :model="selectedFlowNode.data" label-width="80px" size="small">
            <el-form-item label="节点标签">
              <el-input v-model="selectedFlowNode.data.label" placeholder="输入标签" />
            </el-form-item>
            <el-form-item
              v-for="(def, key) in getNodeParams(selectedFlowNode.data.nodeType)"
              :key="key"
              :label="def.label"
            >
              <el-input
                v-if="def.type === 'string'"
                v-model="selectedFlowNode.data[key]"
                :placeholder="def.placeholder"
              />
              <el-input-number
                v-else-if="def.type === 'number'"
                v-model="selectedFlowNode.data[key]"
                :step="def.step || 1"
                style="width: 100%"
              />
              <el-select
                v-else-if="def.type === 'select'"
                v-model="selectedFlowNode.data[key]"
                style="width: 100%"
              >
                <el-option v-for="opt in def.options" :key="opt" :label="opt" :value="opt" />
              </el-select>
            </el-form-item>
          </el-form>
          <el-divider />
          <!-- 端口类型提示 -->
          <div v-if="getNodePortInfo(selectedFlowNode.data.nodeType)" class="wf-config__ports">
            <div class="wf-config__ports-title">端口类型</div>
            <div
              v-if="getNodePortInfo(selectedFlowNode.data.nodeType)!.inputs.length"
              class="wf-config__port-group"
            >
              <span class="wf-config__port-label">输入：</span>
              <el-tag
                v-for="port in getNodePortInfo(selectedFlowNode.data.nodeType)!.inputs"
                :key="port.id"
                size="small"
                type="info"
                style="margin: 2px"
              >
                {{ port.label }} ({{ getPortTypeLabel(port.type) }})
              </el-tag>
            </div>
            <div
              v-if="getNodePortInfo(selectedFlowNode.data.nodeType)!.outputs.length"
              class="wf-config__port-group"
            >
              <span class="wf-config__port-label">输出：</span>
              <el-tag
                v-for="port in getNodePortInfo(selectedFlowNode.data.nodeType)!.outputs"
                :key="port.id"
                size="small"
                type="success"
                style="margin: 2px"
              >
                {{ port.label }} ({{ getPortTypeLabel(port.type) }})
              </el-tag>
            </div>
          </div>
          <el-divider />
          <el-button size="small" type="danger" style="width: 100%" @click="removeSelectedNode">
            <i class="ri-delete-bin-line"></i> 删除节点
          </el-button>
        </template>
        <div v-else class="wf-config__empty">
          <i class="ri-cursor-line"></i>
          <p>选中画布中的节点以配置</p>
        </div>
      </div>
    </div>

    <!-- 底部工具栏 -->
    <div class="wf-toolbar glass-card">
      <div class="wf-toolbar__info">
        <span>节点: {{ store.flowNodes.length }}</span>
        <span>连接: {{ store.flowEdges.length }}</span>
        <span v-if="queueStatus" class="wf-toolbar__queue">
          <el-tooltip
            :content="`全局运行中: ${queueStatus.global_running} / ${queueStatus.user.max_concurrent}`"
          >
            <i class="ri-cpu-line"></i>
          </el-tooltip>
          {{ queueStatus.user.running }}运行 / {{ queueStatus.user.queued }}排队
        </span>
        <div v-if="isRunning" class="wf-toolbar__progress">
          <el-progress
            :percentage="runProgressPercent"
            :format="() => runProgressText"
            :stroke-width="6"
            style="width: 200px"
          />
        </div>
        <span v-if="isRunning" class="wf-toolbar__running">
          <i class="ri-loader-4-line spin"></i> 运行中...
        </span>
        <span
          v-else-if="lastRunStatus"
          class="wf-toolbar__run-result"
          :class="lastRunStatus === 'completed' ? 'is-ok' : 'is-fail'"
        >
          <i
            :class="
              lastRunStatus === 'completed' ? 'ri-checkbox-circle-line' : 'ri-error-warning-line'
            "
          ></i>
          {{ lastRunStatus === 'completed' ? '运行完成' : '运行失败' }}
        </span>
        <div v-if="lastRunStatus === 'failed' && lastRunError" class="wf-toolbar__error-msg">
          <i class="ri-error-warning-line"></i> {{ lastRunError }}
        </div>
        <el-button
          v-if="lastRunStatus === 'completed'"
          size="small"
          text
          type="primary"
          @click="viewLastRunOutput"
        >
          <i class="ri-eye-line"></i> 查看结果
        </el-button>
      </div>
      <div class="wf-toolbar__actions">
        <el-button size="small" :loading="isValidating" @click="validateCurrentWorkflow">
          <i class="ri-shield-check-line"></i> 校验
        </el-button>
        <el-button size="small" @click="saveCurrentWorkflow">
          <i class="ri-save-line"></i> 保存
        </el-button>
        <el-button v-if="isRunning" size="small" type="danger" @click="cancelRun">
          <i class="ri-stop-circle-line"></i> 停止
        </el-button>
        <el-button
          v-else
          size="small"
          type="primary"
          :loading="store.loading"
          @click="runCurrentWorkflow"
        >
          <i class="ri-play-line"></i> 运行
        </el-button>
      </div>
    </div>

    <!-- 运行历史抽屉 -->
    <el-drawer v-model="showRunHistory" title="历史记录" size="400px">
      <el-tabs v-model="historyTab">
        <el-tab-pane label="工作流列表" name="workflows">
          <QuantEmptyState
            v-if="store.workflowList.length === 0"
            type="history"
            title="暂无工作流记录"
          />
          <div v-else class="wf-history-list">
            <div
              v-for="wf in store.workflowList"
              :key="wf.id as string"
              class="wf-history-item"
              :class="{ 'is-active': store.currentWorkflow?.id === wf.id }"
              @click="loadWorkflow(wf)"
            >
              <div class="wf-history-item__header">
                <strong>{{ (wf.name as string) || '未命名工作流' }}</strong>
                <div style="display: flex; align-items: center; gap: 4px">
                  <el-tag
                    v-if="wf.status"
                    :type="runStatusTagType(wf.status as WorkflowRunStatus) as any"
                    size="small"
                  >
                    {{ runStatusLabel(wf.status as WorkflowRunStatus) }}
                  </el-tag>
                  <el-button
                    size="small"
                    text
                    type="primary"
                    title="复制"
                    @click.stop="copyWorkflowById(wf.id as string)"
                  >
                    <i class="ri-file-copy-line"></i>
                  </el-button>
                </div>
              </div>
              <div class="wf-history-item__meta">
                <span>{{
                  formatQuantTime((wf.updated_at as string) || (wf.created_at as string))
                }}</span>
                <span>{{ (wf.nodes as unknown[])?.length || 0 }} 节点</span>
                <el-button
                  v-if="wf.status === 'completed'"
                  size="small"
                  text
                  type="primary"
                  @click.stop="viewRunOutput(wf.id as string)"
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
              @click="viewRunResult(run)"
            >
              <div class="wf-history__run-status">
                <el-tag
                  :type="runStatusType(run.status as WorkflowRunStatus) as any"
                  size="small"
                  >{{ runStatusDisplayLabel(run.status as WorkflowRunStatus) }}</el-tag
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
              v-model="logLevelFilter"
              placeholder="日志级别"
              clearable
              size="small"
              style="width: 120px"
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
              <el-tag :type="logLevelTagType(log.level as string) as any" size="small">{{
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
        (tpl: Record<string, unknown>) => createFromTemplate(tpl as WorkflowTemplate)()
      "
    />

    <!-- 节点输出抽屉 -->
    <el-drawer v-model="nodeOutputDrawerVisible" title="节点输出" size="560px">
      <el-alert
        v-if="nodeOutputData?.error_msg"
        :title="String(nodeOutputData.error_msg)"
        type="error"
        show-icon
        :closable="false"
        style="margin-bottom: 12px"
      />
      <div v-if="!nodeOutputData" class="wf-empty-history">
        <i class="ri-loader-4-line spin"></i>
        <p>加载中...</p>
      </div>
      <div v-else-if="nodeOutputItems.length === 0" class="wf-empty-history">
        <i class="ri-inbox-line"></i>
        <p>暂无节点输出数据</p>
      </div>
      <div v-else class="wf-node-output-list">
        <div v-for="(item, index) in nodeOutputItems" :key="index" class="wf-node-output-card">
          <div class="wf-node-output-card__header">
            <strong>{{ item.name }}</strong>
            <div style="display: flex; align-items: center; gap: 6px">
              <el-tag v-if="item.nodeType" size="small" type="info">{{ item.nodeType }}</el-tag>
              <el-tag
                :type="
                  item.status === 'completed'
                    ? 'success'
                    : item.status === 'failed'
                      ? 'danger'
                      : 'info'
                "
                size="small"
              >
                {{
                  item.status === 'completed'
                    ? '完成'
                    : item.status === 'failed'
                      ? '失败'
                      : item.status
                }}
              </el-tag>
            </div>
          </div>
          <!-- 结构化指标卡片 -->
          <div v-if="item.metrics && item.metrics.length > 0" class="wf-metrics-bar">
            <div
              v-for="(m, mi) in item.metrics"
              :key="mi"
              class="wf-metric-chip"
              :class="{ 'is-profit': m.type === 'profit', 'is-loss': m.type === 'loss' }"
            >
              <span class="wf-metric-label">{{ m.label }}</span>
              <strong class="wf-metric-value">{{ m.value }}</strong>
            </div>
          </div>
          <!-- ECharts 图表 -->
          <div
            v-if="item.chartData"
            :ref="
              (el) => {
                if (el) nodeOutputChartEls[index] = el as HTMLElement
              }
            "
            class="wf-node-output-chart"
          ></div>
          <!-- 纯文本 / 对象展示 -->
          <template v-else>
            <el-descriptions v-if="isObjectOutput(item.output)" :column="1" border size="small">
              <el-descriptions-item
                v-for="(val, key) in flattenOutput(item.output)"
                :key="String(key)"
                :label="String(key)"
              >
                {{ formatOutputValue(val) }}
              </el-descriptions-item>
            </el-descriptions>
            <pre v-else class="wf-node-output-pre">{{ formatJsonOutput(item.output) }}</pre>
          </template>
        </div>
      </div>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
  // @ts-nocheck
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
  import QuantEmptyState from '@/components/quant-analysis/QuantEmptyState.vue'
  import { ElMessageBox, ElMessage } from '@/utils/element'
  import { onBeforeRouteLeave, useRouter } from 'vue-router'
  import { quantEventBus } from '@/store/modules/quant-event-bus'
  import { useWorkflowRunner } from './composables/useWorkflowRunner'
  import type { WorkflowRunStatus, WorkflowTemplate } from './types'
  import { useWorkflowHistory } from './composables/useWorkflowHistory'
  import { useWorkflowCanvas } from './composables/useWorkflowCanvas'
  import { useWorkflowActions } from './composables/useWorkflowActions'
  import WorkflowValidateDialog from './components/WorkflowValidateDialog.vue'
  import WorkflowTemplateDialog from './components/WorkflowTemplateDialog.vue'

  defineOptions({ name: 'QuantWorkflow' })

  const router = useRouter()

  // ── Store ──
  const store = useQuantWorkflowStore()

  const workflowStats = computed(() => [
    { label: '节点', value: store.flowNodes.length },
    { label: '连接', value: store.flowEdges.length }
  ])

  // ── Composables: Canvas (must be initialized first) ──
  const {
    // 连接校验
    onConnectHandler,
    // 节点端口
    getNodePortInfo,
    getPortTypeLabel,
    getNodeParams,
    // 节点分组
    nodeGroups,
    expandedGroups,
    // 选中节点
    selectedFlowNode,
    onNodeClick,
    removeSelectedNode,
    // 拖拽
    onDragStart,
    onDragOver,
    onDrop,
    // 画布
    clearCanvas,
    saveCurrentWorkflow,
    // 校验
    validateResult,
    showValidateDialog,
    isValidating,
    validateCurrentWorkflow,
    // 快捷键
    handleKeydown,
    handleBeforeUnload,
    // 节点输出
    nodeOutputDrawerVisible,
    nodeOutputData,
    nodeOutputChartEls,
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

  // ── Composables: History (depends on runner + canvas refs) ──
  const {
    showRunHistory,
    historyTab,
    workflowRuns: historyRuns,
    workflowLogs,
    logLevelFilter,
    loadWorkflowRuns,
    runStatusType,
    runStatusDisplayLabel,
    runStatusTagType,
    runStatusLabel,
    viewRunResult,
    loadWorkflowLogs,
    logLevelTagType,
    loadWorkflow,
    formatQuantTime
  } = useWorkflowHistory({
    currentRunId,
    nodeOutputData,
    nodeOutputDrawerVisible,
    renderNodeOutputCharts
  })

  // ── Composables: Actions (template/copy/validate — 从 useWorkflowCanvas 已获取部分) ──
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

  // ── 路由离开提示 ──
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

  // ── P1-3: 发送到实验管道 ──
  const canSendToExperiment = computed(() => {
    return !!(store.currentWorkflow?.id && store.flowNodes.length > 0)
  })

  function sendToExperiment() {
    if (!store.currentWorkflow?.id) {
      ElMessage.warning('请先保存工作流')
      return
    }

    // 从工作流节点中提取策略 ID 和参数空间
    const strategyNodes = store.flowNodes.filter(
      (n) => (n.data as Record<string, unknown>)?.nodeType === 'strategy_node'
    )
    const strategyId =
      strategyNodes.length > 0
        ? String(
            (strategyNodes[0].data as Record<string, unknown>)?.strategy_id ||
              (strategyNodes[0].data as Record<string, unknown>)?.id ||
              ''
          )
        : ''

    // 收集所有可调参数
    const params: Record<string, unknown> = {}
    for (const node of store.flowNodes) {
      const data = (node.data || {}) as Record<string, unknown>
      // 提取非系统字段作为参数
      for (const key of Object.keys(data)) {
        if (!['id', 'label', 'nodeType', 'type', 'node_type', 'name'].includes(key)) {
          const val = data[key]
          if (val !== undefined && val !== null && val !== '') {
            params[key] = val
          }
        }
      }
    }

    const workflowName = (store.currentWorkflow.name as string) || '未命名工作流'
    const strategyName =
      strategyNodes.length > 0
        ? String((strategyNodes[0].data as Record<string, unknown>)?.label || strategyId)
        : strategyId

    // 通过 event bus 发送到 Experiment 页面
    quantEventBus.emit('workflowToExperiment', {
      workflowId: store.currentWorkflow.id as string,
      workflowName,
      strategyId,
      strategyName,
      parameterSpace: params,
      nodes: store.flowNodes as unknown[],
      edges: store.flowEdges as unknown[]
    })

    ElMessage.success(`已发送"${workflowName}"到实验管道，即将跳转...`)

    // 跳转到实验管道页面
    setTimeout(() => {
      router.push('/quant-analysis/experiment')
    }, 800)
  }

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
    grid-template-columns: 220px 1fr 280px;
    gap: 12px;
    flex: 1;
    min-height: 0;
  }

  .wf-panel {
    padding: 12px;
    overflow-y: auto;

    &__title {
      font-size: 14px;
      font-weight: 600;
      margin-bottom: 8px;
      display: flex;
      align-items: center;
      gap: 6px;
    }
  }

  .wf-node-item {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 8px 10px;
    margin-bottom: 4px;
    border-radius: 8px;
    border: 1px solid var(--quant-border-soft);
    background: var(--quant-surface-1);
    cursor: grab;
    font-size: 13px;
    transition: all 0.2s;

    &:hover {
      border-color: var(--el-color-primary, var(--art-primary));
      background: rgba(var(--quant-accent-rgb), 0.08);
    }

    &:active {
      cursor: grabbing;
    }

    i {
      color: var(--el-color-primary, var(--art-primary));
    }
  }

  /* VueFlow 画布容器 */
  .wf-canvas {
    border-radius: 12px;
    overflow: hidden;
    min-height: 400px;
    border: 1px solid var(--quant-border-soft);
    background: var(--quant-surface-1);
  }

  /* ── 节点运行状态可视化 ── */
  :deep(.vue-flow__node.running) {
    .vue-flow__node-content,
    & > div:first-child {
      box-shadow: 0 0 8px 2px rgba(64, 158, 255, 0.6);
      animation: wf-pulse 1.5s infinite;
    }
  }
  :deep(.vue-flow__node.completed) {
    .vue-flow__node-content,
    & > div:first-child {
      box-shadow: 0 0 6px 1px rgba(103, 194, 58, 0.6);
      border-color: var(--el-color-success) !important;
    }
  }
  :deep(.vue-flow__node.error) {
    .vue-flow__node-content,
    & > div:first-child {
      box-shadow: 0 0 6px 1px rgba(245, 108, 108, 0.6);
      border-color: var(--el-color-danger) !important;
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

  .wf-config {
    padding: 12px;
    overflow-y: auto;

    &__title {
      font-size: 14px;
      font-weight: 600;
      margin-bottom: 12px;
      display: flex;
      align-items: center;
      gap: 6px;
    }

    &__empty {
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      height: 200px;
      color: var(--quant-text-muted, var(--art-gray-700));

      i {
        font-size: 32px;
        margin-bottom: 8px;
        opacity: 0.4;
      }
      p {
        font-size: 13px;
      }
    }

    &__ports {
      margin-bottom: 12px;
    }

    &__ports-title {
      font-size: 12px;
      font-weight: 600;
      margin-bottom: 6px;
      color: var(--quant-text-muted, var(--art-gray-700));
    }

    &__port-group {
      display: flex;
      align-items: center;
      flex-wrap: wrap;
      gap: 2px;
      margin-bottom: 4px;
    }

    &__port-label {
      font-size: 11px;
      color: var(--quant-text-muted, var(--art-gray-700));
      min-width: 40px;
    }
  }

  .wf-toolbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 10px 16px;

    &__info {
      display: flex;
      gap: 16px;
      font-size: 12px;
      color: var(--quant-text-muted, var(--art-gray-700));
      align-items: center;
    }

    &__running {
      color: var(--el-color-warning, var(--art-warning));
      display: flex;
      align-items: center;
      gap: 4px;
    }

    &__progress {
      display: flex;
      align-items: center;
    }

    &__run-result {
      display: flex;
      align-items: center;
      gap: 4px;

      &.is-ok {
        color: var(--el-color-success, var(--art-success));
      }
      &.is-fail {
        color: var(--el-color-danger, var(--art-error));
      }
    }

    &__error-msg {
      font-size: 12px;
      color: var(--el-color-danger, var(--art-error));
      display: flex;
      align-items: center;
      gap: 4px;
      max-width: 400px;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    &__actions {
      display: flex;
      gap: 8px;
    }
  }

  .wf-empty-history {
    text-align: center;
    padding: 40px 0;
    color: var(--quant-text-muted, var(--art-gray-700));

    i {
      font-size: 36px;
      display: block;
      margin-bottom: 8px;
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
    border-radius: 10px;
    border: 1px solid var(--quant-border-soft);
    background: var(--quant-surface-1);
    cursor: pointer;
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
      justify-content: space-between;
      align-items: center;
      margin-bottom: 6px;
      font-size: 13px;
    }

    &__meta {
      font-size: 12px;
      color: var(--quant-text-muted, var(--art-gray-700));
      display: flex;
      gap: 12px;
      align-items: center;
    }
  }

  .wf-node-output-list {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .wf-node-output-card {
    border: 1px solid var(--quant-border-soft);
    border-radius: 10px;
    padding: 14px;
    background: var(--quant-surface-1);

    &__header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 10px;
      font-size: 14px;
    }
  }

  .wf-metrics-bar {
    display: flex;
    gap: 10px;
    flex-wrap: wrap;
    margin-bottom: 10px;
  }

  .wf-metric-chip {
    display: inline-flex;
    flex-direction: column;
    align-items: center;
    padding: 6px 14px;
    border-radius: 8px;
    border: 1px solid var(--quant-border-soft);
    background: var(--quant-surface-2);
    min-width: 90px;

    &.is-profit .wf-metric-value {
      color: var(--el-color-danger, var(--art-error));
    }
    &.is-loss .wf-metric-value {
      color: var(--el-color-success, var(--art-success));
    }
  }

  .wf-metric-label {
    font-size: 11px;
    color: var(--quant-text-muted, var(--art-gray-700));
    margin-bottom: 2px;
  }

  .wf-metric-value {
    font-size: 16px;
    font-weight: 600;
  }

  .wf-node-output-chart {
    width: 100%;
    height: 280px;
    border-radius: 6px;
    background: var(--quant-surface-1);
  }

  .wf-node-output-pre {
    background: rgba(0, 0, 0, 0.04);
    border-radius: 6px;
    padding: 10px;
    font-size: 12px;
    line-height: 1.5;
    overflow-x: auto;
    white-space: pre-wrap;
    word-break: break-all;
    max-height: 240px;
    overflow-y: auto;
    margin: 0;
  }

  /* ── 运行记录列表 ── */
  .wf-history__runs {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .wf-history__run-item {
    display: flex;
    align-items: flex-start;
    gap: 8px;
    padding: 8px 12px;
    border-radius: 4px;
    cursor: pointer;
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
    font-size: 12px;
    color: var(--el-color-danger);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  /* ── 运行日志 ── */
  .wf-history__logs {
    display: flex;
    flex-direction: column;
    font-family: 'Consolas', 'Monaco', monospace;
    font-size: 12px;
    background: rgba(0, 0, 0, 0.04);
    border-radius: 6px;
    padding: 8px;
    max-height: 500px;
    overflow-y: auto;
  }

  .wf-history__log-item {
    display: flex;
    align-items: flex-start;
    gap: 8px;
    padding: 3px 0;
    border-bottom: 1px solid rgba(0, 0, 0, 0.04);
  }

  .wf-history__log-time {
    color: var(--quant-text-muted, var(--art-gray-700));
    font-size: 11px;
    white-space: nowrap;
    flex-shrink: 0;
  }

  .wf-history__log-msg {
    flex: 1;
    word-break: break-all;
  }

  /* ── 执行队列状态 ── */
  .wf-toolbar__queue {
    display: flex;
    align-items: center;
    gap: 4px;
    color: var(--quant-text-muted, var(--art-gray-700));

    i {
      font-size: 14px;
    }
  }

  @media (max-width: ($breakpoint-lg - 1px)) {
    .wf-main {
      grid-template-columns: 180px 1fr 240px;
    }
  }

  @media (max-width: ($breakpoint-md - 1px)) {
    .wf-main {
      grid-template-columns: 1fr;
      grid-template-rows: auto 1fr auto;
    }
  }
</style>
