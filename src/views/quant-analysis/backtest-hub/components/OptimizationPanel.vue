<template>
  <div class="bh-tab-stack bh-tab-stack--optimization">
    <div class="bh-result-section glass-card">
      <div class="bh-result-section__header">
        <span class="bh-result-section__title">
          <i class="ri-settings-line"></i>
          参数优化
        </span>
        <div class="bh-result-section__meta">
          <span class="bh-result-meta-tag"
            >{{ optimizer.optimizerEnabledCount.value }} 个启用参数</span
          >
          <span class="bh-result-meta-tag"
            >{{ optimizer.optimizerCombinationCount.value }} 组预估</span
          >
          <span class="bh-result-meta-tag"
            >目标：{{ optimizer.optimizationObjectiveLabel.value }}</span
          >
        </div>
      </div>

      <div class="bh-opt-panel glass-subcard bh-opt-panel--embedded">
        <div class="bh-opt-panel__header">
          <div>
            <div class="bh-opt-panel__title">
              <i class="ri-function-line"></i>
              <span>参数优化控制台</span>
            </div>
            <p class="bh-opt-panel__desc">
              在结果区直接维护参数搜索空间、生成预览并执行优化，结果与解释会在当前页签持续更新
            </p>
          </div>
          <div class="bh-opt-panel__meta">
            <el-select
              v-model="localOptimizationObjective"
              size="small"
              class="bh-opt-toolbar__select"
            >
              <el-option label="夏普比率" value="sharpe_ratio" />
              <el-option label="总收益率" value="total_return" />
              <el-option label="最大回撤" value="max_drawdown" />
              <el-option label="卡玛比率" value="calmar_ratio" />
            </el-select>
            <span class="bh-opt-chip"
              >结果 {{ optimizer.optimizationSortedRows.value.length }} 组</span
            >
          </div>
        </div>

        <div v-if="optimizer.optimizerRows.value.length" class="bh-opt-panel__grid">
          <div
            v-for="row in optimizer.optimizerRows.value"
            :key="row.key"
            class="bh-optimizer-card"
            :class="{
              'is-enabled': row.enabled && row.optimizable,
              'is-disabled': !row.optimizable
            }"
          >
            <div class="bh-optimizer-card__head">
              <div>
                <strong>{{ row.label }}</strong>
                <p>{{ row.key }} · {{ optimizerTypeLabel(row.type) }}</p>
              </div>
              <el-switch
                v-model="row.enabled"
                :disabled="!row.optimizable || optimizer.optimizationRunning.value"
                inline-prompt
                active-text="启用"
                inactive-text="关闭"
              />
            </div>

            <div
              v-if="row.type === 'number' || row.type === 'integer'"
              class="bh-optimizer-card__body"
            >
              <div class="bh-optimizer-inline-fields">
                <div class="bh-optimizer-field">
                  <label>起点</label>
                  <el-input-number v-model="row.start" :step="row.type === 'integer' ? 1 : 0.1" />
                </div>
                <div class="bh-optimizer-field">
                  <label>终点</label>
                  <el-input-number v-model="row.end" :step="row.type === 'integer' ? 1 : 0.1" />
                </div>
                <div class="bh-optimizer-field">
                  <label>步长</label>
                  <el-input-number
                    v-model="row.step"
                    :min="row.type === 'integer' ? 1 : 0.000001"
                    :step="row.type === 'integer' ? 1 : 0.1"
                  />
                </div>
              </div>
            </div>

            <div v-else-if="row.type === 'select'" class="bh-optimizer-card__body">
              <div class="bh-optimizer-field">
                <label>候选值</label>
                <el-select v-model="row.candidates" multiple collapse-tags collapse-tags-tooltip>
                  <el-option
                    v-for="option in row.options || []"
                    :key="String(option.value)"
                    :label="option.label"
                    :value="option.value"
                  />
                </el-select>
              </div>
            </div>

            <div v-else-if="row.type === 'boolean'" class="bh-optimizer-card__body">
              <div class="bh-optimizer-field">
                <label>候选值</label>
                <el-checkbox-group v-model="row.candidates as Array<string | number>">
                  <el-checkbox :label="true">true</el-checkbox>
                  <el-checkbox :label="false">false</el-checkbox>
                </el-checkbox-group>
              </div>
            </div>

            <div v-else class="bh-optimizer-card__body">
              <div class="bh-optimizer-field">
                <label>候选值</label>
                <el-input v-model="row.candidateText" placeholder="用逗号分隔多个候选值" />
              </div>
            </div>

            <div class="bh-optimizer-card__foot">
              <span v-if="!row.optimizable">当前类型仅支持单值显示</span>
              <span v-else>预计 {{ optimizer.estimateRowCount(row) }} 个候选值</span>
            </div>
          </div>
        </div>
        <QuantEmptyState
          v-else
          type="no-data"
          title="当前策略不支持参数优化"
          description="当前策略尚未定义结构化参数，暂不支持优化"
          icon="ri-settings-3-line"
        />

        <div v-if="optimizer.optimizerRows.value.length" class="bh-optimizer-actions">
          <div class="bh-optimizer-stats">
            <span
              >组合预估：<strong>{{ optimizer.optimizerCombinationCount.value }}</strong></span
            >
            <span
              >原始组合：<strong>{{ optimizer.optimizerStatsSummary.value.raw }}</strong></span
            >
            <span
              >过滤后：<strong>{{ optimizer.optimizerStatsSummary.value.filtered }}</strong></span
            >
            <span v-if="optimizer.optimizerStatsSummary.value.filteredOut > 0"
              >约束剔除：<strong>{{
                optimizer.optimizerStatsSummary.value.filteredOut
              }}</strong></span
            >
            <span
              >预览展示：前 <strong>{{ optimizer.optimizerPreview.value.length }}</strong> 组</span
            >
            <span
              >执行上限：<strong>{{ optimizer.optimizerExecutionLimit }}</strong> 组</span
            >
            <span v-if="optimizer.optimizationMeta.value.maxWorkers > 1"
              >并发：<strong
                >{{ optimizer.optimizerStatsSummary.value.mode }} /
                {{ optimizer.optimizerStatsSummary.value.maxWorkers }}</strong
              ></span
            >
            <span v-if="optimizer.optimizationRunning.value"
              >执行进度：<strong
                >{{ optimizer.optimizerProgress.value.current }}/{{
                  optimizer.optimizerProgress.value.total
                }}</strong
              ></span
            >
            <span v-else-if="optimizer.optimizationResults.value.length"
              >目标最优：<strong>{{ optimizer.bestObjectiveDisplay.value }}</strong></span
            >
          </div>
          <div class="bh-optimizer-actions__buttons">
            <el-select v-model="localExecutionMode" size="small" style="width: 120px">
              <el-option label="自动" value="auto" />
              <el-option label="串行" value="serial" />
              <el-option label="并行" value="process_pool" />
            </el-select>
            <el-input-number v-model="localMaxWorkers" :min="1" :max="8" size="small" />
            <el-button
              :disabled="optimizer.optimizationRunning.value"
              @click="optimizer.resetOptimizerRows()"
              >重置优化</el-button
            >
            <el-button
              type="primary"
              plain
              :disabled="optimizer.optimizationRunning.value"
              @click="optimizer.runOptimizationPreview()"
              >生成预览</el-button
            >
            <el-button
              type="primary"
              :loading="optimizer.optimizationRunning.value"
              @click="optimizer.runOptimization()"
              >执行优化</el-button
            >
          </div>
        </div>

        <div v-if="optimizer.optimizationRunning.value" class="bh-opt-progress glass-subcard">
          <div class="bh-opt-progress__header">
            <span>优化执行中</span>
            <strong
              >{{ optimizer.optimizerProgress.value.current }}/{{
                optimizer.optimizerProgress.value.total
              }}</strong
            >
          </div>
          <el-progress
            :percentage="optimizer.optimizerProgressPercent.value"
            :stroke-width="10"
            status="success"
          />
        </div>

        <div
          v-if="optimizer.optimizationFailures.value.length"
          class="bh-optimizer-preview bh-optimizer-preview--ghost"
        >
          <div class="bh-result-section__header bh-result-section__header--inner">
            <span class="bh-result-section__title"
              ><i class="ri-alarm-warning-line"></i> 失败样本</span
            >
            <div class="bh-result-section__meta">
              <span class="bh-result-meta-tag"
                >失败 {{ optimizer.optimizationFailures.value.length }} 组</span
              >
            </div>
          </div>
          <el-table :data="optimizer.optimizationFailures.value" size="small" stripe>
            <el-table-column prop="error" label="错误" min-width="320" />
            <el-table-column label="参数" min-width="420">
              <template #default="{ row }">
                {{
                  Object.entries(row.params || {})
                    .map(([key, value]) => `${key}=${value}`)
                    .join(', ')
                }}
              </template>
            </el-table-column>
          </el-table>
        </div>

        <div
          v-if="optimizer.optimizerPreview.value.length"
          class="bh-optimizer-preview bh-optimizer-preview--ghost"
        >
          <div class="bh-result-section__header bh-result-section__header--inner">
            <span class="bh-result-section__title"><i class="ri-eye-line"></i> 组合预览</span>
            <div class="bh-result-section__meta">
              <span class="bh-result-meta-tag"
                >展示前 {{ optimizer.optimizerPreview.value.length }} 组</span
              >
            </div>
          </div>
          <el-table :data="optimizer.optimizerPreview.value" size="small" stripe>
            <el-table-column prop="index" label="#" width="64" />
            <el-table-column prop="summary" label="参数组合预览" min-width="420" />
          </el-table>
        </div>

        <div
          v-if="optimizer.optimizationSortedRows.value.length"
          class="bh-optimizer-visual glass-subcard"
        >
          <div class="bh-result-section__header bh-result-section__header--inner">
            <span class="bh-result-section__title"
              ><i class="ri-bar-chart-box-line"></i> 优化图形</span
            >
            <div class="bh-result-section__meta">
              <span class="bh-result-meta-tag"
                >{{ optimizer.optimizationSortedRows.value.length }} 组结果</span
              >
              <span class="bh-result-meta-tag"
                >Top5 均值{{ formatPercent(optimizer.optimizationTopFiveAverage.value) }}</span
              >
            </div>
          </div>
          <div ref="optimizationChartRef" class="bh-optimization-chart"></div>
        </div>

        <div
          v-if="optimizer.optimizationSortedRows.value.length"
          class="bh-optimizer-explain glass-subcard"
        >
          <div class="bh-result-section__header bh-result-section__header--inner">
            <span class="bh-result-section__title"><i class="ri-mind-map"></i> 结果解释 </span>
            <div class="bh-result-section__meta">
              <span class="bh-result-meta-tag">最优组合解读</span>
              <span class="bh-result-meta-tag">参数敏感度</span>
            </div>
          </div>

          <div class="bh-explain-grid">
            <section class="bh-explain-card bh-explain-card--hero">
              <div class="bh-explain-card__head">
                <div>
                  <h4>最优参数摘要</h4>
                  <p>基于当前排序口径自动提炼主导参数与结果区间。</p>
                </div>
                <span class="bh-explain-badge">Top 1</span>
              </div>
              <div v-if="optimizer.bestOptimizationResult.value" class="bh-best-combo">
                <div class="bh-best-metric">
                  <span>总收益率</span>
                  <strong
                    :class="optimizer.bestOptimizationResult.value.totalReturn >= 0 ? 'up' : 'down'"
                    >{{ formatPercent(optimizer.bestOptimizationResult.value.totalReturn) }}</strong
                  >
                </div>
                <div class="bh-best-metric">
                  <span>最大回撤</span>
                  <strong class="down">{{
                    formatPercent(optimizer.bestOptimizationResult.value.maxDrawdown)
                  }}</strong>
                </div>
                <div class="bh-best-metric">
                  <span>夏普比率</span>
                  <strong>{{
                    optimizer.bestOptimizationResult.value.sharpeRatio.toFixed(2)
                  }}</strong>
                </div>
              </div>
              <div class="bh-best-combo__params">
                <div
                  v-for="item in optimizer.bestParamEntries.value"
                  :key="item.key"
                  class="bh-best-param-pill"
                >
                  <span>{{ item.label }}</span>
                  <strong>{{ item.value }}</strong>
                </div>
              </div>
              <div class="bh-explain-copy">
                <p>{{ optimizer.bestOptimizationNarrative.value }}</p>
              </div>
            </section>

            <section class="bh-explain-card">
              <div class="bh-explain-card__head">
                <div>
                  <h4>主导因子标签</h4>
                  <p>把最优组合压缩成可快速决策的标签。</p>
                </div>
              </div>
              <div class="bh-driver-tags">
                <span
                  v-for="tag in optimizer.optimizationDriverTags.value"
                  :key="tag.label"
                  class="bh-driver-tag"
                  :class="tag.tone"
                >
                  <i :class="tag.icon"></i>
                  <span>{{ tag.label }}</span>
                </span>
              </div>
            </section>

            <section class="bh-explain-card bh-explain-card--full">
              <div class="bh-explain-card__head">
                <div>
                  <h4>参数敏感度排序</h4>
                  <p>观察各参数改变时，对收益、回撤与夏普的影响强度。</p>
                </div>
              </div>
              <div
                v-if="optimizer.optimizationSensitivity.value.length"
                class="bh-sensitivity-list"
              >
                <div
                  v-for="item in optimizer.optimizationSensitivity.value"
                  :key="item.key"
                  class="bh-sensitivity-row"
                >
                  <div class="bh-sensitivity-row__meta">
                    <div>
                      <strong>{{ item.label }}</strong>
                      <p>{{ item.key }} · {{ item.distinctCount }} 个取值</p>
                    </div>
                    <span class="bh-sensitivity-score">{{ item.score.toFixed(1) }}</span>
                  </div>
                  <div class="bh-sensitivity-bars">
                    <div class="bh-sensitivity-bar">
                      <span>收益弹性</span>
                      <div class="bh-bar-track"
                        ><div
                          class="bh-bar-fill is-profit"
                          :style="{ width: `${item.returnImpact}%` }"
                        ></div
                      ></div>
                    </div>
                    <div class="bh-sensitivity-bar">
                      <span>回撤扰动</span>
                      <div class="bh-bar-track"
                        ><div
                          class="bh-bar-fill is-drawdown"
                          :style="{ width: `${item.drawdownImpact}%` }"
                        ></div
                      ></div>
                    </div>
                    <div class="bh-sensitivity-bar">
                      <span>夏普改善</span>
                      <div class="bh-bar-track"
                        ><div
                          class="bh-bar-fill is-sharpe"
                          :style="{ width: `${item.sharpeImpact}%` }"
                        ></div
                      ></div>
                    </div>
                  </div>
                </div>
              </div>
              <QuantEmptyState
                v-else
                type="no-data"
                title="参数组合数量不足"
                description="暂时无法生成稳定的敏感度排行"
                icon="ri-settings-3-line"
              />
            </section>
          </div>
        </div>

        <div v-if="optimizer.optimizationSortedRows.value.length" class="bh-optimizer-preview">
          <div class="bh-result-section__header bh-result-section__header--inner">
            <span class="bh-result-section__title"><i class="ri-trophy-line"></i> 优化结果</span>
            <div class="bh-result-section__meta">
              <el-select v-model="localSortBy" size="small" style="width: 160px">
                <el-option label="按总收益排序" value="totalReturn" />
                <el-option label="按年化收益排序" value="annualReturn" />
                <el-option label="按夏普比率排序" value="sharpeRatio" />
                <el-option label="按最大回撤排序" value="maxDrawdown" />
              </el-select>
              <el-button size="small" @click="optimizer.exportOptimizationResults()">
                <i class="ri-download-line"></i>
                导出优化结果
              </el-button>
            </div>
          </div>
          <el-table :data="optimizer.optimizationSortedRows.value" size="small" stripe>
            <el-table-column label="参数组合" min-width="360">
              <template #default="{ row }">
                {{
                  Object.entries(row.paramsSnapshot || {})
                    .map(([key, value]) => `${key}=${value}`)
                    .join(', ')
                }}
              </template>
            </el-table-column>
            <el-table-column prop="totalReturn" label="总收益率" width="110">
              <template #default="{ row }">
                <span :class="row.totalReturn >= 0 ? 'up' : 'down'">{{
                  formatPercent(row.totalReturn)
                }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="annualReturn" label="年化" width="110">
              <template #default="{ row }">
                <span :class="row.annualReturn >= 0 ? 'up' : 'down'">{{
                  formatPercent(row.annualReturn)
                }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="maxDrawdown" label="最大回撤" width="120">
              <template #default="{ row }">
                <span class="down">{{ formatPercent(row.maxDrawdown) }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="sharpeRatio" label="夏普" width="100" />
            <el-table-column prop="robustness" label="稳健性" width="100">
              <template #default="{ row }">{{
                optimizer.getOptimizationRowRobustness(row as unknown as BacktestResult)
              }}</template>
            </el-table-column>
            <el-table-column label="操作" width="180">
              <template #default="{ row }">
                <div class="bh-inline-actions">
                  <el-button
                    size="small"
                    text
                    type="primary"
                    @click="optimizer.applyOptimizationResult(row as unknown as BacktestResult)"
                    >回填</el-button
                  >
                  <el-button
                    size="small"
                    text
                    type="success"
                    @click="handleRerunOptimizationResult(row)"
                    >最优重跑</el-button
                  >
                </div>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed, ref, toRef } from 'vue'
  import type { UseBacktestOptimizerReturn } from '../composables/useBacktestOptimizer'
  import QuantEmptyState from '@/components/quant-analysis/QuantEmptyState.vue'
  import { formatPercent } from '../composables/useBacktestMetrics'
  import type { BacktestResult } from '@/types/quant-analysis'

  const props = defineProps<{
    optimizer: UseBacktestOptimizerReturn
  }>()

  /** 本地状态（Objective 和 ExecutionMode 需要 v-model 绑定） */
  const localOptimizationObjective = computed({
    get: () => props.optimizer.optimizationObjective.value,
    set: (val: string) => {
      // eslint-disable-next-line vue/no-mutating-props -- optimizer是父组件共享的composable ref，Vue3标准模式
      props.optimizer.optimizationObjective.value =
        val as typeof props.optimizer.optimizationObjective.value
    }
  })

  const localExecutionMode = ref<string>('auto')
  const localMaxWorkers = ref<number>(4)
  const localSortBy = ref<string>('totalReturn')

  // 同步本地执行模式到 optimizer（共享composable ref，Vue3标准模式）
  /* eslint-disable vue/no-mutating-props */
  watch(localExecutionMode, (val) => {
    props.optimizer.optimizationExecutionMode.value =
      val as typeof props.optimizer.optimizationExecutionMode.value
  })
  watch(localMaxWorkers, (val) => {
    props.optimizer.optimizationMaxWorkers.value = val
  })
  watch(localSortBy, (val) => {
    props.optimizer.optimizationSortBy.value =
      val as typeof props.optimizer.optimizationSortBy.value
  })
  /* eslint-enable vue/no-mutating-props */

  const optimizerTypeLabel = (type: string): string => {
    const map: Record<string, string> = {
      number: '数值',
      integer: '整数',
      select: '下拉选择',
      boolean: '布尔'
    }
    return map[type] || '其他'
  }

  const handleRerunOptimizationResult = (row: Record<string, unknown>) => {
    emit('rerun-optimization-result', row)
  }

  const emit = defineEmits<{
    'rerun-optimization-result': [row: Record<string, unknown>]
  }>()
</script>
