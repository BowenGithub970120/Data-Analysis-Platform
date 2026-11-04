<template>
  <div class="mon-section glass-card">
    <!-- 上半区：通知渠道设置 -->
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
              <el-input v-model="localChannelForm.smtp_host" placeholder="smtp.qq.com" />
            </el-form-item>
            <el-form-item label="端口">
              <el-input-number v-model="localChannelForm.smtp_port" :min="1" :max="65535" />
            </el-form-item>
            <el-form-item label="用户名">
              <el-input v-model="localChannelForm.smtp_user" placeholder="your@email.com" />
            </el-form-item>
            <el-form-item label="授权码">
              <el-input
                v-model="localChannelForm.smtp_pass"
                type="password"
                show-password
                :placeholder="
                  channelSettings?.smtp_pass_set ? '已设置，留空保持不变' : '请输入SMTP授权码'
                "
              />
            </el-form-item>
            <el-form-item label="发件人">
              <el-input v-model="localChannelForm.smtp_from" placeholder="留空则使用用户名" />
            </el-form-item>
            <el-button
              size="small"
              type="primary"
              :loading="savingChannel"
              @click="$emit('save-channel-settings', 'email', { ...localChannelForm })"
            >
              保存邮件配置
            </el-button>
            <el-button
              size="small"
              :loading="testingChannel === 'email'"
              @click="$emit('test-channel-settings', 'email')"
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
                v-model="localChannelForm.wechat_webhook"
                placeholder="请输入企业微信 Webhook 地址"
              />
            </el-form-item>
            <el-button
              size="small"
              type="primary"
              :loading="savingChannel"
              @click="$emit('save-channel-settings', 'wechat', { ...localChannelForm })"
            >
              保存微信配置
            </el-button>
            <el-button
              size="small"
              :loading="testingChannel === 'wechat'"
              @click="$emit('test-channel-settings', 'wechat')"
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
                v-model="localChannelForm.sms_api_url"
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

    <!-- 下半区：策略通知配置 -->
    <div class="mon-notif-zone">
      <div class="mon-notif-zone__header">
        <h3><i class="ri-notification-3-line"></i> 策略通知配置</h3>
        <span class="mon-notif-zone__hint">绑定策略信号到通知渠道</span>
        <AuthButton
          explain
          type="primary"
          size="small"
          action="add"
          @click="$emit('open-ntf-config-dialog')"
        >
          <i class="ri-add-line"></i> 新建
        </AuthButton>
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
                @click="$emit('select-ntf-config', cfg)"
              >
                <div class="mon-ntf-card__header">
                  <strong>{{ cfg.name || '未命名配置' }}</strong>
                  <el-tag size="small" :type="ntfChannelTagType(cfg.channel as string) as any">{{
                    ntfChannelLabel(cfg.channel as string)
                  }}</el-tag>
                </div>
                <div class="mon-ntf-card__meta">
                  <span>绑定策略: {{ (cfg.bound_strategies as unknown[])?.length || 0 }}</span>
                </div>
              </div>
            </div>
          </div>

          <!-- 右侧：配置详情/编辑 -->
          <div class="mon-ntf-detail">
            <template v-if="editingNtfConfig">
              <h3 class="mon-ntf-detail__title"><i class="ri-edit-line"></i> 配置详情</h3>
              <el-form :model="localEditingNtfConfig" label-width="100px" size="small">
                <el-form-item label="配置名称">
                  <el-input v-model="localEditingNtfConfig.name" placeholder="配置名称" />
                </el-form-item>
                <el-form-item label="通知通道">
                  <el-select v-model="localEditingNtfConfig.channel" style="width: 100%">
                    <el-option label="Webhook" value="webhook" />
                    <el-option label="邮件" value="email" />
                    <el-option label="Telegram" value="telegram" />
                  </el-select>
                </el-form-item>

                <template v-if="localEditingNtfConfig.channel === 'webhook'">
                  <el-form-item label="Webhook URL" required>
                    <el-input
                      v-model="localEditingNtfConfig.webhook_url"
                      placeholder="https://hooks.example.com/..."
                    />
                  </el-form-item>
                  <el-form-item>
                    <el-button size="small" :loading="testingNtf" @click="$emit('test-ntf-config')">
                      <i class="ri-test-tube-line"></i> 测试
                    </el-button>
                  </el-form-item>
                </template>

                <template v-if="localEditingNtfConfig.channel === 'email'">
                  <el-form-item label="收件人" required>
                    <el-input
                      v-model="localEditingNtfConfig.recipients"
                      type="textarea"
                      :rows="2"
                      placeholder="每行一个邮箱地址"
                    />
                  </el-form-item>
                </template>

                <template v-if="localEditingNtfConfig.channel === 'telegram'">
                  <el-form-item label="Bot Token" required>
                    <el-input
                      v-model="localEditingNtfConfig.bot_token"
                      placeholder="输入 Telegram Bot Token"
                    />
                  </el-form-item>
                  <el-form-item label="Chat ID" required>
                    <el-input v-model="localEditingNtfConfig.chat_id" placeholder="输入 Chat ID" />
                  </el-form-item>
                </template>

                <el-form-item>
                  <el-button
                    type="primary"
                    :loading="savingNtf"
                    @click="$emit('save-ntf-config', { ...localEditingNtfConfig })"
                    >保存</el-button
                  >
                  <el-button
                    v-if="localEditingNtfConfig.id"
                    type="danger"
                    plain
                    @click="$emit('delete-ntf-config', localEditingNtfConfig.id as string)"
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
      <el-dialog
        :model-value="ntfConfigDialogVisible"
        title="新建通知配置"
        width="min(460px, calc(100vw - 32px))"
        @update:model-value="$emit('update:ntfConfigDialogVisible', $event)"
      >
        <el-form :model="localNewNtfConfigForm" label-width="100px" size="default">
          <el-form-item label="名称" required>
            <el-input v-model="localNewNtfConfigForm.name" placeholder="配置名称" />
          </el-form-item>
          <el-form-item label="通道" required>
            <el-select v-model="localNewNtfConfigForm.channel" style="width: 100%">
              <el-option label="Webhook" value="webhook" />
              <el-option label="邮件" value="email" />
              <el-option label="Telegram" value="telegram" />
            </el-select>
          </el-form-item>
        </el-form>
        <template #footer>
          <el-button @click="$emit('update:ntfConfigDialogVisible', false)">取消</el-button>
          <el-button
            type="primary"
            :loading="savingNtf"
            @click="$emit('submit-new-ntf-config', { ...localNewNtfConfigForm })"
            >创建</el-button
          >
        </template>
      </el-dialog>
    </div>
  </div>
</template>

<script setup lang="ts">
  import QuantEmptyState from '@/components/quant-analysis/QuantEmptyState.vue'

  interface Props {
    loadingChannelSettings: boolean
    channelSettings: Record<string, unknown> | null
    savingChannel: boolean
    testingChannel: string | null
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    channelForm: any
    loadingNtfConfigs: boolean
    savingNtf: boolean
    testingNtf: boolean
    ntfConfigList: Record<string, unknown>[]
    selectedNtfConfigId: unknown
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    editingNtfConfig: any
    ntfConfigDialogVisible: boolean
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    newNtfConfigForm: any
    ntfChannelTagType: (ch: string) => string
    ntfChannelLabel: (ch: string) => string
  }

  import { reactive, watch } from 'vue'

  const props = defineProps<Props>()

  const _emit = defineEmits<{
    'save-channel-settings': [channel: string, form: Record<string, unknown>]
    'test-channel-settings': [channel: 'email' | 'wechat' | 'sms']
    'select-ntf-config': [cfg: Record<string, unknown>]
    'open-ntf-config-dialog': []
    'submit-new-ntf-config': [form: Record<string, unknown>]
    'save-ntf-config': [form: Record<string, unknown>]
    'delete-ntf-config': [id: string]
    'test-ntf-config': []
    'update:ntfConfigDialogVisible': [value: boolean]
  }>()

  // channelForm prop 只读：本地可编辑副本，父级变更时同步（vue/no-mutating-props 修复）
  const localChannelForm = reactive({ ...(props.channelForm ?? {}) })
  watch(
    () => props.channelForm,
    (v) => Object.assign(localChannelForm, v ?? {}),
    { deep: true }
  )

  // 编辑/新建通知配置：本地可编辑副本（vue/no-mutating-props 修复）
  const localEditingNtfConfig = reactive({ ...(props.editingNtfConfig ?? {}) })
  watch(
    () => props.editingNtfConfig,
    (v) => Object.assign(localEditingNtfConfig, v ?? {}),
    { deep: true }
  )
  const localNewNtfConfigForm = reactive({ ...(props.newNtfConfigForm ?? {}) })
  watch(
    () => props.newNtfConfigForm,
    (v) => Object.assign(localNewNtfConfigForm, v ?? {}),
    { deep: true }
  )
</script>
