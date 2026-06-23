<template>
  <div class="live-trading-page quant-page art-full-height animate-slide-up">
    <!-- 页头 -->
    <PageHeader
      v-model="activeTab"
      :eyebrow="'Live Trading'"
      :title="'实盘交易'"
      :description="'管理交易所账户凭证、连接交易网关、实时下单与条件单管理（Beta 功能，实盘交易存在风险，请谨慎使用）'"
      :stats="liveTradingStats"
      :tabs="liveTradingTabs"
    >
      <template #description-extra>
        <el-tag type="warning" size="small" effect="dark" style="margin-top: 6px">Beta</el-tag>
      </template>
      <template #actions>
        <el-button type="primary" @click="openAccountDialog">
          <i class="ri-add-line"></i> 添加账户
        </el-button>
        <el-button @click="refreshAll">
          <i class="ri-refresh-line"></i> 刷新
        </el-button>
      </template>
    </PageHeader>

    <!-- ============================================================ -->
    <!-- Tab 1: 网关概览 (overview)                                    -->
    <!-- ============================================================ -->
    <template v-if="activeTab === 'overview'">
      <!-- 连接状态指示 -->
      <div class="lt-overview-conn glass-card">
        <div class="lt-section-header">
          <h3><i class="ri-wifi-line"></i> 连接状态</h3>
          <div class="lt-conn-indicator">
            <span class="lt-conn-dot" :class="wsConnected ? 'is-on' : 'is-off'"></span>
            <span class="lt-conn-label">{{ wsConnected ? 'WebSocket 已连接' : 'WebSocket 未连接' }}</span>
          </div>
        </div>
        <div class="lt-conn-grid">
          <div class="lt-conn-item">
            <span class="lt-conn-item__label">行情连接</span>
            <el-tag
              :type="primaryGateway ? connTagType(primaryGateway.market_connection) : 'info'"
              size="small"
            >
              {{ primaryGateway ? connLabel(primaryGateway.market_connection) : '未连接' }}
            </el-tag>
          </div>
          <div class="lt-conn-item">
            <span class="lt-conn-item__label">交易连接</span>
            <el-tag
              :type="primaryGateway ? connTagType(primaryGateway.trade_connection) : 'info'"
              size="small"
            >
              {{ primaryGateway ? connLabel(primaryGateway.trade_connection) : '未连接' }}
            </el-tag>
          </div>
          <div class="lt-conn-item">
            <span class="lt-conn-item__label">运行时间</span>
            <span class="lt-conn-item__value">
              {{ primaryGateway ? formatQuantUptime(primaryGateway.uptime_sec) : '-' }}
            </span>
          </div>
          <div class="lt-conn-item">
            <span class="lt-conn-item__label">已选网关</span>
            <span class="lt-conn-item__value">{{ selectedGatewayKey || '未选择' }}</span>
          </div>
        </div>
      </div>

      <!-- 网关健康状态 -->
      <div class="lt-overview-gw glass-card">
        <div class="lt-section-header">
          <h3><i class="ri-router-line"></i> 网关列表</h3>
          <div class="lt-gateway__summary">
            <span>{{ healthyCount }}/{{ gateways.length }} 在线</span>
            <el-button size="small" type="primary" @click="showConnectDialog = true">
              <i class="ri-add-line"></i> 连接网关
            </el-button>
          </div>
        </div>

        <QuantEmptyState v-if="connLoading" type="loading" title="加载网关状态..." />
        <el-alert
          v-else-if="isGatewayEngineUnavailable"
          type="warning"
          :title="gatewayErrorMessage || 'Gateway 引擎不可用'"
          show-icon
          :closable="false"
          class="mb-4"
        />
        <template v-else>
          <el-row :gutter="16">
            <el-col v-for="gw in gateways" :key="gw.gateway_key" :xs="24" :sm="12" :lg="8" class="mb-4">
              <el-card
                shadow="hover"
                :class="{ 'is-active': selectedGatewayKey === gw.gateway_key }"
                @click="selectedGatewayKey = gw.gateway_key"
              >
                <template #header>
                  <div class="flex items-center justify-between">
                    <span class="font-medium">{{ gw.strategy_name || gw.gateway_key }}</span>
                    <div class="flex items-center gap-2">
                      <el-tag :type="gw.is_healthy ? 'success' : 'danger'" size="small">
                        {{ gw.is_healthy ? '在线' : '离线' }}
                      </el-tag>
                      <el-popconfirm :title="`确定断开网关 ${gw.strategy_name || gw.gateway_key}？`" @confirm="handleDisconnect(gw.gateway_key, () => fetchHealth())">
                        <template #reference>
                          <el-button size="small" text type="danger" :loading="disconnecting === gw.gateway_key">
                            <i class="ri-close-circle-line"></i>
                          </el-button>
                        </template>
                      </el-popconfirm>
                    </div>
                  </div>
                </template>
                <div class="text-sm text-gray-500 space-y-1">
                  <div v-if="gw.uptime_sec !== undefined">运行时间: {{ formatQuantUptime(gw.uptime_sec) }}</div>
                  <div>行情: {{ gw.market_connection }} | 交易: {{ gw.trade_connection }}</div>
                </div>
              </el-card>
            </el-col>
          </el-row>
          <QuantEmptyState
            v-if="gateways.length === 0"
            type="no-data"
            title="暂无网关数据"
            icon="ri-router-line"
            :primary-action="'连接网关'"
            :show-default-action="true"
            @primary-action="showConnectDialog = true"
          />
        </template>
      </div>

      <!-- 最近订单概览 -->
      <div class="lt-overview-orders glass-card">
        <div class="lt-section-header">
          <h3><i class="ri-file-list-3-line"></i> 最近订单</h3>
          <el-button size="small" text @click="trading.loadOrders()">
            <i class="ri-refresh-line"></i> 刷新
          </el-button>
        </div>
        <QuantEmptyState
          v-if="orders.length === 0"
          type="no-data"
          title="暂无订单数据"
          icon="ri-file-list-3-line"
        />
        <el-table v-else :data="orders.slice(0, 10)" size="small" stripe>
          <el-table-column label="交易对" min-width="100">
            <template #default="{ row }"><strong>{{ (row as Record<string, unknown>).symbol || '-' }}</strong></template>
          </el-table-column>
          <el-table-column label="方向" width="70">
            <template #default="{ row }">
              <el-tag :type="(row as Record<string, unknown>).side === 'buy' ? 'danger' : 'success'" size="small">
                {{ (row as Record<string, unknown>).side === 'buy' ? '买' : '卖' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="价格" width="100" align="right">
            <template #default="{ row }">{{ (row as Record<string, unknown>).price ?? '-' }}</template>
          </el-table-column>
          <el-table-column label="数量" width="80" align="right">
            <template #default="{ row }">{{ (row as Record<string, unknown>).volume ?? '-' }}</template>
          </el-table-column>
          <el-table-column label="状态" width="80">
            <template #default="{ row }">
              <el-tag :type="orderStatusType((row as Record<string, unknown>).status as string) as any" size="small">
                {{ orderStatusLabel((row as Record<string, unknown>).status as string) }}
              </el-tag>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </template>

    <!-- ============================================================ -->
    <!-- Tab 5: 风控设置 (risk) - P0 新增                                -->
    <!-- ============================================================ -->
    <template v-if="activeTab === 'risk'">
      <div class="lt-risk-section glass-card">
        <div class="lt-section-header">
          <h3><i class="ri-shield-check-line"></i> 风控参数</h3>
          <el-tag :type="riskParamsLoaded ? 'success' : 'warning'" size="small">
            {{ riskParamsLoaded ? '已加载' : '未连接网关' }}
          </el-tag>
        </div>

        <el-alert
          type="warning"
          :closable="false"
          show-icon
          style="margin-bottom: 16px"
        >
          <template #title>
            以下风控参数将直接影响实盘交易行为，修改前请确认风险可控
          </template>
        </el-alert>

        <div class="lt-risk-grid">
          <!-- 单笔最大金额 -->
          <div class="lt-risk-card">
            <div class="lt-risk-card__header">
              <i class="ri-money-cny-circle-line"></i>
              <span>单笔最大金额</span>
            </div>
            <div class="lt-risk-card__body">
              <el-input-number
                v-model="riskForm.max_single_order_value"
                :min="1000"
                :max="10000000"
                :step="10000"
                :disabled="!riskParamsLoaded"
                style="width: 100%"
              />
              <span class="lt-risk-card__unit">元</span>
            </div>
            <p class="lt-risk-card__desc">单笔订单金额超过此值将被拒绝</p>
          </div>

          <!-- 日最大亏损 -->
          <div class="lt-risk-card" :class="{ 'is-breached': riskDailyPnlBreached }">
            <div class="lt-risk-card__header">
              <i class="ri-error-warning-line"></i>
              <span>日最大亏损</span>
            </div>
            <div class="lt-risk-card__body">
              <el-input-number
                v-model="riskForm.max_daily_loss"
                :min="100"
                :max="1000000"
                :step="1000"
                :disabled="!riskParamsLoaded"
                style="width: 100%"
              />
              <span class="lt-risk-card__unit">元</span>
            </div>
            <p class="lt-risk-card__desc">
              当日累计亏损达此值后禁止新开仓位
              <span v-if="riskDailyPnl !== null" class="lt-risk-card__pnl" :class="riskDailyPnl >= 0 ? 'is-profit' : 'is-loss'">
                (当前: {{ riskDailyPnl >= 0 ? '+' : '' }}{{ riskDailyPnl.toFixed(2) }})
              </span>
            </p>
          </div>

          <!-- 单只股票最大仓位 -->
          <div class="lt-risk-card">
            <div class="lt-risk-card__header">
              <i class="ri-pie-chart-line"></i>
              <span>单只最大仓位</span>
            </div>
            <div class="lt-risk-card__body">
              <el-slider
                v-model="riskForm.max_position_pct"
                :min="0.05"
                :max="1"
                :step="0.05"
                :disabled="!riskParamsLoaded"
                :format-tooltip="(v: number) => (v * 100).toFixed(0) + '%'"
                style="flex: 1; padding: 0 8px"
              />
              <span class="lt-risk-card__unit">{{ (riskForm.max_position_pct * 100).toFixed(0) }}%</span>
            </div>
            <p class="lt-risk-card__desc">单只股票持仓占比达此值后禁止买入</p>
          </div>

          <!-- 开盘交易限制 -->
          <div class="lt-risk-card">
            <div class="lt-risk-card__header">
              <i class="ri-time-line"></i>
              <span>开盘交易</span>
            </div>
            <div class="lt-risk-card__body">
              <el-switch
                v-model="riskForm.allow_market_open"
                :disabled="!riskParamsLoaded"
                active-text="允许"
                inactive-text="禁止"
              />
            </div>
            <p class="lt-risk-card__desc">控制是否允许在开盘集合竞价阶段下单</p>
          </div>

          <!-- 交易时间检查 -->
          <div class="lt-risk-card">
            <div class="lt-risk-card__header">
              <i class="ri-calendar-check-line"></i>
              <span>交易时间检查</span>
            </div>
            <div class="lt-risk-card__body">
              <el-switch
                v-model="riskForm.allow_trading_time_check"
                :disabled="!riskParamsLoaded"
                active-text="开启"
                inactive-text="关闭"
              />
            </div>
            <p class="lt-risk-card__desc">非交易时间是否允许下单</p>
          </div>

          <!-- 交易时段 -->
          <div class="lt-risk-card lt-risk-card--wide">
            <div class="lt-risk-card__header">
              <i class="ri-timer-line"></i>
              <span>交易时段</span>
            </div>
            <div class="lt-risk-card__body lt-risk-card__body--time">
              <div class="lt-risk-time-item">
                <span class="lt-risk-time-item__label">早盘</span>
                <el-time-picker
                  v-model="riskForm.morning_start"
                  format="HH:mm"
                  value-format="HH:mm"
                  :disabled="!riskParamsLoaded"
                  style="width: 120px"
                />
                <span class="lt-risk-time-item__sep">-</span>
                <el-time-picker
                  v-model="riskForm.morning_end"
                  format="HH:mm"
                  value-format="HH:mm"
                  :disabled="!riskParamsLoaded"
                  style="width: 120px"
                />
              </div>
              <div class="lt-risk-time-item">
                <span class="lt-risk-time-item__label">午盘</span>
                <el-time-picker
                  v-model="riskForm.afternoon_start"
                  format="HH:mm"
                  value-format="HH:mm"
                  :disabled="!riskParamsLoaded"
                  style="width: 120px"
                />
                <span class="lt-risk-time-item__sep">-</span>
                <el-time-picker
                  v-model="riskForm.afternoon_end"
                  format="HH:mm"
                  value-format="HH:mm"
                  :disabled="!riskParamsLoaded"
                  style="width: 120px"
                />
              </div>
            </div>
          </div>
        </div>

        <div class="lt-risk-actions">
          <el-button type="primary" :disabled="!riskParamsLoaded || riskSaving" @click="saveRiskParams">
            <i class="ri-save-line"></i> {{ riskSaving ? '保存中...' : '保存风控参数' }}
          </el-button>
          <el-button :disabled="!riskParamsLoaded" @click="resetRiskForm">
            <i class="ri-refresh-line"></i> 重置
          </el-button>
        </div>
      </div>
    </template>

    <!-- ============================================================ -->
    <!-- Tab 2: 交易面板 (trading)                                      -->
    <!-- ============================================================ -->
    <template v-if="activeTab === 'trading'">
      <!-- 下单表单 -->
      <div class="lt-trading-form glass-card">
        <div class="lt-section-header">
          <h3><i class="ri-add-circle-line"></i> 快速下单</h3>
          <el-tag v-if="!selectedGatewayKey" type="warning" size="small">请先选择网关</el-tag>
        </div>
        <el-form :model="orderForm" label-width="80px" size="default" :disabled="!selectedGatewayKey">
          <el-row :gutter="16">
            <el-col :xs="24" :sm="12" :md="6">
              <el-form-item label="交易对">
                <el-input v-model="orderForm.symbol" placeholder="如 000001.SZ" />
              </el-form-item>
            </el-col>
            <el-col :xs="24" :sm="12" :md="6">
              <el-form-item label="方向">
                <el-select v-model="orderForm.side" style="width: 100%">
                  <el-option label="买入" value="buy" />
                  <el-option label="卖出" value="sell" />
                </el-select>
              </el-form-item>
            </el-col>
            <el-col :xs="24" :sm="12" :md="6">
              <el-form-item label="价格">
                <el-input-number v-model="orderForm.price" :step="0.01" :min="0" style="width: 100%" />
              </el-form-item>
            </el-col>
            <el-col :xs="24" :sm="12" :md="6">
              <el-form-item label="数量">
                <el-input-number v-model="orderForm.volume" :step="1" :min="1" style="width: 100%" />
              </el-form-item>
            </el-col>
          </el-row>
          <div class="lt-trading-form__actions">
            <el-button
              type="danger"
              :loading="submittingOrder"
              :disabled="!orderForm.symbol || !selectedGatewayKey"
              @click="confirmAndSubmitOrder"
            >
              <i class="ri-arrow-up-line"></i> 买入
            </el-button>
            <el-button
              type="success"
              :loading="submittingOrder"
              :disabled="!orderForm.symbol || !selectedGatewayKey"
              @click="confirmAndSubmitSellOrder"
            >
              <i class="ri-arrow-down-line"></i> 卖出
            </el-button>
          </div>
        </el-form>
      </div>

      <!-- 委托订单 -->
      <div class="lt-trading-orders glass-card">
        <div class="lt-section-header">
          <h3><i class="ri-file-list-3-line"></i> 委托订单</h3>
          <el-button size="small" text @click="trading.loadOrders()">
            <i class="ri-refresh-line"></i> 刷新
          </el-button>
        </div>
        <QuantEmptyState
          v-if="orders.length === 0"
          type="no-data"
          title="暂无委托订单"
          icon="ri-file-list-3-line"
        />
        <el-table v-else :data="orders" size="small" stripe>
          <el-table-column label="订单ID" min-width="120">
            <template #default="{ row }">{{ (row as Record<string, unknown>).order_id || '-' }}</template>
          </el-table-column>
          <el-table-column label="交易对" min-width="100">
            <template #default="{ row }"><strong>{{ (row as Record<string, unknown>).symbol || '-' }}</strong></template>
          </el-table-column>
          <el-table-column label="方向" width="70">
            <template #default="{ row }">
              <el-tag :type="(row as Record<string, unknown>).side === 'buy' ? 'danger' : 'success'" size="small">
                {{ (row as Record<string, unknown>).side === 'buy' ? '买' : '卖' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="价格" width="100" align="right">
            <template #default="{ row }">{{ (row as Record<string, unknown>).price ?? '-' }}</template>
          </el-table-column>
          <el-table-column label="数量" width="80" align="right">
            <template #default="{ row }">{{ (row as Record<string, unknown>).volume ?? '-' }}</template>
          </el-table-column>
          <el-table-column label="状态" width="80">
            <template #default="{ row }">
              <el-tag :type="orderStatusType((row as Record<string, unknown>).status as string) as any" size="small">
                {{ orderStatusLabel((row as Record<string, unknown>).status as string) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="80" fixed="right">
            <template #default="{ row }">
              <el-button
                v-if="(row as Record<string, unknown>).status === 'pending' || (row as Record<string, unknown>).status === 'partial'"
                size="small"
                text
                type="danger"
                @click="cancelOrder(row as Record<string, unknown>, () => trading.loadOrders())"
              >
                <i class="ri-close-circle-line"></i> 撤单
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </template>

    <!-- ============================================================ -->
    <!-- Tab 3: 账户资产 (account)                                      -->
    <!-- ============================================================ -->
    <template v-if="activeTab === 'account'">
      <!-- 账户余额卡片 -->
      <div class="lt-account-balance glass-card">
        <div class="lt-section-header">
          <h3><i class="ri-wallet-3-line"></i> 账户资产</h3>
          <el-button size="small" text @click="trading.loadAccountAndPositions()">
            <i class="ri-refresh-line"></i> 刷新
          </el-button>
        </div>
        <QuantEmptyState
          v-if="!selectedGatewayKey"
          type="search"
          title="请先选择网关"
          description='请先在"网关概览"中选择网关'
          icon="ri-router-line"
        />
        <template v-else>
          <el-row :gutter="16" class="lt-balance-cards">
            <el-col :xs="12" :sm="6">
              <div class="lt-balance-item">
                <span class="lt-balance-item__label">总资产</span>
                <strong class="lt-balance-item__value">{{ formatBalance(accountInfo.total_balance) }}</strong>
              </div>
            </el-col>
            <el-col :xs="12" :sm="6">
              <div class="lt-balance-item">
                <span class="lt-balance-item__label">可用资金</span>
                <strong class="lt-balance-item__value is-ok">{{ formatBalance(accountInfo.available) }}</strong>
              </div>
            </el-col>
            <el-col :xs="12" :sm="6">
              <div class="lt-balance-item">
                <span class="lt-balance-item__label">冻结资金</span>
                <strong class="lt-balance-item__value is-warn">{{ formatBalance(accountInfo.frozen) }}</strong>
              </div>
            </el-col>
            <el-col :xs="12" :sm="6">
              <div class="lt-balance-item">
                <span class="lt-balance-item__label">未实现盈亏</span>
                <strong class="lt-balance-item__value" :class="(accountInfo.unrealized_pnl as number) >= 0 ? 'up' : 'down'">
                  {{ formatQuantPnl(accountInfo.unrealized_pnl as number) }}
                </strong>
              </div>
            </el-col>
          </el-row>
        </template>
      </div>

      <!-- 交易所账户管理 -->
      <div class="lt-account-exchanges glass-card">
        <div class="lt-section-header">
          <h3><i class="ri-bank-line"></i> 交易所账户</h3>
          <span class="text-sm text-gray-500">管理 API Key 凭证</span>
        </div>
        <QuantEmptyState v-if="exchangeStore.loading" type="loading" />
        <QuantEmptyState
          v-else-if="exchangeStore.accounts.length === 0"
          type="no-data"
          title="暂无交易所账户"
          icon="ri-bank-line"
          :primary-action="'添加账户'"
          :show-default-action="true"
          @primary-action="openAccountDialog"
        />
        <el-table v-else :data="exchangeStore.accounts" size="small" stripe>
          <el-table-column label="交易所" min-width="100">
            <template #default="{ row }">
              <strong>{{ exchangeLabel(row.exchange as string) }}</strong>
            </template>
          </el-table-column>
          <el-table-column label="标签" min-width="100">
            <template #default="{ row }">{{ row.label || '-' }}</template>
          </el-table-column>
          <el-table-column label="状态" width="100">
            <template #default="{ row }">
              <el-tag :type="row.status === 'connected' ? 'success' : 'info'" size="small">
                {{ row.status === 'connected' ? '已连接' : '未连接' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="测试网" width="80" align="center">
            <template #default="{ row }">
              <el-tag v-if="row.testnet" type="warning" size="small">测试</el-tag>
              <span v-else>-</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="160" fixed="right">
            <template #default="{ row }">
              <el-button size="small" text type="primary" @click="exchangeStore.testConnection(row.id as string)">
                <i class="ri-wifi-line"></i> 测试
              </el-button>
              <el-popconfirm title="确定删除此账户？" @confirm="exchangeStore.removeAccount(row.id as string)">
                <template #reference>
                  <el-button size="small" text type="danger">
                    <i class="ri-delete-bin-line"></i>
                  </el-button>
                </template>
              </el-popconfirm>
            </template>
          </el-table-column>
        </el-table>
      </div>

      <!-- 持仓列表 -->
      <div class="lt-account-positions glass-card">
        <div class="lt-section-header">
          <h3><i class="ri-stock-line"></i> 持仓</h3>
        </div>
        <QuantEmptyState
          v-if="positions.length === 0"
          type="no-data"
          title="暂无持仓"
          icon="ri-stock-line"
        />
        <el-table v-else :data="positions" size="small" stripe>
          <el-table-column label="交易对" min-width="100">
            <template #default="{ row }"><strong>{{ (row as Record<string, unknown>).symbol }}</strong></template>
          </el-table-column>
          <el-table-column label="方向" width="70">
            <template #default="{ row }">
              <el-tag :type="(row as Record<string, unknown>).side === 'long' ? 'danger' : 'success'" size="small">
                {{ (row as Record<string, unknown>).side === 'long' ? '多' : '空' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="数量" width="80" align="right">
            <template #default="{ row }">{{ (row as Record<string, unknown>).quantity ?? '-' }}</template>
          </el-table-column>
          <el-table-column label="均价" width="100" align="right">
            <template #default="{ row }">{{ (row as Record<string, unknown>).avg_price ?? '-' }}</template>
          </el-table-column>
          <el-table-column label="未实现盈亏" width="120" align="right">
            <template #default="{ row }">
              <span :class="((row as Record<string, unknown>).unrealized_pnl as number) >= 0 ? 'up' : 'down'">
                {{ formatQuantPnl((row as Record<string, unknown>).unrealized_pnl as number) }}
              </span>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </template>

    <!-- ============================================================ -->
    <!-- Tab 4: 条件单 (conditions)                                     -->
    <!-- ============================================================ -->
    <template v-if="activeTab === 'conditions'">
      <!-- 条件单创建表单 -->
      <div class="lt-conditions-form glass-card">
        <div class="lt-section-header">
          <h3><i class="ri-stop-circle-line"></i> 创建条件单</h3>
          <el-tag v-if="!selectedGatewayKey" type="warning" size="small">请先选择网关</el-tag>
        </div>
        <el-form :model="stopForm" label-width="80px" size="default" :disabled="!selectedGatewayKey">
          <el-row :gutter="16">
            <el-col :xs="24" :sm="12" :md="6">
              <el-form-item label="交易对">
                <el-input v-model="stopForm.symbol" placeholder="如 600519.SH" />
              </el-form-item>
            </el-col>
            <el-col :xs="24" :sm="12" :md="6">
              <el-form-item label="触发价">
                <el-input-number v-model="stopForm.trigger_price" :step="0.01" :min="0" style="width: 100%" />
              </el-form-item>
            </el-col>
            <el-col :xs="24" :sm="12" :md="6">
              <el-form-item label="数量">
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
              type="danger"
              :disabled="!stopForm.symbol || !selectedGatewayKey"
              @click="submitStopLoss(() => trading.loadConditionOrders())"
            >
              <i class="ri-arrow-down-line"></i> 止损
            </el-button>
            <el-button
              type="success"
              :disabled="!stopForm.symbol || !selectedGatewayKey"
              @click="submitStopProfit(() => trading.loadConditionOrders())"
            >
              <i class="ri-arrow-up-line"></i> 止盈
            </el-button>
          </div>
        </el-form>
      </div>

      <!-- 条件单列表 -->
      <div class="lt-conditions-list glass-card">
        <div class="lt-section-header">
          <h3><i class="ri-list-check-2"></i> 条件单列表</h3>
          <div class="lt-conditions-list__tools">
            <el-input
              v-model="conditionSymbolFilter"
              size="small"
              placeholder="按交易对筛选"
              clearable
              style="width: 160px"
              @clear="trading.loadConditionOrders()"
              @keyup.enter="trading.loadConditionOrders()"
            />
            <el-button size="small" text @click="trading.loadConditionOrders()">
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
            <template #default="{ row }">{{ (row as Record<string, unknown>).condition_id || (row as Record<string, unknown>).id || '-' }}</template>
          </el-table-column>
          <el-table-column label="交易对" min-width="100">
            <template #default="{ row }"><strong>{{ (row as Record<string, unknown>).symbol || '-' }}</strong></template>
          </el-table-column>
          <el-table-column label="触发价" width="100" align="right">
            <template #default="{ row }">{{ (row as Record<string, unknown>).trigger_price ?? '-' }}</template>
          </el-table-column>
          <el-table-column label="数量" width="80" align="right">
            <template #default="{ row }">{{ (row as Record<string, unknown>).volume ?? '-' }}</template>
          </el-table-column>
          <el-table-column label="状态" width="80">
            <template #default="{ row }">
              <el-tag :type="conditionStatusType((row as Record<string, unknown>).status as string) as any" size="small">
                {{ conditionStatusLabel((row as Record<string, unknown>).status as string) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="备注" min-width="100">
            <template #default="{ row }">{{ (row as Record<string, unknown>).remark || '-' }}</template>
          </el-table-column>
          <el-table-column label="操作" width="80" fixed="right">
            <template #default="{ row }">
              <el-button
                size="small"
                text
                type="danger"
                :loading="deletingConditionId === trading.resolveConditionId(row as Record<string, unknown>)"
                @click="cancelConditionOrder(row as Record<string, unknown>, () => trading.loadConditionOrders())"
              >
                <i class="ri-close-circle-line"></i> 取消
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </template>

    <!-- 连接网关对话框 -->
    <el-dialog
      v-model="showConnectDialog"
      title="连接交易网关"
      width="480px"
      :close-on-click-modal="false"
      @closed="onExchangeChange"
    >
      <el-form label-width="100px">
        <el-form-item label="交易所">
          <el-select
            v-model="connectForm.exchange_type"
            placeholder="选择交易所"
            style="width: 100%"
            @change="onExchangeChange"
          >
            <el-option label="QMT (宽睿)" value="QMT" />
            <el-option label="XTQuant (迅投)" value="XTQUANT" />
            <el-option label="CTP (期货)" value="CTP" />
            <el-option label="IB Web (盈透)" value="IB_WEB" />
            <el-option label="Binance (币安)" value="BINANCE" />
            <el-option label="OKX" value="OKX" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="connectForm.exchange_type === 'QMT' || connectForm.exchange_type === 'XTQUANT'" label="QMT 路径">
          <el-input v-model="connectForm.credentials.qmt_path" placeholder="QMT 客户端路径（可选）" />
        </el-form-item>
        <el-form-item v-if="connectForm.exchange_type === 'QMT' || connectForm.exchange_type === 'XTQUANT'" label="账户 ID">
          <el-input v-model="connectForm.credentials.account_id" placeholder="交易账户 ID" />
        </el-form-item>
        <el-form-item v-if="connectForm.exchange_type === 'BINANCE' || connectForm.exchange_type === 'OKX'" label="API Key">
          <el-input v-model="connectForm.credentials.api_key" placeholder="API Key" />
        </el-form-item>
        <el-form-item v-if="connectForm.exchange_type === 'BINANCE' || connectForm.exchange_type === 'OKX'" label="Secret">
          <el-input v-model="connectForm.credentials.api_secret" type="password" placeholder="API Secret" show-password />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showConnectDialog = false">取消</el-button>
        <el-button type="primary" :loading="connecting" :disabled="!connectForm.exchange_type" @click="handleConnect(() => fetchHealth())">
          连接
        </el-button>
      </template>
    </el-dialog>

    <!-- 新增账户对话框 -->
    <el-dialog v-model="accountDialogVisible" title="添加交易所账户" width="460px">
      <el-form :model="accountForm" label-width="100px" size="default">
        <el-form-item label="交易所" required>
          <el-select v-model="accountForm.exchange" style="width: 100%" placeholder="选择交易所">
            <el-option label="Binance" value="binance" />
            <el-option label="OKX" value="okx" />
            <el-option label="Bybit" value="bybit" />
            <el-option label="Gate.io" value="gate" />
          </el-select>
        </el-form-item>
        <el-form-item label="标签">
          <el-input v-model="accountForm.label" placeholder="如：主账户" />
        </el-form-item>
        <el-form-item label="API Key" required>
          <el-input v-model="accountForm.api_key" placeholder="输入 API Key" />
        </el-form-item>
        <el-form-item label="Secret" required>
          <el-input v-model="accountForm.api_secret" type="password" show-password placeholder="输入 API Secret" />
        </el-form-item>
        <el-form-item label="Passphrase">
          <el-input v-model="accountForm.passphrase" type="password" show-password placeholder="OKX 等需要" />
        </el-form-item>
        <el-form-item label="测试网">
          <el-switch v-model="accountForm.testnet" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="accountDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="savingAccount" @click="submitAccount">添加</el-button>
      </template>
    </el-dialog>

    <!-- 订单确认弹窗 -->
    <el-dialog v-model="orderConfirmVisible" title="确认下单" width="400px" :close-on-click-modal="false">
      <div class="lt-confirm-order">
        <p>请确认以下订单信息：</p>
        <el-descriptions :column="1" border size="small">
          <el-descriptions-item label="交易对">{{ orderForm.symbol }}</el-descriptions-item>
          <el-descriptions-item label="方向">
            <el-tag :type="orderForm.side === 'buy' ? 'danger' : 'success'" size="small">
              {{ orderForm.side === 'buy' ? '买入' : '卖出' }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="价格">{{ orderForm.price }}</el-descriptions-item>
          <el-descriptions-item label="数量">{{ orderForm.volume }}</el-descriptions-item>
        </el-descriptions>
      </div>
      <template #footer>
        <el-button @click="orderConfirmVisible = false">取消</el-button>
        <el-button type="primary" :loading="submittingOrder" @click="doSubmitOrder">
          确认下单
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
// @ts-nocheck
/* eslint-disable no-console */
import { ref, computed, onMounted, onBeforeUnmount, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from '@/utils/element'
import { useQuantExchangeStore } from '@/store/modules/quant-exchange'
import { useGatewayConnection } from '../gateway/composables/useGatewayConnection'
import { useGatewayTrading } from '../gateway/composables/useGatewayTrading'
  import { formatQuantPnl, formatQuantUptime } from '../quant-common'
  import PageHeader from '../components/PageHeader.vue'
  import QuantEmptyState from '@/components/quant-analysis/QuantEmptyState.vue'
  import type { GatewayHealthInfo } from '@/api/system/gateway'

defineOptions({ name: 'QuantLiveTrading' })

const exchangeStore = useQuantExchangeStore()

// ── Tab（4 Tab：overview / trading / account / conditions） ──
type TabKey = 'overview' | 'trading' | 'account' | 'conditions' | 'risk'
const TABS: { key: TabKey; label: string; icon: string }[] = [
  { key: 'overview', label: '网关概览', icon: 'ri-dashboard-line' },
  { key: 'trading', label: '交易面板', icon: 'ri-exchange-line' },
  { key: 'account', label: '账户资产', icon: 'ri-wallet-3-line' },
  { key: 'conditions', label: '条件单', icon: 'ri-stop-circle-line' },
  { key: 'risk', label: '风控设置', icon: 'ri-shield-check-line' },
]
const activeTab = ref<TabKey>('overview')

const liveTradingStats = computed(() => [
  {
    label: '已连接',
    value: connectedCount.value > 0 ? `${connectedCount.value} 个` : '无',
    tone: (connectedCount.value > 0 ? 'active' : 'alert') as 'active' | 'alert'
  },
  { label: '活跃策略', value: activeStrategies.value },
  { label: '测试网账户', value: testnetCount.value },
  {
    label: '网关',
    value: `${healthyCount.value} 在线`,
    tone: (healthyCount.value > 0 ? 'active' : 'alert') as 'active' | 'alert'
  }
])

const liveTradingTabs = TABS

// ── Risk Control (P0 新增：前端风控参数展示/配置) ──
const riskParamsLoaded = ref(false)
const riskSaving = ref(false)
const riskDailyPnl = ref<number | null>(null)

interface RiskParamsForm {
  max_single_order_value: number
  max_daily_loss: number
  max_position_pct: number
  allow_market_open: boolean
  allow_trading_time_check: boolean
  morning_start: string
  morning_end: string
  afternoon_start: string
  afternoon_end: string
}

const defaultRiskForm = (): RiskParamsForm => ({
  max_single_order_value: 100000,
  max_daily_loss: 5000,
  max_position_pct: 0.3,
  allow_market_open: true,
  allow_trading_time_check: true,
  morning_start: '09:30',
  morning_end: '11:30',
  afternoon_start: '13:00',
  afternoon_end: '15:00',
})

const riskForm = ref<RiskParamsForm>(defaultRiskForm())
const riskFormBackup = ref<RiskParamsForm>(defaultRiskForm())

const riskDailyPnlBreached = computed(() => {
  if (riskDailyPnl.value === null) return false
  return riskDailyPnl.value < 0 && Math.abs(riskDailyPnl.value) >= riskForm.value.max_daily_loss
})

function resetRiskForm() {
  riskForm.value = { ...riskFormBackup.value }
}

async function saveRiskParams() {
  if (!selectedGatewayKey.value) return
  riskSaving.value = true
  try {
    // 调用后端 API 保存风控参数
    // POST /api/v1/gateway/{gateway_key}/risk-params
    await trading.updateRiskParams?.(selectedGatewayKey.value, {
      max_single_order_value: riskForm.value.max_single_order_value,
      max_daily_loss: riskForm.value.max_daily_loss,
      max_position_pct: riskForm.value.max_position_pct,
      allow_market_open: riskForm.value.allow_market_open,
      allow_trading_time_check: riskForm.value.allow_trading_time_check,
      morning_start: riskForm.value.morning_start,
      morning_end: riskForm.value.morning_end,
      afternoon_start: riskForm.value.afternoon_start,
      afternoon_end: riskForm.value.afternoon_end,
    })
    riskFormBackup.value = { ...riskForm.value }
    ElMessage.success('风控参数已保存')
  } catch (err: unknown) {
    ElMessage.error('保存风控参数失败: ' + (err?.message || '未知错误'))
  } finally {
    riskSaving.value = false
  }
}

async function loadRiskParams() {
  if (!selectedGatewayKey.value) {
    riskParamsLoaded.value = false
    return
  }
  try {
    // 尝试从后端加载风控参数
    const params = await trading.loadRiskParams?.(selectedGatewayKey.value)
    if (params) {
      riskForm.value = {
        max_single_order_value: params.max_single_order_value ?? 100000,
        max_daily_loss: params.max_daily_loss ?? 5000,
        max_position_pct: params.max_position_pct ?? 0.3,
        allow_market_open: params.allow_market_open ?? true,
        allow_trading_time_check: params.allow_trading_time_check ?? true,
        morning_start: typeof params.morning_start === 'string' ? params.morning_start : '09:30',
        morning_end: typeof params.morning_end === 'string' ? params.morning_end : '11:30',
        afternoon_start: typeof params.afternoon_start === 'string' ? params.afternoon_start : '13:00',
        afternoon_end: typeof params.afternoon_end === 'string' ? params.afternoon_end : '15:00',
      }
      riskDailyPnl.value = typeof params.daily_pnl === 'number' ? params.daily_pnl : null
      riskFormBackup.value = { ...riskForm.value }
      riskParamsLoaded.value = true
    }
  } catch (error: unknown) {
    console.error("[index->params] error:", error)
    // 风控参数加载失败（后端可能未就绪），使用默认值
    riskParamsLoaded.value = false
  }
}

// ── Exchange account ──
const accountDialogVisible = ref(false)
const savingAccount = ref(false)

const accountForm = ref({
  exchange: '',
  label: '',
  api_key: '',
  api_secret: '',
  passphrase: '',
  testnet: false,
})

const connectedCount = computed(() => exchangeStore.accounts.filter((a) => a.status === 'connected').length)
const testnetCount = computed(() => exchangeStore.accounts.filter((a) => a.testnet).length)
const activeStrategies = computed(() => {
  const ids = new Set(exchangeStore.accounts.map((a) => a.strategy_id).filter(Boolean))
  return ids.size
})

function openAccountDialog() {
  accountForm.value = { exchange: '', label: '', api_key: '', api_secret: '', passphrase: '', testnet: false }
  accountDialogVisible.value = true
}

async function submitAccount() {
  savingAccount.value = true
  try {
    await exchangeStore.addAccount(accountForm.value)
    accountDialogVisible.value = false
  } finally {
    savingAccount.value = false
  }
}

function exchangeLabel(exchange: string) {
  const map: Record<string, string> = { binance: 'Binance', okx: 'OKX', bybit: 'Bybit', gate: 'Gate.io' }
  return map[exchange] || exchange || '-'
}

// ── Gateway ──
const selectedGatewayKey = ref('')
const wsConnected = ref(false)

const conn = useGatewayConnection()
const {
  loading: connLoading, gateways, gatewayUnavailable, gatewayErrorMessage,
  showConnectDialog, connecting, disconnecting, connectForm, healthyCount,
  isGatewayEngineUnavailable,
  fetchHealth, handleConnect, handleDisconnect,
} = conn

const trading = useGatewayTrading({
  selectedGatewayKey: () => selectedGatewayKey.value,
  onError: (error, fallbackMessage, opts) => {
    conn.handleGatewayRuntimeError(error, fallbackMessage, {
      silent: opts?.silent,
      resetData: opts?.resetData ? () => trading.resetGatewayRuntimeData() : undefined,
    })
  },
})

const {
  positions, orders, conditionOrders, account,
  submittingOrder, deletingConditionId, conditionSymbolFilter,
  orderForm, stopForm,
  submitOrder, cancelOrder, cancelConditionOrder,
  submitStopLoss, submitStopProfit, connectGatewayWebSocket,
} = trading

// ── Account info computed（从 trading.account 提取安全字段） ──
const accountInfo = computed(() => {
  const raw = account.value as Record<string, unknown>
  return {
    total_balance: raw.total_balance ?? raw.balance ?? 0,
    available: raw.available ?? raw.free ?? 0,
    frozen: raw.frozen ?? raw.locked ?? 0,
    unrealized_pnl: raw.unrealized_pnl ?? 0,
  }
})

function formatBalance(value: unknown): string {
  const num = Number(value ?? 0)
  if (!Number.isFinite(num)) return '-'
  return num.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

// ── Primary gateway（当前选中网关） ──
const primaryGateway = computed<GatewayHealthInfo | null>(() => {
  if (!selectedGatewayKey.value) return null
  return gateways.value.find((g) => g.gateway_key === selectedGatewayKey.value) ?? null
})

function connTagType(connState: string): 'info' | 'success' | 'warning' | 'danger' {
  switch (connState) {
    case 'connected': return 'success'
    case 'connecting': case 'reconnecting': return 'warning'
    case 'error': return 'danger'
    default: return 'info'
  }
}

function connLabel(connState: string): string {
  const map: Record<string, string> = {
    connected: '已连接',
    connecting: '连接中',
    reconnecting: '重连中',
    error: '错误',
    disconnected: '已断开',
  }
  return map[connState] || connState || '未知'
}

// ── Order status helpers ──
function orderStatusType(status: string): '' | 'success' | 'warning' | 'danger' | 'info' {
  const map: Record<string, '' | 'success' | 'warning' | 'danger' | 'info'> = {
    filled: 'success', partial: 'warning', pending: 'info', cancelled: 'danger', rejected: 'danger',
  }
  return map[status] || 'info'
}

function orderStatusLabel(status: string) {
  const map: Record<string, string> = {
    filled: '已成', partial: '部成', pending: '待成', cancelled: '已撤', rejected: '废单',
  }
  return map[status] || status || '未知'
}

function conditionStatusType(status: string): '' | 'success' | 'warning' | 'danger' | 'info' {
  const map: Record<string, '' | 'success' | 'warning' | 'danger' | 'info'> = {
    active: 'success', triggered: 'warning', cancelled: 'danger', expired: 'info',
  }
  return map[status] || 'info'
}

function conditionStatusLabel(status: string) {
  const map: Record<string, string> = {
    active: '待触发', triggered: '已触发', cancelled: '已取消', expired: '已过期',
  }
  return map[status] || status || '未知'
}

// ── Order confirmation ──
const orderConfirmVisible = ref(false)

function confirmAndSubmitOrder() {
  orderForm.side = 'buy'
  orderConfirmVisible.value = true
}

function confirmAndSubmitSellOrder() {
  orderForm.side = 'sell'
  orderConfirmVisible.value = true
}

async function doSubmitOrder() {
  await submitOrder(() => {
    trading.loadOrders()
    trading.loadConditionOrders()
  })
  orderConfirmVisible.value = false
}

// ── WebSocket lifecycle（P0 修复：集成自动重连） ──
let pollTimer: ReturnType<typeof setInterval> | null = null
let wsInstance: WebSocket | null = null
let wsReconnectAttempts = 0
const WS_MAX_RECONNECT_ATTEMPTS = 10
const WS_RECONNECT_BASE_DELAY = 2000 // ms
let wsReconnectTimer: ReturnType<typeof setTimeout> | null = null

function clearWsReconnectTimer() {
  if (wsReconnectTimer) {
    clearTimeout(wsReconnectTimer)
    wsReconnectTimer = null
  }
}

function getWsReconnectDelay(): number {
  // 指数退避 + 随机抖动，避免多个客户端同时重连
  const jitter = Math.random() * 1000
  const baseDelay = Math.min(
    WS_RECONNECT_BASE_DELAY * Math.pow(1.5, wsReconnectAttempts - 1),
    WS_RECONNECT_BASE_DELAY * 8
  )
  return baseDelay + jitter
}

function startWsAutoReconnect(gatewayKey: string) {
  if (wsReconnectAttempts >= WS_MAX_RECONNECT_ATTEMPTS) {
    wsConnected.value = false
    console.error(
      `[LiveTrading] WebSocket 重连失败：已达最大重连次数 (${WS_MAX_RECONNECT_ATTEMPTS})，请手动刷新`
    )
    return
  }

  clearWsReconnectTimer()
  wsReconnectAttempts++
  const delay = getWsReconnectDelay()
  console.log(
    `[LiveTrading] WebSocket 将在 ${(delay / 1000).toFixed(1)}s 后重连 (${wsReconnectAttempts}/${WS_MAX_RECONNECT_ATTEMPTS})`
  )

  wsReconnectTimer = setTimeout(() => {
    if (!gatewayKey) return
    try {
      // 清理旧实例
      if (wsInstance) {
        wsInstance.close()
        wsInstance = null
      }
      const ws = connectGatewayWebSocket(gatewayKey)
      wsInstance = ws

      ws.onopen = () => {
        wsConnected.value = true
        wsReconnectAttempts = 0 // 重连成功，重置计数
        // 重连后恢复数据加载
        trading.loadOrders({ silent: true })
        trading.loadConditionOrders({ silent: true })
        trading.loadAccountAndPositions({ silent: true })
      }
      ws.onclose = () => {
        wsConnected.value = false
        startWsAutoReconnect(gatewayKey)
      }
      ws.onerror = () => {
        wsConnected.value = false
        // onerror 后通常会触发 onclose，由 onclose 处理重连
      }
    } catch (err) {
      console.error('[LiveTrading] WebSocket 重连异常:', err)
      wsConnected.value = false
      startWsAutoReconnect(gatewayKey)
    }
  }, delay)
}

watch(selectedGatewayKey, async (newKey, oldKey) => {
  // 先关闭旧 WebSocket 并清理重连定时器
  clearWsReconnectTimer()
  if (wsInstance) {
    wsInstance.close()
    wsInstance = null
  }
  wsConnected.value = false
  wsReconnectAttempts = 0

  if (!newKey) return

  const ws = connectGatewayWebSocket(newKey)
  wsInstance = ws
  wsConnected.value = true

  ws.onopen = () => {
    wsConnected.value = true
    wsReconnectAttempts = 0
  }
  ws.onclose = () => {
    wsConnected.value = false
    startWsAutoReconnect(newKey)
  }
  ws.onerror = () => {
    wsConnected.value = false
  }

  await Promise.all([
    trading.loadOrders({ silent: true }),
    trading.loadConditionOrders({ silent: true }),
    trading.loadAccountAndPositions({ silent: true }),
  ])
  // 加载风控参数
  loadRiskParams()
})

function onExchangeChange() {
  conn.onExchangeChange()
}

function refreshAll() {
  exchangeStore.fetchAccounts()
  fetchHealth()
  if (selectedGatewayKey.value) {
    trading.loadOrders({ silent: true })
    trading.loadConditionOrders({ silent: true })
    trading.loadAccountAndPositions({ silent: true })
    loadRiskParams()
  }
}

// ── Lifecycle ──
const route = useRoute()

onMounted(() => {
  exchangeStore.fetchAccounts()
  fetchHealth()
  pollTimer = setInterval(() => {
    void fetchHealth({ silent: true })
  }, 10000)

  // 检测从回测结果页跳转的"部署到实盘"入口
  if (route.query.deploy === '1') {
    showConnectDialog.value = true
    if (route.query.strategy_id) {
      const strategyId = String(route.query.strategy_id)
      connectForm.credentials = {
        ...connectForm.credentials,
        strategy_id: strategyId,
      }
    }
  }
})

onBeforeUnmount(() => {
  // 清理定时器
  if (pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
  // 清理 WebSocket 重连定时器
  clearWsReconnectTimer()
  // 关闭 WebSocket 连接
  if (wsInstance) {
    wsInstance.close()
    wsInstance = null
  }
  wsConnected.value = false
  wsReconnectAttempts = 0
  // 重置交易数据
  trading.resetGatewayRuntimeData()
  // 清除网关选择
  selectedGatewayKey.value = ''
})
</script>

<style lang="scss" scoped>
@use '../quant-common' as *;


  // ── Section card common ──
.lt-overview-conn,
.lt-overview-gw,
.lt-overview-orders,
.lt-trading-form,
.lt-trading-orders,
.lt-account-balance,
.lt-account-exchanges,
.lt-account-positions,
.lt-conditions-form,
.lt-conditions-list {
  padding: 16px;
}

.lt-section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;

  h3 {
    font-size: 15px;
    font-weight: 600;
    display: flex;
    align-items: center;
    gap: 6px;
  }
}

// ── Connection indicator ──
.lt-conn-indicator {
  display: flex;
  align-items: center;
  gap: 8px;
}

.lt-conn-dot {
  display: inline-block;
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: var(--el-color-danger, var(--art-error));

  &.is-on {
    background: var(--el-color-success, var(--art-success));
    box-shadow: 0 0 6px rgba(103, 194, 58, 0.5);
  }

  &.is-off {
    background: var(--el-color-danger, var(--art-error));
  }
}

.lt-conn-label {
  font-size: 13px;
  color: var(--quant-text-muted, var(--art-gray-700));
}

.lt-conn-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
  gap: 12px;
  margin-top: 8px;
}

.lt-conn-item {
  display: flex;
  flex-direction: column;
  gap: 4px;

  &__label {
    font-size: 12px;
    color: var(--quant-text-muted, var(--art-gray-700));
  }

  &__value {
    font-size: 14px;
    font-weight: 600;
  }
}

.lt-gateway__summary {
  display: flex;
  align-items: center;
  gap: 12px;
  font-size: 13px;
  color: var(--quant-text-muted, var(--art-gray-700));
}

// ── Trading form ──
.lt-trading-form__actions {
  display: flex;
  gap: 12px;
  margin-top: 12px;
  justify-content: flex-end;
}

// ── Account balance ──
.lt-balance-cards {
  margin-top: 8px;
}

.lt-balance-item {
  padding: 16px;
  text-align: center;

  &__label {
    display: block;
    font-size: 12px;
    color: var(--quant-text-muted, var(--art-gray-700));
    margin-bottom: 6px;
  }

  &__value {
    font-size: 18px;
    font-weight: 700;

    &.is-ok { color: var(--el-color-success, var(--art-success)); }
    &.is-warn { color: var(--el-color-warning, var(--art-warning)); }
  }
}

// ── Conditions form ──
.lt-conditions-form__actions {
  display: flex;
  gap: 12px;
  margin-top: 12px;
  justify-content: flex-end;
}

.lt-conditions-list__tools {
  display: flex;
  align-items: center;
  gap: 8px;
}

// ── Confirm order dialog ──
.lt-confirm-order {
  p {
    margin-bottom: 12px;
    font-size: 14px;
    color: var(--quant-text-muted, var(--art-gray-700));
  }
}

  @media (max-width: ($breakpoint-md - 1px)) {
    .lt-conn-grid {
      grid-template-columns: 1fr 1fr;
    }

    .lt-trading-form__actions,
    .lt-conditions-form__actions {
      flex-direction: column;
    }
  }

// ── 风控设置 Tab 样式 (P0 新增) ──
.lt-risk-section {
  padding: 20px;

  .lt-section-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 16px;

    h3 {
      margin: 0;
      font-size: 16px;
      display: flex;
      align-items: center;
      gap: 8px;
    }
  }

  .lt-risk-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 16px;
  }

  .lt-risk-card {
    background: var(--el-bg-color-page, var(--art-gray-200));
    border: 1px solid var(--el-border-color-lighter, var(--art-gray-400));
    border-radius: 8px;
    padding: 16px;
    transition: border-color 0.3s;

    &.is-breached {
      border-color: var(--el-color-danger, var(--art-error));
      background: var(--el-color-danger-light-9, var(--art-gray-100));
    }

    &--wide {
      grid-column: span 2;
    }

    &__header {
      display: flex;
      align-items: center;
      gap: 6px;
      font-weight: 600;
      font-size: 14px;
      margin-bottom: 12px;
      color: var(--el-text-color-primary);

      i {
        font-size: 18px;
        color: var(--el-color-primary);
      }
    }

    &__body {
      display: flex;
      align-items: center;
      gap: 8px;
      margin-bottom: 8px;

      &--time {
        flex-direction: column;
        gap: 12px;
        align-items: stretch;
      }
    }

    &__unit {
      font-size: 13px;
      color: var(--el-text-color-secondary);
      white-space: nowrap;
      min-width: 40px;
    }

    &__desc {
      font-size: 12px;
      color: var(--el-text-color-placeholder);
      margin: 0;
    }

    &__pnl {
      &.is-profit { color: var(--el-color-danger, var(--art-error)); font-weight: 600; }
      &.is-loss { color: var(--el-color-success, var(--art-success)); font-weight: 600; }
    }
  }

  .lt-risk-time-item {
    display: flex;
    align-items: center;
    gap: 8px;

    &__label {
      font-size: 13px;
      color: var(--el-text-color-secondary);
      min-width: 40px;
    }

    &__sep {
      color: var(--el-text-color-placeholder);
    }
  }

  .lt-risk-actions {
    margin-top: 20px;
    display: flex;
    gap: 12px;
    justify-content: flex-end;
  }
}

@media (max-width: 768px) {
  .lt-risk-section .lt-risk-grid {
    grid-template-columns: 1fr;
  }

  .lt-risk-section .lt-risk-card--wide {
    grid-column: span 1;
  }
}
</style>
