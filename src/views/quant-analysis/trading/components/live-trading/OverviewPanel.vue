<template>
  <div>
    <!-- 连接状态指示 -->
    <div class="lt-overview-conn glass-card">
      <div class="lt-section-header">
        <h3><i class="ri-wifi-line"></i> 连接状态</h3>
        <div class="lt-conn-indicator">
          <span class="lt-conn-dot" :class="wsConnected ? 'is-on' : 'is-off'"></span>
          <span class="lt-conn-label">{{
            wsConnected ? 'WebSocket 已连接' : 'WebSocket 未连接'
          }}</span>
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
          <el-button size="small" type="primary" @click="$emit('openConnect')">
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
          <el-col
            v-for="gw in gateways"
            :key="gw.gateway_key"
            :xs="24"
            :sm="12"
            :lg="8"
            class="mb-4"
          >
            <el-card
              shadow="hover"
              :class="{ 'is-active': selectedGatewayKey === gw.gateway_key }"
              @click="$emit('selectGateway', gw.gateway_key)"
            >
              <template #header>
                <div class="flex items-center justify-between">
                  <span class="font-medium">{{ gw.strategy_name || gw.gateway_key }}</span>
                  <div class="flex items-center gap-2">
                    <el-tag :type="gw.is_healthy ? 'success' : 'danger'" size="small">
                      {{ gw.is_healthy ? '在线' : '离线' }}
                    </el-tag>
                    <el-popconfirm
                      :title="`确定断开网关 ${gw.strategy_name || gw.gateway_key}？`"
                      @confirm="$emit('disconnect', gw.gateway_key)"
                    >
                      <template #reference>
                        <el-button
                          size="small"
                          text
                          type="danger"
                          :loading="disconnecting === gw.gateway_key"
                        >
                          <i class="ri-close-circle-line"></i>
                        </el-button>
                      </template>
                    </el-popconfirm>
                  </div>
                </div>
              </template>
              <div class="text-sm text-gray-500 space-y-1">
                <div v-if="gw.uptime_sec !== undefined"
                  >运行时间: {{ formatQuantUptime(gw.uptime_sec) }}</div
                >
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
          @primary-action="$emit('openConnect')"
        />
      </template>
    </div>

    <!-- 最近订单概览 -->
    <div class="lt-overview-orders glass-card">
      <div class="lt-section-header">
        <h3><i class="ri-file-list-3-line"></i> 最近订单</h3>
        <el-button size="small" text @click="$emit('refreshOrders')">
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
          <template #default="{ row }"
            ><strong>{{ row.symbol || '-' }}</strong></template
          >
        </el-table-column>
        <el-table-column label="方向" width="70">
          <template #default="{ row }">
            <el-tag :type="row.side === 'buy' ? 'danger' : 'success'" size="small">
              {{ row.side === 'buy' ? '买' : '卖' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="价格" width="100" align="right">
          <template #default="{ row }">{{ row.price ?? '-' }}</template>
        </el-table-column>
        <el-table-column label="数量" width="80" align="right">
          <template #default="{ row }">{{ row.volume ?? '-' }}</template>
        </el-table-column>
        <el-table-column label="状态" width="80">
          <template #default="{ row }">
            <el-tag :type="orderStatusType(row.status)" size="small">
              {{ orderStatusLabel(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
      </el-table>
    </div>
  </div>
</template>

<script setup lang="ts">
  import QuantEmptyState from '@/components/quant-analysis/QuantEmptyState.vue'
  import { formatQuantUptime } from '../../../quant-common'
  import type { GatewayHealthInfo } from '@/api/system/gateway'

  defineProps<{
    wsConnected: boolean
    selectedGatewayKey: string
    connLoading: boolean
    isGatewayEngineUnavailable: boolean
    gatewayErrorMessage: string
    gateways: GatewayHealthInfo[]
    healthyCount: number
    disconnecting: string | null
    orders: Record<string, unknown>[]
    primaryGateway: GatewayHealthInfo | null
  }>()

  defineEmits<{
    openConnect: []
    selectGateway: [key: string]
    disconnect: [key: string]
    refreshOrders: []
  }>()

  function connTagType(connState: string): 'info' | 'success' | 'warning' | 'danger' {
    switch (connState) {
      case 'connected':
        return 'success'
      case 'connecting':
      case 'reconnecting':
        return 'warning'
      case 'error':
        return 'danger'
      default:
        return 'info'
    }
  }

  function connLabel(connState: string): string {
    const map: Record<string, string> = {
      connected: '已连接',
      connecting: '连接中',
      reconnecting: '重连中',
      error: '错误',
      disconnected: '已断开'
    }
    return map[connState] || connState || '未知'
  }

  function orderStatusType(status: string): 'info' | 'success' | 'warning' | 'danger' {
    const map: Record<string, '' | 'success' | 'warning' | 'danger' | 'info'> = {
      filled: 'success',
      partial: 'warning',
      pending: 'info',
      cancelled: 'danger',
      rejected: 'danger'
    }
    return map[status] || 'info'
  }

  function orderStatusLabel(status: string) {
    const map: Record<string, string> = {
      filled: '已成',
      partial: '部成',
      pending: '待成',
      cancelled: '已撤',
      rejected: '废单'
    }
    return map[status] || status || '未知'
  }
</script>

<style lang="scss" scoped>
  @use '../../quant-analysis/quant-common' as *;

  .lt-overview-conn,
  .lt-overview-gw,
  .lt-overview-orders {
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

  .lt-conn-indicator {
    display: flex;
    gap: 8px;
    align-items: center;
  }

  .lt-conn-dot {
    display: inline-block;
    width: 10px;
    height: 10px;
    background: var(--el-color-danger, var(--art-error));
    border-radius: 50%;

    &.is-on {
      background: var(--el-color-success, var(--art-success));
      box-shadow: 0 0 6px var(--art-success);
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
    gap: 12px;
    align-items: center;
    font-size: 13px;
    color: var(--quant-text-muted, var(--art-gray-700));
  }

  @media (max-width: (768px - 1px)) {
    .lt-conn-grid {
      grid-template-columns: 1fr 1fr;
    }
  }
</style>
