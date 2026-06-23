<template>
  <div class="fcp-shell">
    <!-- 介绍卡 -->
    <div class="fcp-intro glass-card">
      <div>
        <h3>因子加权合成</h3>
        <p
          >将多个因子按自定义权重加权组合，生成综合因子信号。拖拽滑块调整权重，实时预览合成因子表现。</p
        >
      </div>
    </div>

    <div class="grid grid-cols-12 gap-4">
      <!-- 左侧：权重配置 + 操作 -->
      <div class="col-span-12 lg:col-span-4">
        <div class="glass-card p-4">
          <h3 class="fa-panel-title mb-4">权重配置</h3>

          <!-- 添加因子 -->
          <div class="fcp-add-row">
            <el-select
              size="small"
              filterable
              placeholder="选择因子添加"
              class="fcp-add-select"
              :model-value="null"
              @change="onAddFactor"
            >
              <el-option
                v-for="f in availableFactors"
                :key="f.value"
                :label="f.label"
                :value="f.value"
              >
                <div class="fcp-factor-opt">
                  <span>{{ f.label }}</span>
                  <span class="fcp-factor-cat">{{ f.category }}</span>
                </div>
              </el-option>
            </el-select>
            <el-button size="small" @click="equalizeWeights">
              <i class="ri-scales-3-line"></i> 等权
            </el-button>
          </div>

          <!-- 已添加因子列表 + 权重滑块 -->
          <div v-if="weightedFactors.length > 0" class="fcp-weight-list">
            <div v-for="wf in weightedFactors" :key="wf.factorName" class="fcp-weight-item">
              <div class="fcp-weight-header">
                <span class="fcp-weight-name">{{ wf.label }}</span>
                <el-tag size="small" type="info">{{ wf.category }}</el-tag>
                <button class="fcp-weight-remove" title="移除" @click="removeFactor(wf.factorName)">
                  <i class="ri-close-line" />
                </button>
              </div>
              <div class="fcp-weight-slider-row">
                <el-slider
                  :model-value="wf.weight"
                  :min="0"
                  :max="100"
                  :step="1"
                  :show-tooltip="false"
                  class="fcp-slider"
                  @update:model-value="(v: number) => updateWeight(wf.factorName, v)"
                />
                <el-input-number
                  :model-value="wf.weight"
                  :min="0"
                  :max="100"
                  size="small"
                  controls-position="right"
                  class="fcp-weight-num"
                  @update:model-value="
                    (v: number | undefined) => updateWeight(wf.factorName, v ?? 0)
                  "
                />
              </div>
            </div>
          </div>
          <div v-else class="fcp-empty-hint">
            <i class="ri-add-circle-line"></i>
            <p>点击上方下拉框添加因子</p>
          </div>

          <!-- 归一化提示 -->
          <div v-if="weightedFactors.length > 0" class="fcp-norm-hint">
            <i class="ri-information-line"></i>
            权重自动归一化：当前总和 {{ totalWeight }}%
            <span v-if="totalWeight !== 100" class="fcp-norm-warn">（将按比例归一化至 100%）</span>
          </div>

          <!-- 操作按钮 -->
          <div class="fcp-actions">
            <el-button
              type="primary"
              :loading="compositionLoading"
              :disabled="weightedFactors.length < 2"
              @click="runCompositionPreview"
            >
              <i
                :class="
                  compositionLoading ? 'ri-loader-4-line animate-spin' : 'ri-play-circle-line'
                "
              />
              预览合成因子
            </el-button>
          </div>
        </div>

        <!-- 合成预览结果卡 -->
        <div v-if="compositionPreview.compositeName" class="glass-card p-4 mt-4">
          <h3 class="fa-panel-title mb-3">合成因子预览</h3>
          <div class="fcp-preview-name">
            <i class="ri-merge-cells-horizontal"></i>
            {{ compositionPreview.compositeName }}
          </div>
          <div class="fcp-preview-stats">
            <div class="fcp-preview-stat">
              <span class="fcp-preview-label">IC 均值</span>
              <span class="fcp-preview-value">{{
                compositionPreview.icMean != null ? compositionPreview.icMean.toFixed(4) : '--'
              }}</span>
            </div>
            <div class="fcp-preview-stat">
              <span class="fcp-preview-label">ICIR</span>
              <span class="fcp-preview-value">{{
                compositionPreview.icir != null ? compositionPreview.icir.toFixed(2) : '--'
              }}</span>
            </div>
            <div class="fcp-preview-stat">
              <span class="fcp-preview-label">IC 胜率</span>
              <span class="fcp-preview-value">{{
                compositionPreview.icWinRate != null
                  ? (compositionPreview.icWinRate * 100).toFixed(1) + '%'
                  : '--'
              }}</span>
            </div>
          </div>
        </div>

        <!-- 方案管理 -->
        <div class="glass-card p-4 mt-4">
          <h3 class="fa-panel-title mb-3">方案管理</h3>
          <el-input v-model="schemeName" size="small" placeholder="方案名称" class="mb-3" />
          <div class="fcp-scheme-actions">
            <el-button size="small" @click="saveScheme">
              <i class="ri-save-line"></i> 保存方案
            </el-button>
            <el-button
              size="small"
              type="warning"
              plain
              :disabled="weightedFactors.length < 2"
              @click="exportToBacktest"
            >
              <i class="ri-rocket-line"></i> 导出到回测
            </el-button>
          </div>
          <div v-if="savedSchemes.length > 0" class="fcp-scheme-list">
            <div
              v-for="s in savedSchemes"
              :key="s.name"
              class="fcp-scheme-item"
              @click="loadScheme(s)"
            >
              <span class="fcp-scheme-name">{{ s.name }}</span>
              <span class="fcp-scheme-count">{{ s.factors.length }}因子</span>
            </div>
          </div>
        </div>
      </div>

      <!-- 右侧：权重可视化 -->
      <div class="col-span-12 lg:col-span-8">
        <div class="glass-card p-4">
          <h3 class="fa-panel-title mb-3">权重分布</h3>
          <template v-if="normalizedWeights.length > 0">
            <div class="fcp-bar-chart">
              <div v-for="wf in normalizedWeights" :key="wf.factorName" class="fcp-bar-row">
                <span class="fcp-bar-label">{{ wf.label }}</span>
                <div class="fcp-bar-track">
                  <div
                    class="fcp-bar-fill"
                    :style="{ width: (wf.normalizedWeight * 100).toFixed(1) + '%' }"
                  />
                </div>
                <span class="fcp-bar-pct">{{ (wf.normalizedWeight * 100).toFixed(1) }}%</span>
              </div>
            </div>

            <!-- 归一化权重表 -->
            <el-table :data="normalizedWeights" size="small" class="mt-4">
              <el-table-column prop="label" label="因子" />
              <el-table-column prop="category" label="分类" width="100" />
              <el-table-column label="原始权重" width="100" align="right">
                <template #default="{ row }">{{ row.weight }}%</template>
              </el-table-column>
              <el-table-column label="归一化权重" width="120" align="right">
                <template #default="{ row }"
                  >{{ (row.normalizedWeight * 100).toFixed(2) }}%</template
                >
              </el-table-column>
            </el-table>
          </template>
          <div v-else class="fcp-empty-viz">
            <i class="ri-pie-chart-line" style="font-size: 48px; opacity: 0.2"></i>
            <p>添加因子后显示权重分布</p>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  // @ts-nocheck
  import { computed } from 'vue'
  import { useFactorComposition } from '../composables/analysis/useFactorComposition'

  const {
    weightedFactors,
    schemeName,
    compositionLoading,
    compositionPreview,
    savedSchemes,
    normalizedWeights,
    availableFactors,
    addFactor,
    removeFactor,
    updateWeight,
    equalizeWeights,
    runCompositionPreview,
    saveScheme,
    loadScheme,
    exportToBacktest
  } = useFactorComposition()

  const totalWeight = computed(() => weightedFactors.value.reduce((s, f) => s + f.weight, 0))

  function onAddFactor(val: string) {
    if (val) addFactor(val)
  }

  defineOptions({ name: 'FactorCompositionPanel' })
</script>

<style lang="scss" scoped>
  @use '../factor-common';

  .fcp-shell {
    display: flex;
    flex-direction: column;
    gap: 16px;
    padding: 0 4px;
  }

  .fcp-intro {
    padding: 16px;
    h3 {
      margin: 0 0 6px;
      font-size: 18px;
      font-weight: 800;
      color: var(--qa-text, var(--art-gray-900));
    }
    p {
      margin: 0;
      font-size: 13px;
      color: var(--qa-text-sub, var(--art-gray-700));
      line-height: 1.5;
    }
  }

  // ── 权重配置 ──────────────────────────────────────────────────────────────

  .fcp-add-row {
    display: flex;
    gap: 8px;
    margin-bottom: 14px;
  }

  .fcp-add-select {
    flex: 1;
  }

  .fcp-factor-opt {
    display: flex;
    justify-content: space-between;
    gap: 12px;
    align-items: center;
  }

  .fcp-factor-cat {
    font-size: 11px;
    color: var(--el-text-color-placeholder);
  }

  .fcp-weight-list {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .fcp-weight-item {
    padding: 10px 12px;
    border-radius: 10px;
    border: 1px solid var(--qa-border, rgba(148, 163, 184, 0.16));
    background: rgba(255, 255, 255, 0.5);
  }

  .fcp-weight-header {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 8px;
  }

  .fcp-weight-name {
    font-size: 13px;
    font-weight: 700;
    color: var(--qa-text, var(--art-gray-900));
    flex: 1;
  }

  .fcp-weight-remove {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 20px;
    height: 20px;
    border-radius: 50%;
    border: none;
    background: transparent;
    color: var(--art-gray-400);
    cursor: pointer;
    font-size: 14px;
    transition: all 0.15s;

    &:hover {
      color: var(--el-color-danger);
      background: rgba(245, 108, 108, 0.08);
    }
  }

  .fcp-weight-slider-row {
    display: flex;
    align-items: center;
    gap: 10px;
  }

  .fcp-slider {
    flex: 1;
  }

  .fcp-weight-num {
    width: 80px;
  }

  .fcp-empty-hint {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 6px;
    padding: 24px;
    color: var(--qa-text-sub, var(--art-gray-700));
    font-size: 13px;
    i {
      font-size: 28px;
      opacity: 0.3;
    }
  }

  .fcp-norm-hint {
    display: flex;
    align-items: center;
    gap: 4px;
    margin-top: 10px;
    padding: 8px 12px;
    border-radius: 8px;
    background: rgba(59, 130, 246, 0.04);
    border: 1px solid rgba(59, 130, 246, 0.1);
    font-size: 11px;
    color: var(--qa-text-sub, var(--art-gray-700));
  }

  .fcp-norm-warn {
    color: var(--art-warning);
    font-weight: 600;
  }

  .fcp-actions {
    margin-top: 14px;
    display: flex;
    gap: 8px;
  }

  // ── 预览 ──────────────────────────────────────────────────────────────────

  .fcp-preview-name {
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 14px;
    font-weight: 700;
    color: var(--el-color-primary);
    margin-bottom: 12px;
    padding: 8px 12px;
    background: rgba(59, 130, 246, 0.06);
    border-radius: 8px;
  }

  .fcp-preview-stats {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 8px;
  }

  .fcp-preview-stat {
    text-align: center;
    padding: 10px;
    border-radius: 8px;
    border: 1px solid var(--qa-border, rgba(148, 163, 184, 0.16));
  }

  .fcp-preview-label {
    display: block;
    font-size: 11px;
    color: var(--qa-text-sub, var(--art-gray-700));
    margin-bottom: 4px;
  }

  .fcp-preview-value {
    font-size: 18px;
    font-weight: 800;
    color: var(--qa-text, var(--art-gray-900));
    font-variant-numeric: tabular-nums;
  }

  // ── 方案管理 ──────────────────────────────────────────────────────────────

  .fcp-scheme-actions {
    display: flex;
    gap: 8px;
    margin-bottom: 12px;
  }

  .fcp-scheme-list {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }

  .fcp-scheme-item {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 8px 12px;
    border-radius: 8px;
    border: 1px solid var(--qa-border, rgba(148, 163, 184, 0.16));
    cursor: pointer;
    transition: all 0.15s;

    &:hover {
      border-color: var(--el-color-primary);
      background: rgba(59, 130, 246, 0.04);
    }
  }

  .fcp-scheme-name {
    font-size: 13px;
    font-weight: 600;
    color: var(--qa-text, var(--art-gray-900));
  }

  .fcp-scheme-count {
    font-size: 11px;
    color: var(--qa-text-sub, var(--art-gray-700));
  }

  // ── 权重可视化 ──────────────────────────────────────────────────────────

  .fcp-bar-chart {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .fcp-bar-row {
    display: flex;
    align-items: center;
    gap: 10px;
  }

  .fcp-bar-label {
    width: 120px;
    font-size: 12px;
    font-weight: 600;
    color: var(--qa-text, var(--art-gray-900));
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .fcp-bar-track {
    flex: 1;
    height: 20px;
    border-radius: 4px;
    background: rgba(148, 163, 184, 0.1);
    overflow: hidden;
  }

  .fcp-bar-fill {
    height: 100%;
    border-radius: 4px;
    background: linear-gradient(90deg, var(--art-primary), var(--chart-8));
    transition: width 0.3s ease;
  }

  .fcp-bar-pct {
    width: 60px;
    font-size: 12px;
    font-weight: 700;
    color: var(--qa-text, var(--art-gray-900));
    text-align: right;
    font-variant-numeric: tabular-nums;
  }

  .fcp-empty-viz {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 8px;
    padding: 60px;
    color: var(--qa-text-sub, var(--art-gray-700));
    font-size: 13px;
  }
</style>
