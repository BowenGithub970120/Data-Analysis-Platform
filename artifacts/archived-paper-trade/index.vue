<template>
  <div
    class="paper-trade-page quant-page art-full-height animate-slide-up"
    :class="themeClass"
    v-bind="$attrs"
  >
    <!-- 模拟环境警告横幅 -->
    <el-alert type="warning" :closable="false" show-icon style="margin-bottom: 8px">
      <template #title>模拟交易 [MOCK] 环境，使用虚拟资金，不产生真实盘口交易</template>
    </el-alert>
    <!-- 页头 -->
    <div class="pt-hero glass-card">
      <div class="pt-hero__copy">
        <p class="pt-hero__eyebrow">Paper Trading Engine [MOCK]</p>
        <h1 class="pt-hero__title"
          >模拟交易
          <el-tag
            type="warning"
            size="small"
            effect="dark"
            style="vertical-align: middle; margin-left: 8px"
            >MOCK</el-tag
          ></h1
        >
        <p class="pt-hero__desc">
          基于虚拟资金创建模拟账户，观察订单、持仓与盈盈亏变化（所有数据均为模拟，不产生真实交易）
        </p>
      </div>
      <div class="pt-hero__actions">
        <el-button type="primary" @click="trade.openCreateAccountDialog">
          <i class="ri-add-circle-line"></i> 新建账户
        </el-button>
        <el-button @click="trade.carryBacktestIntoAccountDraft">
          <i class="ri-play-list-add-line"></i> 带入最近回测
        </el-button>
        <el-button @click="goToBacktestHub">
          <i class="ri-line-chart-line"></i> 策略回测
        </el-button>
        <el-button @click="goToLiveTradingHub">
          <i class="ri-router-line"></i> 去实盘交易
        </el-button>
        <el-button @click="trade.loadAllAccounts"> <i class="ri-refresh-line"></i> 刷新 </el-button>
        <el-popconfirm
          width="260"
          title="将删除所有无持仓的空账户，确认继续？"
          @confirm="trade.deleteEmptyAccounts"
        >
          <template #reference>
            <el-button type="danger" plain :disabled="trade.accounts.length === 0">
              <i class="ri-delete-bin-line"></i> 清空空账户
            </el-button>
          </template>
        </el-popconfirm>
      </div>
    </div>

    <!-- 回测带入条 -->
    <div
      class="pt-link-bar glass-card"
      :class="{ 'is-empty': !trade.latestBacktestResult || !trade.hasBacktestMetrics }"
      role="button"
      tabindex="0"
      @click="trade.carryBacktestIntoAccountDraft"
      @keydown.enter.prevent="trade.carryBacktestIntoAccountDraft"
      @keydown.space.prevent="trade.carryBacktestIntoAccountDraft"
    >
      <div class="pt-link-bar__eyebrow">回测带入</div>
      <div class="pt-link-bar__content">
        <span class="pt-link-bar__label">当前策略</span>
        <strong class="pt-link-bar__title">{{ trade.selectedStrategy?.name || '未选择' }}</strong>
        <span class="pt-link-bar__desc" :class="{ 'is-empty': !trade.hasBacktestMetrics }">
          {{ trade.latestBacktestSummary || '可从最近一次回测结果直接创建模拟账户' }}
        </span>
      </div>
      <div class="pt-link-bar__metrics">
        <div class="pt-link-metric" :class="{ 'is-empty': !trade.hasBacktestMetrics }">
          <span>回测收益</span>
          <strong :class="trade.latestBacktestReturnDisplayClass">
            {{ helpers.formatPercentValue(trade.latestBacktestReturn) }}
          </strong>
        </div>
        <div class="pt-link-metric" :class="{ 'is-empty': !trade.hasBacktestMetrics }">
          <span>夏普比率</span>
          <strong>{{ helpers.formatMetricValue(trade.latestBacktestSharpe) }}</strong>
        </div>
      </div>
      <i class="ri-arrow-right-s-line pt-link-bar__arrow"></i>
    </div>

    <!-- 账户选择条 -->
    <div v-if="trade.accounts.length > 0" class="pt-account-bar glass-card">
      <span class="pt-account-bar__label">当前账户</span>
      <div class="pt-account-bar__list">
        <div
          v-for="acc in trade.accounts"
          :key="acc.id"
          role="button"
          tabindex="0"
          class="pt-account-pill"
          :class="{ 'is-active': acc.id === trade.activeAccountId }"
          @click="trade.switchAccount(acc.id)"
          @keydown.enter.prevent="trade.switchAccount(acc.id)"
          @keydown.space.prevent="trade.switchAccount(acc.id)"
        >
          <span class="pt-account-pill__main">
            <span class="pt-account-pill__name">{{ helpers.safeAccountName(acc.name) }}</span>
            <small class="pt-account-pill__equity"
              >¥{{ helpers.formatNumber(acc.snapshot?.total_equity ?? acc.initial_cash) }}</small
            >
          </span>
          <el-popconfirm
            width="260"
            title="删除后无法恢复，确认删除该账户吗？"
            @confirm="trade.deleteAccount(acc.id)"
          >
            <template #reference>
              <span
                class="pt-account-pill__delete"
                role="button"
                tabindex="0"
                @click.stop
                @keydown.enter.stop.prevent
                @keydown.space.stop.prevent
              >
                <i v-if="trade.deletingIds.has(acc.id)" class="ri-loader-4-line spin"></i>
                <i v-else class="ri-close-line"></i>
              </span>
            </template>
          </el-popconfirm>
        </div>
      </div>
    </div>

    <!-- 主内容区：左右分栏 -->
    <div v-if="trade.currentAccount" class="pt-main-grid">
      <!-- 左侧：资产概况 + 持仓 -->
      <div class="pt-left-col">
        <!-- 资产卡片 -->
        <div class="pt-snapshot glass-card">
          <h3><i class="ri-wallet-3-line"></i> 资产概况</h3>
          <div class="pt-snapshot__grid">
            <div class="pt-snap-item">
              <span class="pt-snap-item__label">总资产</span>
              <strong class="pt-snap-item__value">{{
                helpers.formatNumber(trade.snapshot.total_equity)
              }}</strong>
            </div>
            <div class="pt-snap-item">
              <span class="pt-snap-item__label">可用现金</span>
              <strong class="pt-snap-item__value">{{
                helpers.formatNumber(trade.snapshot.cash)
              }}</strong>
            </div>
            <div class="pt-snap-item">
              <span class="pt-snap-item__label">持仓市值</span>
              <strong class="pt-snap-item__value">{{
                helpers.formatNumber(trade.snapshot.total_position_value)
              }}</strong>
            </div>
            <div
              class="pt-snap-item"
              :class="{
                'is-profit': trade.snapshot.total_pnl >= 0,
                'is-loss': trade.snapshot.total_pnl < 0
              }"
            >
              <span class="pt-snap-item__label">累计盈亏</span>
              <strong class="pt-snap-item__value"
                >{{ trade.snapshot.total_pnl >= 0 ? '+' : ''
                }}{{ helpers.formatNumber(trade.snapshot.total_pnl) }}</strong
              >
            </div>
            <div class="pt-snap-item">
              <span class="pt-snap-item__label">收益率</span>
              <strong
                class="pt-snap-item__value"
                :class="{ 'is-profit': trade.totalReturn >= 0, 'is-loss': trade.totalReturn < 0 }"
              >
                {{ trade.totalReturn >= 0 ? '+' : '' }}{{ trade.totalReturn.toFixed(2) }}%
              </strong>
            </div>
            <div class="pt-snap-item">
              <span class="pt-snap-item__label">初始资金</span>
              <strong class="pt-snap-item__value">{{
                helpers.formatNumber(trade.currentAccount.initial_cash)
              }}</strong>
            </div>
          </div>
        </div>

        <div class="pt-strategy-card glass-card">
          <div class="pt-strategy-card__header">
            <h3><i class="ri-git-branch-line"></i> 策略绑定</h3>
            <el-tag v-if="trade.currentAccount?.strategy_name" size="small" type="success"
              >已绑定</el-tag
            >
            <el-tag v-else size="small" type="info">未绑定</el-tag>
          </div>
          <div class="pt-strategy-card__content">
            <div class="pt-strategy-card__row">
              <span class="pt-strategy-card__label">账户策略</span>
              <strong class="pt-strategy-card__value">{{ trade.strategyBindingText }}</strong>
            </div>
            <div class="pt-strategy-card__row">
              <span class="pt-strategy-card__label">策略参数</span>
              <span class="pt-strategy-card__value"
                >{{ Object.keys(trade.currentAccount?.strategy_params || {}).length }} 个</span
              >
            </div>
            <div class="pt-strategy-card__row">
              <span class="pt-strategy-card__label">最近回测</span>
              <span class="pt-strategy-card__value">{{
                trade.latestBacktestSummary || '暂无'
              }}</span>
            </div>
          </div>
        </div>

        <!-- 持仓列表 -->
        <div class="pt-positions glass-card">
          <div class="pt-section-header">
            <h3><i class="ri-stock-line"></i> 当前持仓</h3>
            <el-tag size="small" type="info">{{ trade.positions.length }} 只标的</el-tag>
          </div>

          <div v-if="trade.positions.length === 0" class="pt-empty">
            <i class="ri-inbox-line"></i>
            <p>暂无持仓，下单后在此显示</p>
          </div>

          <el-table v-else :data="trade.positions" size="small" stripe>
            <el-table-column label="标的" min-width="90">
              <template #default="{ row }">
                <strong>{{ row.symbol }}</strong>
              </template>
            </el-table-column>
            <el-table-column label="持仓量" width="80" align="right">
              <template #default="{ row }">{{ row.quantity }}</template>
            </el-table-column>
            <el-table-column label="成本价" width="90" align="right">
              <template #default="{ row }">{{ row.avg_cost.toFixed(2) }}</template>
            </el-table-column>
            <el-table-column label="市值" width="100" align="right">
              <template #default="{ row }">{{ helpers.formatNumber(row.market_value) }}</template>
            </el-table-column>
            <el-table-column label="实现盈亏" width="110" align="right">
              <template #default="{ row }">
                <span :class="row.realized_pnl >= 0 ? 'text-profit' : 'text-loss'">
                  {{ row.realized_pnl >= 0 ? '+' : '' }}{{ row.realized_pnl.toFixed(2) }}
                </span>
              </template>
            </el-table-column>
          </el-table>
        </div>

        <div class="pt-analysis glass-card">
          <div class="pt-section-header">
            <h3><i class="ri-bar-chart-box-line"></i> 账户分析</h3>
            <el-tag size="small" type="info"
              >{{ trade.accountAnalysis?.trades?.length || 0 }} 笔成交</el-tag
            >
          </div>
          <div class="pt-analysis__grid">
            <div
              class="pt-analysis__item"
              :class="
                (trade.accountAnalysis?.metrics?.total_return || 0) >= 0 ? 'is-profit' : 'is-loss'
              "
            >
              <span>累计收益</span>
              <strong>{{
                helpers.formatPercentValue(
                  (trade.accountAnalysis?.metrics?.total_return || 0) / 100
                )
              }}</strong>
            </div>
            <div
              class="pt-analysis__item"
              :class="(trade.accountAnalysis?.metrics?.max_drawdown || 0) > 0 ? 'is-loss' : ''"
            >
              <span>最大回撤</span>
              <strong>{{
                helpers.formatPercentValue(
                  -Math.abs((trade.accountAnalysis?.metrics?.max_drawdown || 0) / 100)
                )
              }}</strong>
            </div>
            <div class="pt-analysis__item">
              <span>夏普比率</span>
              <strong>{{
                helpers.formatMetricValue(trade.accountAnalysis?.metrics?.sharpe_ratio)
              }}</strong>
            </div>
            <div class="pt-analysis__item">
              <span>月度记录</span>
              <strong>{{ trade.monthlyReturns.length }} 个月</strong>
            </div>
          </div>
        </div>
      </div>

      <!-- 右侧：下单 + 订单记录 -->
      <div class="pt-right-col">
        <!-- 下单面板 -->
        <div class="pt-order-panel glass-card">
          <h3><i class="ri-exchange-dollar-line"></i> 下单</h3>
          <el-form :model="trade.orderForm" label-width="70px" size="default" class="pt-order-form">
            <el-form-item label="方向">
              <el-radio-group v-model="trade.orderForm.side" size="small">
                <el-radio-button value="buy"><i class="ri-arrow-up-line"></i> 买入</el-radio-button>
                <el-radio-button value="sell"
                  ><i class="ri-arrow-down-line"></i> 卖出</el-radio-button
                >
              </el-radio-group>
            </el-form-item>
            <el-form-item label="标的" required>
              <el-input
                v-model="trade.orderForm.symbol"
                placeholder="如 000001.SZ 或 AAPL"
                style="width: 100%"
              />
            </el-form-item>
            <el-form-item label="现价" required>
              <el-input-number
                v-model="trade.orderForm.current_price"
                :step="0.01"
                :min="0.0001"
                :precision="4"
                style="width: 100%"
                controls-position="right"
                :placeholder="trade.quoteLoading ? '正在获取行情...' : '输入标的代码自动获取现价'"
                :disabled="trade.quoteLoading"
              />
              <div v-if="trade.quoteLoading" class="pt-quote-loading">
                <i class="ri-loader-4-line spin"></i> 正在获取实时行情...
              </div>
            </el-form-item>
            <el-form-item label="类型">
              <el-select v-model="trade.orderForm.order_type" style="width: 100%">
                <el-option label="市价单" value="market" />
                <el-option label="限价单" value="limit" />
                <el-option label="止损单" value="stop" />
              </el-select>
            </el-form-item>
            <el-form-item v-if="trade.orderForm.order_type !== 'market'" label="价格">
              <el-input-number
                v-model="trade.orderForm.price"
                :step="0.01"
                :precision="4"
                style="width: 100%"
                controls-position="right"
              />
            </el-form-item>
            <el-form-item label="数量" required>
              <el-input-number
                v-model="trade.orderForm.quantity"
                :step="100"
                :min="1"
                style="width: 100%"
                controls-position="right"
              />
            </el-form-item>
            <el-form-item
              v-if="
                trade.orderForm.order_type === 'limit' &&
                (trade.orderForm.price ?? 0) > 0 &&
                trade.orderForm.quantity > 0
              "
              label="预估金额"
            >
              <span class="pt-estimate">{{
                helpers.formatNumber((trade.orderForm.price ?? 0) * trade.orderForm.quantity)
              }}</span>
            </el-form-item>
            <el-form-item>
              <el-button
                type="primary"
                :loading="trade.submittingOrder"
                :disabled="!trade.canSubmitOrder"
                style="width: 100%"
                @click="trade.submitOrder"
              >
                <i
                  :class="
                    trade.orderForm.side === 'buy'
                      ? 'ri-arrow-up-circle-fill'
                      : 'ri-arrow-down-circle-fill'
                  "
                ></i>
                {{ trade.orderForm.side === 'buy' ? '买入' : '卖出' }}
              </el-button>
            </el-form-item>
          </el-form>
        </div>

        <!-- 订单记录 -->
        <div class="pt-orders glass-card">
          <div class="pt-section-header">
            <h3><i class="ri-list-ordered"></i> 订单记录</h3>
            <el-button size="small" text @click="trade.loadOrders">
              <i class="ri-refresh-line"></i>
            </el-button>
          </div>

          <div v-if="trade.orders.length === 0" class="pt-empty-sm">
            <p>暂无订单记录</p>
          </div>

          <el-table v-else :data="trade.orders" size="small" stripe max-height="360">
            <el-table-column label="标的" min-width="80">
              <template #default="{ row }">
                <strong>{{ row.symbol }}</strong>
              </template>
            </el-table-column>
            <el-table-column label="方向" width="55">
              <template #default="scope">
                <el-tag :type="scope.row.side === 'buy' ? 'success' : 'danger'" size="small">
                  {{ scope.row.side === 'buy' ? '买入' : '卖出' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="类型" width="60">
              <template #default="scope">{{
                helpers.orderTypeLabel(scope.row.order_type)
              }}</template>
            </el-table-column>
            <el-table-column label="数量" width="65" align="right">
              <template #default="scope">{{ scope.row.quantity }}</template>
            </el-table-column>
            <el-table-column label="成交均价" width="85" align="right">
              <template #default="scope">{{
                scope.row.avg_fill_price ? scope.row.avg_fill_price.toFixed(2) : '-'
              }}</template>
            </el-table-column>
            <el-table-column label="状态" width="70">
              <template #default="scope">
                <el-tag :type="helpers.statusTagType(scope.row.status)" size="small">{{
                  helpers.statusLabel(scope.row.status)
                }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="时间" min-width="95">
              <template #default="scope">{{
                helpers.formatTimeShort(scope.row.created_at)
              }}</template>
            </el-table-column>
            <el-table-column label="" width="50" fixed="right">
              <template #default="scope">
                <el-popconfirm
                  v-if="scope.row.status === 'created' || scope.row.status === 'pending'"
                  title="撤单确认"
                  @confirm="trade.cancelOrder(scope.row)"
                >
                  <template #reference>
                    <el-button size="small" text type="danger" icon="ri-close-line" />
                  </template>
                </el-popconfirm>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </div>
    </div>

    <!-- 空状态 -->
    <div v-if="!trade.loading && trade.accounts.length === 0" class="pt-empty-state glass-card">
      <i class="ri-wallet-3-line"></i>
      <h3>暂无模拟账户</h3>
      <p>创建一个账户开始模拟交易</p>
      <el-button type="primary" @click="trade.openCreateAccountDialog">
        <i class="ri-add-circle-line"></i> 新建账户
      </el-button>
    </div>

    <!-- 加载中 -->
    <div v-if="trade.loading" class="pt-loading glass-card">
      <i class="ri-loader-4-line spin"></i> 加载中...
    </div>

    <!-- 新建账户对话框 -->
    <el-dialog v-model="trade.accountDialogVisible" title="新建模拟账户" width="420px">
      <el-form :model="trade.newAccount" label-width="80px" size="default">
        <el-form-item label="名称" required>
          <el-input
            v-model="trade.newAccount.name"
            placeholder="如：我的 A 股模拟账户"
            maxlength="30"
            show-word-limit
          />
        </el-form-item>
        <el-form-item label="初始资金">
          <el-input-number
            v-model="trade.newAccount.initial_cash"
            :step="50000"
            :min="10000"
            :max="100000000"
            style="width: 100%"
            controls-position="right"
          />
        </el-form-item>
        <el-form-item label="关联策略">
          <el-input
            :model-value="trade.newAccount.strategy_name || '未关联当前研究策略'"
            readonly
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="trade.accountDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="trade.creatingAccount" @click="trade.createAccount"
          >创建</el-button
        >
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
  import { computed, reactive, onMounted, onActivated, onDeactivated } from 'vue'
  import { useRouter } from 'vue-router'
  import { useSettingStore } from '@/store/modules/setting'
  import { usePaperTrade } from './composables/usePaperTrade'
  import * as helpers from './composables/paperTradeHelpers'

  defineOptions({ name: 'QuantPaperTrading', inheritAttrs: false })

  const router = useRouter()
  const settingStore = useSettingStore()
  const themeClass = computed(() => (settingStore.isDark ? 'theme-dark' : 'theme-light'))

  // ── 核心逻辑 ────────────────────────────────────────────
  const trade = reactive(usePaperTrade())

  onMounted(() => {
    trade.loadAllAccounts()
  })

  onActivated(() => {
    trade.loadAllAccounts()
  })

  onDeactivated(() => {
    trade.loading = false
    trade.creatingAccount = false
    trade.deletingIds = new Set()
  })

  // ── 导航 ────────────────────────────────────────────────
  function goToBacktestHub() {
    router.push('/quant-analysis/backtest')
  }

  function goToLiveTradingHub() {
    router.push('/quant-analysis/live-trading')
  }
</script>

<style lang="scss">
  @use './styles/theme';
  @use './styles/layout';
  @use './styles/account';
  @use './styles/snapshot';
  @use './styles/analysis';
  @use './styles/order';
  @use './styles/states';
  @use './styles/responsive';

  .pt-quote-loading {
    font-size: 12px;
    color: var(--el-color-primary);
    margin-top: 4px;
    display: flex;
    align-items: center;
    gap: 4px;
  }
</style>
