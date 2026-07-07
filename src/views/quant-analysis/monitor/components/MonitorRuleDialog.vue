<template>
  <el-dialog
    :model-value="ruleDialogVisible"
    :title="editingRule?.id ? '编辑告警规则' : '新建告警规则'"
    width="520px"
    class="mon-rule-dialog"
    @update:model-value="$emit('update:ruleDialogVisible', $event)"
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
            <el-option v-for="op in operators" :key="op" :label="op" :value="op" />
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
      <el-button @click="$emit('update:ruleDialogVisible', false)">取消</el-button>
      <el-button type="primary" :loading="savingRule" @click="$emit('save')">保存</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
  interface MetricItem {
    key: string
    label: string
  }

  interface Props {
    ruleDialogVisible: boolean
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    editingRule: any
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    ruleForm: any
    savingRule: boolean
    supportedMetrics: MetricItem[]
    operators: string[]
  }

  defineProps<Props>()

  defineEmits<{
    'update:ruleDialogVisible': [value: boolean]
    save: []
  }>()
</script>
