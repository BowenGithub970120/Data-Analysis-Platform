<template>
  <div class="forward-panel glass-card">
    <div class="forward-panel__header">
      <div>
        <h3><i class="ri-exchange-dollar-line"></i> 前向测试</h3>
        <p class="forward-panel__desc">基于回测结果，在当前策略和参数基础上运行模拟交易验证。</p>
      </div>
      <div class="forward-panel__badges">
        <el-tag type="info" size="small">模拟环境</el-tag>
        <el-tag v-if="latestResult" type="success" size="small">
          回测夏普: {{ latestResult.sharpeRatio?.toFixed(2) || '-' }}
        </el-tag>
      </div>
    </div>

    <!-- 无回测结果时 -->
    <el-empty v-if="!latestResult" description="请先完成回测，再进入前向测试验证">
      <i class="ri-flask-line" style="font-size: 48px; color: var(--el-color-info)"></i>
    </el-empty>

    <!-- 有回测结果时 -->
    <template v-else>
      <!-- 快速操作 -->
      <div class="forward-panel__actions">
        <el-button type="primary" @click="openCreateAccount">
          <i class="ri-add-line"></i> 新建模拟账户
        </el-button>
        <el-button :loading="loading" @click="loadAccounts">
          <i class="ri-refresh-line"></i> 刷新
        </el-button>
      </div>

      <!-- 账户列表 -->
      <div v-if="accounts.length > 0" class="forward-panel__accounts">
        <div
          v-for="acc in accounts"
          :key="acc.id"
          class="forward-account-card glass-subcard"
          :class="{ 'is-active': acc.id === activeAccountId }"
          @click="switchAccount(acc.id)"
        >
          <div class="forward-account-card__header">
            <strong>{{ acc.name }}</strong>
            <el-tag size="small" :type="acc.id === activeAccountId ? 'primary' : 'info'">
              {{ acc.id === activeAccountId ? '当前' : '切换' }}
            </el-tag>
          </div>
          <div class="forward-account-card__stats">
            <div class="forward-stat">
              <span>总资产</span>
              <strong>{{ formatMoney(snapshot?.total_equity) }}</strong>
            </div>
            <div class="forward-stat">
              <span>收益率</span>
              <strong :class="(snapshot?.total_return ?? 0) >= 0 ? 'up' : 'down'">
                {{ formatPercent(snapshot?.total_return) }}
              </strong>
            </div>
            <div class="forward-stat">
              <span>持仓</span>
              <strong>{{ positions.length }}</strong>
            </div>
          </div>
        </div>
      </div>

      <!-- 账户为空时 -->
      <el-empty
        v-else-if="!loading"
        description="暂无模拟账户，点击上方按钮创建"
        :image-size="80"
      />

      <!-- 当前账户详情 -->
      <div v-if="currentAccount" class="forward-panel__detail">
        <!-- 下单面板 -->
        <div class="forward-order-section">
          <h4><i class="ri-money-dollar-circle-line"></i> 快速下单</h4>
          <div class="forward-order-form">
            <el-input v-model="orderForm.symbol" placeholder="标的代码" style="width: 140px" />
            <el-input-number v-model="orderForm.volume" :min="1" style="width: 120px" />
            <el-select v-model="orderForm.side" style="width: 90px">
              <el-option label="买入" value="buy" />
              <el-option label="卖出" value="sell" />
            </el-select>
            <el-button type="primary" :loading="submittingOrder" @click="submitOrder">
              提交
            </el-button>
          </div>
        </div>

        <!-- 持仓列表 -->
        <div v-if="positions.length > 0" class="forward-positions-section">
          <h4><i class="ri-stack-line"></i> 当前持仓</h4>
          <el-table :data="positions" size="small" stripe>
            <el-table-column prop="symbol" label="标的" width="120" />
            <el-table-column prop="volume" label="持仓量" width="100" />
            <el-table-column prop="cost_price" label="成本价" width="120" />
            <el-table-column prop="market_value" label="市值" width="120" />
            <el-table-column prop="pnl" label="浮动盈亏" width="120">
              <template #default="{ row }">
                <span :class="(row.pnl ?? 0) >= 0 ? 'up' : 'down'">
                  {{ formatMoney(row.pnl) }}
                </span>
              </template>
            </el-table-column>
          </el-table>
        </div>

        <!-- 订单记录 -->
        <div v-if="orders.length > 0" class="forward-orders-section">
          <h4><i class="ri-file-list-3-line"></i> 订单记录</h4>
          <el-table :data="orders" size="small" stripe>
            <el-table-column prop="symbol" label="标的" width="120" />
            <el-table-column prop="side" label="方向" width="70">
              <template #default="{ row }">
                <el-tag :type="row.side === 'buy' ? 'danger' : 'success'" size="small">
                  {{ row.side === 'buy' ? '买入' : '卖出' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="volume" label="数量" width="80" />
            <el-table-column prop="price" label="价格" width="100" />
            <el-table-column prop="status" label="状态" width="90">
              <template #default="{ row }">
                <el-tag :type="row.status === 'filled' ? 'success' : 'warning'" size="small">
                  {{ row.status === 'filled' ? '成交' : '待成交' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="created_at" label="时间" min-width="160" />
          </el-table>
        </div>
      </div>
    </template>

    <!-- 新建账户对话框 -->
    <el-dialog v-model="accountDialogVisible" title="新建模拟账户" width="420px" append-to-body>
      <el-form :model="newAccount" label-width="100px">
        <el-form-item label="账户名称">
          <el-input v-model="newAccount.name" placeholder="如: 前向测试-001" />
        </el-form-item>
        <el-form-item label="初始资金">
          <el-input-number v-model="newAccount.initial_capital" :min="10000" :step="10000" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="accountDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="creatingAccount" @click="createAccount">创建</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
  import { ref, computed, onMounted, watch } from 'vue'
  import { ElMessage, ElMessageBox } from '@/utils/element'
  import {
    paperTradeApi,
    type PaperAccount,
    type PaperOrder,
    type Position,
    type SubmitOrderPayload
  } from '@/api/quant/paper-trade'
  import type { BacktestResult } from '@/types/quant-analysis'

  defineOptions({ name: 'ForwardTestPanel' })

  const props = defineProps<{
    strategyId?: string
    strategyName?: string
    latestResult?: BacktestResult | null
    initialCapital?: number | string
  }>()

  // ── 状态 ──
  const accounts = ref<PaperAccount[]>([])
  const activeAccountId = ref<string>('')
  const orders = ref<PaperOrder[]>([])
  const positions = ref<Position[]>([])
  const snapshot = ref<{ total_equity?: number; total_return?: number } | null>(null)
  const loading = ref(false)
  const submittingOrder = ref(false)
  const creatingAccount = ref(false)
  const accountDialogVisible = ref(false)

  const newAccount = ref({ name: '', initial_capital: 100000 })
  const orderForm = ref({ symbol: '', volume: 100, side: 'buy' as 'buy' | 'sell' })

  // ── 计算属性 ──
  const currentAccount = computed(() => accounts.value.find((a) => a.id === activeAccountId.value))

  // ── 方法 ──
  async function loadAccounts() {
    loading.value = true
    try {
      const list = await paperTradeApi.listAccounts()
      accounts.value = Array.isArray(list) ? list : []
      if (!activeAccountId.value && accounts.value.length > 0) {
        activeAccountId.value = accounts.value[0].id
      }
    } catch (error: unknown) {
      console.error('[ForwardTestPanel->list] error:', error)
      accounts.value = []
    } finally {
      loading.value = false
    }
  }

  async function loadAccountDetail() {
    if (!activeAccountId.value) return
    try {
      const [orderList, posList, accDetail] = await Promise.all([
        paperTradeApi.listOrders(activeAccountId.value),
        paperTradeApi.getPositions(activeAccountId.value),
        paperTradeApi.getAccount(activeAccountId.value).catch(() => null)
      ])
      orders.value = Array.isArray(orderList) ? orderList : []
      positions.value = Array.isArray(posList) ? posList : []
      if (accDetail) {
        snapshot.value = {
          total_equity: (accDetail as any).total_equity,
          total_return: (accDetail as any).total_return
        }
      }
    } catch (error: unknown) {
      console.error('[ForwardTestPanel->loadAccountDetail] error:', error)
      // silent
    }
  }

  function switchAccount(id: string) {
    activeAccountId.value = id
    loadAccountDetail()
  }

  function openCreateAccount() {
    newAccount.value = {
      name: `前向测试-${Date.now().toString(36)}`,
      initial_capital: Number(props.initialCapital) || 100000
    }
    accountDialogVisible.value = true
  }

  async function createAccount() {
    if (!newAccount.value.name.trim()) {
      ElMessage.warning('请输入账户名称')
      return
    }
    creatingAccount.value = true
    try {
      await paperTradeApi.createAccount(newAccount.value)
      ElMessage.success('模拟账户已创建')
      accountDialogVisible.value = false
      await loadAccounts()
      if (accounts.value.length > 0) {
        activeAccountId.value = accounts.value[0].id
        await loadAccountDetail()
      }
    } catch (error: unknown) {
      ElMessage.error('创建失败: ' + ((error as { message?: string })?.message || '未知错误'))
    } finally {
      creatingAccount.value = false
    }
  }

  async function submitOrder() {
    if (!activeAccountId.value || !orderForm.value.symbol.trim()) {
      ElMessage.warning('请先选择账户并输入标的代码')
      return
    }
    submittingOrder.value = true
    try {
      const payload: SubmitOrderPayload = {
        account_id: activeAccountId.value,
        symbol: orderForm.value.symbol.trim().toUpperCase(),
        order_type: 'market',
        quantity: orderForm.value.volume,
        side: orderForm.value.side
      }
      await paperTradeApi.submitOrder(payload)
      ElMessage.success('订单已提交')
      await loadAccountDetail()
    } catch (error: unknown) {
      ElMessage.error('下单失败: ' + ((error as { message?: string })?.message || '未知错误'))
    } finally {
      submittingOrder.value = false
    }
  }

  function formatMoney(val?: number): string {
    if (val == null) return '-'
    return `¥${val.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
  }

  function formatPercent(val?: number): string {
    if (val == null) return '-'
    return `${(val * 100).toFixed(2)}%`
  }

  // ── 生命周期 ──
  onMounted(() => {
    loadAccounts()
  })

  watch(activeAccountId, (id) => {
    if (id) loadAccountDetail()
  })
</script>

<style lang="scss" scoped>
  .forward-panel {
    padding: 20px;

    &__header {
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      margin-bottom: 20px;

      h3 {
        display: flex;
        gap: 8px;
        align-items: center;
        margin: 0 0 4px;
        font-size: 16px;
      }

      &__desc {
        margin: 0;
        font-size: 13px;
        color: var(--art-gray-500);
      }
    }

    &__badges {
      display: flex;
      gap: 8px;
    }

    &__actions {
      display: flex;
      gap: 8px;
      margin-bottom: 16px;
    }

    &__accounts {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
      gap: 12px;
      margin-bottom: 20px;
    }

    &__detail {
      > div {
        margin-bottom: 20px;
      }
    }
  }

  .forward-account-card {
    padding: 14px;
    cursor: pointer;
    transition: all 0.15s ease;

    &.is-active {
      border-color: var(--el-color-primary);
      box-shadow: 0 0 0 1px var(--el-color-primary);
    }

    &__header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 10px;
    }

    &__stats {
      display: flex;
      gap: 16px;

      .forward-stat {
        display: flex;
        flex-direction: column;
        gap: 2px;

        span {
          font-size: 11px;
          color: var(--art-gray-500);
        }

        strong {
          font-size: 15px;

          &.up {
            color: var(--el-color-success);
          }

          &.down {
            color: var(--el-color-danger);
          }
        }
      }
    }
  }

  .forward-order-form {
    display: flex;
    gap: 8px;
    align-items: center;
    margin-top: 8px;
  }

  :deep(.up) {
    color: var(--el-color-success);
  }

  :deep(.down) {
    color: var(--el-color-danger);
  }
</style>
