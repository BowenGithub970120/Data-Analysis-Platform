<template>
  <div class="experiment-page quant-page art-full-height animate-slide-up">
    <!-- 页头 -->
    <PageHeader
      :eyebrow="'Experiment Pipeline'"
      :title="'实验管道'"
      :description="'多策略批量对比平台：从策略库或工作流编辑器导入，批量运行回测并排名对比，选出最优策略（Beta 功能 · 支持：策略导入/批量运行/排名对比/图表可视化）'"
      :stats="experimentStats"
    >
      <template #description-extra>
        <el-tag type="warning" size="small" effect="dark" style="margin-top: 6px">Beta</el-tag>
      </template>
      <template #actions>
        <el-button type="primary" @click="openCreateDialog">
          <i class="ri-add-line"></i> 新建实验
        </el-button>
        <el-button type="warning" @click="aiPipelineDialogVisible = true">
          <i class="ri-robot-line"></i> AI Pipeline
        </el-button>
        <el-button @click="store.fetchExperiments">
          <i class="ri-refresh-line"></i> 刷新
        </el-button>
      </template>
    </PageHeader>

    <!-- 运行进度条 -->
    <div v-if="isRunning && runProgress" class="exp-progress glass-card">
      <div class="exp-progress__header">
        <span class="exp-progress__title">
          <i class="ri-loader-4-line spin"></i>
          实验运行中...
        </span>
        <el-button size="small" text @click="cancelRun">
          <i class="ri-close-line"></i> 取消
        </el-button>
      </div>
      <!-- 步骤展示 -->
      <div class="exp-progress__steps">
        <div
          v-for="(stage, idx) in STAGES"
          :key="stage.key"
          class="exp-progress__step"
          :class="{
            'is-active': runProgress.status === stage.key,
            'is-done': getStageIndex(runProgress.status) > idx
          }"
        >
          <div class="exp-progress__step-dot">
            <i v-if="getStageIndex(runProgress.status) > idx" class="ri-check-line"></i>
            <i v-else-if="runProgress.status === stage.key" class="ri-loader-4-line spin"></i>
            <span v-else>{{ idx + 1 }}</span>
          </div>
          <span class="exp-progress__step-label">{{ stage.label }}</span>
        </div>
      </div>
      <!-- 进度条 -->
      <el-progress
        :percentage="runProgress.progress"
        :stroke-width="6"
        :format="(p: number) => `${p}%`"
        status=""
      />
      <div v-if="runProgress.message" class="exp-progress__message">
        {{ runProgress.message }}
      </div>
    </div>

    <!-- 实验列表 -->
    <div class="exp-section glass-card">
      <QuantEmptyState v-if="store.loading" type="loading" />
      <QuantEmptyState
        v-else-if="store.experimentList.length === 0"
        type="no-data"
        title="暂无实验"
        description="点击「新建实验」开始你的第一次实验"
        icon="ri-test-tube-line"
        :primary-action="'新建实验'"
        :show-default-action="true"
        @primary-action="openCreateDialog"
      />
      <el-table v-else :data="store.experimentList" size="small" stripe>
        <el-table-column label="实验名称" min-width="140">
          <template #default="{ row }">
            <strong>{{ row.name || '-' }}</strong>
          </template>
        </el-table-column>
        <el-table-column label="策略" min-width="120">
          <template #default="{ row }">
            {{ row.strategy_name || row.strategy_id || '-' }}
            <el-tag
              v-if="row.mode === 'evolution'"
              type="warning"
              size="small"
              style="margin-left: 6px"
              >进化</el-tag
            >
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="statusTagType(row.status)" size="small">
              {{ statusLabel(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="进度" width="120">
          <template #default="{ row }">
            <el-progress
              v-if="
                row.status === 'running' || row.status === 'queued' || row.status === 'analyzing'
              "
              :percentage="row.progress ?? 0"
              :stroke-width="4"
              :show-text="true"
              :format="(p: number) => `${p}%`"
            />
            <span v-else-if="row.status === 'completed'" style="color: var(--el-color-success)"
              >完成</span
            >
            <span v-else>-</span>
          </template>
        </el-table-column>
        <el-table-column label="运行时长" width="100">
          <template #default="{ row }">
            {{ formatDuration(row.started_at, row.completed_at) }}
          </template>
        </el-table-column>
        <el-table-column label="创建时间" min-width="140">
          <template #default="{ row }">
            {{ formatTime(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="160" fixed="right">
          <template #default="{ row }">
            <el-button size="small" text @click="viewDetail(row)">
              <i class="ri-file-info-line"></i> 详情
            </el-button>
            <el-button size="small" text @click="viewResult(row)">
              <i class="ri-eye-line"></i> 结果
            </el-button>
            <el-popconfirm title="确定删除此实验？" @confirm="deleteExperiment(row.id)">
              <template #reference>
                <el-button size="small" text type="danger">
                  <i class="ri-delete-bin-line"></i>
                </el-button>
              </template>
            </el-popconfirm>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- 实验结果面板 -->
    <div v-if="resultVisible" class="exp-result glass-card">
      <div class="exp-result__header">
        <h3><i class="ri-bar-chart-grouped-line"></i> 实验结果排名</h3>
        <el-button size="small" text @click="resultVisible = false">
          <i class="ri-close-line"></i>
        </el-button>
      </div>
      <el-table :data="resultData" size="small" stripe>
        <el-table-column label="排名" width="60" type="index" />
        <el-table-column label="策略" min-width="120">
          <template #default="{ row }">
            {{ row.strategy_name || row.strategy_id || '-' }}
          </template>
        </el-table-column>
        <el-table-column label="总收益" width="100" align="right">
          <template #default="{ row }">
            <span :class="row.total_return >= 0 ? 'up' : 'down'">
              {{ formatPercent(row.total_return) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="夏普比率" width="100" align="right">
          <template #default="{ row }">{{ formatMetric(row.sharpe_ratio) }}</template>
        </el-table-column>
        <el-table-column label="最大回撤" width="100" align="right">
          <template #default="{ row }">{{ formatPercent(-Math.abs(row.max_drawdown)) }}</template>
        </el-table-column>
        <el-table-column label="综合评分" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="scoreTagType(row.score)" size="small">
              {{ row.score ?? '-' }}
            </el-tag>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- 新建实验对话框 -->
    <el-dialog v-model="createDialogVisible" title="新建实验" width="520px">
      <el-form :model="createForm" label-width="100px" size="default">
        <el-form-item label="实验名称" required>
          <el-input
            v-model="createForm.name"
            placeholder="请输入实验名称"
            maxlength="50"
            show-word-limit
          />
        </el-form-item>
        <el-form-item label="来源" required>
          <el-radio-group v-model="sourceMode">
            <el-radio value="strategy">从策略导入</el-radio>
            <el-radio value="workflow">从工作流导入</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item v-if="sourceMode === 'strategy'" label="选择策略" required>
          <el-select
            v-model="selectedStrategyId"
            placeholder="选择已有策略"
            :loading="strategyLoading"
            style="width: 100%"
            clearable
            filterable
            @change="onStrategySelected"
          >
            <el-option
              v-for="s in strategyList"
              :key="s.id"
              :label="s.name || s.id"
              :value="s.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item v-if="sourceMode === 'workflow'" label="选择工作流" required>
          <el-select
            v-model="selectedWorkflowId"
            placeholder="选择已有工作流"
            :loading="workflowLoading"
            style="width: 100%"
            clearable
            filterable
          >
            <el-option v-for="wf in workflowList" :key="wf.id" :label="wf.name" :value="wf.id" />
          </el-select>
          <div
            v-if="workflowLoading"
            style="
              margin-top: 4px;
              font-size: 12px;
              color: var(--quant-text-muted, var(--art-gray-700));
            "
            >加载工作流列表中...</div
          >
        </el-form-item>
        <el-form-item label="策略 ID">
          <el-input
            v-model="createForm.strategy_id"
            :placeholder="sourceMode === 'strategy' ? '自动填充' : '从工作流自动填充'"
            :disabled="true"
          />
        </el-form-item>
        <el-form-item label="开始日期" required>
          <el-date-picker
            v-model="createForm.start_date"
            type="date"
            value-format="YYYY-MM-DD"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="结束日期" required>
          <el-date-picker
            v-model="createForm.end_date"
            type="date"
            value-format="YYYY-MM-DD"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="参数空间（自动提取）">
          <el-input
            v-model="paramSpaceText"
            type="textarea"
            :rows="3"
            placeholder="选择策略或工作流后自动填充"
            :disabled="true"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submitCreate">创建并运行</el-button>
      </template>
    </el-dialog>

    <!-- 实验详情抽屉 -->
    <el-drawer v-model="detailDrawerVisible" title="实验详情" size="480px">
      <template v-if="detailData">
        <el-descriptions :column="1" border size="small">
          <el-descriptions-item label="实验名称">{{ detailData.name || '-' }}</el-descriptions-item>
          <el-descriptions-item label="策略">{{
            detailData.strategy_name || detailData.strategy_id || '-'
          }}</el-descriptions-item>
          <el-descriptions-item label="状态">
            <el-tag :type="statusTagType(detailData.status)" size="small">
              {{ statusLabel(detailData.status) }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="运行时长">{{
            formatDuration(detailData.started_at, detailData.completed_at)
          }}</el-descriptions-item>
          <el-descriptions-item label="创建时间">{{
            formatTime(detailData.created_at)
          }}</el-descriptions-item>
        </el-descriptions>
        <el-divider />
        <h4 style="margin-bottom: 8px; font-size: 14px">参数配置</h4>
        <el-input
          type="textarea"
          :model-value="formatJson(detailData.parameterSpace || detailData.parameters)"
          :rows="4"
          readonly
        />
        <el-divider />
        <h4 style="margin-bottom: 8px; font-size: 14px">收益曲线</h4>
        <!-- 有收益曲线数据时显示 ECharts 图表 -->
        <div
          v-if="hasEquityCurve(detailData)"
          ref="equityChartRef"
          class="exp-detail-equity-chart"
        ></div>
        <!-- 无收益曲线数据时显示占位 -->
        <div v-else class="exp-detail-chart-placeholder">
          <i class="ri-line-chart-line"></i>
          <p>实验完成后将显示收益曲线</p>
        </div>
        <!-- 评分雷达图（已完成且有结果数据时显示） -->
        <template v-if="hasScoreMetrics(detailData)">
          <el-divider />
          <h4 style="margin-bottom: 8px; font-size: 14px">评分指标</h4>
          <div ref="scoreRadarRef" class="exp-detail-score-radar"></div>
        </template>
      </template>
    </el-drawer>

    <!-- AI Pipeline 对话框 -->
    <el-dialog v-model="aiPipelineDialogVisible" title="AI Pipeline 策略优化" width="520px">
      <el-form :model="aiPipelineForm" label-width="100px" size="default">
        <el-form-item label="运行模式">
          <el-radio-group v-model="aiPipelineForm.mode">
            <el-radio value="ai_pipeline">AI Pipeline</el-radio>
            <el-radio value="evolution">策略进化</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="策略 ID" required>
          <el-input v-model="aiPipelineForm.strategy_id" placeholder="输入策略 ID" />
        </el-form-item>
        <el-form-item label="优化目标">
          <el-select v-model="aiPipelineForm.objective" style="width: 100%">
            <el-option label="总收益" value="total_return" />
            <el-option label="夏普比率" value="sharpe_ratio" />
            <el-option label="综合评分" value="score" />
          </el-select>
        </el-form-item>
        <el-form-item label="最大轮次">
          <el-input-number v-model="aiPipelineForm.max_rounds" :min="1" :max="50" />
        </el-form-item>
        <el-form-item label="初始参数">
          <el-input
            v-model="aiPipelineForm.initial_params"
            type="textarea"
            :rows="2"
            placeholder='如 {"period": 20}'
          />
        </el-form-item>
        <template v-if="aiPipelineForm.mode === 'evolution'">
          <el-divider content-position="left">进化参数</el-divider>
          <el-form-item label="种群大小">
            <el-input-number v-model="aiPipelineForm.population_size" :min="5" :max="100" />
          </el-form-item>
          <el-form-item label="变异率">
            <el-input-number
              v-model="aiPipelineForm.mutation_rate"
              :min="0"
              :max="1"
              :step="0.01"
              :precision="2"
            />
          </el-form-item>
          <el-form-item label="进化代数">
            <el-input-number v-model="aiPipelineForm.generations" :min="1" :max="100" />
          </el-form-item>
        </template>
      </el-form>
      <template #footer>
        <el-button @click="aiPipelineDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="aiSubmitting" @click="submitAiPipeline"
          >启动优化</el-button
        >
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
  import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
  import { formatQuantTime } from '../quant-common'
  import PageHeader from '../components/PageHeader.vue'
  import QuantEmptyState from '@/components/quant-analysis/QuantEmptyState.vue'
  import { useExperimentList } from './composables/useExperimentList'
  import { useExperimentDetail } from './composables/useExperimentDetail'
  import { useExperimentRun } from './composables/useExperimentRun'
  import { quantEventBus } from '@/store/modules/quant-event-bus'
  import type { AiPipelinePayload } from './types'

  defineOptions({ name: 'QuantExperiment' })

  // ── Composables ──
  const {
    store,
    resultVisible,
    resultData,
    createDialogVisible,
    submitting,
    createForm,
    paramSpaceText,
    sourceMode,
    strategyList,
    selectedStrategyId,
    strategyLoading,
    workflowList,
    selectedWorkflowId,
    workflowLoading,
    openCreateDialog,
    submitCreate,
    viewResult,
    deleteExperiment,
    statusTagType,
    statusLabel,
    scoreTagType,
    formatPercent,
    formatMetric,
    formatDuration,
    onStrategySelected,
    openCreateFromWorkflow
  } = useExperimentList()

  const experimentStats = computed(() => [
    { label: '实验总数', value: store.experimentList.length }
  ])

  const {
    detailDrawerVisible,
    detailData,
    equityChartRef,
    scoreRadarRef,
    viewDetail,
    hasEquityCurve,
    hasScoreMetrics,
    formatJson
  } = useExperimentDetail()

  const { isRunning, runProgress, STAGES, runExperiment, runAiPipeline, cancelRun, getStageIndex } =
    useExperimentRun()

  // ── 监听 Workflow→Experiment 事件（P1-3） ──
  onMounted(() => {
    store.fetchExperiments()
    quantEventBus.on('workflowToExperiment', (payload) => {
      openCreateFromWorkflow(payload)
    })
  })

  onBeforeUnmount(() => {
    quantEventBus.off('workflowToExperiment')
  })

  // ── AI Pipeline ──
  const aiPipelineDialogVisible = ref(false)
  const aiSubmitting = ref(false)
  const aiPipelineForm = ref({
    strategy_id: '',
    objective: 'score',
    max_rounds: 5,
    initial_params: '',
    mode: 'ai_pipeline' as 'ai_pipeline' | 'evolution',
    population_size: 20,
    mutation_rate: 0.1,
    generations: 10
  })

  async function submitAiPipeline() {
    aiSubmitting.value = true
    try {
      const payload: AiPipelinePayload = {
        strategy_id: aiPipelineForm.value.strategy_id,
        objective: aiPipelineForm.value.objective,
        max_rounds: aiPipelineForm.value.max_rounds,
        mode: aiPipelineForm.value.mode
      }
      if (aiPipelineForm.value.mode === 'evolution') {
        payload.population_size = aiPipelineForm.value.population_size
        payload.mutation_rate = aiPipelineForm.value.mutation_rate
        payload.generations = aiPipelineForm.value.generations
      }
      if (aiPipelineForm.value.initial_params) {
        try {
          payload.parameterSpace = JSON.parse(aiPipelineForm.value.initial_params)
        } catch (error: unknown) {
          console.error('[index->submitAiPipeline] error:', error)
          /* ignore */
        }
      }
      await runAiPipeline(payload)
      aiPipelineDialogVisible.value = false
    } finally {
      aiSubmitting.value = false
    }
  }

  const formatTime = formatQuantTime
</script>

<style lang="scss" scoped>
  @use '../quant-common' as *;
  @use '../quant-common-responsive' as *;

  .exp-section {
    padding: 16px;
  }

  .exp-progress {
    padding: 16px;

    &__header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 12px;
    }

    &__title {
      display: flex;
      gap: 6px;
      align-items: center;
      font-size: 14px;
      font-weight: 600;
      color: var(--el-color-warning, var(--art-warning));
    }

    &__steps {
      display: flex;
      justify-content: space-between;
      margin-bottom: 16px;
    }

    &__step {
      display: flex;
      flex: 1;
      flex-direction: column;
      gap: 6px;
      align-items: center;

      &-dot {
        display: flex;
        align-items: center;
        justify-content: center;
        width: 28px;
        height: 28px;
        font-size: 12px;
        color: var(--quant-text-muted, var(--art-gray-700));
        background: var(--quant-surface-1);
        border: 2px solid var(--quant-border-soft);
        border-radius: 50%;
        transition: all 0.3s;
      }

      &-label {
        font-size: 11px;
        color: var(--quant-text-muted, var(--art-gray-700));
      }

      &.is-active {
        .exp-progress__step-dot {
          color: var(--text-inverse);
          background: var(--el-color-primary, var(--art-primary));
          border-color: var(--el-color-primary, var(--art-primary));
        }

        .exp-progress__step-label {
          font-weight: 600;
          color: var(--el-color-primary, var(--art-primary));
        }
      }

      &.is-done {
        .exp-progress__step-dot {
          color: var(--text-inverse);
          background: var(--el-color-success, var(--art-success));
          border-color: var(--el-color-success, var(--art-success));
        }

        .exp-progress__step-label {
          color: var(--el-color-success, var(--art-success));
        }
      }
    }

    &__message {
      margin-top: 8px;
      font-size: 12px;
      color: var(--quant-text-muted, var(--art-gray-700));
    }
  }

  .exp-result {
    padding: 16px;

    &__header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 12px;

      h3 {
        display: flex;
        gap: 6px;
        align-items: center;
        font-size: 15px;
        font-weight: 600;
      }
    }
  }

  .exp-json-error {
    display: flex;
    gap: 4px;
    align-items: center;
    margin-top: 4px;
    font-size: 12px;
    color: var(--el-color-danger, var(--art-error));

    i {
      font-size: 14px;
    }
  }

  .exp-detail-equity-chart {
    width: 100%;
    height: 260px;
    background: var(--quant-surface-1);
    border: 1px solid var(--quant-border-soft);
    border-radius: 8px;
  }

  .exp-detail-chart-placeholder {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    height: 120px;
    color: var(--quant-text-muted, var(--art-gray-700));
    border: 1px dashed var(--quant-border-soft);
    border-radius: 8px;

    i {
      margin-bottom: 6px;
      font-size: 28px;
      opacity: 0.3;
    }

    p {
      font-size: 12px;
    }
  }

  .exp-detail-score-radar {
    width: 100%;
    height: 280px;
    background: var(--quant-surface-1);
    border: 1px solid var(--quant-border-soft);
    border-radius: 8px;
  }
</style>
