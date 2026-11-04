<template>
  <div class="fa-module">
    <!-- 顶部控制条 -->
    <div class="glass-card p-4 mb-4">
      <div class="flex items-center justify-between flex-wrap gap-3">
        <div class="flex items-center gap-3">
          <h3 class="fa-panel-title"> <i class="ri-trophy-line"></i> 因子排行榜 </h3>
          <el-tag type="info" size="small">{{ rankedFactors.length }} 个因子</el-tag>
        </div>
        <div class="flex items-center gap-3">
          <el-select v-model="sortBy" size="default" style="width: 140px">
            <el-option label="因子评分" value="qualityScore" />
            <el-option label="IC 均值" value="icMean" />
            <el-option label="ICIR" value="icir" />
            <el-option label="IC 胜率" value="icWinRate" />
          </el-select>
          <el-select
            v-model="filterCategory"
            size="default"
            style="width: 140px"
            clearable
            placeholder="因子分类"
          >
            <el-option v-for="cat in categories" :key="cat" :label="cat" :value="cat" />
          </el-select>
          <el-button type="primary" :loading="scanning" @click="scanAllFactors">
            <i :class="scanning ? 'ri-loader-4-line animate-spin' : 'ri-scan-line'"></i>
            {{ scanning ? '扫描中...' : '全量扫描' }}
          </el-button>
          <el-button v-if="scanning" type="danger" size="default" @click="cancelScan">
            <i class="ri-stop-circle-line"></i> 取消
          </el-button>
        </div>
      </div>
      <!-- 进度条 -->
      <div v-if="scanning || scanProgress > 0" class="frp-progress-wrap">
        <el-progress :percentage="scanProgress" :stroke-width="6" :format="progressFormat" />
        <span class="frp-progress-text">{{ scanStatusText }}</span>
      </div>
    </div>

    <!-- 排行榜主体 -->
    <div class="glass-card p-4">
      <el-table
        :data="rankedFactors"
        stripe
        size="default"
        max-height="600"
        row-class-name="fa-rank-row"
      >
        <el-table-column label="排名" width="70" align="center">
          <template #default="{ $index }">
            <span v-if="$index < 3" class="fa-rank-medal"> 🥇🥈🥉{{ $index }} </span>
            <span v-else class="text-gray-400">{{ $index + 1 }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="label" label="因子名称" min-width="160">
          <template #default="{ row }">
            <span class="font-semibold">{{ row.label }}</span>
            <el-tag size="small" class="ml-2">{{ row.category }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="qualityScore" label="评分" width="80" sortable>
          <template #default="{ row }">
            <span :class="getGradeColorClass(row.qualityGrade)" class="font-bold">
              {{ row.qualityScore }}
            </span>
          </template>
        </el-table-column>
        <el-table-column prop="qualityGrade" label="评级" width="70" align="center">
          <template #default="{ row }">
            <span class="fa-grade-badge" :class="getGradeColorClass(row.qualityGrade)">{{
              row.qualityGrade
            }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="icMean" label="IC 均值" width="100" sortable>
          <template #default="{ row }">
            <span :class="getICClass(row.icMean)">{{ row.icMean.toFixed(4) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="icir" label="ICIR" width="100" sortable>
          <template #default="{ row }">
            <span :class="getICIRClass(row.icir)">{{ row.icir.toFixed(4) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="icWinRate" label="IC 胜率" width="100" sortable>
          <template #default="{ row }"> {{ (row.icWinRate * 100).toFixed(1) }}% </template>
        </el-table-column>
        <el-table-column label="操作" width="100" fixed="right">
          <template #default="{ row }">
            <el-button size="small" text type="primary" @click="onJumpToFactor(row)">
              <i class="ri-flashlight-line"></i> 分析
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- 空状态 -->
      <div v-if="rankedFactors.length === 0 && !scanning" class="fa-chart-empty">
        <div class="text-center">
          <i class="ri-trophy-line text-4xl text-gray-300 mb-2 block"></i>
          <p>点击「全量扫描」评估所有因子</p>
          <p class="text-xs text-gray-400 mt-1"
            >优先使用后端批量扫描（单次请求），不可用时自动降级为逐个调用</p
          >
        </div>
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
    computeFactorQualityScore,
    getGradeFromScore,
    getGradeColorClass,
    getICClass,
    getICIRClass
  } from '../composables/core/useFactorFormatters'
  import {
    rankData as sharedRankData,
    lastScanTime,
    type FactorRankRow
  } from '../composables/analysis/useFactorRanking'

  defineOptions({ name: 'FactorRankingPanel' })

  const { factorCatalog } = useFactorState()
  const { state: globalState } = useGlobalParams()

  const sortBy = ref<'qualityScore' | 'icMean' | 'icir' | 'icWinRate'>('qualityScore')
  const filterCategory = ref<string>('')
  const scanning = ref(false)
  const scanProgress = ref(0)
  const scanStatusText = ref('')
  let scanAborted = false

  /** 所有分类 */
  const categories = computed(() => {
    const cats = new Set(sharedRankData.value.map((r) => r.category))
    return Array.from(cats)
  })

  /** 排序 + 筛选后的排行 */
  const rankedFactors = computed(() => {
    let data = [...sharedRankData.value]
    if (filterCategory.value) {
      data = data.filter((r) => r.category === filterCategory.value)
    }
    data.sort((a, b) => {
      const va = a[sortBy.value]
      const vb = b[sortBy.value]
      return Math.abs(vb) - Math.abs(va)
    })
    return data
  })

  /** 进度格式化 */
  function progressFormat(percentage: number) {
    return `${Math.round(percentage)}%`
  }

  /** 取消扫描 */
  function cancelScan() {
    scanAborted = true
    scanning.value = false
    scanStatusText.value = '已取消'
  }

  /** 全量扫描：优先后端批量端点，降级到逐个调用 */
  async function scanAllFactors() {
    const implementedFactors = factorCatalog.value.filter((f) => f.implemented)
    if (implementedFactors.length === 0) {
      ElMessage.warning('暂无可用的已实现因子')
      return
    }

    scanning.value = true
    scanAborted = false
    sharedRankData.value = []
    scanProgress.value = 0

    // ── 策略1：后端批量扫描（单次 HTTP 请求）──
    try {
      scanStatusText.value = '后端批量扫描中...'
      const result = await factorApi.batchScan({
        symbol: globalState.symbol,
        period: globalState.period,
        count: globalState.count,
        forward_days: 5,
        quantiles: 5,
        periods: [1, 5, 10],
        source: 'auto'
      })

      if (result?.results) {
        sharedRankData.value = result.results
          .filter((r) => r.error === null)
          .map((r) => ({
            factorName: r.factorName,
            label: r.label,
            category: r.category || '其他',
            qualityScore: r.qualityScore,
            qualityGrade: r.qualityGrade,
            icMean: r.icMean,
            icir: r.icir,
            icWinRate: r.icWinRate
          }))
        lastScanTime.value = Date.now()
        scanProgress.value = 100
        scanStatusText.value = `完成：${result.successCount} 成功 / ${result.failCount} 失败`
        scanning.value = false
        ElMessage.success(`批量扫描完成：${result.successCount} 个因子成功`)
        return
      }
    } catch (error: unknown) {
      console.error('[FactorRankingPanel->unknown] error:', error)
      // 后端不可用，降级到逐个调用
      scanStatusText.value = '后端不可用，降级逐个扫描...'
      scanProgress.value = 0
    }

    // ── 策略2：逐个调用降级（并发池 3）──
    const CONCURRENCY = 3
    let completed = 0
    const total = implementedFactors.length
    const queue = [...implementedFactors]

    async function processNext(): Promise<void> {
      while (queue.length > 0 && !scanAborted) {
        const factor = queue.shift()!
        try {
          const result = await factorApi.analyzeSingle({
            symbol: globalState.symbol,
            factor_name: factor.value,
            period: globalState.period,
            count: globalState.count,
            forward_days: 5,
            quantiles: 5,
            periods: [1, 5, 10],
            source: 'auto',
            n_peers: 20
          })

          if (result?.tear_sheet?.ic_analysis?.ic_summary) {
            const summary = result.tear_sheet.ic_analysis.ic_summary
            const firstKey = Object.keys(summary)[0]
            const s = firstKey ? summary[firstKey] : null

            if (s) {
              // 优先使用后端统一评分，降级时前端计算
              const backendScore = (result as unknown as Record<string, unknown>).quality_score as
                | number
                | undefined
              const backendGrade = (result as unknown as Record<string, unknown>).quality_grade as
                | string
                | undefined
              const score =
                typeof backendScore === 'number'
                  ? backendScore
                  : computeFactorQualityScore({
                      icMean: s.mean,
                      icir: s.ir,
                      icWinRate: s.positive_rate / 100,
                      turnover: result.tear_sheet.turnover_analysis?.factor_autocorrelation
                        ? (Object.values(
                            result.tear_sheet.turnover_analysis.factor_autocorrelation
                          )[0]?.mean ?? 0.5)
                        : 0.5
                    })
              sharedRankData.value.push({
                factorName: factor.value,
                label: factor.label,
                category: factor.category || '其他',
                qualityScore: score,
                qualityGrade: backendGrade ?? getGradeFromScore(score),
                icMean: s.mean,
                icir: s.ir,
                icWinRate: s.positive_rate / 100
              })
            }
          }
        } catch (error: unknown) {
          console.error('[FactorRankingPanel->score] error:', error)
          // 单个因子失败不影响整体
        }
        completed++
        scanProgress.value = Math.round((completed / total) * 100)
        scanStatusText.value = `${completed} / ${total} 因子已扫描`
      }
    }

    // 启动并发池
    const workers = Array.from({ length: Math.min(CONCURRENCY, total) }, () => processNext())
    await Promise.all(workers)

    scanning.value = false
    if (!scanAborted) {
      ElMessage.success(`扫描完成：${sharedRankData.value.length} 个因子成功`)
    }
  }

  /** 跳转到单因子分析查看详情（模板行类型为 DefaultRow，需转换） */
  function onJumpToFactor(row: unknown) {
    jumpToFactor(row as FactorRankRow)
  }
  function jumpToFactor(row: FactorRankRow) {
    globalState.factorName = row.factorName
    globalState.activeMode = 'single'
  }
</script>

<style lang="scss" scoped>
  @use '../factor-common';
  @use '../../quant-common' as *;

  .fa-rank-medal {
    font-size: 18px;
  }

  .fa-rank-row {
    cursor: pointer;
  }

  .fa-grade-badge {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 22px;
    height: 22px;
    font-size: 12px;
    font-weight: 800;
    background: rgb(139 92 246 / 10%);
    border: 1px solid rgb(139 92 246 / 20%);
    border-radius: 6px;
  }

  .fa-grade-badge.text-green-500 {
    background: rgb(34 197 94 / 10%);
    border-color: rgb(34 197 94 / 20%);
  }

  .fa-grade-badge.text-blue-500 {
    background: rgb(59 130 246 / 10%);
    border-color: rgb(59 130 246 / 20%);
  }

  .fa-grade-badge.text-yellow-500 {
    background: rgb(234 179 8 / 10%);
    border-color: rgb(234 179 8 / 20%);
  }

  .fa-grade-badge.text-red-500 {
    background: rgb(239 68 68 / 10%);
    border-color: rgb(239 68 68 / 20%);
  }

  .fa-chart-empty {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 200px;
    font-size: 14px;
    color: var(--el-text-color-placeholder, var(--art-gray-600));
  }

  .frp-progress-wrap {
    display: flex;
    gap: 10px;
    align-items: center;
    margin-top: 12px;
  }

  .frp-progress-text {
    min-width: 120px;
    font-size: 12px;
    color: var(--art-gray-500);
    white-space: nowrap;
  }
</style>
