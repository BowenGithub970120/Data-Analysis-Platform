<template>
  <div class="sktime-step-content">
    <!-- 执行状态总览 -->
    <div class="art-custom-card">
      <div class="sktime-card-header">
        <h3>🚀 执行流水线</h3>
        <el-tag :type="statusTagType" size="small">{{ statusLabel }}</el-tag>
      </div>

      <!-- 流水线可视化 -->
      <div class="sktime-pipeline">
        <div v-for="stage in pipelineStages" :key="stage.key" class="sktime-pipeline__stage">
          <div
            class="sktime-pipeline__icon"
            :class="stage.iconClass"
            :title="stage.label"
            @click="runStage(stage.key)"
          >
            <!-- eslint-disable-next-line vue/no-v-html -->
            <span v-html="stage.icon" />
          </div>
          <div class="sktime-pipeline__label">{{ stage.label }}</div>
          <div class="sktime-pipeline__sub">{{ stage.subLabel }}</div>
          <div class="sktime-pipeline__action">
            <el-button
              v-if="stage.iconClass !== 'is-done'"
              size="small"
              :loading="stage.key === runningStage"
              :disabled="
                stage.key === runningStage || executionStore.activeTaskStatus === 'running'
              "
              @click="runStage(stage.key)"
            >
              {{ stage.key === 'analyze' ? '执行' : '运行' }}
            </el-button>
            <el-tag v-else type="success" size="small">已完成</el-tag>
          </div>
        </div>
      </div>
    </div>

    <!-- 预处理结果 -->
    <div v-if="executionStore.preprocessResult" class="art-custom-card">
      <div class="sktime-card-header">
        <h3>🔧 预处理结果</h3>
      </div>
      <div class="sktime-data-preview__stats">
        <div class="sktime-data-preview__stat is-good">
          <span>填充方法</span>
          <strong>{{ executionStore.preprocessFillMethod }}</strong>
        </div>
        <div class="sktime-data-preview__stat is-good">
          <span>填充数量</span>
          <strong>{{ executionStore.preprocessResult.filled_count ?? '—' }}</strong>
        </div>
        <div class="sktime-data-preview__stat is-good">
          <span>差分阶数</span>
          <strong>{{ executionStore.preprocessDifferenceOrder }}</strong>
        </div>
      </div>
    </div>

    <!-- 训练结果 -->
    <div v-if="executionStore.trainResult" class="art-custom-card">
      <div class="sktime-card-header">
        <h3>🧠 训练完成</h3>
        <el-tag type="success" size="small">Done</el-tag>
      </div>
      <div class="sktime-data-preview__stats">
        <div class="sktime-data-preview__stat is-good">
          <span>主模型</span>
          <strong>{{ executionStore.trainResult.model_key }}</strong>
        </div>
      </div>
    </div>

    <!-- 预测结果 -->
    <div v-if="executionStore.predictionResult" class="art-custom-card">
      <div class="sktime-card-header">
        <h3>📈 预测结果</h3>
        <el-tag type="success" size="small">Done</el-tag>
      </div>
      <div class="sktime-data-preview__stats">
        <div class="sktime-data-preview__stat is-good">
          <span>预测步长</span>
          <strong>{{ executionStore.horizon }} 步</strong>
        </div>
        <div class="sktime-data-preview__stat is-good">
          <span>预测点数</span>
          <strong>{{ executionStore.predictionResult.prediction_points?.length ?? 0 }}</strong>
        </div>
      </div>
    </div>

    <!-- 执行按钮 -->
    <div class="art-custom-card">
      <div class="sktime-card-header">
        <h3>⚡ 快速执行</h3>
      </div>
      <div class="step4-actions">
        <button
          class="step4-action-btn"
          :disabled="executionStore.activeTaskStatus === 'running'"
          @click="runFull"
        >
          <span class="step4-action-btn__icon">▶</span>
          <div>
            <strong>完整分析</strong>
            <small>预处理 → 训练 → 分析 → 预测</small>
          </div>
        </button>
        <button
          class="step4-action-btn"
          :disabled="executionStore.activeTaskStatus === 'running'"
          @click="runAnalyze"
        >
          <span class="step4-action-btn__icon">📊</span>
          <div>
            <strong>多模型对比</strong>
            <small>仅运行分析对比（使用已有训练结果）</small>
          </div>
        </button>
      </div>
    </div>

    <!-- 步骤导航 -->
    <div class="step-nav">
      <el-button @click="emit('prev')">
        <el-icon><ArrowLeft /></el-icon>
        上一步
      </el-button>
      <el-button type="primary" :disabled="!executionStore.trainResult" @click="emit('next')">
        查看结果
        <el-icon><ArrowRight /></el-icon>
      </el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed, ref, onMounted } from 'vue'
  import { ArrowLeft, ArrowRight } from '@element-plus/icons-vue'
  import { ElMessage } from '@/utils/element'
  import {
    useMarketSktimeExecutionStore,
    useMarketSktimeDataStore,
    useMarketSktimeModelStore
  } from '@/store/modules/market-sktime'

  const props = defineProps<{ autoRun?: boolean }>()
  const emit = defineEmits<{ prev: []; next: [] }>()

  const executionStore = useMarketSktimeExecutionStore()
  const dataStore = useMarketSktimeDataStore()
  const modelStore = useMarketSktimeModelStore()
  const runningStage = ref('')
  // 本地状态追踪（activeTaskStatus 是 computed，只能读取）
  const localStatus = ref<'idle' | 'running' | 'success' | 'failed'>('idle')

  const taskStatus = computed(() => {
    // 如果有 store 中的状态，用 store 的；否则用本地状态
    return executionStore.activeTaskStatus !== 'idle' &&
      executionStore.activeTaskStatus !== 'pending'
      ? executionStore.activeTaskStatus
      : localStatus.value
  })
  const statusLabel = computed(() => {
    const map: Record<string, string> = {
      idle: '空闲',
      running: '运行中',
      success: '已完成',
      failed: '出错',
      pending: '等待中'
    }
    return map[taskStatus.value] ?? taskStatus.value ?? '—'
  })
  const statusTagType = computed(() => {
    if (taskStatus.value === 'success') return 'success'
    if (taskStatus.value === 'failed') return 'danger'
    if (taskStatus.value === 'running') return 'warning'
    return 'info'
  })

  const hasPreprocess = computed(() => !!executionStore.preprocessResult)
  const hasTrain = computed(() => !!executionStore.trainResult)
  const hasPredict = computed(() => !!executionStore.predictionResult)
  const hasAnalyze = computed(() => !!executionStore.analyzeResult)

  const pipelineStages = computed(() => [
    {
      key: 'preprocess',
      label: '预处理',
      subLabel: '缺失值填充 · 差分',
      icon: '🔧',
      iconClass: hasPreprocess.value
        ? 'is-done'
        : runningStage.value === 'preprocess'
          ? 'is-running'
          : 'is-pending'
    },
    {
      key: 'train',
      label: '训练',
      subLabel: '模型参数学习',
      icon: '🧠',
      iconClass: hasTrain.value
        ? 'is-done'
        : runningStage.value === 'train'
          ? 'is-running'
          : 'is-pending'
    },
    {
      key: 'analyze',
      label: '分析',
      subLabel: '多模型对比 · 排行榜',
      icon: '📊',
      iconClass: hasAnalyze.value
        ? 'is-done'
        : runningStage.value === 'analyze'
          ? 'is-running'
          : 'is-pending'
    },
    {
      key: 'predict',
      label: '预测',
      subLabel: `${executionStore.horizon} 步预测`,
      icon: '📈',
      iconClass: hasPredict.value
        ? 'is-done'
        : runningStage.value === 'predict'
          ? 'is-running'
          : 'is-pending'
    }
  ])

  const runStage = async (key: string) => {
    if (executionStore.activeTaskStatus === 'running') return
    runningStage.value = key
    try {
      if (key === 'preprocess') {
        await executionStore.runPreprocess()
      } else if (key === 'train') {
        await executionStore.runTrain()
      } else if (key === 'analyze') {
        await runAnalyze()
      } else if (key === 'predict') {
        await executionStore.runPredict()
      }
    } finally {
      runningStage.value = ''
    }
  }

  const runFull = async () => {
    if (!dataStore.rawRows.length) {
      ElMessage.warning('请先在第1步导入数据')
      return
    }
    runningStage.value = 'preprocess'
    localStatus.value = 'running'
    try {
      await executionStore.runPreprocess()
      runningStage.value = 'train'
      await executionStore.runTrain()
      runningStage.value = 'analyze'
      await runAnalyze()
      runningStage.value = 'predict'
      await executionStore.runPredict()
      localStatus.value = 'success'
      ElMessage.success('分析完成！请查看结果。')
    } catch (error: unknown) {
      console.error('[Step4Execute->runFull] error:', error)
      localStatus.value = 'failed'
      ElMessage.error('执行过程中出错')
    } finally {
      runningStage.value = ''
    }
  }

  const runAnalyze = async () => {
    if (!dataStore.rawRows.length) {
      ElMessage.warning('请先在第1步导入数据')
      return
    }
    await executionStore.runAnalyze()
  }

  // 一键演示：autoRun 触发时自动加载模型并执行
  onMounted(async () => {
    if (!props.autoRun) return
    // 如果模型未加载，先获取模型列表（会自动选中第一个）
    if (modelStore.models.length === 0) {
      await modelStore.loadOverview()
    }
    // 自动触发完整分析
    await runFull()
  })
</script>

<style scoped lang="scss">
  @use '../Steps/shared' as *;

  .step4-actions {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
  }

  .step4-action-btn {
    display: flex;
    gap: 12px;
    align-items: center;
    padding: 16px;
    text-align: left;
    cursor: pointer;
    background: var(--el-fill-color-lighter);
    border: 1px solid var(--el-border-color-light);
    border-radius: 12px;
    transition: all 0.15s;

    &:hover:not(:disabled) {
      background: color-mix(in srgb, var(--el-color-primary) 4%, var(--el-fill-color-lighter));
      border-color: var(--el-color-primary-light-5);
    }

    &:disabled {
      cursor: not-allowed;
      opacity: 0.5;
    }

    &__icon {
      flex-shrink: 0;
      font-size: 24px;
    }

    div {
      strong {
        display: block;
        font-size: 13px;
        font-weight: 600;
        color: var(--el-text-color-primary);
      }

      small {
        margin-top: 2px;
        font-size: 11px;
        color: var(--el-text-color-placeholder);
      }
    }
  }

  .step-nav {
    display: flex;
    align-items: center;
    justify-content: space-between;
  }
</style>
