<template>
  <div class="paper-trade-page quant-page art-full-height animate-slide-up">
    <!-- 页头 -->
    <PageHeader v-bind="header" v-model="activeTab" compact :stats="pageStats">
      <template #actions>
        <AuthButton
          explain
          type="primary"
          action="add"
          page-auth-mark="quant-analysis:paper-trade"
          @click="openCreateDialog"
        >
          <i class="ri-add-line"></i> 新建账户
        </AuthButton>
        <el-button @click="refreshAll"> <i class="ri-refresh-line"></i> 刷新 </el-button>
      </template>
    </PageHeader>

    <!-- Tab: 账户概览 -->
    <div v-if="mountedTabs.has('overview')" v-show="activeTab === 'overview'" class="qa-tab-pane">
      <AccountPanel
        ref="accountPanelRef"
        :accounts="accounts"
        :accounts-loading="accountsLoading"
        :selected-account-id="selectedAccountId"
        :selected-account="selectedAccount"
        :creating="creatingAccount"
        @refresh="fetchAccounts"
        @select-account="handleSelectAccount"
        @create-account="handleCreateAccount"
        @delete-account="handleDeleteAccount"
      />
    </div>

    <!-- Tab: 交易面板 -->
    <div v-if="mountedTabs.has('trading')" v-show="activeTab === 'trading'" class="qa-tab-pane">
      <div class="pt-trading-layout">
        <OrderPanel
          :selected-account-id="selectedAccountId"
          :orders="orders"
          :orders-loading="ordersLoading"
          :submitting="submittingOrder"
          @submit-order="handleSubmitOrder"
          @cancel-order="handleCancelOrder"
          @refresh-orders="refreshOrders"
        />
        <PositionPanel
          :selected-account-id="selectedAccountId"
          :positions="positions"
          :loading="positionsLoading"
          @refresh="refreshPositions"
        />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { quantPageHeaderProps } from '@/views/quant-analysis/page-config'
  const header = quantPageHeaderProps('paperWorkspace')
  import { ref, computed, onMounted, watch } from 'vue'
  import PageHeader from '../../../components/PageHeader.vue'
  import AccountPanel from './components/AccountPanel.vue'
  import OrderPanel from './components/OrderPanel.vue'
  import PositionPanel from './components/PositionPanel.vue'
  import {
    accounts,
    accountsLoading,
    selectedAccountId,
    positions,
    positionsLoading,
    orders,
    ordersLoading,
    submittingOrder,
    creatingAccount,
    fetchAccounts,
    createAccount,
    deleteAccount,
    fetchPositions,
    fetchOrders,
    submitOrder,
    cancelOrder,
    selectAccount
  } from './composables/usePaperTrade'
  import type { PaperAccount, PaperOrder, CreateAccountRequest } from './types'

  defineOptions({ name: 'QuantPaperTrade' })

  // ── Tab ──
  type TabKey = 'overview' | 'trading'
  const activeTab = ref<TabKey>('overview')

  // ── Tab 状态保持：首次访问才挂载，之后用 v-show 保留表单输入/滚动位置/分页 ──
  const mountedTabs = ref(new Set<string>([activeTab.value]))
  watch(activeTab, (key) => {
    mountedTabs.value.add(key)
  })

  const pageStats = computed(() => [
    { label: '账户数', value: accounts.value.length },
    { label: '持仓标的', value: positions.value.length },
    { label: '挂单', value: orders.value.filter((o) => o.status === 'pending').length }
  ])

  // ── 选中账户 ──
  const selectedAccount = computed<PaperAccount | null>(() => {
    return accounts.value.find((a) => a.id === selectedAccountId.value) ?? null
  })

  // ── AccountPanel ref ──
  const accountPanelRef = ref<InstanceType<typeof AccountPanel> | null>(null)

  function openCreateDialog(): void {
    accountPanelRef.value?.openCreateDialog()
  }

  // ── 事件处理 ──
  async function handleSelectAccount(id: string): Promise<void> {
    await selectAccount(id)
  }

  async function handleCreateAccount(data: CreateAccountRequest): Promise<void> {
    await createAccount(data)
  }

  async function handleDeleteAccount(id: string): Promise<void> {
    await deleteAccount(id)
  }

  async function handleSubmitOrder(data: PaperOrder): Promise<void> {
    await submitOrder(data)
  }

  async function handleCancelOrder(orderId: string): Promise<void> {
    await cancelOrder(orderId, selectedAccountId.value)
  }

  function refreshAll(): void {
    fetchAccounts()
    if (selectedAccountId.value) {
      refreshPositions()
      refreshOrders()
    }
  }

  function refreshPositions(): void {
    if (selectedAccountId.value) {
      fetchPositions(selectedAccountId.value)
    }
  }

  function refreshOrders(): void {
    if (selectedAccountId.value) {
      fetchOrders(selectedAccountId.value)
    }
  }

  // ── 账户变化时刷新持仓和订单 ──
  watch(selectedAccountId, (newId) => {
    if (newId) {
      fetchPositions(newId)
      fetchOrders(newId)
    }
  })

  // ── 生命周期 ──
  onMounted(() => {
    fetchAccounts()
  })
</script>

<style lang="scss" scoped>
  @use '../../../quant-common' as *;
  @use '../../../quant-common-responsive' as *;

  .pt-trading-layout {
    display: flex;
    flex-direction: column;
    gap: var(--quant-section-gap);
  }
</style>
