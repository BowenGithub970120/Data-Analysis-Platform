<template>
  <div>
    <!-- 条件单创建表单 -->
    <div class="lt-conditions-form glass-card">
      <div class="lt-section-header">
        <h3><i class="ri-stop-circle-line"></i> 创建条件单</h3>
        <el-tag v-if="!selectedGatewayKey" type="warning" size="small">请先选择网关</el-tag>
      </div>
      <!-- eslint-disable vue/no-mutating-props -- 既有双向表单绑定：父组件传入 stopForm 对象由子组件直接编辑，保留行为 -->
      <el-form
        ref="formRef"
        :model="stopForm"
        :rules="stopRules"
        label-width="80px"
        size="default"
        :disabled="!selectedGatewayKey"
      >
        <el-row :gutter="16">
          <el-col :xs="24" :sm="12" :md="6">
            <el-form-item label="交易对" prop="symbol">
              <el-input v-model="stopForm.symbol" placeholder="如 600519.SH" />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12" :md="6">
            <el-form-item label="触发价" prop="trigger_price">
              <el-input-number
                v-model="stopForm.trigger_price"
                :step="0.01"
                :min="0"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12" :md="6">
            <el-form-item label="数量" prop="volume">
              <el-input-number v-model="stopForm.volume" :step="1" :min="1" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12" :md="6">
            <el-form-item label="备注">
              <el-input v-model="stopForm.remark" placeholder="可选备注" />
            </el-form-item>
          </el-col>
        </el-row>
        <div class="lt-conditions-form__actions">
          <el-button
            type="primary"
            :disabled="!stopForm.symbol || !selectedGatewayKey"
            @click="requestStop('loss')"
          >
            <i class="ri-arrow-down-line" aria-hidden="true"></i> 止损单
          </el-button>
          <el-button
            :disabled="!stopForm.symbol || !selectedGatewayKey"
            @click="requestStop('profit')"
          >
            <i class="ri-arrow-up-line" aria-hidden="true"></i> 止盈单
          </el-button>
        </div>
      </el-form>
      <!-- eslint-enable vue/no-mutating-props -->
    </div>

    <!-- 条件单列表 -->
    <div class="lt-conditions-list glass-card">
      <div class="lt-section-header">
        <h3><i class="ri-list-check-2"></i> 条件单列表</h3>
        <div class="lt-conditions-list__tools">
          <el-input
            :model-value="conditionSymbolFilter"
            size="small"
            placeholder="按交易对筛选"
            clearable
            style="width: 160px"
            @update:model-value="$emit('update:conditionSymbolFilter', $event)"
            @clear="$emit('refreshConditions')"
            @keyup.enter="$emit('refreshConditions')"
          />
          <el-button size="small" text @click="$emit('refreshConditions')">
            <i class="ri-refresh-line"></i> 刷新
          </el-button>
        </div>
      </div>
      <QuantEmptyState
        v-if="conditionOrders.length === 0"
        type="no-data"
        title="暂无条件单"
        icon="ri-stop-circle-line"
      />
      <el-table v-else :data="conditionOrders" size="small" stripe>
        <el-table-column label="条件ID" min-width="120">
          <template #default="{ row }">{{ row.condition_id || row.id || '-' }}</template>
        </el-table-column>
        <el-table-column label="交易对" min-width="100">
          <template #default="{ row }"
            ><strong>{{ row.symbol || '-' }}</strong></template
          >
        </el-table-column>
        <el-table-column label="触发价" width="100" align="right">
          <template #default="{ row }">{{ row.trigger_price ?? '-' }}</template>
        </el-table-column>
        <el-table-column label="数量" width="80" align="right">
          <template #default="{ row }">{{ row.volume ?? '-' }}</template>
        </el-table-column>
        <el-table-column label="状态" width="80">
          <template #default="{ row }">
            <el-tag :type="conditionStatusType(row.status)" size="small">
              {{ conditionStatusLabel(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="备注" min-width="100">
          <template #default="{ row }">{{ row.remark || '-' }}</template>
        </el-table-column>
        <el-table-column label="操作" width="80" fixed="right">
          <template #default="{ row }">
            <el-button
              size="small"
              text
              type="danger"
              :loading="deletingConditionId === resolveConditionId(row)"
              @click="$emit('cancelCondition', row)"
            >
              <i class="ri-close-circle-line"></i> 取消
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ref } from 'vue'
  import type { FormInstance, FormRules } from 'element-plus'
  import { SYMBOL_RULES, positiveNumber, integerAtLeast } from '@/views/quant-analysis/form-rules'

  const formRef = ref<FormInstance>()
  const stopRules: FormRules = {
    symbol: SYMBOL_RULES,
    trigger_price: positiveNumber('触发价'),
    volume: integerAtLeast('数量')
  }

  async function requestStop(type: 'loss' | 'profit') {
    const valid = await formRef.value?.validate().catch(() => false)
    if (!valid) return
    if (type === 'loss') emit('submitStopLoss')
    else emit('submitStopProfit')
  }
  import QuantEmptyState from '@/components/quant-analysis/QuantEmptyState.vue'

  defineProps<{
    selectedGatewayKey: string
    stopForm: { symbol: string; trigger_price: number; volume: number; remark: string }
    conditionOrders: Record<string, unknown>[]
    conditionSymbolFilter: string
    deletingConditionId: string | null
    resolveConditionId: (row: Record<string, unknown>) => string | null
  }>()

  const emit = defineEmits<{
    'update:conditionSymbolFilter': [value: string]
    submitStopLoss: []
    submitStopProfit: []
    refreshConditions: []
    cancelCondition: [row: Record<string, unknown>]
  }>()

  function conditionStatusType(status: string): 'info' | 'success' | 'warning' | 'danger' {
    const map: Record<string, '' | 'success' | 'warning' | 'danger' | 'info'> = {
      active: 'success',
      triggered: 'warning',
      cancelled: 'danger',
      expired: 'info'
    }
    return map[status] || 'info'
  }

  function conditionStatusLabel(status: string) {
    const map: Record<string, string> = {
      active: '待触发',
      triggered: '已触发',
      cancelled: '已取消',
      expired: '已过期'
    }
    return map[status] || status || '未知'
  }
</script>

<style lang="scss" scoped>
  @use '../../../quant-common' as *;

  .lt-conditions-form,
  .lt-conditions-list {
    padding: 16px;
  }

  .lt-section-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 12px;

    h3 {
      display: flex;
      gap: 6px;
      align-items: center;
      font-size: 15px;
      font-weight: 600;
    }
  }

  .lt-conditions-form__actions {
    display: flex;
    gap: 12px;
    justify-content: flex-end;
    margin-top: 12px;
  }

  .lt-conditions-list__tools {
    display: flex;
    gap: 8px;
    align-items: center;
  }

  @media (max-width: (768px - 1px)) {
    .lt-conditions-form__actions {
      flex-direction: column;
    }
  }
</style>
