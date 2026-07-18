<!--
  NassCropProgressSection — NASS 作物进度 Section (Phase 2)

  展示美国各州玉米/大豆的种植进度。
  支持双模式切换：
  - "按州对比"：单阶段 × 多州折线图（Phase 1 逻辑）
  - "按阶段趋势"：多阶段 × 州均值折线图（从 PastureCropProgressSection 迁移）

  数据源：后端 /api/v1/cattle-global/climate/nass-crop
  不再自行包裹 ChainSection，由父 Composite 统一包裹。
-->
<template>
  <div class="nass-crop-section-content" style="display: contents">
    <!-- 加载态 -->
    <div v-if="loading" class="section-loading">
      <el-skeleton :rows="4" animated />
    </div>

    <!-- 错误态 -->
    <div v-else-if="error" class="section-error">
      <span class="error-text">数据加载失败: {{ error }}</span>
    </div>

    <!-- 空态 -->
    <div v-else-if="!hasData" class="section-empty">
      <span class="empty-text">暂无 NASS 作物进度数据</span>
    </div>

    <!-- 数据态 -->
    <template v-else>
      <!-- 模式切换 -->
      <div class="crop-controls">
        <div class="control-group">
          <span class="control-label">模式：</span>
          <el-radio-group v-model="viewMode" size="small" @change="onFilterChange">
            <el-radio-button value="by_state">按州对比</el-radio-button>
            <el-radio-button value="by_stage">按阶段趋势</el-radio-button>
          </el-radio-group>
        </div>
      </div>

      <!-- 按州对比模式 -->
      <template v-if="viewMode === 'by_state'">
        <div class="crop-controls">
          <div class="control-group">
            <span class="control-label">作物：</span>
            <el-select
              v-model="selectedCommodity"
              size="small"
              style="width: 160px"
              @change="onFilterChange"
            >
              <el-option
                v-for="commodity in availableCommodities"
                :key="commodity"
                :label="commodity"
                :value="commodity"
              />
            </el-select>
          </div>
          <div class="control-group">
            <span class="control-label">阶段：</span>
            <el-select
              v-model="selectedStage"
              size="small"
              style="width: 200px"
              @change="onFilterChange"
            >
              <el-option
                v-for="stage in availableStages"
                :key="stage"
                :label="stage"
                :value="stage"
              />
            </el-select>
          </div>
          <div class="control-group">
            <span class="control-label">年份：</span>
            <el-select
              v-model="selectedYear"
              size="small"
              style="width: 120px"
              clearable
              @change="onFilterChange"
            >
              <el-option
                v-for="year in availableYears"
                :key="year"
                :label="String(year)"
                :value="year"
              />
            </el-select>
          </div>
        </div>
        <ChartTableCard
          v-if="byStateChartOption"
          :title="byStateChartTitle"
          :meta="{ frequency: '周度', source: 'USDA NASS', unit: '%' }"
          :option="byStateChartOption"
          height="420px"
          :hide-interpretation="true"
        />
        <div v-else class="section-empty">
          <span class="empty-text">当前筛选条件下无数据</span>
        </div>
      </template>

      <!-- 按阶段趋势模式 -->
      <template v-else>
        <div class="crop-controls">
          <div class="control-group">
            <span class="control-label">品种：</span>
            <el-radio-group v-model="selectedCommodity" size="small" @change="onFilterChange">
              <el-radio-button v-for="c in availableCommodities" :key="c" :label="c" :value="c">
                {{ COMMODITY_LABELS[c] || c }}
              </el-radio-button>
            </el-radio-group>
          </div>
          <div class="control-group">
            <span class="control-label">州：</span>
            <el-select
              v-model="selectedStates"
              multiple
              collapse-tags
              collapse-tags-tooltip
              placeholder="全部州"
              size="small"
              style="width: 320px"
              @change="onFilterChange"
            >
              <el-option
                v-for="state in stateOptions"
                :key="state.value"
                :label="state.label"
                :value="state.value"
              />
            </el-select>
          </div>
          <div class="control-group">
            <span class="control-label">阶段：</span>
            <el-select
              v-model="selectedStages"
              multiple
              collapse-tags
              collapse-tags-tooltip
              placeholder="主要阶段"
              size="small"
              style="width: 320px"
              @change="onFilterChange"
            >
              <el-option
                v-for="stage in stageOptions"
                :key="stage"
                :label="STAGE_LABELS[stage] || stage"
                :value="stage"
              />
            </el-select>
          </div>
          <div class="control-group">
            <span class="control-label">年份：</span>
            <el-select
              v-model="selectedYear"
              size="small"
              style="width: 120px"
              clearable
              @change="onFilterChange"
            >
              <el-option
                v-for="year in availableYears"
                :key="year"
                :label="String(year)"
                :value="year"
              />
            </el-select>
          </div>
        </div>
        <ChartTableCard
          v-if="byStageChartOption"
          :title="byStageChartTitle"
          :meta="{ frequency: '周度', source: 'USDA NASS', unit: '%' }"
          :option="byStageChartOption"
          height="420px"
          :hide-interpretation="true"
        />
        <div v-else class="section-empty">
          <span class="empty-text">当前筛选条件下无数据</span>
        </div>
      </template>
    </template>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { NassCropProgressPoint } from '@/types/cattle-global'
  import { useNassCropData } from '@/views/market-analysis/cattle-global/composables/use-nass-crop-data'

  defineOptions({ name: 'NassCropProgressSection' })

  const props = defineProps<{
    data?: NassCropProgressPoint[] | null
    loading?: boolean
    error?: string | null
    open: boolean
  }>()

  const {
    viewMode,
    selectedCommodity,
    selectedYear,
    selectedStage,
    selectedStates,
    selectedStages,
    hasData,
    availableCommodities,
    availableYears,
    availableStages,
    stateOptions,
    stageOptions,
    byStateChartTitle,
    byStateChartOption,
    byStageChartTitle,
    byStageChartOption,
    COMMODITY_LABELS,
    STAGE_LABELS,
    US_STATE_LABELS,
    onFilterChange
  } = useNassCropData(() => props.data)
</script>

<style scoped lang="scss">
  .nass-crop-section-content {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .crop-view-mode {
    padding: 4px 0;
  }

  .crop-controls {
    display: flex;
    flex-wrap: wrap;
    gap: 16px;
    align-items: center;
    padding: 4px 0;

    .control-group {
      display: flex;
      gap: 6px;
      align-items: center;

      .control-label {
        font-size: 13px;
        color: var(--text-secondary, #666);
        white-space: nowrap;
      }
    }
  }

  .section-loading,
  .section-error,
  .section-empty {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 200px;
    padding: 24px;
  }

  .error-text {
    font-size: 14px;
    color: var(--el-color-danger, #f56c6c);
  }

  .empty-text {
    font-size: 14px;
    color: var(--text-muted, #999);
  }
</style>
