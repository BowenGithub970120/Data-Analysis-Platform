<template>
  <div class="backtest-config backtest-config--embedded">
    <div class="config-panel">
      <div class="config-panel__head">
        <div>
          <div class="panel-eyebrow">Strategy Studio</div>
          <h3 class="panel-title">执行配置</h3>
          <p class="panel-subtitle"
            >使用当前引用策略执行回测。标的支持多选，多选时自动切换为批量回测。</p
          >
        </div>
        <div class="config-panel__tools">
          <el-button size="small" text @click="strategyChooserVisible = true">
            <i class="ri-arrow-down-s-line"></i>
            切换策略
          </el-button>
          <el-button size="small" text @click="handleImportText">
            <i class="ri-clipboard-line"></i>
            粘贴导入
          </el-button>
          <el-button
            size="small"
            text
            :disabled="selectedSymbols.length < 2 || localDataSource === 'csv'"
            @click="dedupeSymbols"
          >
            <i class="ri-filter-3-line"></i>
            去重
          </el-button>
          <el-button
            size="small"
            text
            :disabled="selectedSymbols.length === 0 || localDataSource === 'csv'"
            @click="clearSymbols"
          >
            <i class="ri-eraser-line"></i>
            清空
          </el-button>
        </div>
      </div>

      <BacktestRunSummary
        :selected-strategy="selectedStrategy"
        :strategy-lifecycle-label="strategyLifecycleLabel"
        :strategy-runtime-label="strategyRuntimeLabel"
        :strategy-asset-scope-label="strategyAssetScopeLabel"
        :run-mode-text="runModeText"
        :local-data-source="localDataSource"
        :selected-symbols="selectedSymbols"
        :params="params"
        :selected-strategy-data-profile-label="selectedStrategyDataProfileLabel"
        :selected-strategy-provider-ready="selectedStrategyProviderReady"
        :stream-state="streamState"
        :format-stream-step-label="formatStreamStepLabel"
        :normalize-task-message="normalizeTaskMessage"
        :current-task="currentTask"
        :stream-timeline="streamTimeline"
        :format-task-status-label="formatTaskStatusLabel"
        :latest-task="latestTask"
      />

      <BacktestBaseParamsSection
        :params="params"
        :local-data-source="localDataSource"
        :asset-label="assetLabel"
        :selected-symbols="selectedSymbols"
        :symbol-placeholder="symbolPlaceholder"
        :recent-symbols="recentSymbols"
        :preset-symbols="presetSymbols"
        :benchmark-placeholder="benchmarkPlaceholder"
        :benchmark-preset-symbols="benchmarkPresetSymbols"
        :is-batch-mode="isBatchMode"
        :invalid-symbols="invalidSymbols"
        @reset="resetBaseParams"
        @remove-symbol="removeSymbol"
        @update:selected-symbols="selectedSymbols = $event"
      />

      <section v-if="selectedStrategy?.advancedConfig?.useMultiTimeframe" class="config-section">
        <div class="section-title">高级周期</div>
        <div class="form-grid form-grid--quad responsive-auto-grid">
          <div class="field-block">
            <label>主周期</label>
            <el-input :model-value="params.period" disabled />
          </div>
          <div class="field-block">
            <label>参考周期</label>
            <el-select v-model="params.reference_period" size="default">
              <el-option label="日线 1d" value="1d" />
              <el-option label="周线 1w" value="1w" />
              <el-option label="1分钟" value="1m" />
              <el-option label="5分钟" value="5m" />
              <el-option label="15分钟" value="15m" />
              <el-option label="30分钟" value="30m" />
              <el-option label="60分钟" value="60m" />
            </el-select>
          </div>
        </div>
      </section>

      <ExecutionLiquiditySection
        :params="params"
        @update:params="(p) => Object.assign(params, p)"
      />

      <!-- 策略选择抽屉：使用 StrategyLibraryDrawer 组件 (chooser 模式) -->
      <StrategyLibraryDrawer
        v-model="strategyChooserVisible"
        mode="chooser"
        :only-research="true"
        :active-strategy-id="selectedStrategy?.id"
        drawer-title="引用策略"
        drawer-subtitle="选择来自策略研究的策略后，将自动更新执行配置"
        toolbar-placeholder="搜索策略名称 / 描述 / 分类"
        @select="handleLibrarySelect"
      />

      <section v-if="selectedStrategy?.requiresSpecialData" class="config-section">
        <div class="section-title">数据画像</div>
        <div class="form-grid form-grid--quad responsive-auto-grid">
          <div class="field-block">
            <label>数据画像</label>
            <el-input :model-value="selectedStrategyDataProfileLabel" disabled />
          </div>
          <div class="field-block">
            <label>Provider 状态</label>
            <el-input
              :model-value="
                selectedStrategyProviderReady ? '已接入真实 Provider' : '仅 Mock / 待接入'
              "
              disabled
            />
          </div>
          <div class="field-block field-block--span-2">
            <label>依赖字段</label>
            <el-input
              :model-value="selectedStrategyRequiredColumnsLabel"
              type="textarea"
              :rows="2"
              resize="none"
              disabled
            />
          </div>
        </div>
      </section>

      <section v-if="intradayWindowFields.length" class="config-section">
        <div class="section-title">观察窗口</div>
        <div class="form-grid form-grid--quad responsive-auto-grid">
          <div v-for="field in intradayWindowFields" :key="field.key" class="field-block">
            <label>{{ field.label }}</label>
            <el-input-number
              v-if="field.type === 'number' || field.type === 'integer'"
              :model-value="(params as any)[field.key]"
              :step="resolveStep(field)"
              :precision="field.type === 'integer' ? 0 : undefined"
              :controls="field.type !== 'integer'"
              size="default"
              controls-position="right"
              @update:model-value="
                (val: unknown) => {
                  if (val !== undefined) (params as any)[field.key] = val
                }
              "
            />
            <el-input
              v-else
              :model-value="(params as any)[field.key]"
              :placeholder="field.placeholder || `请输入${field.label}`"
              @update:model-value="
                (v: unknown) => {
                  ;(params as any)[field.key] = v
                }
              "
            />
            <span v-if="field.description" class="field-help">{{ field.description }}</span>
          </div>
        </div>
      </section>

      <section v-if="renderableStrategyParams.length" class="config-section">
        <div class="section-title">策略参数</div>
        <div class="form-grid form-grid--quad responsive-auto-grid">
          <div v-for="field in renderableStrategyParams" :key="field.key" class="field-block">
            <label>{{ field.label }}</label>
            <el-input-number
              v-if="field.type === 'number' || field.type === 'integer'"
              :model-value="(params as any)[field.key]"
              :step="resolveStep(field)"
              :precision="field.type === 'integer' ? 0 : undefined"
              :controls="field.type !== 'integer'"
              size="default"
              controls-position="right"
              @update:model-value="
                (val: unknown) => {
                  if (val !== undefined) (params as any)[field.key] = val
                }
              "
            />
            <el-switch
              v-else-if="field.type === 'boolean'"
              :model-value="(params as any)[field.key]"
              @update:model-value="
                (v: unknown) => {
                  ;(params as any)[field.key] = v
                }
              "
            />
            <el-select
              v-else-if="field.type === 'select'"
              :model-value="(params as any)[field.key]"
              size="default"
              :placeholder="field.placeholder || `请选择${field.label}`"
              @update:model-value="
                (v: unknown) => {
                  ;(params as any)[field.key] = v
                }
              "
            >
              <el-option
                v-for="option in field.options || []"
                :key="String(option.value)"
                :label="option.label"
                :value="option.value"
              />
            </el-select>
            <el-input
              v-else
              :model-value="(params as any)[field.key]"
              :placeholder="field.placeholder || `请输入${field.label}`"
              @update:model-value="
                (v: unknown) => {
                  ;(params as any)[field.key] = v
                }
              "
            />
            <span v-if="field.description" class="field-help">{{ field.description }}</span>
          </div>
        </div>
      </section>

      <section v-if="assetType === 'futures'" class="config-section">
        <div class="section-title">期货参数</div>
        <div class="form-grid form-grid--quad responsive-auto-grid">
          <div class="field-block">
            <label>保证金比率</label>
            <el-input-number
              v-model="params.margin_ratio"
              :min="0.05"
              :max="1"
              :step="0.01"
              :precision="2"
              size="default"
              controls-position="right"
            />
          </div>
          <div class="field-block">
            <label>合约乘数</label>
            <el-input-number
              v-model="params.contract_multiplier"
              :min="1"
              :max="10000"
              :step="1"
              size="default"
              controls-position="right"
            />
          </div>
        </div>
      </section>

      <section v-if="assetType === 'options'" class="config-section">
        <div class="section-title">期权参数</div>
        <div class="form-grid form-grid--quad responsive-auto-grid">
          <div class="field-block">
            <label>期权类型</label>
            <el-select v-model="params.option_type" size="default">
              <el-option label="认购（Call）" value="call" />
              <el-option label="认沽（Put）" value="put" />
            </el-select>
          </div>
          <div class="field-block field-block--date">
            <label>到期日</label>
            <el-date-picker
              :model-value="params.expiry_date as any"
              type="date"
              placeholder="选择到期日"
              format="YYYY-MM-DD"
              value-format="YYYY-MM-DD"
              size="default"
              @update:model-value="(v: unknown) => (params.expiry_date = v as string)"
            />
          </div>
          <div class="field-block">
            <label>行权价</label>
            <el-input-number
              v-model="params.strike_price"
              :min="0"
              :step="0.05"
              :precision="2"
              size="default"
              controls-position="right"
            />
          </div>
          <div class="field-block">
            <label>无风险利率</label>
            <el-input-number
              v-model="params.risk_free_rate"
              :min="0"
              :max="0.2"
              :step="0.001"
              :precision="3"
              size="default"
              controls-position="right"
            />
          </div>
        </div>
      </section>

      <section v-if="localDataSource === 'csv' && assetType === 'stock'" class="config-section">
        <div class="section-title">CSV 数据</div>
        <div class="upload-card">
          <div class="upload-card__head">
            <div>
              <div class="upload-title">上传本地 CSV</div>
              <p class="upload-subtitle"
                >支持 datetime/open/high/low/close/volume，兼容中英文字段名</p
              >
            </div>
            <el-upload
              :show-file-list="false"
              :auto-upload="false"
              :on-change="handleCsvSelect"
              accept=".csv"
            >
              <el-button type="primary" plain>选择 CSV</el-button>
            </el-upload>
          </div>
          <div v-if="uploadedCsv" class="upload-preview">
            <div class="upload-meta">
              <span>{{ uploadedCsv.filename }}</span>
              <span>{{ uploadedCsv.row_count }} 行</span>
            </div>
            <div class="upload-columns">字段：{{ uploadedCsv.columns.join(' / ') }}</div>
          </div>
        </div>
      </section>

      <section
        v-if="selectedStrategy?.requiresSpecialData && localDataSource !== 'csv'"
        class="config-section"
      >
        <div class="section-title">特殊数据</div>
        <div class="upload-card upload-card--special">
          <div class="upload-card__head upload-card__head--stack">
            <div>
              <div class="upload-title">上传特殊数据 CSV</div>
              <p class="upload-subtitle">
                当前策略需要 {{ selectedStrategyDataProfileLabel }} 扩展列；请上传包含
                {{ selectedStrategyRequiredColumnsLabel }} 的 CSV 文件。
              </p>
            </div>
            <el-upload
              :show-file-list="false"
              :auto-upload="false"
              :on-change="handleSpecialDataSelect"
              accept=".csv"
            >
              <el-button type="primary" plain>选择特殊数据 CSV</el-button>
            </el-upload>
          </div>
          <div class="special-data-status" :class="specialDataReady ? 'is-ready' : 'is-pending'">
            <i :class="specialDataReady ? 'ri-checkbox-circle-line' : 'ri-alert-line'"></i>
            <span>{{ specialDataStatusText }}</span>
          </div>
          <div v-if="uploadedSpecialData" class="upload-preview">
            <div class="upload-meta">
              <span>{{ uploadedSpecialData.filename }}</span>
              <span>{{ uploadedSpecialData.row_count }} 行</span>
            </div>
            <div class="upload-columns">字段：{{ uploadedSpecialData.columns.join(' / ') }}</div>
          </div>
        </div>
      </section>

      <div class="config-panel__footer">
        <el-button
          type="primary"
          class="run-button"
          :loading="loading"
          :disabled="!canRun"
          size="large"
          @click="runBacktest()"
        >
          <i v-if="!loading" class="ri-play-fill"></i>
          <span>{{ loading ? '回测中...' : runButtonText }}</span>
        </el-button>
      </div>
    </div>
  </div>
</template>
<script setup lang="ts">
  import BacktestBaseParamsSection from './BacktestBaseParamsSection.vue'
  import BacktestRunSummary from './BacktestRunSummary.vue'
  import ExecutionLiquiditySection from './ExecutionLiquiditySection.vue'
  import StrategyLibraryDrawer from '@/views/quant-analysis/strategy/components/StrategyLibraryDrawer.vue'
  import type { UploadFile } from '@/utils/element'
  import type { BacktestResult, BacktestRequest } from '@/api/quant/backtrader'
  import {
    useBacktestConfigState,
    useBacktestConfigFormatters,
    useBacktestConfigActions
  } from './composables'

  defineOptions({ name: 'BacktestConfigInner' })

  const props = defineProps<{
    assetType?: 'stock' | 'futures' | 'options'
    forcedDataSource?: string | null
  }>()

  const emit = defineEmits<{
    'backtest-start': [payload: { taskId: string }]
    'backtest-complete': [result: BacktestResult] // NOTE: BacktestResult 类型需与运行时数据对齐
    'config-change': [
      payload: {
        params: BacktestRequest
        selectedSymbols: string[]
        dataSource: string
        strategyId: string
      }
    ]
  }>()

  // ── Layer 1: State ───────────────────────────────────────────────────────
  // Props 暴露为模板变量
  const assetType = props.assetType
  // 只创建一个 state 实例，供模板和 actions 共享
  const state = useBacktestConfigState({
    assetType: props.assetType,
    forcedDataSource: props.forcedDataSource
  })
  const {
    params,
    selectedSymbols,
    recentSymbols,
    uploadedCsv,
    uploadedSpecialData,
    strategyChooserVisible,
    loading,
    streamState,
    streamTimeline,
    selectedStrategy,
    currentTask,
    localDataSource,
    presetSymbols,
    benchmarkPresetSymbols,
    invalidSymbols,
    isBatchMode,
    xtquantConnected,
    selectedStrategyProviderReady,
    selectedStrategyDataProfileLabel,
    selectedStrategyRequiredColumnsLabel,
    specialDataReady,
    specialDataStatusText,
    strategyLifecycleLabel,
    strategyRuntimeLabel,
    strategyAssetScopeLabel,
    strategyParams,
    renderableStrategyParams,
    intradayWindowFields,
    assetLabel,
    symbolPlaceholder,
    benchmarkPlaceholder,
    runModeText,
    runButtonText,
    canRun,
    resetBaseParams,
    dedupeSymbols,
    clearSymbols,
    removeSymbol,
    applyFactorPreset
  } = state

  // latestTask 是 currentTask 的别名（模板 prop 名称）
  const latestTask = currentTask

  // ── Layer 2: Formatters ─────────────────────────────────────────────────
  const { formatStreamStepLabel, normalizeTaskMessage, formatTaskStatusLabel, resolveStep } =
    useBacktestConfigFormatters()

  // ── Layer 3: Actions ────────────────────────────────────────────────────
  // 使用同一个 state 实例，确保状态同步
  const {
    handleImportText,
    handleCsvSelect,
    handleSpecialDataSelect,
    handleLibrarySelect,
    runBacktest,
    cancelActiveBacktest,
    setupWatchers
  } = useBacktestConfigActions(state, (result) => emit('backtest-complete', result))

  // ── Watches ────────────────────────────────────────────────────────────
  setupWatchers()

  defineExpose({ cancelActiveBacktest, applyFactorPreset })
</script>

<style scoped lang="scss">
  @use '../../../views/quant-analysis/quant-common';

  .backtest-config--embedded {
    width: 100%;
  }

  .config-panel {
    display: flex;
    flex-direction: column;
    gap: 20px;
    padding: 0;
    overflow-y: visible;

    // 确保面板内所有表单控件撑满格子
    :deep(.el-date-editor),
    :deep(.el-input-number),
    :deep(.el-select),
    :deep(.el-input),
    :deep(.el-date-editor.el-input__wrapper) {
      width: 100%;
    }
  }

  .config-panel__head {
    display: flex;
    gap: 16px;
    align-items: flex-start;
    justify-content: space-between;
  }

  .config-panel__tools {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }

  .panel-eyebrow {
    margin-bottom: 6px;
    font-size: 11px;
    color: var(--art-gray-600);
    text-transform: uppercase;
    letter-spacing: 0.18em;
  }

  .panel-title {
    margin: 0;
    font-size: 20px;
    font-weight: 700;
    color: var(--art-gray-900);
  }

  .panel-subtitle {
    margin: 8px 0 0;
    font-size: 12px;
    line-height: 1.6;
    color: var(--art-gray-600);
  }

  .glass-subcard {
    padding: 14px 16px;
    background: linear-gradient(135deg, rgb(59 130 246 / 8%), rgb(15 23 42 / 2%));
    border: 1px solid rgb(59 130 246 / 12%);
    border-radius: 16px;
  }

  .run-summary__main {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 12px;
  }

  .run-stream-status {
    display: flex;
    flex-direction: column;
    gap: 8px;
    margin-top: 14px;
  }

  .run-stream-status__meta {
    display: flex;
    gap: 12px;
    justify-content: space-between;
    font-size: 12px;
    color: var(--art-gray-600);
  }

  .run-stream-rail {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    align-items: flex-start;
    margin-top: 12px;
  }

  .run-task-chip {
    display: inline-flex;
    flex-wrap: wrap;
    gap: 10px;
    align-items: center;
    padding: 10px 14px;
    margin-top: 0;
    background: linear-gradient(135deg, rgb(255 255 255 / 86%), rgb(241 245 249 / 92%));
    border: 1px solid rgb(148 163 184 / 24%);
    border-radius: 16px;
    box-shadow: 0 10px 24px rgb(15 23 42 / 8%);
  }

  .run-task-chip__label {
    font-size: 11px;
    font-weight: 700;
    color: var(--art-gray-500);
    text-transform: uppercase;
    letter-spacing: 0.08em;
  }

  .run-task-chip__name {
    font-size: 13px;
    color: var(--art-gray-900);
  }

  .run-task-chip__status,
  .run-task-chip__progress {
    display: inline-flex;
    align-items: center;
    height: 26px;
    padding: 0 10px;
    font-size: 12px;
    font-weight: 600;
    border-radius: 999px;
  }

  .run-task-chip__status {
    color: var(--art-gray-700);
    background: rgb(148 163 184 / 16%);
  }

  .run-task-chip__status.is-success {
    color: #15803d;
    background: rgb(22 163 74 / 14%);
  }

  .run-task-chip__status.is-running,
  .run-task-chip__status.is-queued {
    color: #2563eb;
    background: rgb(59 130 246 / 14%);
  }

  .run-task-chip__status.is-failed,
  .run-task-chip__status.is-cancelled {
    color: var(--art-danger);
    background: rgb(220 38 38 / 14%);
  }

  .run-task-chip__progress {
    color: var(--art-gray-800);
    background: rgb(15 23 42 / 6%);
  }

  .run-task-detail {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    margin-top: 10px;
    font-size: 12px;
    color: var(--art-gray-600);
  }

  .run-stream-timeline {
    display: flex;
    flex: 1 1 520px;
    flex-wrap: wrap;
    gap: 10px;
    align-items: stretch;
  }

  .run-stream-timeline__item {
    display: grid;
    flex: 0 1 auto;
    grid-template-columns: 12px 1fr;
    gap: 10px;
    align-items: center;
    min-height: 48px;
    padding: 10px 12px;
    white-space: nowrap;
    background: rgb(255 255 255 / 55%);
    border: 1px solid rgb(148 163 184 / 16%);
    border-radius: 12px;
  }

  .run-stream-timeline__dot {
    width: 10px;
    height: 10px;
    margin-top: 4px;
    background: #94a3b8;
    border-radius: 999px;
  }

  .run-stream-timeline__body {
    display: flex;
    gap: 8px;
    align-items: center;
  }

  .run-stream-timeline__body strong {
    font-size: 12px;
    color: var(--art-gray-800);
  }

  .run-stream-timeline__body span {
    font-size: 12px;
    color: var(--art-gray-600);
  }

  .run-stream-timeline__item.is-success .run-stream-timeline__dot {
    background: var(--art-success);
  }

  .run-stream-timeline__item.is-danger .run-stream-timeline__dot {
    background: var(--art-danger);
  }

  .run-task-detail .is-error {
    font-weight: 600;
    color: var(--art-danger);
  }

  .summary-item {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }

  .summary-item--wide {
    grid-column: span 2;
  }

  .summary-label {
    font-size: 11px;
    color: var(--art-gray-500);
    text-transform: uppercase;
    letter-spacing: 0.08em;
  }

  .config-section {
    display: flex;
    flex-direction: column;
    gap: 14px;
  }

  .section-title {
    font-size: 13px;
    font-weight: 700;
    color: var(--art-gray-700);
    text-transform: uppercase;
    letter-spacing: 0.08em;
  }

  .form-grid {
    display: grid;
    gap: 12px;
  }

  .form-grid--quad {
    grid-template-columns: repeat(4, minmax(0, 1fr));

    @media (width <= 1280px) {
      grid-template-columns: repeat(3, minmax(0, 1fr));
    }

    @media (width <= 960px) {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }

    @media (max-width: ($breakpoint-sm - 1px)) {
      grid-template-columns: 1fr;
    }
  }

  .responsive-auto-grid {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }

  .field-block--span-2 {
    grid-column: span 2;
  }

  .field-block {
    display: flex;
    flex-direction: column;
    gap: 8px;

    label {
      font-size: 12px;
      font-weight: 600;
      color: var(--art-gray-700);
    }

    // 日期选择器、下拉、数字输入框全部撑满格子
    :deep(.el-date-editor),
    :deep(.el-input-number),
    :deep(.el-select),
    :deep(.el-input) {
      width: 100%;
    }
  }

  // 开关行：4列等宽，标签在左、开关在右
  .compact-switch-grid {
    grid-template-columns: repeat(4, minmax(0, 1fr));
    align-items: start;

    .field-block--switch {
      flex-direction: row;
      gap: 8px;
      align-items: center;
      justify-content: space-between;
      padding: 8px 12px;
      background: rgb(15 23 42 / 3%);
      border: 1px solid rgb(148 163 184 / 14%);
      border-radius: var(--radius-lg);

      label {
        flex: 1 1 0;
        min-width: 0;
        margin: 0;
        font-size: 12px;
        line-height: 1.4;
        color: var(--art-gray-700);
      }
    }
  }

  // 响应式：1280px 以下折为 3 列
  @media (width <= 1280px) {
    .responsive-auto-grid {
      grid-template-columns: repeat(3, minmax(0, 1fr));
    }

    .compact-switch-grid {
      grid-template-columns: repeat(3, minmax(0, 1fr));
    }
  }

  // 响应式：960px 以下折为 2 列
  @media (width <= 960px) {
    .responsive-auto-grid {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }

    .compact-switch-grid {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }

    .field-block--span-2 {
      grid-column: span 2;
    }
  }

  // 响应式：640px 以下单列
  @media (max-width: ($breakpoint-sm - 1px)) {
    .responsive-auto-grid,
    .form-grid--quad {
      grid-template-columns: 1fr;
    }

    .compact-switch-grid {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }

    .field-block--span-2 {
      grid-column: span 1;
    }
  }

  .selected-symbols-tip {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    align-items: center;
    font-size: 12px;
    color: var(--art-gray-600);
  }

  .mode-pill {
    padding: 4px 10px;
    font-weight: 600;
    color: #2563eb;
    background: rgb(59 130 246 / 10%);
    border-radius: 999px;
  }

  .mode-pill--batch {
    color: #059669;
    background: rgb(16 185 129 / 12%);
  }

  .mode-pill--warn {
    color: #b45309;
    background: rgb(245 158 11 / 14%);
  }

  .symbol-chip-list {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }

  .symbol-chip {
    display: inline-flex;
    gap: 6px;
    align-items: center;
    padding: 6px 10px;
    color: var(--art-gray-700);
    cursor: pointer;
    background: rgb(15 23 42 / 6%);
    border: none;
    border-radius: 999px;
  }

  .symbol-chip.is-invalid {
    color: #b91c1c;
    background: rgb(239 68 68 / 12%);
  }

  .upload-card {
    padding: 14px;
    background: rgb(59 130 246 / 6%);
    border: 1px dashed rgb(59 130 246 / 35%);
    border-radius: var(--radius-lg);
  }

  .upload-card__head {
    display: flex;
    gap: 12px;
    align-items: flex-start;
    justify-content: space-between;
  }

  .upload-card__head--stack {
    align-items: flex-start;
  }

  .upload-title {
    font-size: 14px;
    font-weight: 700;
    color: var(--art-gray-900);
  }

  .upload-subtitle,
  .upload-columns,
  .upload-meta {
    font-size: 12px;
    color: var(--art-gray-600);
  }

  .upload-preview {
    display: flex;
    flex-direction: column;
    gap: 6px;
    margin-top: 12px;
  }

  .upload-meta {
    display: flex;
    gap: 12px;
    justify-content: space-between;
  }

  .special-data-status {
    display: inline-flex;
    gap: 8px;
    align-items: center;
    padding: 8px 12px;
    margin-top: 12px;
    font-size: 12px;
    font-weight: 600;
    border-radius: 999px;
  }

  .special-data-status.is-ready {
    color: #15803d;
    background: rgb(34 197 94 / 14%);
  }

  .special-data-status.is-pending {
    color: #b45309;
    background: rgb(245 158 11 / 14%);
  }

  .config-panel__footer {
    margin-top: 8px;
  }
</style>
