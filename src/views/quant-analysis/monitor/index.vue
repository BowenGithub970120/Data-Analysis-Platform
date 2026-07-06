<template>
  <div class="monitor-page quant-page art-full-height animate-slide-up">
    <!-- 页头 -->
    <PageHeader
      v-model="activeTab"
      eyebrow="Alert & Notification Center"
      title="告警与通知"
      description="阈值告警规则、通知渠道与策略通知配置、触发历史与信号日志（Beta 功能，部分功能仍在开发中）"
      :stats="monitorStats"
      :tabs="tabs"
    >
      <template #description-extra>
        <el-tag type="warning" size="small" effect="dark" style="margin-top: 6px">Beta</el-tag>
      </template>
    </PageHeader>

    <!-- Tab: 告警规则 -->
    <div v-if="activeTab === 'rules'" class="mon-section glass-card">
      <div class="mon-section__header">
        <h2><i class="ri-alarm-warning-line"></i> 告警规则</h2>
        <el-button type="primary" size="small" @click="openCreateDialog">
          <i class="ri-add-line"></i> 新建规则
        </el-button>
      </div>

      <QuantEmptyState v-if="loadingRules" type="loading" />

      <QuantEmptyState
        v-else-if="rules.length === 0"
        type="no-data"
        title="暂无告警规则"
        description="点击「新建规则」开始添加"
        icon="ri-alarm-line"
        :primary-action="'新建规则'"
        :show-default-action="true"
        @primary-action="openCreateDialog"
      />

      <el-table v-else :data="rules" size="small" stripe class="mon-rules-table">
        <el-table-column label="规则名称" min-width="160">
          <template #default="{ row }">
            <div class="mon-rule-name">
              <span
                class="mon-status-dot"
                :class="row.enabled ? 'is-active' : 'is-inactive'"
              ></span>
              {{ row.name }}
            </div>
          </template>
        </el-table-column>
        <el-table-column label="指标" min-width="120">
          <template #default="{ row }">
            <span class="mon-metric-tag">{{ metricLabel(row.metric) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="触发条件" min-width="140">
          <template #default="{ row }">
            <code class="mon-condition">{{ row.operator }} {{ row.threshold }}</code>
          </template>
        </el-table-column>
        <el-table-column label="频率" width="80">
          <template #default="{ row }">
            <span class="mon-freq-tag">{{ freqLabel(row.frequency) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="通知渠道" min-width="120">
          <template #default="{ row }">
            <span v-for="ch in row.channels" :key="ch" class="mon-channel-tag">
              <i :class="channelIcon(ch)"></i> {{ channelLabel(ch) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="触发次数" width="80" align="center">
          <template #default="{ row }">
            <el-badge :value="row.trigger_count" :max="99" :hidden="!row.trigger_count" />
          </template>
        </el-table-column>
        <el-table-column label="最后触发" min-width="130">
          <template #default="{ row }">
            <span class="mon-time">{{ formatQuantTime(row.last_triggered) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="190" fixed="right">
          <template #default="{ row }">
            <div class="mon-actions">
              <el-tooltip :content="row.enabled ? '禁用' : '启用'">
                <el-button size="small" text @click="toggleRule(row)">
                  <i :class="row.enabled ? 'ri-pause-circle-line' : 'ri-play-circle-line'"></i>
                </el-button>
              </el-tooltip>
              <el-tooltip content="编辑">
                <el-button size="small" text @click="openEditDialog(row)">
                  <i class="ri-edit-line"></i>
                </el-button>
              </el-tooltip>
              <el-tooltip content="测试触发">
                <el-button size="small" text type="warning" @click="openTestDialog(row)">
                  <i class="ri-test-tube-line"></i>
                </el-button>
              </el-tooltip>
              <el-popconfirm title="确定删除此规则？" @confirm="deleteRule(String(row.id))">
                <template #reference>
                  <el-button size="small" text type="danger" @click.stop>
                    <i class="ri-delete-bin-line"></i>
                  </el-button>
                </template>
              </el-popconfirm>
            </div>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- Tab: 告警历史 -->
    <div v-if="activeTab === 'history'" class="mon-section glass-card">
      <div class="mon-section__header">
        <h2><i class="ri-history-line"></i> 告警历史</h2>
        <el-button size="small" @click="loadHistory">
          <i class="ri-refresh-line"></i> 刷新
        </el-button>
        <el-popconfirm title="确定清空全部历史记录？" @confirm="clearHistory">
          <template #reference>
            <el-button size="small" type="danger" plain>
              <i class="ri-delete-bin-2-line"></i> 清空
            </el-button>
          </template>
        </el-popconfirm>
      </div>

      <QuantEmptyState v-if="loadingHistory" type="loading" />
      <QuantEmptyState v-else-if="history.length === 0" type="history" title="暂无告警历史记录" />

      <el-timeline v-else class="mon-timeline">
        <el-timeline-item
          v-for="item in history"
          :key="item.id"
          :timestamp="formatQuantTime(item.triggered_at)"
          placement="top"
          type="danger"
          :icon="'ri-alarm-warning-line'"
        >
          <div class="mon-history-card glass-card">
            <div class="mon-history-card__header">
              <strong>{{ item.rule_name }}</strong>
              <div class="mon-channel-group">
                <span v-for="ch in item.channels" :key="ch" class="mon-channel-tag">
                  <i :class="channelIcon(ch)"></i>
                </span>
              </div>
            </div>
            <p class="mon-history-card__message">{{ item.message }}</p>
            <div class="mon-history-card__meta">
              <span>指标: {{ metricLabel(item.metric) }}</span>
              <span
                >当前值：<strong>{{ item.current_value }}</strong></span
              >
              <span>阈值：{{ item.operator }} {{ item.threshold }}</span>
            </div>
          </div>
        </el-timeline-item>
      </el-timeline>
    </div>

    <!-- Tab: 通知中心（原 通知渠道 + 通知配置 合并） -->
    <div v-if="activeTab === 'notifications'" class="mon-section glass-card">
      <!-- 上半区：基础设施 — 通知渠道设置（SMTP / 微信 / SMS） -->
      <div class="mon-notif-zone">
        <div class="mon-notif-zone__header">
          <h3><i class="ri-settings-3-line"></i> 通知渠道</h3>
          <span class="mon-notif-zone__hint">基础设施配置：邮件 SMTP / 企业微信 / SMS</span>
        </div>

        <QuantEmptyState v-if="loadingChannelSettings" type="loading" />

        <div v-else class="mon-channel-settings">
          <!-- 邮件 SMTP -->
          <div class="mon-channel-block">
            <div class="mon-channel-block__header">
              <i class="ri-mail-line"></i>
              <strong>邮件 (SMTP)</strong>
              <span v-if="channelSettings?.smtp_user" class="mon-status-dot is-active"></span>
              <span v-else class="mon-status-dot is-inactive"></span>
            </div>
            <el-form label-width="100px" size="small" class="mon-form">
              <el-form-item label="SMTP 服务器">
                <el-input v-model="channelForm.smtp_host" placeholder="smtp.qq.com" />
              </el-form-item>
              <el-form-item label="端口">
                <el-input-number v-model="channelForm.smtp_port" :min="1" :max="65535" />
              </el-form-item>
              <el-form-item label="用户名">
                <el-input v-model="channelForm.smtp_user" placeholder="your@email.com" />
              </el-form-item>
              <el-form-item label="授权码">
                <el-input
                  v-model="channelForm.smtp_pass"
                  type="password"
                  show-password
                  :placeholder="
                    channelSettings?.smtp_pass_set ? '已设置，留空保持不变' : '请输入SMTP授权码'
                  "
                />
              </el-form-item>
              <el-form-item label="发件人">
                <el-input v-model="channelForm.smtp_from" placeholder="留空则使用用户名" />
              </el-form-item>
              <el-button
                size="small"
                type="primary"
                :loading="savingChannel"
                @click="saveChannelSettings('email')"
              >
                保存邮件配置
              </el-button>
              <el-button
                size="small"
                :loading="testingChannel === 'email'"
                @click="testChannelSettings('email')"
              >
                <i class="ri-test-tube-line"></i> 测试
              </el-button>
            </el-form>
          </div>

          <!-- 企业微信 -->
          <div class="mon-channel-block">
            <div class="mon-channel-block__header">
              <i class="ri-wechat-line"></i>
              <strong>企业微信 Webhook</strong>
              <span v-if="channelSettings?.wechat_webhook" class="mon-status-dot is-active"></span>
              <span v-else class="mon-status-dot is-inactive"></span>
            </div>
            <el-form label-width="100px" size="small" class="mon-form">
              <el-form-item label="Webhook URL">
                <el-input
                  v-model="channelForm.wechat_webhook"
                  placeholder="请输入企业微信 Webhook 地址"
                />
              </el-form-item>
              <el-button
                size="small"
                type="primary"
                :loading="savingChannel"
                @click="saveChannelSettings('wechat')"
              >
                保存微信配置
              </el-button>
              <el-button
                size="small"
                :loading="testingChannel === 'wechat'"
                @click="testChannelSettings('wechat')"
              >
                <i class="ri-test-tube-line"></i> 测试
              </el-button>
            </el-form>
          </div>

          <!-- SMS -->
          <div class="mon-channel-block">
            <div class="mon-channel-block__header">
              <i class="ri-message-3-line"></i>
              <strong>短信 (SMS)</strong>
              <span class="mon-status-dot is-inactive"></span>
              <el-tag size="small" type="info" effect="plain">即将上线</el-tag>
            </div>
            <el-form label-width="100px" size="small" class="mon-form">
              <el-form-item label="SMS API URL">
                <el-input
                  v-model="channelForm.sms_api_url"
                  placeholder="短信服务 API 地址（预留）"
                />
              </el-form-item>
              <el-tooltip content="短信通知功能即将上线，敬请期待">
                <el-button size="small" type="primary" disabled :loading="savingChannel">
                  保存短信配置
                </el-button>
              </el-tooltip>
            </el-form>
          </div>
        </div>
      </div>

      <el-divider />

      <!-- 下半区：策略通知 — 通知配置绑定（Webhook / Email / Telegram） -->
      <div class="mon-notif-zone">
        <div class="mon-notif-zone__header">
          <h3><i class="ri-notification-3-line"></i> 策略通知配置</h3>
          <span class="mon-notif-zone__hint">绑定策略信号到通知渠道</span>
          <el-button type="primary" size="small" @click="openNtfConfigDialog">
            <i class="ri-add-line"></i> 新建
          </el-button>
        </div>

        <QuantEmptyState v-if="loadingNtfConfigs" type="loading" />

        <template v-else>
          <div class="mon-ntf-main">
            <!-- 左侧：配置列表 -->
            <div class="mon-ntf-list">
              <QuantEmptyState
                v-if="ntfConfigList.length === 0"
                type="no-data"
                title="暂无通知配置"
                icon="ri-notification-off-line"
              />
              <div v-else class="mon-ntf-cards">
                <div
                  v-for="cfg in ntfConfigList"
                  :key="cfg.id as string"
                  class="mon-ntf-card"
                  :class="{ 'is-active': selectedNtfConfigId === cfg.id }"
                  @click="selectNtfConfig(cfg)"
                >
                  <div class="mon-ntf-card__header">
                    <strong>{{ cfg.name || '未命名配置' }}</strong>
                    <el-tag size="small" :type="ntfChannelTagType(cfg.channel as string) as any">{{
                      ntfChannelLabel(cfg.channel as string)
                    }}</el-tag>
                  </div>
                  <div class="mon-ntf-card__meta">
                    <span>绑定策略: {{ cfg.bound_strategies?.length || 0 }}</span>
                  </div>
                </div>
              </div>
            </div>

            <!-- 右侧：配置详情/编辑 -->
            <div class="mon-ntf-detail">
              <template v-if="editingNtfConfig">
                <h3 class="mon-ntf-detail__title"><i class="ri-edit-line"></i> 配置详情</h3>
                <el-form :model="editingNtfConfig" label-width="100px" size="small">
                  <el-form-item label="配置名称">
                    <el-input v-model="editingNtfConfig.name" placeholder="配置名称" />
                  </el-form-item>
                  <el-form-item label="通知通道">
                    <el-select v-model="editingNtfConfig.channel" style="width: 100%">
                      <el-option label="Webhook" value="webhook" />
                      <el-option label="邮件" value="email" />
                      <el-option label="Telegram" value="telegram" />
                    </el-select>
                  </el-form-item>

                  <!-- Webhook 配置 -->
                  <template v-if="editingNtfConfig.channel === 'webhook'">
                    <el-form-item label="Webhook URL" required>
                      <el-input
                        v-model="editingNtfConfig.webhook_url"
                        placeholder="https://hooks.example.com/..."
                      />
                    </el-form-item>
                    <el-form-item>
                      <el-button size="small" :loading="testingNtf" @click="testNtfConfig">
                        <i class="ri-test-tube-line"></i> 测试
                      </el-button>
                    </el-form-item>
                  </template>

                  <!-- 邮件配置 -->
                  <template v-if="editingNtfConfig.channel === 'email'">
                    <el-form-item label="收件人" required>
                      <el-input
                        v-model="editingNtfConfig.recipients"
                        type="textarea"
                        :rows="2"
                        placeholder="每行一个邮箱地址"
                      />
                    </el-form-item>
                  </template>

                  <!-- Telegram 配置 -->
                  <template v-if="editingNtfConfig.channel === 'telegram'">
                    <el-form-item label="Bot Token" required>
                      <el-input
                        v-model="editingNtfConfig.bot_token"
                        placeholder="输入 Telegram Bot Token"
                      />
                    </el-form-item>
                    <el-form-item label="Chat ID" required>
                      <el-input v-model="editingNtfConfig.chat_id" placeholder="输入 Chat ID" />
                    </el-form-item>
                  </template>

                  <el-form-item>
                    <el-button type="primary" :loading="savingNtf" @click="saveNtfConfig"
                      >保存</el-button
                    >
                    <el-button
                      v-if="editingNtfConfig.id"
                      type="danger"
                      plain
                      @click="deleteNtfConfig(editingNtfConfig.id as string)"
                      >删除</el-button
                    >
                  </el-form-item>
                </el-form>
              </template>
              <div v-else class="mon-ntf-detail__empty">
                <i class="ri-cursor-line"></i>
                <p>选择左侧配置查看详情</p>
              </div>
            </div>
          </div>
        </template>

        <!-- 新建配置对话框 -->
        <el-dialog v-model="ntfConfigDialogVisible" title="新建通知配置" width="460px">
          <el-form :model="newNtfConfigForm" label-width="100px" size="default">
            <el-form-item label="名称" required>
              <el-input v-model="newNtfConfigForm.name" placeholder="配置名称" />
            </el-form-item>
            <el-form-item label="通道" required>
              <el-select v-model="newNtfConfigForm.channel" style="width: 100%">
                <el-option label="Webhook" value="webhook" />
                <el-option label="邮件" value="email" />
                <el-option label="Telegram" value="telegram" />
              </el-select>
            </el-form-item>
          </el-form>
          <template #footer>
            <el-button @click="ntfConfigDialogVisible = false">取消</el-button>
            <el-button type="primary" :loading="savingNtf" @click="submitNewNtfConfig"
              >创建</el-button
            >
          </template>
        </el-dialog>
      </div>
    </div>

    <!-- Tab: 信号日志 -->
    <div v-if="activeTab === 'signals'" class="mon-section glass-card">
      <div class="mon-section__header">
        <h2><i class="ri-signal-tower-line"></i> 信号日志</h2>
        <el-button size="small" @click="loadNtfSignals">
          <i class="ri-refresh-line"></i> 刷新
        </el-button>
      </div>

      <QuantEmptyState
        v-if="ntfSignalList.length === 0"
        type="no-data"
        title="暂无信号记录"
        icon="ri-signal-tower-line"
      />
      <el-table v-else :data="ntfSignalList" size="small" stripe>
        <el-table-column label="时间" min-width="140">
          <template #default="{ row }">{{ formatQuantTime(row.created_at as string) }}</template>
        </el-table-column>
        <el-table-column label="策略" min-width="100">
          <template #default="{ row }">{{ row.strategy_name || row.strategy_id || '-' }}</template>
        </el-table-column>
        <el-table-column label="信号" width="80">
          <template #default="{ row }">
            <el-tag :type="row.signal_type === 'buy' ? 'danger' : 'success'" size="small">
              {{ row.signal_type === 'buy' ? '买入' : '卖出' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="方向" width="70">
          <template #default="{ row }">{{ row.direction || '-' }}</template>
        </el-table-column>
        <el-table-column label="通知状态" width="90">
          <template #default="{ row }">
            <el-tag :type="row.notified ? 'success' : 'info'" size="small">
              {{ row.notified ? '已发送' : '未发送' }}
            </el-tag>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- Tab: 实时指标 -->
    <div v-if="activeTab === 'realtime'" class="mon-section glass-card">
      <div class="mon-section__header">
        <h2><i class="ri-line-chart-line"></i> 实时指标</h2>
        <div class="mon-actions" style="display: flex; gap: 12px; align-items: center">
          <el-button size="small" @click="loadRealtimeMetrics">
            <i class="ri-refresh-line"></i> 刷新
          </el-button>
          <el-switch v-model="autoRefresh" active-text="自动刷新(10s)" />
        </div>
      </div>
      <div class="mon-charts-grid">
        <div ref="cpuChartRef" class="mon-chart-box"></div>
        <div ref="memChartRef" class="mon-chart-box"></div>
        <div ref="diskChartRef" class="mon-chart-box"></div>
      </div>
    </div>

    <!-- Tab: 熔断器状态 (P4 新增) -->
    <div v-if="activeTab === 'breakers'" class="mon-section glass-card">
      <div class="mon-section__header">
        <h2><i class="ri-shield-flash-line"></i> 熔断器状态</h2>
        <div style="display: flex; gap: 12px; align-items: center">
          <el-tag :type="breakerOpenCount > 0 ? 'danger' : 'success'" size="small">
            {{ breakerOpenCount > 0 ? `${breakerOpenCount} 个已熔断` : '全部正常' }}
          </el-tag>
          <el-button size="small" @click="loadCircuitBreakers">
            <i class="ri-refresh-line"></i> 刷新
          </el-button>
        </div>
      </div>

      <QuantEmptyState v-if="breakerLoading" type="loading" />

      <QuantEmptyState
        v-else-if="breakers.length === 0"
        type="no-data"
        title="暂无熔断器数据"
        description="后端端点可能尚未就绪"
        icon="ri-information-line"
      />

      <div v-else class="mon-breaker-grid">
        <div
          v-for="breaker in breakers"
          :key="breaker.name"
          class="mon-breaker-card"
          :class="{
            'is-open': breaker.state === 'OPEN',
            'is-half-open': breaker.state === 'HALF_OPEN',
            'is-closed': breaker.state === 'CLOSED'
          }"
        >
          <div class="mon-breaker-card__header">
            <span class="mon-breaker-card__name">{{ breaker.name }}</span>
            <el-tag :type="breakerStateTagType(breaker.state)" size="small" effect="dark">
              {{ breakerStateLabel(breaker.state) }}
            </el-tag>
          </div>
          <div class="mon-breaker-card__stats">
            <div class="mon-breaker-stat">
              <span class="mon-breaker-stat__label">熔断次数</span>
              <strong class="mon-breaker-stat__value">{{ breaker.trip_count }}</strong>
            </div>
            <div class="mon-breaker-stat">
              <span class="mon-breaker-stat__label">拒绝次数</span>
              <strong class="mon-breaker-stat__value">{{ breaker.reject_count }}</strong>
            </div>
            <div class="mon-breaker-stat">
              <span class="mon-breaker-stat__label">失败计数</span>
              <strong
                class="mon-breaker-stat__value"
                :class="{ 'is-danger': breaker.failure_count > 0 }"
              >
                {{ breaker.failure_count }}
              </strong>
            </div>
            <div class="mon-breaker-stat">
              <span class="mon-breaker-stat__label">成功计数</span>
              <strong class="mon-breaker-stat__value">{{ breaker.success_count }}</strong>
            </div>
          </div>
          <div v-if="breaker.last_failure_time" class="mon-breaker-card__last-failure">
            <i class="ri-error-warning-line"></i>
            最近失败: {{ breaker.last_failure_time }}
          </div>
          <div class="mon-breaker-card__actions">
            <el-button
              v-if="breaker.state === 'CLOSED'"
              size="small"
              type="danger"
              plain
              @click="triggerBreaker(breaker.name)"
            >
              <i class="ri-shield-off-line"></i> 手动熔断
            </el-button>
            <el-button v-else size="small" type="success" plain @click="resetBreaker(breaker.name)">
              <i class="ri-shield-check-line"></i> 手动恢复
            </el-button>
          </div>
        </div>
      </div>
    </div>

    <!-- 新建/编辑规则对话框 -->
    <el-dialog
      v-model="ruleDialogVisible"
      :title="editingRule?.id ? '编辑告警规则' : '新建告警规则'"
      width="520px"
      class="mon-rule-dialog"
    >
      <el-form :model="ruleForm" label-width="90px" size="default" class="mon-form">
        <el-form-item label="规则名称" required>
          <el-input
            v-model="ruleForm.name"
            placeholder="如：最大回撤超标告警"
            maxlength="50"
            show-word-limit
          />
        </el-form-item>
        <el-form-item label="监控指标" required>
          <el-select v-model="ruleForm.metric" placeholder="选择指标" style="width: 100%">
            <el-option
              v-for="m in supportedMetrics"
              :key="m.key"
              :label="`${m.label} (${m.key})`"
              :value="m.key"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="触发条件" required>
          <div class="mon-condition-row">
            <el-select v-model="ruleForm.operator" style="width: 100px">
              <el-option v-for="op in OPERATORS" :key="op" :label="op" :value="op" />
            </el-select>
            <el-input-number v-model="ruleForm.threshold" :step="0.01" style="flex: 1" />
          </div>
        </el-form-item>
        <el-form-item label="检查频率">
          <el-radio-group v-model="ruleForm.frequency">
            <el-radio value="realtime">实时</el-radio>
            <el-radio value="daily">每日</el-radio>
            <el-radio value="weekly">每周</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="通知渠道">
          <el-checkbox-group v-model="ruleForm.channels">
            <el-checkbox value="email"><i class="ri-mail-line"></i> 邮件</el-checkbox>
            <el-checkbox value="wechat"><i class="ri-wechat-line"></i> 微信</el-checkbox>
            <el-checkbox value="sms"><i class="ri-message-3-line"></i> SMS</el-checkbox>
          </el-checkbox-group>
        </el-form-item>
        <el-form-item v-if="ruleForm.channels.includes('email')" label="邮件地址" required>
          <el-input
            v-model="ruleForm.channel_config.email"
            placeholder="请输入邮箱，如 alert@example.com"
          />
        </el-form-item>
        <el-form-item v-if="ruleForm.channels.includes('wechat')" label="微信通知" required>
          <el-input
            v-model="ruleForm.channel_config.wechat"
            placeholder="请输入企业微信 webhook 或接收标识"
          />
        </el-form-item>
        <el-form-item v-if="ruleForm.channels.includes('sms')" label="短信号码" required>
          <el-input
            v-model="ruleForm.channel_config.sms"
            placeholder="请输入手机号，如 13800000000"
          />
        </el-form-item>
        <el-form-item label="说明">
          <el-input
            v-model="ruleForm.description"
            type="textarea"
            :rows="2"
            placeholder="可选，描述此规则的用途"
            maxlength="200"
          />
        </el-form-item>
        <el-form-item label="启用状态">
          <el-switch v-model="ruleForm.enabled" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="ruleDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="savingRule" @click="saveRule">保存</el-button>
      </template>
    </el-dialog>

    <!-- 测试规则对话框 -->
    <el-dialog v-model="testDialogVisible" title="测试告警规则" width="420px">
      <div v-if="testingRule" class="mon-test-panel">
        <p
          >规则：<strong>{{ testingRule.name }}</strong></p
        >
        <p
          >条件：指标 <code>{{ testingRule.metric }}</code> {{ testingRule.operator }}
          {{ testingRule.threshold }}</p
        >
        <el-divider />
        <el-form label-width="80px">
          <el-form-item label="测试收件人">
            <el-input-number v-model="testValue" :step="0.01" style="width: 100%" />
          </el-form-item>
        </el-form>
        <div
          v-if="testResult !== null"
          class="mon-test-result"
          :class="testResult ? 'is-triggered' : 'is-normal'"
        >
          <i :class="testResult ? 'ri-alarm-warning-fill' : 'ri-checkbox-circle-fill'"></i>
          {{ testResult ? '告警会被触发' : '不会触发告警' }}
        </div>
      </div>
      <template #footer>
        <el-button @click="testDialogVisible = false">关闭</el-button>
        <el-button type="warning" :loading="testingLoading" @click="runTest">运行测试</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
  // @ts-nocheck
  import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
  import { ElMessage } from '@/utils/element'
  import { useMonitorRules } from './composables/useMonitorRules'
  import { useMonitorData } from './composables/useMonitorData'
  import { useMonitorRealtime } from './composables/useMonitorRealtime'
  import { useMonitorNotifications } from './composables/useMonitorNotifications'
  import {
    quantMonitorApi,
    type CircuitBreakerInfo,
    type CircuitBreakerState
  } from '@/api/quant/quant-monitor'
  import { formatQuantTime } from '../quant-common'
  import PageHeader from '../components/PageHeader.vue'
  import QuantEmptyState from '@/components/quant-analysis/QuantEmptyState.vue'

  defineOptions({ name: 'QuantMonitorAlerts' })

  // ── Tab（6 Tab，使用 PageHeader） ──
  type TabKey = 'rules' | 'history' | 'notifications' | 'signals' | 'realtime' | 'breakers'
  const tabs = [
    { key: 'rules', label: '告警规则', icon: 'ri-alarm-warning-line' },
    { key: 'history', label: '告警历史', icon: 'ri-history-line' },
    { key: 'notifications', label: '通知中心', icon: 'ri-notification-3-line' },
    { key: 'signals', label: '信号日志', icon: 'ri-signal-tower-line' },
    { key: 'realtime', label: '实时指标', icon: 'ri-line-chart-line' },
    { key: 'breakers', label: '熔断器', icon: 'ri-shield-flash-line' }
  ]
  const activeTab = ref<TabKey>('rules')
  const OPERATORS = ['<', '<=', '>', '>=', '==', '!=']

  // ── Monitor composables ──
  const _rules = useMonitorRules()
  const {
    rules,
    loadingRules,
    ruleDialogVisible,
    savingRule,
    editingRule,
    ruleForm,
    testDialogVisible,
    testingRule,
    testValue,
    testResult,
    testingLoading,
    loadRules,
    toggleRule,
    deleteRule,
    openCreateDialog,
    openEditDialog,
    openTestDialog,
    runTest
  } = _rules

  const _data = useMonitorData()
  const {
    history,
    supportedMetrics,
    quantSummary,
    loadingHistory,
    enabledCount,
    todayAlerts,
    channelSettings,
    loadingChannelSettings,
    savingChannel,
    testingChannel,
    channelForm,
    loadHistory,
    loadSupportedMetrics,
    loadQuantSummary,
    loadChannelSettings,
    saveChannelSettings,
    testChannelSettings,
    metricLabel,
    freqLabel,
    channelLabel,
    channelIcon
  } = _data

  const {
    cpuChartRef,
    memChartRef,
    diskChartRef,
    autoRefresh,
    loadRealtimeMetrics,
    startAutoRefresh,
    stopAutoRefresh,
    disposeCharts
  } = useMonitorRealtime()

  // ── 熔断器状态 (P4 新增) ──
  const breakers = ref<CircuitBreakerInfo[]>([])
  const breakerLoading = ref(false)

  const breakerOpenCount = computed(() => breakers.value.filter((b) => b.state === 'OPEN').length)

  function breakerStateTagType(
    state: CircuitBreakerState
  ): 'success' | 'warning' | 'danger' | 'info' {
    switch (state) {
      case 'CLOSED':
        return 'success'
      case 'HALF_OPEN':
        return 'warning'
      case 'OPEN':
        return 'danger'
      default:
        return 'info'
    }
  }

  function breakerStateLabel(state: CircuitBreakerState): string {
    switch (state) {
      case 'CLOSED':
        return '正常'
      case 'HALF_OPEN':
        return '半开'
      case 'OPEN':
        return '熔断'
      default:
        return state
    }
  }

  async function loadCircuitBreakers() {
    breakerLoading.value = true
    try {
      const res = await quantMonitorApi.circuitBreakers()
      breakers.value = res?.breakers ?? []
    } catch (err) {
      console.warn('[Monitor] 熔断器端点不可用:', err)
      breakers.value = []
    } finally {
      breakerLoading.value = false
    }
  }

  /** 手动触发熔断（P3-4 新增） */
  async function triggerBreaker(name: string) {
    try {
      const res = await fetch(
        `/api/v1/monitor/circuit-breaker/${encodeURIComponent(name)}/trigger`,
        {
          method: 'POST'
        }
      )
      if (res.ok) {
        ElMessage.success(`熔断器「${name}」已手动触发`)
        await loadCircuitBreakers()
      } else {
        ElMessage.warning('后端可能尚未支持手动熔断操作')
      }
    } catch (error: unknown) {
      console.error('[index->res] error:', error)
      ElMessage.warning('后端可能尚未支持手动熔断操作')
    }
  }

  /** 手动恢复熔断（P3-4 新增） */
  async function resetBreaker(name: string) {
    try {
      const res = await fetch(`/api/v1/monitor/circuit-breaker/${encodeURIComponent(name)}/reset`, {
        method: 'POST'
      })
      if (res.ok) {
        ElMessage.success(`熔断器「${name}」已手动恢复`)
        await loadCircuitBreakers()
      } else {
        ElMessage.warning('后端可能尚未支持手动恢复操作')
      }
    } catch (error: unknown) {
      console.error('[index->res] error:', error)
      ElMessage.warning('后端可能尚未支持手动恢复操作')
    }
  }

  // ── 通知配置 composable ──
  const _ntf = useMonitorNotifications()
  const {
    loadingNtfConfigs,
    savingNtf,
    testingNtf,
    ntfConfigList,
    ntfSignalList,
    selectedNtfConfigId,
    editingNtfConfig,
    ntfConfigDialogVisible,
    newNtfConfigForm,
    loadNtfConfigs,
    loadNtfSignals,
    selectNtfConfig,
    openNtfConfigDialog,
    submitNewNtfConfig,
    saveNtfConfig,
    deleteNtfConfig,
    testNtfConfig,
    ntfChannelTagType,
    ntfChannelLabel
  } = _ntf

  // ── PageHeader 统计 ──
  const monitorStats = computed(() => [
    { label: '规则总数', value: quantSummary?.alerts.rule_total ?? rules.length },
    { label: '已启用', value: enabledCount, tone: 'active' as const },
    { label: '今日触发', value: todayAlerts, tone: 'alert' as const },
    { label: '通知配置', value: ntfConfigList.length }
  ])

  // ── Wrapped actions ──
  async function saveRule() {
    await _rules.saveRule()
    await loadRules()
    await loadQuantSummary()
  }

  async function clearHistory() {
    await _rules.clearHistory()
    history.value = []
  }

  // ── Lifecycle ──
  onMounted(async () => {
    await Promise.all([
      loadRules(),
      loadSupportedMetrics(),
      loadQuantSummary(),
      loadChannelSettings(),
      loadNtfConfigs(),
      loadNtfSignals()
    ])
    // 不在 onMounted 加载实时指标（默认 Tab 不是 realtime，v-if 导致 DOM 不存在）
    startAutoRefresh(() => activeTab.value === 'realtime')
    await loadHistory()
  })

  // 切换到 realtime Tab 时加载图表；切换到 breakers Tab 时加载熔断器
  watch(activeTab, async (tab) => {
    if (tab === 'realtime') {
      await loadRealtimeMetrics()
    } else if (tab === 'breakers') {
      await loadCircuitBreakers()
    }
  })

  onUnmounted(() => {
    stopAutoRefresh()
    disposeCharts()
  })
</script>

<style lang="scss">
  @use '../quant-common' as *;
  @use './styles/rules';
  @use './styles/history';
  @use './styles/test';
  @use './styles/channels';
  @use './styles/responsive';

  /* 通知中心区域样式 */
  .mon-notif-zone {
    &__header {
      display: flex;
      gap: 8px;
      align-items: center;
      margin-bottom: 16px;

      h3 {
        display: flex;
        gap: 6px;
        align-items: center;
        font-size: 15px;
        font-weight: 600;
      }
    }

    &__hint {
      flex: 1;
      font-size: 12px;
      color: var(--quant-text-muted, var(--art-gray-700));
    }
  }

  .mon-ntf-main {
    display: grid;
    grid-template-columns: 320px 1fr;
    gap: 12px;
  }

  .mon-ntf-list {
    padding: 0;
  }

  .mon-ntf-cards {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .mon-ntf-card {
    padding: 12px;
    cursor: pointer;
    background: var(--quant-surface-1);
    border: 1px solid var(--quant-border-soft);
    border-radius: var(--radius-lg);
    transition: all 0.2s;

    &:hover {
      border-color: var(--el-color-primary, var(--art-primary));
    }

    &.is-active {
      border-color: var(--el-color-primary, var(--art-primary));
      box-shadow: 0 0 0 2px rgba(var(--quant-accent-rgb), 0.2);
    }

    &__header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 6px;
      font-size: 13px;
    }

    &__meta {
      font-size: 12px;
      color: var(--quant-text-muted, var(--art-gray-700));
    }
  }

  .mon-ntf-detail {
    padding: 16px;

    &__title {
      display: flex;
      gap: 6px;
      align-items: center;
      margin-bottom: 16px;
      font-size: 14px;
      font-weight: 600;
    }

    &__empty {
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      height: 200px;
      color: var(--quant-text-muted, var(--art-gray-700));

      i {
        margin-bottom: 8px;
        font-size: 32px;
        opacity: 0.4;
      }

      p {
        font-size: 13px;
      }
    }
  }

  @media (max-width: ($breakpoint-md - 1px)) {
    .mon-ntf-main {
      grid-template-columns: 1fr;
    }
  }

  // ── 熔断器样式 (P4 新增) ──
  .mon-breaker-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
    gap: 16px;
  }

  .mon-breaker-card {
    padding: 16px;
    background: var(--el-bg-color-page, var(--art-gray-200));
    border: 1px solid var(--el-border-color-lighter, var(--art-gray-400));
    border-radius: 8px;
    transition: all 0.3s;

    &.is-closed {
      border-left: 4px solid var(--el-color-success, var(--art-success));
    }

    &.is-half-open {
      border-left: 4px solid var(--el-color-warning, var(--art-warning));
    }

    &.is-open {
      background: var(--el-color-danger-light-9, var(--art-gray-100));
      border-left: 4px solid var(--el-color-danger, var(--art-error));
    }

    &__header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 12px;
    }

    &__name {
      font-size: 14px;
      font-weight: 600;
      text-transform: uppercase;
    }

    &__stats {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 8px;
    }

    &__last-failure {
      display: flex;
      gap: 4px;
      align-items: center;
      margin-top: 10px;
      font-size: 12px;
      color: var(--el-text-color-placeholder);
    }

    &__actions {
      display: flex;
      gap: 8px;
      justify-content: flex-end;
      padding-top: 10px;
      margin-top: 12px;
      border-top: 1px solid var(--el-border-color-lighter, var(--art-gray-400));
    }
  }

  .mon-breaker-stat {
    &__label {
      display: block;
      font-size: 12px;
      color: var(--el-text-color-secondary);
    }

    &__value {
      font-size: 18px;
      font-weight: 700;

      &.is-danger {
        color: var(--el-color-danger, var(--art-error));
      }
    }
  }
</style>
