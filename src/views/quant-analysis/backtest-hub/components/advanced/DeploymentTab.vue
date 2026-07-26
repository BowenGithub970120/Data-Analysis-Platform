<template>
  <div class="dp-panel">
    <div class="dp-panel__header">
      <h4><i class="ri-rocket-2-line"></i> 策略部署流水线</h4>
      <p class="dp-panel__desc">回测 → 模拟交易 → 实盘交易 的自动化晋级管理</p>
    </div>

    <el-form :inline="true" class="dp-panel__form">
      <el-form-item label="策略 ID">
        <el-input v-model="strategyId" placeholder="如 strategy_001" style="width: 200px" />
      </el-form-item>
      <el-form-item>
        <el-button type="primary" :loading="creating" @click="handleCreate">
          <i class="ri-add-line"></i> 创建部署
        </el-button>
        <el-button @click="loadList">
          <i class="ri-refresh-line"></i> 刷新列表
        </el-button>
      </el-form-item>
    </el-form>

    <div v-if="loading" class="dp-panel__loading">
      <el-skeleton :rows="4" animated />
    </div>

    <div v-else-if="deployments.length > 0" class="dp-panel__result">
      <el-table :data="deployments" stripe>
        <el-table-column prop="strategy_id" label="策略 ID" />
        <el-table-column prop="stage" label="当前阶段" width="120">
          <template #default="{ row }">
            <el-tag :type="stageTagType(row.stage)">{{ stageLabel(row.stage) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" width="200" />
        <el-table-column label="操作" width="240">
          <template #default="{ row }">
            <el-button
              v-if="canPromote(row.stage, 'paper')"
              size="small"
              type="primary"
              @click="handlePromote((row as any), 'paper')"
            >
              晋级 → 模拟
            </el-button>
            <el-button
              v-if="canPromote(row.stage, 'live')"
              size="small"
              type="success"
              @click="handlePromote((row as any), 'live')"
            >
              晋级 → 实盘
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <div v-else class="dp-panel__placeholder">
      <el-empty description="暂无部署记录，输入策略 ID 创建第一条" />
    </div>
  </div>
</template>

<script setup lang="ts">
  /**
   * DeploymentTab — 策略部署流水线 Tab
   * 列表 + 创建 + 晋级（draft → paper → live）
   * T2 增强：接收 latestBacktestResult，回测通过后创建部署自动附带
   *         sharpe/return/drawdown 三个核心指标，透传到后端。
   */
  import { ref, onMounted } from 'vue'
  import { ElMessage, ElMessageBox } from 'element-plus'
  import {
    listDeployments,
    createDeployment,
    promoteDeployment
  } from '@/api/quant/advanced'
  import type { DeploymentRecord } from '@/api/quant/advanced'
  import type { BacktestResult } from '@/api/quant/backtrader'

  // T2: 接收父组件透传的最新回测结果
  const props = defineProps<{
    latestBacktestResult?: BacktestResult | null
  }>()

  const strategyId = ref('')
  const deployments = ref<DeploymentRecord[]>([])
  const loading = ref(false)
  const creating = ref(false)

  const stageLabel = (stage: string) => {
    const map: Record<string, string> = {
      draft: '草稿',
      paper: '模拟交易',
      live: '实盘',
      retired: '已退役'
    }
    return map[stage] || stage
  }

  const stageTagType = (stage: string): 'success' | 'warning' | 'info' | 'primary' => {
    if (stage === 'live') return 'success'
    if (stage === 'paper') return 'warning'
    if (stage === 'retired') return 'info'
    return 'primary'
  }

  const canPromote = (current: string, target: string) => {
    if (current === 'draft' && target === 'paper') return true
    if (current === 'paper' && target === 'live') return true
    return false
  }

  const loadList = async () => {
    loading.value = true
    try {
      const res = await listDeployments()
      deployments.value = res.deployments
    } catch (e) {
      ElMessage.error(`加载部署列表失败：${e instanceof Error ? e.message : '未知错误'}`)
    } finally {
      loading.value = false
    }
  }

  // T2: 从 latestBacktestResult 抽取核心指标（sharpe/return/drawdown）
  const extractBacktestMetrics = (): Record<string, number> | undefined => {
    const r = props.latestBacktestResult
    if (!r || !r.summary) return undefined
    const num = (v: string | number | undefined): number | undefined => {
      if (v === undefined || v === null) return undefined
      const n = typeof v === 'number' ? v : Number(v)
      return Number.isFinite(n) ? n : undefined
    }
    const out: Record<string, number> = {}
    const sharpe = num(r.summary.sharpe_ratio)
    const ret = num(r.summary.total_return)
    const dd = num(r.summary.max_drawdown)
    if (sharpe !== undefined) out.sharpe = sharpe
    if (ret !== undefined) out.return = ret
    if (dd !== undefined) out.drawdown = dd
    return Object.keys(out).length > 0 ? out : undefined
  }

  const handleCreate = async () => {
    if (!strategyId.value.trim()) {
      ElMessage.warning('请输入策略 ID')
      return
    }
    creating.value = true
    try {
      const backtest_metrics = extractBacktestMetrics()
      await createDeployment({
        strategy_id: strategyId.value.trim(),
        backtest_metrics
      })
      ElMessage.success(`已创建部署：${strategyId.value}`)
      await loadList()
    } catch (e) {
      ElMessage.error(`创建部署失败：${e instanceof Error ? e.message : '未知错误'}`)
    } finally {
      creating.value = false
    }
  }

  const handlePromote = async (row: DeploymentRecord, target: string) => {
    try {
      await ElMessageBox.confirm(
        `确认将策略 ${row.strategy_id} 晋级到 ${stageLabel(target)}？`,
        '晋级确认',
        { type: 'warning' }
      )
    } catch {
      return
    }
    try {
      await promoteDeployment({
        strategy_id: row.strategy_id,
        target_stage: target
      })
      ElMessage.success(`已晋级到 ${stageLabel(target)}`)
      await loadList()
    } catch (e) {
      ElMessage.error(`晋级失败：${e instanceof Error ? e.message : '未知错误'}`)
    }
  }

  onMounted(() => {
    loadList()
  })
</script>

<style lang="scss" scoped>
  .dp-panel {
    padding: var(--space-md);

    &__header h4 {
      display: flex;
      align-items: center;
      gap: var(--space-xs);
      font-size: 16px;
      font-weight: 600;
    }

    &__desc {
      margin: var(--space-xs) 0 var(--space-md);
      color: var(--text-secondary);
      font-size: 13px;
    }

    &__form {
      margin-bottom: var(--space-md);
    }

    &__loading,
    &__placeholder {
      padding: var(--space-xl) 0;
    }
  }
</style>
