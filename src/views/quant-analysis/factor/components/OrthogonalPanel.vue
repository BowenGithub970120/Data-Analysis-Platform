<template>
  <div class="fa-module fa-module--stacked">
    <div class="fa-module-note glass-card fa-module-note--orthogonal">
      <div>
        <h3>因子正交化分析</h3>
        <p
          >检验目标因子在控制了其他因子后的增量贡献，通过 OLS 残差回归、VIF 冗余检验和增量 IC
          评估因子独立性。</p
        >
      </div>
    </div>

    <div class="grid grid-cols-12 gap-4">
      <!-- 左侧：参数配置 -->
      <div class="col-span-12 lg:col-span-4">
        <div class="glass-card p-4">
          <h3 class="fa-panel-title mb-4">正交化参数</h3>
          <div class="space-y-4">
            <!-- 全局参数摘要 -->
            <div class="fa-param-summary">
              <div class="fa-param-summary__row">
                <span class="fa-param-summary__label">周期</span>
                <span class="fa-param-summary__val">{{ periodLabel }}</span>
              </div>
              <div class="fa-param-summary__row">
                <span class="fa-param-summary__label">K线数</span>
                <span class="fa-param-summary__val">{{ globalState.count }}</span>
              </div>
            </div>
            <div>
              <label class="quant-label">目标因子</label>
              <el-select
                v-model="params.targetFactor"
                size="default"
                class="w-full"
                placeholder="选择目标因子"
              >
                <el-option
                  v-for="f in factorOptions"
                  :key="f.value"
                  :label="f.label"
                  :value="f.value"
                >
                  <div
                    style="
                      display: flex;
                      justify-content: space-between;
                      gap: 12px;
                      align-items: center;
                    "
                  >
                    <span>{{ f.label }}</span>
                    <span style="font-size: 11px; color: var(--el-text-color-placeholder)">{{
                      f.category
                    }}</span>
                  </div>
                </el-option>
              </el-select>
              <p style="font-size: 11px; color: var(--el-text-color-placeholder); margin-top: 4px">
                需要检验增量贡献的因子
              </p>
            </div>
            <div>
              <label class="quant-label">控制因子</label>
              <el-select
                v-model="params.controlFactors"
                multiple
                filterable
                collapse-tags
                collapse-tags-tooltip
                size="default"
                class="w-full"
                placeholder="选择控制因子"
              >
                <el-option
                  v-for="f in factorOptions"
                  :key="f.value"
                  :label="f.label"
                  :value="f.value"
                >
                  <div
                    style="
                      display: flex;
                      justify-content: space-between;
                      gap: 12px;
                      align-items: center;
                    "
                  >
                    <span>{{ f.label }}</span>
                    <span style="font-size: 11px; color: var(--el-text-color-placeholder)">{{
                      f.category
                    }}</span>
                  </div>
                </el-option>
              </el-select>
              <p style="font-size: 11px; color: var(--el-text-color-placeholder); margin-top: 4px">
                用于正交化的控制变量，至少 1 个
              </p>
            </div>
            <div>
              <label class="quant-label">标的代码池</label>
              <el-select
                v-model="params.symbols"
                multiple
                filterable
                allow-create
                size="default"
                class="w-full"
                placeholder="输入或选择标的代码"
              >
                <el-option label="000001.SZ" value="000001.SZ" />
                <el-option label="600036.SH" value="600036.SH" />
                <el-option label="000300.SH" value="000300.SH" />
                <el-option label="600519.SH" value="600519.SH" />
                <el-option label="000858.SZ" value="000858.SZ" />
              </el-select>
              <p style="font-size: 11px; color: var(--el-text-color-placeholder); margin-top: 4px">
                至少 2 个标的代码，支持手动输入
              </p>
            </div>
            <div>
              <label class="quant-label">正交化方法</label>
              <el-radio-group v-model="params.method" size="small" class="w-full">
                <el-radio-button value="ols">OLS 回归</el-radio-button>
                <el-radio-button value="gruca">GRUCA</el-radio-button>
              </el-radio-group>
            </div>
            <div>
              <label class="quant-label">分位数</label>
              <el-select v-model="params.quantiles" size="default" class="w-full">
                <el-option label="3 组" :value="3" />
                <el-option label="5 组" :value="5" />
                <el-option label="10 组" :value="10" />
              </el-select>
            </div>
            <el-button type="primary" :loading="loading" class="w-full" @click="runAnalysis">
              <i :class="loading ? 'ri-loader-4-line animate-spin' : 'ri-git-merge-line'"></i>
              {{ loading ? '分析中...' : '运行正交化分析' }}
            </el-button>
            <el-button
              type="warning"
              plain
              class="w-full"
              :disabled="!result"
              @click="handleSaveAndGoBacktest"
            >
              <i class="ri-rocket-line"></i> 导出到回测
            </el-button>
          </div>
        </div>
      </div>

      <!-- 右侧：结果展示 -->
      <div class="col-span-12 lg:col-span-8">
        <!-- 空状态 -->
        <div v-if="!result && !loading" class="glass-card p-4 flex flex-col items-center gap-3">
          <i class="ri-git-merge-line" style="font-size: 40px; opacity: 0.3"></i>
          <p style="font-size: 14px; color: var(--el-text-color-secondary)"
            >配置目标因子与控制因子后，点击「运行正交化分析」</p
          >
        </div>

        <!-- 分析结果 -->
        <template v-if="result">
          <!-- KPI 概览 -->
          <div class="fa-orth-kpi-grid mb-4">
            <div class="glass-card fa-orth-kpi-card">
              <div class="fa-orth-kpi-card__icon"><i class="ri-focus-3-line"></i></div>
              <div class="fa-orth-kpi-card__label">残差 IC 均值</div>
              <div
                class="fa-orth-kpi-card__value"
                :class="
                  Math.abs(result.residual_stats.ic_mean) > 0.02
                    ? 'text-green-500'
                    : 'text-yellow-500'
                "
              >
                {{ result.residual_stats.ic_mean.toFixed(4) }}
              </div>
              <div class="fa-orth-kpi-card__hint">正交化后的因子区分度</div>
            </div>
            <div class="glass-card fa-orth-kpi-card">
              <div class="fa-orth-kpi-card__icon"><i class="ri-bar-chart-2-line"></i></div>
              <div class="fa-orth-kpi-card__label">残差 ICIR</div>
              <div
                class="fa-orth-kpi-card__value"
                :class="
                  Math.abs(result.residual_stats.icir) > 0.5 ? 'text-green-500' : 'text-yellow-500'
                "
              >
                {{ result.residual_stats.icir.toFixed(4) }}
              </div>
              <div class="fa-orth-kpi-card__hint">正交化后因子稳定性</div>
            </div>
            <div class="glass-card fa-orth-kpi-card">
              <div class="fa-orth-kpi-card__icon"><i class="ri-scales-3-line"></i></div>
              <div class="fa-orth-kpi-card__label">VIF</div>
              <div
                class="fa-orth-kpi-card__value"
                :class="
                  result.redundancy_test.vif > 10
                    ? 'text-red-500'
                    : result.redundancy_test.vif > 5
                      ? 'text-yellow-500'
                      : 'text-green-500'
                "
              >
                {{ result.redundancy_test.vif.toFixed(2) }}
              </div>
              <div class="fa-orth-kpi-card__hint">VIF &gt; 10 表示高度冗余</div>
            </div>
            <div class="glass-card fa-orth-kpi-card">
              <div class="fa-orth-kpi-card__icon"><i class="ri-pie-chart-2-line"></i></div>
              <div class="fa-orth-kpi-card__label">解释比率</div>
              <div class="fa-orth-kpi-card__value">
                {{ (result.incremental_info.explained_ratio * 100).toFixed(1) }}%
              </div>
              <div class="fa-orth-kpi-card__hint">控制因子对目标因子的解释比例</div>
            </div>
          </div>

          <!-- 评估结论卡片 -->
          <div class="glass-card p-4 mb-4">
            <div class="fa-orth-verdict-row">
              <div
                v-if="incrementalVerdict"
                class="fa-orth-verdict-card"
                :class="`tone-${incrementalVerdict.tone}`"
              >
                <i
                  :class="
                    incrementalVerdict.tone === 'success'
                      ? 'ri-checkbox-circle-line'
                      : incrementalVerdict.tone === 'danger'
                        ? 'ri-close-circle-line'
                        : 'ri-information-line'
                  "
                ></i>
                <span>增量评估：{{ incrementalVerdict.label }}</span>
              </div>
              <div
                v-if="redundancyVerdict"
                class="fa-orth-verdict-card"
                :class="`tone-${redundancyVerdict.tone}`"
              >
                <i
                  :class="
                    redundancyVerdict.tone === 'success'
                      ? 'ri-shield-check-line'
                      : redundancyVerdict.tone === 'danger'
                        ? 'ri-alert-line'
                        : 'ri-error-warning-line'
                  "
                ></i>
                <span>冗余检验：{{ redundancyVerdict.label }}</span>
              </div>
            </div>
          </div>

          <!-- 残差时序图 -->
          <div class="glass-card p-4 mb-4">
            <h4 class="fa-panel-title mb-3"> <i class="ri-line-chart-line"></i> 正交化残差时序 </h4>
            <div ref="residualChartRef" style="height: 380px" />
          </div>

          <!-- 增量贡献图 -->
          <div class="glass-card p-4 mb-4">
            <h4 class="fa-panel-title mb-3">
              <i class="ri-bar-chart-grouped-line"></i> 增量贡献指标
            </h4>
            <div ref="incrementalChartRef" style="height: 320px" />
          </div>

          <!-- 详细统计表格 -->
          <div class="glass-card p-4">
            <h4 class="fa-panel-title mb-3"> <i class="ri-table-line"></i> 详细统计 </h4>
            <div class="grid grid-cols-2 gap-4">
              <!-- 残差统计 -->
              <div>
                <h5 class="fa-section-subtitle mb-2">残差统计</h5>
                <el-table :data="residualStatsRows" size="small" stripe>
                  <el-table-column prop="metric" label="指标" width="120" />
                  <el-table-column prop="value" label="值" />
                </el-table>
              </div>
              <!-- 冗余检验 -->
              <div>
                <h5 class="fa-section-subtitle mb-2">冗余检验</h5>
                <el-table :data="redundancyRows" size="small" stripe>
                  <el-table-column prop="metric" label="指标" width="120" />
                  <el-table-column prop="value" label="值" />
                </el-table>
              </div>
            </div>
          </div>
        </template>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed, watch } from 'vue'
  import { useOrthogonal } from '../composables/analysis/useOrthogonal'
  import { useGlobalParams } from '../composables/core/useGlobalParams'
  import { handleSaveAndGoBacktest } from '../composables/analysis/useMultiFactor'

  defineOptions({ name: 'OrthogonalPanel' })

  // ── 全局参数接入 ─────────────────────────────────────────────────────────────
  const { state: globalState, periodLabel } = useGlobalParams()

  const {
    // state
    params,
    loading,
    result,
    // chart refs
    residualChartRef,
    incrementalChartRef,
    // computed
    factorOptions,
    incrementalVerdict,
    redundancyVerdict,
    // actions
    runAnalysis
  } = useOrthogonal()

  // ── 全局参数 → 正交化 params 同步 ────────────────────────────────────────────
  params.period = globalState.period
  params.count = globalState.count

  watch(
    () => globalState.period,
    (v) => {
      params.period = v
    }
  )
  watch(
    () => globalState.count,
    (v) => {
      params.count = v
    }
  )

  /** 残差统计表格行 */
  const residualStatsRows = computed(() => {
    if (!result.value) return []
    const s = result.value.residual_stats
    return [
      { metric: 'IC 均值', value: s.ic_mean.toFixed(4) },
      { metric: 'ICIR', value: s.icir.toFixed(4) },
      { metric: 'IC 胜率', value: `${s.ic_win_rate.toFixed(1)}%` },
      { metric: '有效数据', value: String(s.data_points) }
    ]
  })

  /** 冗余检验表格行 */
  const redundancyRows = computed(() => {
    if (!result.value) return []
    const r = result.value.redundancy_test
    return [
      { metric: 'VIF', value: r.vif.toFixed(4) },
      { metric: '容忍度', value: r.tolerance.toFixed(4) },
      { metric: '是否冗余', value: r.is_redundant ? '是' : '否' }
    ]
  })
</script>

<style lang="scss" scoped>
  @use '../factor-common';
  @use '../../quant-common' as *;

  .fa-module--stacked {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  // 全局参数摘要展示区（复用 SingleFactorPanel 同款样式）
  .fa-param-summary {
    background: rgba(99, 102, 241, 0.04);
    border: 1px solid rgba(99, 102, 241, 0.12);
    border-radius: 12px;
    padding: 10px 14px;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }

  .fa-param-summary__row {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    font-size: 12px;
    line-height: 1.5;
  }

  .fa-param-summary__label {
    color: var(--el-text-color-secondary, #64748b);
    font-weight: 600;
  }

  .fa-param-summary__val {
    color: var(--el-text-color-primary, #0f172a);
    font-weight: 700;
    font-family: 'JetBrains Mono', monospace;
    font-size: 11px;
  }

  .fa-orth-kpi-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 12px;
  }

  @media (max-width: 1024px) {
    .fa-orth-kpi-grid {
      grid-template-columns: repeat(2, 1fr);
    }
  }

  .fa-orth-kpi-card {
    display: flex;
    flex-direction: column;
    gap: 6px;
    padding: 16px;
    border-radius: 16px;
    text-align: center;
  }

  .fa-orth-kpi-card__icon {
    width: 36px;
    height: 36px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    border-radius: 10px;
    background: linear-gradient(135deg, rgba(99, 102, 241, 0.12), rgba(139, 92, 246, 0.18));
    color: #6366f1;
    margin: 0 auto;
    i {
      font-size: 17px;
      line-height: 1;
    }
  }

  .fa-orth-kpi-card__label {
    font-size: 12px;
    color: var(--el-text-color-secondary, #64748b);
    font-weight: 600;
  }

  .fa-orth-kpi-card__value {
    font-size: 22px;
    font-weight: 800;
    color: var(--el-text-color-primary, #0f172a);
  }

  .fa-orth-kpi-card__hint {
    font-size: 11px;
    color: var(--el-text-color-regular, #94a3b8);
  }

  .fa-orth-verdict-row {
    display: flex;
    gap: 16px;
    flex-wrap: wrap;
  }

  .fa-orth-verdict-card {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 10px 16px;
    border-radius: 12px;
    font-size: 13px;
    font-weight: 600;

    &.tone-success {
      background: rgba(34, 197, 94, 0.1);
      color: #22c55e;
      border: 1px solid rgba(34, 197, 94, 0.2);
    }
    &.tone-warning {
      background: rgba(250, 204, 21, 0.1);
      color: #ca8a04;
      border: 1px solid rgba(250, 204, 21, 0.2);
    }
    &.tone-danger {
      background: rgba(239, 68, 68, 0.1);
      color: #ef4444;
      border: 1px solid rgba(239, 68, 68, 0.2);
    }
    &.tone-info {
      background: rgba(59, 130, 246, 0.1);
      color: #3b82f6;
      border: 1px solid rgba(59, 130, 246, 0.2);
    }
  }

  .text-green-500 {
    color: var(--el-color-success, #22c55e);
  }

  .text-yellow-500 {
    color: var(--el-color-warning, #eab308);
  }

  .text-red-500 {
    color: var(--el-color-danger, #f56c6c);
  }
</style>
