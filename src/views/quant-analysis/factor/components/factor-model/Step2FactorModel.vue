<template>
  <div class="fmp-step-content">
    <!-- 模型参数 -->
    <div class="glass-card fmp-params-card">
      <div class="fmp-params-row">
        <div class="fmp-param-field">
          <span class="fmp-param-label">提取方法</span>
          <el-select
            :model-value="extractMethod"
            size="small"
            class="fmp-select--md"
            @update:model-value="$emit('update:extractMethod', $event)"
          >
            <el-option label="PCA（主成分）" value="pca" />
            <el-option label="EFA（探索因子）" value="efa" />
          </el-select>
        </div>

        <div class="fmp-param-field">
          <span class="fmp-param-label">旋转方法</span>
          <el-select
            :model-value="rotation"
            size="small"
            class="fmp-select--md"
            @update:model-value="$emit('update:rotation', $event)"
          >
            <el-option label="Varimax（正交）" value="varimax" />
            <el-option label="Promax（斜交）" value="promax" />
            <el-option label="不旋转" value="none" />
          </el-select>
        </div>

        <div class="fmp-param-field">
          <span class="fmp-param-label">评分方法</span>
          <el-select
            :model-value="scoreMethod"
            size="small"
            class="fmp-select--lg"
            @update:model-value="$emit('update:scoreMethod', $event)"
          >
            <el-option label="方差贡献加权" value="variance_weighted" />
            <el-option label="等权" value="equal" />
            <el-option label="IC 加权" value="ic_weighted" />
          </el-select>
        </div>

        <div class="fmp-actions">
          <el-button type="primary" size="small" :loading="loading" @click="$emit('run')">
            <i :class="loading ? 'ri-loader-4-line animate-spin' : 'ri-play-circle-line'" />
            {{ loading ? '计算中...' : '运行因子模型' }}
          </el-button>
          <el-button size="small" @click="$emit('goBack')">← 返回截面验证</el-button>
        </div>
      </div>
    </div>

    <!-- Step 2 输出区（智能折叠） -->
    <template v-if="result">
      <!-- Bartlett/KMO 检验 KPI -->
      <div class="glass-card fmp-test-card">
        <h4 class="fmp-section-title">Bartlett + KMO 适合性检验</h4>
        <div class="fmp-test-grid">
          <div class="fmp-test-item">
            <span class="fmp-test-label">Bartlett 球形检验 p 值</span>
            <span class="fmp-test-val" :class="bartlettPClass">{{ bartlettP }}</span>
          </div>
          <div class="fmp-test-item">
            <span class="fmp-test-label">KMO 取样充分性</span>
            <span class="fmp-test-val" :class="kmoClass">{{ kmoValue }}</span>
          </div>
          <div class="fmp-test-item">
            <span class="fmp-test-label">提取因子数</span>
            <span class="fmp-test-val">{{ result.n_components ?? '-' }}</span>
          </div>
          <div class="fmp-test-item">
            <span class="fmp-test-label">累计方差贡献</span>
            <span class="fmp-test-val">{{ cumulativeVariance }}</span>
          </div>
        </div>
      </div>

      <!-- 载荷热力图 -->
      <div class="glass-card fmp-chart-card">
        <h4 class="fmp-section-title">因子载荷热力图</h4>
        <div ref="loadingsHeatmapRef" class="fmp-chart-area"></div>
      </div>

      <!-- 评分排名 -->
      <div class="glass-card fmp-chart-card">
        <h4 class="fmp-section-title">🏆 综合评分排名</h4>
        <div ref="scoreRankRef" class="fmp-chart-area fmp-chart-area--sm"></div>
        <el-table
          v-if="scoreRankData.length > 0"
          :data="scoreRankData"
          size="small"
          class="fmp-score-table"
        >
          <el-table-column label="排名" prop="rank" width="60" align="center" />
          <el-table-column label="标的" prop="symbol" min-width="100" />
          <el-table-column label="综合得分" prop="score" min-width="90" align="right">
            <template #default="{ row }">
              <span :class="row.score >= 0 ? 'text-green-600' : 'text-red-500'">
                {{ typeof row.score === 'number' ? row.score.toFixed(4) : row.score }}
              </span>
            </template>
          </el-table-column>
        </el-table>
        <div class="fmp-export-row">
          <el-button size="small" @click="$emit('exportScores')">
            <i class="ri-download-line" /> 导出排名
          </el-button>
        </div>
      </div>

      <!-- 可折叠：聚类树状图 + 归因 -->
      <el-collapse v-model="collapseState" @change="$emit('collapseChange', $event as string[])">
        <el-collapse-item name="cluster" title="聚类分析（层次聚类树状图）">
          <div v-if="clusterLoading" class="fmp-collapse-loading">
            <i class="ri-loader-4-line animate-spin" /> 聚类分析中...
          </div>
          <div v-else-if="!clusterResult" class="fmp-collapse-empty">
            展开此面板自动运行聚类分析
          </div>
          <div ref="clusterRef" class="fmp-chart-area"></div>
          <div v-if="clusterResult" class="fmp-cluster-summary">
            <span>聚类方法：{{ clusterResult.method }}</span>
            <span>聚类数：{{ clusterResult.n_clusters }}</span>
          </div>
        </el-collapse-item>
        <el-collapse-item name="attribution" title="因子归因（堆叠面积图）">
          <div v-if="attributionLoading" class="fmp-collapse-loading">
            <i class="ri-loader-4-line animate-spin" /> 归因分析中...
          </div>
          <div v-else-if="!attributionResult" class="fmp-collapse-empty">
            展开此面板自动运行归因分析
          </div>
          <div ref="attributionRef" class="fmp-chart-area"></div>
          <div v-if="attributionResult" class="fmp-attribution-summary">
            <span
              >最大贡献因子：{{ attributionResult.top_factor }}（{{
                (attributionResult.top_contribution_pct * 100).toFixed(1)
              }}%）</span
            >
            <span>评分方差：{{ attributionResult.score_variance.toFixed(6) }}</span>
          </div>
        </el-collapse-item>
      </el-collapse>
    </template>

    <!-- Step 2 空状态 -->
    <FactorEmptyState
      v-if="!result && !loading"
      icon="ri-bar-chart-2-line"
      title="因子模型（Step 2/2）"
      desc="配置提取方法后，点击「运行因子模型」获取载荷矩阵和评分排名"
    />
  </div>
</template>

<script setup lang="ts">
  // @ts-nocheck — FIXME: 移除 @ts-nocheck，修复类型错误（审计报告 #9）
  import { ref } from 'vue'
  import FactorEmptyState from '../shared/FactorEmptyState.vue'

  defineProps<{
    extractMethod: string
    rotation: string
    scoreMethod: string
    loading: boolean
    result: Record<string, unknown>
    scoreRankData: unknown[]
    bartlettP: string
    bartlettPClass: string
    kmoValue: string
    kmoClass: string
    cumulativeVariance: string
    loadingsHeatmapRef: HTMLElement | null | undefined
    scoreRankRef: HTMLElement | null | undefined
    clusterRef: HTMLElement | null | undefined
    attributionRef: HTMLElement | null | undefined
    clusterLoading: boolean
    clusterResult: Record<string, unknown>
    attributionLoading: boolean
    attributionResult: Record<string, unknown>
  }>()

  defineEmits<{
    run: []
    goBack: []
    exportScores: []
    collapseChange: [opened: string[]]
    'update:extractMethod': [value: string]
    'update:rotation': [value: string]
    'update:scoreMethod': [value: string]
  }>()

  const collapseState = ref<string[]>([])
</script>

<style lang="scss" scoped>
  @use '../factor-model/factor-model-shared' as *;
</style>
