<template>
  <div class="gpb-wrap glass-card">
    <!-- 第一行：主参数 -->
    <div class="gpb-row gpb-row--main">
      <!-- 标的代码 -->
      <div class="gpb-field">
        <span class="gpb-label">标的</span>
        <el-select
          v-model="state.symbol"
          filterable
          allow-create
          placeholder="000001.SZ"
          class="gpb-select gpb-select--symbol"
          size="small"
          @change="onSymbolChange"
        >
          <el-option v-for="s in recentSymbols" :key="s" :label="s" :value="s" />
        </el-select>
      </div>

      <!-- K线周期 -->
      <div class="gpb-field">
        <span class="gpb-label">周期</span>
        <el-select v-model="state.period" class="gpb-select gpb-select--period" size="small">
          <el-option label="日线" value="1d" />
          <el-option label="周线" value="1w" />
        </el-select>
      </div>

      <!-- 因子选择 -->
      <div class="gpb-field gpb-field--factor">
        <span class="gpb-label">因子</span>
        <el-select
          v-model="state.factorName"
          filterable
          placeholder="选择因子"
          class="gpb-select gpb-select--factor"
          size="small"
        >
          <el-option v-for="f in factorList" :key="f.value" :label="f.label" :value="f.value">
            <div class="gpb-factor-opt">
              <span>{{ f.label }}</span>
              <span class="gpb-factor-cat">{{ f.category }}</span>
            </div>
          </el-option>
        </el-select>
        <FactorFormulaTooltip :factor-name="state.factorName" />
        <button class="gpb-icon-btn" title="打开因子库" @click="emit('openFactorLibrary')">
          <i class="ri-archive-line" />
        </button>
      </div>

      <!-- K线数 滑块 -->
      <div class="gpb-field gpb-field--count">
        <span class="gpb-label"
          >K线数 <b>{{ state.count }}</b></span
        >
        <el-slider
          v-model="state.count"
          :min="50"
          :max="500"
          :step="10"
          :show-tooltip="false"
          class="gpb-slider"
          size="small"
        />
        <span class="gpb-years">{{ yearsLabel }}</span>
      </div>

      <!-- 中性化 -->
      <div class="gpb-field">
        <span class="gpb-label">中性化</span>
        <el-select v-model="state.neutralize" class="gpb-select gpb-select--neutral" size="small">
          <el-option
            v-for="opt in NEUTRALIZE_OPTIONS"
            :key="opt.value"
            :label="opt.label"
            :value="opt.value"
          />
        </el-select>
      </div>

      <!-- 预处理折叠触发 -->
      <button
        class="gpb-preprocess-btn"
        :class="{ 'gpb-preprocess-btn--active': showPreprocess }"
        @click="showPreprocess = !showPreprocess"
      >
        <i class="ri-settings-4-line" />
        预处理
        <i
          :class="showPreprocess ? 'ri-arrow-up-s-line' : 'ri-arrow-down-s-line'"
          class="gpb-preprocess-arrow"
        />
      </button>
    </div>

    <!-- 预处理高级选项（默认收起） -->
    <div v-if="showPreprocess" class="gpb-row gpb-row--preprocess">
      <div class="gpb-field">
        <span class="gpb-label">异常值</span>
        <el-select
          v-model="state.outlierMethod"
          class="gpb-select gpb-select--preprocess"
          size="small"
        >
          <el-option label="3-sigma" value="3std" />
          <el-option label="MAD" value="mad" />
          <el-option label="Winsorize" value="winsorize" />
          <el-option label="不处理" value="none" />
        </el-select>
      </div>
      <div class="gpb-field">
        <span class="gpb-label">标准化</span>
        <el-select
          v-model="state.standardizeMethod"
          class="gpb-select gpb-select--preprocess"
          size="small"
        >
          <el-option label="Z-score" value="zscore" />
          <el-option label="Min-Max" value="minmax" />
          <el-option label="Rank" value="rank" />
          <el-option label="不处理" value="none" />
        </el-select>
      </div>
      <div class="gpb-field">
        <span class="gpb-label">缺失值</span>
        <el-select
          v-model="state.missingMethod"
          class="gpb-select gpb-select--preprocess"
          size="small"
        >
          <el-option label="填充均值" value="fillmean" />
          <el-option label="前向填充" value="ffill" />
          <el-option label="删除" value="drop" />
          <el-option label="不处理" value="none" />
        </el-select>
      </div>
    </div>

    <!-- 第二行：模式切换 + 操作按钮 -->
    <div class="gpb-row gpb-row--guide">
      <AnalysisPathGuide
        :active-mode="state.activeMode"
        :completed-steps="completedSteps"
        @jump="onJumpStep"
      />
      <div class="gpb-guide-actions">
        <button class="gpb-editor-btn" title="因子编辑器" @click="emit('openEditor')">
          <i class="ri-code-s-slash-line" />
          编辑器
        </button>
        <!-- 定时刷新开关（B6） -->
        <button
          class="gpb-editor-btn"
          :class="{ 'gpb-refresh-btn--active': autoRefreshEnabled }"
          title="定时刷新"
          @click="toggleAutoRefresh"
        >
          <i :class="autoRefreshEnabled ? 'ri-pulse-line' : 'ri-refresh-line'" />
          {{ autoRefreshEnabled ? `${formatCountdown(autoRefreshCountdown)}` : '刷新' }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ref } from 'vue'
  import { useGlobalParams } from '../composables/core/useGlobalParams'
  import { useFactorState } from '../composables/core/useFactorState'
  import { NEUTRALIZE_OPTIONS } from '../constants/factor-ui'
  import type { ResearchModeKey } from '../constants/factor-ui'
  import AnalysisPathGuide from './AnalysisPathGuide.vue'
  import FactorFormulaTooltip from './FactorFormulaTooltip.vue'
  import { useFactorAutoRefresh } from '../composables/infra/useFactorAutoRefresh'

  const emit = defineEmits<{
    openFactorLibrary: []
    openEditor: []
    jumpMode: [mode: ResearchModeKey]
  }>()

  const { state, recentSymbols, yearsLabel, addRecentSymbol, completedSteps } = useGlobalParams()
  const { factorList } = useFactorState()
  const {
    autoRefreshEnabled,
    autoRefreshCountdown,
    startAutoRefresh,
    stopAutoRefresh,
    formatCountdown
  } = useFactorAutoRefresh()

  /** 预处理选项展开/收起 */
  const showPreprocess = ref(false)

  function onSymbolChange(val: string) {
    if (val) addRecentSymbol(val)
  }

  function onJumpStep(stepKey: ResearchModeKey) {
    state.activeMode = stepKey
    emit('jumpMode', stepKey)
  }

  function toggleAutoRefresh() {
    if (autoRefreshEnabled.value) {
      stopAutoRefresh()
    } else {
      startAutoRefresh()
    }
  }
</script>

<style lang="scss" scoped>
  .gpb-wrap {
    padding: 12px 18px;
    margin-bottom: 14px;
    display: flex;
    flex-direction: column;
    gap: 10px;
    border-radius: 16px;
  }

  .gpb-row {
    display: flex;
    align-items: center;
    gap: 12px;
    flex-wrap: wrap;

    &--guide {
      gap: 8px;
      flex-wrap: wrap;
    }

    &--guide > .gpb-guide-actions {
      display: flex;
      align-items: center;
      gap: 6px;
      flex-shrink: 0;
      margin-left: auto;
    }
  }

  .gpb-field {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-shrink: 0;

    &--factor {
      flex: 1;
      min-width: 200px;
    }

    &--count {
      flex: 1.2;
      min-width: 200px;
    }
  }

  .gpb-label {
    font-size: 12px;
    font-weight: 600;
    color: var(--art-gray-600);
    white-space: nowrap;

    b {
      font-variant-numeric: tabular-nums;
      color: var(--el-color-primary);
      margin-left: 2px;
    }
  }

  .gpb-select {
    &--symbol {
      width: 140px;
    }
    &--period {
      width: 90px;
    }
    &--factor {
      flex: 1;
    }
    &--neutral {
      width: 120px;
    }
  }

  .gpb-slider {
    flex: 1;
    min-width: 80px;
    max-width: 140px;
  }

  .gpb-years {
    font-size: 11px;
    color: var(--art-gray-400);
    white-space: nowrap;
  }

  .gpb-factor-opt {
    display: flex;
    justify-content: space-between;
    gap: 12px;
    align-items: center;
  }

  .gpb-factor-cat {
    font-size: 11px;
    color: var(--el-text-color-placeholder);
  }

  .gpb-icon-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 28px;
    height: 28px;
    border-radius: 8px;
    border: 1px solid var(--el-border-color);
    background: transparent;
    color: var(--art-gray-600);
    cursor: pointer;
    font-size: 14px;
    transition: all 0.15s ease;
    flex-shrink: 0;

    &:hover {
      color: var(--el-color-primary);
      border-color: var(--el-color-primary);
      background: rgba(59, 130, 246, 0.06);
    }
  }

  .gpb-editor-btn {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 5px 12px;
    border-radius: 8px;
    border: 1px solid var(--el-border-color);
    background: transparent;
    color: var(--art-gray-600);
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
    transition: all 0.15s ease;
    flex-shrink: 0;

    i {
      font-size: 14px;
    }

    &:hover {
      color: var(--el-color-primary);
      border-color: var(--el-color-primary);
      background: rgba(59, 130, 246, 0.06);
    }
  }

  /* 预处理按钮 */
  .gpb-preprocess-btn {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 4px 10px;
    border-radius: 8px;
    border: 1px solid var(--el-border-color);
    background: transparent;
    color: var(--art-gray-600);
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
    transition: all 0.15s ease;
    flex-shrink: 0;

    &--active {
      color: var(--el-color-primary);
      border-color: var(--el-color-primary);
      background: rgba(59, 130, 246, 0.06);
    }

    &:hover {
      color: var(--el-color-primary);
      border-color: var(--el-color-primary);
    }
  }

  .gpb-preprocess-arrow {
    font-size: 12px;
  }

  .gpb-row--preprocess {
    padding: 8px 12px;
    background: rgba(99, 102, 241, 0.03);
    border-radius: 10px;
    border: 1px solid rgba(99, 102, 241, 0.08);
  }

  .gpb-select--preprocess {
    width: 110px;
  }

  /* 定时刷新按钮 */
  .gpb-refresh-btn--active {
    color: #22c55e;
    border-color: #22c55e;
    background: rgba(34, 197, 94, 0.06);
  }
</style>
