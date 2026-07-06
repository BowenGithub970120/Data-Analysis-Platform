<template>
  <div class="fa-module">
    <!-- 顶部控制条 -->
    <div class="glass-card p-4 mb-4">
      <div class="flex items-center justify-between flex-wrap gap-3">
        <div class="flex items-center gap-3">
          <h3 class="fa-panel-title"> <i class="ri-alarm-warning-line"></i> 因子衰减预警 </h3>
          <el-tag
            v-if="alerts.length > 0"
            :type="criticalCount > 0 ? 'danger' : 'warning'"
            size="small"
          >
            {{ criticalCount }} 严重 / {{ warningCount }} 警告
          </el-tag>
          <el-tag v-else type="success" size="small">无预警</el-tag>
        </div>
        <div class="flex items-center gap-3">
          <div class="flex items-center gap-2 text-xs text-gray-500">
            <span>IC 衰减阈值</span>
            <el-input-number
              v-model="icDecayThreshold"
              size="small"
              :min="0.01"
              :max="0.2"
              :step="0.01"
              :precision="2"
              style="width: 100px"
            />
          </div>
          <div class="flex items-center gap-2 text-xs text-gray-500">
            <span>换手率阈值</span>
            <el-input-number
              v-model="turnoverSpikeThreshold"
              size="small"
              :min="0.1"
              :max="1.0"
              :step="0.1"
              :precision="1"
              style="width: 100px"
            />
          </div>
          <el-button type="primary" :loading="detecting" @click="detectDecay">
            <i :class="detecting ? 'ri-loader-4-line animate-spin' : 'ri-search-eye-line'"></i>
            {{ detecting ? '检测中...' : '检测衰减' }}
          </el-button>
        </div>
      </div>
    </div>

    <!-- 预警卡片列表 -->
    <div v-if="alerts.length > 0" class="space-y-3">
      <div
        v-for="alert in alerts"
        :key="`${alert.factorName}-${alert.symbol}`"
        class="glass-card p-4 fa-alert-card"
        :class="`fa-alert--${alert.alertLevel}`"
      >
        <div class="flex items-center justify-between">
          <div class="flex items-center gap-3">
            <div class="fa-alert-icon" :class="`fa-alert-icon--${alert.alertLevel}`">
              <i
                :class="
                  alert.alertLevel === 'critical'
                    ? 'ri-error-warning-fill'
                    : alert.alertLevel === 'warning'
                      ? 'ri-alert-fill'
                      : 'ri-information-fill'
                "
              ></i>
            </div>
            <div>
              <div class="flex items-center gap-2">
                <span class="font-semibold text-sm">{{ alert.factorName }}</span>
                <el-tag size="small" type="info">{{ alert.symbol }}</el-tag>
                <el-tag
                  size="small"
                  :type="
                    alert.alertLevel === 'critical'
                      ? 'danger'
                      : alert.alertLevel === 'warning'
                        ? 'warning'
                        : 'info'
                  "
                >
                  {{
                    alert.currentPhase === 'declining'
                      ? '衰减中'
                      : alert.currentPhase === 'recovering'
                        ? '恢复中'
                        : alert.currentPhase === 'stable'
                          ? '稳定'
                          : '未知'
                  }}
                </el-tag>
              </div>
              <div class="text-xs text-gray-500 mt-1">
                IC 趋势：{{
                  alert.rollingICTrend === 'down'
                    ? '↓ 下降'
                    : alert.rollingICTrend === 'up'
                      ? '↑ 上升'
                      : '→ 平稳'
                }}
                <span class="mx-2">|</span>
                最近 IC 均值：{{ alert.lastICMean.toFixed(4) }}
                <span class="mx-2">|</span>
                换手率{{ alert.turnoverSpike ? '激增' : '正常' }}
              </div>
            </div>
          </div>
          <div class="flex items-center gap-2">
            <span class="text-xs text-gray-400">{{ alert.detectedAt }}</span>
            <el-button size="small" text type="primary" @click="jumpToLifecycle(alert)">
              <i class="ri-magic-line"></i> 查看生命周期
            </el-button>
          </div>
        </div>
      </div>
    </div>

    <!-- 空状态 -->
    <div v-else-if="!detecting" class="glass-card p-4">
      <div class="fa-chart-empty">
        <div class="text-center">
          <i class="ri-shield-check-line text-4xl text-green-300 mb-2 block"></i>
          <p>{{
            hasEverDetected
              ? '当前所有因子状态正常，无衰减预警'
              : '点击「检测衰减」扫描因子衰减状态'
          }}</p>
          <p class="text-xs text-gray-400 mt-1"
            >将调用生命周期分析 API 检测因子 IC 趋势和换手率异常</p
          >
        </div>
      </div>
    </div>

    <!-- 检测进度 -->
    <div v-if="detecting" class="glass-card p-4 mt-4">
      <div class="text-center text-sm text-gray-500">
        <i class="ri-loader-4-line animate-spin mr-2"></i>
        正在检测 {{ detectingProgress }}/{{ factorCatalog.length }} 个因子...
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ref, computed } from 'vue'
  import { ElMessage } from '@/utils/element'
  import { factorApi } from '@/api/quant/factor'
  import { useFactorState } from '../composables/core/useFactorState'
  import { useGlobalParams } from '../composables/core/useGlobalParams'
  import {
    rankData,
    lastScanTime,
    type FactorRankRow
  } from '../composables/analysis/useFactorRanking'
  import { getAnalysisCache } from '../composables/core/useAnalysisCache'
  import type { DecayAlertItem } from '../types/factor'

  defineOptions({ name: 'DecayAlertPanel' })

  const { factorCatalog } = useFactorState()
  const { state: globalState } = useGlobalParams()

  const alerts = ref<DecayAlertItem[]>([])
  const detecting = ref(false)
  const hasEverDetected = ref(false)
  const detectingProgress = ref(0)

  // 预警阈值配置
  const icDecayThreshold = ref(0.03)
  const turnoverSpikeThreshold = ref(0.5)

  const criticalCount = computed(
    () => alerts.value.filter((a) => a.alertLevel === 'critical').length
  )
  const warningCount = computed(() => alerts.value.filter((a) => a.alertLevel === 'warning').length)

  /** 检测因子衰减（#5 修复：优先消费 rankData 已有 IC 数据，减少 API 调用） */
  async function detectDecay() {
    const implementedFactors = factorCatalog.value.filter((f) => f.implemented)
    if (implementedFactors.length === 0) {
      ElMessage.warning('没有可用的已实现因子')
      return
    }

    detecting.value = true
    alerts.value = []
    detectingProgress.value = 0
    hasEverDetected.value = true

    // ── Phase 1：消费已有排行数据（无需 API 调用） ──
    const rankMap = new Map<string, FactorRankRow>()
    for (const r of rankData.value) {
      rankMap.set(r.factorName, r)
    }

    // 有排行数据的因子，先用 IC 统计做初步预警判断
    const needDeepAnalysis: typeof implementedFactors = []
    for (const factor of implementedFactors) {
      const rankRow = rankMap.get(factor.value)
      if (rankRow) {
        // 利用排行扫描已有的 IC 数据做基础衰减判断
        const absICMean = Math.abs(rankRow.icMean)
        const absICIR = Math.abs(rankRow.icir)
        // IC 偏低或 ICIR 弱 → 初步预警，需深入验证
        if (absICMean < icDecayThreshold.value || absICIR < 0.3) {
          needDeepAnalysis.push(factor)
        }
        // IC 尚可但胜率低 → 可能有衰减趋势
        if (rankRow.icWinRate < 0.5 && absICMean > 0) {
          needDeepAnalysis.push(factor)
        }
      } else {
        // 无排行数据的因子，必须做深入分析
        needDeepAnalysis.push(factor)
      }
    }

    // 去重
    const toAnalyze = [...new Set(needDeepAnalysis.map((f) => f.value))]
      .map((v) => implementedFactors.find((f) => f.value === v))
      .filter(Boolean) as typeof implementedFactors

    // ── Phase 2：对需深入验证的因子调用 lifecycle/robustness API ──
    for (let i = 0; i < toAnalyze.length; i++) {
      const factor = toAnalyze[i]
      detectingProgress.value = i + 1

      try {
        // 调用生命周期分析 API
        const lifecycleResult = await factorApi.lifecycleAnalysis({
          symbol: globalState.symbol,
          factor_name: factor.value,
          period: globalState.period,
          count: globalState.count,
          forward_days: 5,
          source: 'auto'
        })

        // 分析 IC 趋势
        const phase = lifecycleResult.lifecycle?.current_phase || 'unknown'
        const isDeclining = phase === 'declining'
        const isDecliningFlag = lifecycleResult.lifecycle?.declining || false

        // 计算 IC 趋势方向
        const icSeries = lifecycleResult.rolling_ic?.ic_series || []
        let rollingICTrend: 'up' | 'down' | 'flat' = 'flat'
        if (icSeries.length >= 20) {
          const recent = icSeries.slice(-10).filter((v) => v !== null) as number[]
          const older = icSeries.slice(-20, -10).filter((v) => v !== null) as number[]
          if (recent.length > 0 && older.length > 0) {
            const recentMean = recent.reduce((a, b) => a + b, 0) / recent.length
            const olderMean = older.reduce((a, b) => a + b, 0) / older.length
            const diff = Math.abs(recentMean) - Math.abs(olderMean)
            if (diff < -icDecayThreshold.value) rollingICTrend = 'down'
            else if (diff > icDecayThreshold.value) rollingICTrend = 'up'
          }
        }

        // 换手率检测（通过 robustness API）
        let turnoverSpike = false
        try {
          const robustnessResult = await factorApi.robustnessAnalysis({
            symbol: globalState.symbol,
            factor_name: factor.value,
            period: globalState.period,
            count: globalState.count,
            forward_days: 5,
            source: 'auto'
          })
          // 如果滚动 IC 窗口的 ICIR 急剧下降，标记换手率异常
          const windows = robustnessResult.rolling_ic?.windows
          if (windows) {
            const windowKeys = Object.keys(windows)
            if (windowKeys.length >= 2) {
              const last = windows[windowKeys[windowKeys.length - 1]]
              const prev = windows[windowKeys[windowKeys.length - 2]]
              if (last && prev && last.icir !== null && prev.icir !== null) {
                turnoverSpike =
                  Math.abs(last.icir) < Math.abs(prev.icir) * (1 - turnoverSpikeThreshold.value)
              }
            }
          }
        } catch (error: unknown) {
          console.error('[DecayAlertPanel->prev] error:', error)
          // robustness 失败不影响主流程
        }

        // 判断预警级别
        const lastICMean =
          icSeries.length > 0
            ? (icSeries.slice(-10).filter((v) => v !== null) as number[]).reduce(
                (a, b) => a + b,
                0
              ) / Math.max(icSeries.slice(-10).filter((v) => v !== null).length, 1)
            : 0

        let alertLevel: 'critical' | 'warning' | 'info' = 'info'
        if (isDeclining && rollingICTrend === 'down') alertLevel = 'critical'
        else if (isDeclining || rollingICTrend === 'down' || turnoverSpike) alertLevel = 'warning'

        // 只记录有预警的因子（不记录正常因子）
        if (alertLevel !== 'info' || isDecliningFlag) {
          alerts.value.push({
            factorName: factor.value,
            symbol: globalState.symbol,
            currentPhase: phase as DecayAlertItem['currentPhase'],
            rollingICTrend,
            lastICMean,
            turnoverSpike,
            alertLevel: isDecliningFlag
              ? rollingICTrend === 'down'
                ? 'critical'
                : 'warning'
              : alertLevel,
            detectedAt: new Date().toLocaleTimeString('zh-CN', {
              hour: '2-digit',
              minute: '2-digit'
            })
          })
        }
      } catch (error: unknown) {
        console.error('[DecayAlertPanel->unknown] error:', error)
        // 单个因子检测失败不影响其他
      }
    }

    detecting.value = false

    // 按预警级别排序
    alerts.value.sort((a, b) => {
      const order = { critical: 0, warning: 1, info: 2 }
      return order[a.alertLevel] - order[b.alertLevel]
    })

    if (alerts.value.length === 0) {
      ElMessage.success('所有因子状态正常，无衰减预警')
    } else {
      ElMessage.warning(`检测到 ${alerts.value.length} 个因子存在衰减预警`)
    }
  }

  /** 跳转到进阶分析的生命周期视图 */
  function jumpToLifecycle(alert: DecayAlertItem) {
    globalState.factorName = alert.factorName
    globalState.activeMode = 'advanced'
  }
</script>

<style lang="scss" scoped>
  @use '../factor-common';
  @use '../../quant-common' as *;

  .fa-alert-card {
    border-left: 3px solid transparent;
    transition: all 0.2s ease;
  }

  .fa-alert--critical {
    background: rgb(239 68 68 / 4%);
    border-left-color: var(--art-error);
  }

  .fa-alert--warning {
    background: rgb(245 158 11 / 4%);
    border-left-color: #f59e0b;
  }

  .fa-alert--info {
    background: rgb(59 130 246 / 4%);
    border-left-color: #3b82f6;
  }

  .fa-alert-icon {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 36px;
    height: 36px;
    font-size: 18px;
    border-radius: var(--radius-lg);
  }

  .fa-alert-icon--critical {
    color: var(--art-error);
    background: rgb(239 68 68 / 12%);
  }

  .fa-alert-icon--warning {
    color: #f59e0b;
    background: rgb(245 158 11 / 12%);
  }

  .fa-alert-icon--info {
    color: #3b82f6;
    background: rgb(59 130 246 / 12%);
  }

  .fa-chart-empty {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 200px;
    font-size: 14px;
    color: var(--el-text-color-placeholder, #94a3b8);
  }
</style>
