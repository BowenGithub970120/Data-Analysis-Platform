<template>
  <div>
    <!-- 账户管理面板 -->
    <div class="pt-accounts glass-card">
      <div class="pt-section-header">
        <h3><i class="ri-bank-line"></i> 账户管理</h3>
        <div class="pt-section-header__actions">
          <el-button size="small" type="primary" @click="$emit('openCreateDialog')">
            <i class="ri-add-line"></i> 新建账户
          </el-button>
          <el-button size="small" text @click="$emit('refresh')">
            <i class="ri-refresh-line"></i> 刷新
          </el-button>
        </div>
      </div>

      <!-- 账户选择 -->
      <div v-if="accounts.length > 0" class="pt-account-selector">
        <el-select
          :model-value="selectedAccountId"
          placeholder="选择模拟账户"
          style="width: 100%"
          filterable
          @change="(val: string) => $emit('selectAccount', val)"
        >
          <el-option v-for="acc in accounts" :key="acc.id" :label="acc.name" :value="acc.id">
            <span style="float: left">{{ acc.name }}</span>
            <span
              style="float: right; font-size: 12px"
              :class="acc.total_return_pct >= 0 ? 'up' : 'down'"
            >
              {{ formatPercent(acc.total_return_pct) }}
            </span>
          </el-option>
        </el-select>
      </div>

      <QuantEmptyState
        v-else-if="!accountsLoading"
        type="no-data"
        title="暂无模拟账户"
        description="点击「新建账户」创建你的第一个模拟账户"
        icon="ri-bank-line"
        :primary-action="'新建账户'"
        :show-default-action="true"
        @primary-action="$emit('openCreateDialog')"
      />
      <QuantEmptyState v-else type="loading" />

      <!-- 账户概览 KPI 卡片 -->
      <template v-if="selectedAccount">
        <div class="pt-kpi-grid">
          <div class="pt-kpi-card">
            <span class="pt-kpi-card__label">初始资金</span>
            <strong class="pt-kpi-card__value data-xl">
              {{ formatMoney(selectedAccount.initial_cash) }}
            </strong>
          </div>
          <div class="pt-kpi-card">
            <span class="pt-kpi-card__label">当前现金</span>
            <strong class="pt-kpi-card__value data-xl">
              {{ formatMoney(selectedAccount.current_cash) }}
            </strong>
          </div>
          <div class="pt-kpi-card">
            <span class="pt-kpi-card__label">持仓市值</span>
            <strong class="pt-kpi-card__value data-xl">
              {{ formatMoney(selectedAccount.market_value) }}
            </strong>
          </div>
          <div class="pt-kpi-card">
            <span class="pt-kpi-card__label">总收益</span>
            <strong
              class="pt-kpi-card__value data-xl"
              :class="selectedAccount.total_return >= 0 ? 'up' : 'down'"
            >
              {{ formatMoney(selectedAccount.total_return) }}
            </strong>
          </div>
          <div class="pt-kpi-card">
            <span class="pt-kpi-card__label">收益率</span>
            <strong
              class="pt-kpi-card__value data-xl"
              :class="selectedAccount.total_return_pct >= 0 ? 'up' : 'down'"
            >
              {{ formatPercent(selectedAccount.total_return_pct) }}
            </strong>
          </div>
          <div class="pt-kpi-card">
            <span class="pt-kpi-card__label">总资产</span>
            <strong class="pt-kpi-card__value data-xl">
              {{ formatMoney(selectedAccount.current_cash + selectedAccount.market_value) }}
            </strong>
          </div>
        </div>

        <!-- 账户详情行 -->
        <div class="pt-account-meta">
          <span class="pt-account-meta__item">
            策略：{{ selectedAccount.strategy_name || selectedAccount.strategy_id || '未绑定' }}
          </span>
          <span class="pt-account-meta__item">
            创建时间：{{ formatTime(selectedAccount.created_at) }}
          </span>
          <el-popconfirm
            title="确定删除此账户？所有关联订单和持仓将被清除。"
            @confirm="$emit('deleteAccount', selectedAccount.id)"
          >
            <template #reference>
              <el-button size="small" text type="danger">
                <i class="ri-delete-bin-line"></i> 删除账户
              </el-button>
            </template>
          </el-popconfirm>
        </div>
      </template>
    </div>

    <!-- 新建账户对话框 -->
    <el-dialog
      v-model="createDialogVisible"
      title="新建模拟账户"
      width="min(440px, calc(100vw - 32px))"
    >
      <el-form :model="createForm" label-width="100px" size="default">
        <el-form-item label="账户名称" required>
          <el-input
            v-model="createForm.name"
            placeholder="如：双均线策略模拟"
            maxlength="50"
            show-word-limit
          />
        </el-form-item>
        <el-form-item label="初始资金" required>
          <el-input-number
            v-model="createForm.initial_cash"
            :min="1000"
            :step="10000"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="绑定策略">
          <el-input v-model="createForm.strategy_id" placeholder="可选，输入策略 ID" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="creating" @click="handleCreate"> 创建账户 </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
  import { ref } from 'vue'
  import QuantEmptyState from '@/components/quant-analysis/QuantEmptyState.vue'
  import { formatQuantTime } from '../../../../quant-common'
  import type { PaperAccount, CreateAccountRequest } from '../types'

  defineOptions({ name: 'PaperTradeAccountPanel' })

  const _props = defineProps<{
    accounts: PaperAccount[]
    accountsLoading: boolean
    selectedAccountId: string
    selectedAccount: PaperAccount | null
    creating: boolean
  }>()

  const emit = defineEmits<{
    (e: 'refresh'): void
    (e: 'selectAccount', id: string): void
    (e: 'openCreateDialog'): void
    (e: 'createAccount', data: CreateAccountRequest): void
    (e: 'deleteAccount', id: string): void
  }>()

  // ── 新建账户对话框 ──
  const createDialogVisible = ref(false)
  const createForm = ref<CreateAccountRequest>({
    name: '模拟账户',
    initial_cash: 100000,
    strategy_id: null
  })

  // 暴露 openCreateDialog 让父组件调用
  function openCreateDialog(): void {
    createForm.value = { name: '模拟账户', initial_cash: 100000, strategy_id: null }
    createDialogVisible.value = true
  }

  function handleCreate(): void {
    emit('createAccount', { ...createForm.value })
    createDialogVisible.value = false
  }

  // 监听父组件 emit 的 openCreateDialog
  defineExpose({ openCreateDialog })

  // ── 格式化 ──
  const formatTime = formatQuantTime

  function formatMoney(v: number | null | undefined): string {
    if (v == null) return '-'
    return v.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
  }

  function formatPercent(v: number | null | undefined): string {
    if (v == null) return '-'
    return `${v >= 0 ? '+' : ''}${v.toFixed(2)}%`
  }
</script>

<style lang="scss" scoped>
  @use '../../../../quant-common' as *;

  .pt-accounts {
    padding: 16px;
  }

  .pt-section-header {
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

    &__actions {
      display: flex;
      gap: 8px;
      align-items: center;
    }
  }

  .pt-account-selector {
    margin-bottom: 16px;
  }

  .pt-kpi-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 12px;
    margin-top: 16px;
  }

  .pt-kpi-card {
    display: flex;
    flex-direction: column;
    gap: 6px;
    padding: 14px 16px;
    background: var(--quant-surface-1);
    border: 1px solid var(--quant-border-soft);
    border-radius: var(--radius-lg);

    &__label {
      font-size: 12px;
      color: var(--quant-text-muted, var(--art-gray-700));
    }

    &__value {
      font-family: var(--font-mono);
      font-size: 20px;
      font-weight: 700;
      font-variant-numeric: tabular-nums;
      color: var(--text-primary);
    }
  }

  .pt-account-meta {
    display: flex;
    flex-wrap: wrap;
    gap: 16px;
    align-items: center;
    margin-top: 12px;
    font-size: 12px;
    color: var(--quant-text-muted, var(--art-gray-700));

    &__item {
      white-space: nowrap;
    }
  }

  // 涨跌色
  .up {
    color: var(--art-error);
  }

  .down {
    color: var(--art-success);
  }

  @media (width <= 767px) {
    .pt-kpi-grid {
      grid-template-columns: repeat(2, 1fr);
    }
  }

  @media (width <= 480px) {
    .pt-kpi-grid {
      grid-template-columns: 1fr;
    }
  }
</style>
