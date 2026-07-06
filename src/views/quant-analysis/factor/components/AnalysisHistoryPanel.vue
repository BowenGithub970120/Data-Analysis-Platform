<template>
  <div class="fa-module">
    <div class="glass-card p-4 fa-section-card">
      <div class="fa-section-header">
        <div>
          <h3 class="fa-panel-title"> <i class="ri-history-line"></i> 分析历史 </h3>
          <p class="fa-section-subtitle">自动保存的分析记录，可恢复复用（本地存储 7 天）</p>
        </div>
        <div class="fa-history-actions">
          <el-button size="small" :loading="historyLoading" @click="loadHistoryList">
            <i class="ri-refresh-line"></i> 刷新
          </el-button>
          <el-button
            size="small"
            type="danger"
            plain
            :disabled="historyList.length === 0"
            @click="confirmClearAll"
          >
            <i class="ri-delete-bin-line"></i> 清空
          </el-button>
        </div>
      </div>

      <!-- 筛选栏 -->
      <div v-if="historyList.length > 0" class="fa-history-filter">
        <el-input
          v-model="filterText"
          placeholder="按因子名或标的筛选..."
          size="small"
          clearable
          class="fa-history-filter-input"
          prefix-icon="ri-search-line"
        />
      </div>

      <!-- 历史列表 -->
      <div v-if="filteredHistory.length > 0" class="fa-history-list">
        <div
          v-for="record in filteredHistory"
          :key="record.id"
          class="fa-history-item"
          :class="{ 'fa-history-item--active': currentRecordId === record.id }"
          @click="handleRestore(record.id)"
        >
          <div class="fa-history-item__header">
            <span class="fa-history-item__factor">{{ record.factorName }}</span>
            <span class="fa-history-item__symbol">{{ record.symbol }}</span>
            <span class="fa-history-item__grade" :class="getGradeColorClass(record.qualityGrade)">{{
              record.qualityGrade
            }}</span>
          </div>
          <div class="fa-history-item__meta">
            <span>{{ formatTime(record.timestamp) }}</span>
            <span>IC: {{ record.icStats.icMean }}</span>
            <span>ICIR: {{ record.icStats.icir }}</span>
            <span v-if="record.crossSectionMode === 'degraded'" class="fa-degraded-tag"
              >降级模式</span
            >
          </div>
          <div class="fa-history-item__actions">
            <el-button size="small" text type="primary" @click.stop="handleRestore(record.id)">
              <i class="ri-play-circle-line"></i> 恢复
            </el-button>
            <el-button size="small" text type="danger" @click.stop="handleDelete(record.id)">
              <i class="ri-close-line"></i>
            </el-button>
          </div>
        </div>
      </div>

      <div v-else class="fa-chart-empty">
        <i class="ri-inbox-line"></i>
        <span>{{ historyLoading ? '加载中...' : '暂无分析历史' }}</span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed, onMounted } from 'vue'
  import { ElMessage, ElMessageBox } from '@/utils/element'
  import {
    useFactorPersistence,
    type PersistedAnalysis
  } from '../composables/infra/useFactorPersistence'
  import { useSingleFactor } from '../composables/analysis/useSingleFactor'
  import { useFactorFormatters } from '../composables/core/useFactorFormatters'

  const {
    historyList,
    historyLoading,
    currentRecordId,
    loadHistoryList,
    restoreRecord,
    deleteRecord,
    clearAllHistory
  } = useFactorPersistence()

  const { getGradeColorClass } = useFactorFormatters()
  const single = useSingleFactor()

  const filterText = ref('')

  const filteredHistory = computed(() => {
    if (!filterText.value) return historyList.value
    const q = filterText.value.toLowerCase()
    return historyList.value.filter(
      (h) => h.factorName.toLowerCase().includes(q) || h.symbol.toLowerCase().includes(q)
    )
  })

  function formatTime(ts: number): string {
    const d = new Date(ts)
    const pad = (n: number) => n.toString().padStart(2, '0')
    return `${d.getMonth() + 1}/${d.getDate()} ${pad(d.getHours())}:${pad(d.getMinutes())}`
  }

  async function handleRestore(id: string) {
    const data = await restoreRecord(id)
    if (!data) {
      ElMessage.warning('记录已过期或不存在')
      return
    }

    // 恢复参数
    single.params.factorName = data.factorName
    single.params.symbol = data.symbol
    single.params.period = data.period
    single.params.count = data.count
    single.params.forwardDays = data.forwardDays

    // 恢复数据
    single.klineData.value = data.klineData
    single.factorValues.value = data.factorValues
    single.icSeries.value = data.icSeries
    single.layerReturnsData.value = data.layerReturnsData
    single.factorStats.value = data.factorStats
    single.qualityScore.value = data.qualityScore
    single.qualityGrade.value = data.qualityGrade
    single.nPeers.value = data.nPeers
    single.peerSymbols.value = data.peerSymbols

    // IC Stats
    Object.assign(single.icStats, data.icStats)

    ElMessage.success(`已恢复 ${data.factorName} @ ${data.symbol} 的分析记录`)
    single.renderCharts()
  }

  async function handleDelete(id: string) {
    await deleteRecord(id)
    ElMessage.success('已删除')
  }

  async function confirmClearAll() {
    try {
      await ElMessageBox.confirm('确认清空所有分析历史？此操作不可撤销。', '清空确认', {
        type: 'warning'
      })
      await clearAllHistory()
    } catch (error: unknown) {
      console.error('[AnalysisHistoryPanel->confirmClearAll] error:', error)
      // 取消
    }
  }

  onMounted(() => {
    loadHistoryList()
  })

  import { ref } from 'vue'
  defineOptions({ name: 'AnalysisHistoryPanel' })
</script>

<style lang="scss" scoped>
  @use '../factor-common';
  @use '../../quant-common' as *;

  .fa-history-actions {
    display: flex;
    gap: 8px;
  }

  .fa-history-filter {
    margin: 12px 0;
  }

  .fa-history-filter-input {
    max-width: 300px;
  }

  .fa-history-list {
    display: flex;
    flex-direction: column;
    gap: 8px;
    max-height: 600px;
    overflow-y: auto;
  }

  .fa-history-item {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 10px 14px;
    cursor: pointer;
    background: rgb(255 255 255 / 60%);
    border: 1px solid rgb(148 163 184 / 15%);
    border-radius: var(--radius-lg);
    transition: all 0.15s ease;

    &:hover {
      background: rgb(99 102 241 / 4%);
      border-color: rgb(99 102 241 / 20%);
    }

    &--active {
      background: rgb(99 102 241 / 6%);
      border-color: rgb(99 102 241 / 40%);
    }
  }

  .fa-history-item__header {
    display: flex;
    gap: 8px;
    align-items: center;
    min-width: 0;
  }

  .fa-history-item__factor {
    font-size: 13px;
    font-weight: 700;
    color: var(--qa-text);
  }

  .fa-history-item__symbol {
    padding: 2px 6px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 11px;
    color: var(--qa-text-sub);
    background: rgb(148 163 184 / 10%);
    border-radius: 4px;
  }

  .fa-history-item__grade {
    padding: 1px 6px;
    font-size: 11px;
    font-weight: 800;
    border-radius: 4px;

    &.text-green-500 {
      color: var(--art-success);
      background: rgb(34 197 94 / 10%);
    }

    &.text-blue-500 {
      color: #2563eb;
      background: rgb(59 130 246 / 10%);
    }

    &.text-yellow-500 {
      color: #ca8a04;
      background: rgb(234 179 8 / 10%);
    }

    &.text-red-500 {
      color: var(--art-danger);
      background: rgb(239 68 68 / 10%);
    }
  }

  .fa-history-item__meta {
    display: flex;
    gap: 12px;
    align-items: center;
    font-size: 11px;
    color: var(--qa-text-sub);
  }

  .fa-degraded-tag {
    padding: 1px 5px;
    font-size: 10px;
    font-weight: 600;
    color: #ca8a04;
    background: rgb(234 179 8 / 10%);
    border-radius: var(--radius-xs);
  }

  .fa-history-item__actions {
    display: flex;
    flex-shrink: 0;
    gap: 4px;
  }

  .fa-chart-empty {
    display: flex;
    flex-direction: column;
    gap: 12px;
    align-items: center;
    justify-content: center;
    padding: 40px 20px;
    font-size: 13px;
    color: var(--qa-text-sub, #64748b);
    text-align: center;

    i {
      font-size: 32px;
      opacity: 0.35;
    }
  }
</style>
