<template>
  <el-dialog
    :model-value="ruleDialogVisible"
    :title="editingRule?.id ? '编辑告警规则' : '新建告警规则'"
    width="min(520px, calc(100vw - 32px))"
    class="mon-rule-dialog"
    @update:model-value="$emit('update:ruleDialogVisible', $event)"
  >
    <el-form
      ref="formRef"
      :model="localRuleForm"
      :rules="ruleFormRules"
      label-width="90px"
      size="default"
      class="mon-form"
    >
      <el-form-item label="规则名称" required prop="name">
        <el-input
          v-model="localRuleForm.name"
          placeholder="如：最大回撤超标告警"
          maxlength="50"
          show-word-limit
        />
      </el-form-item>
      <el-form-item label="监控指标" required prop="metric">
        <el-select v-model="localRuleForm.metric" placeholder="选择指标" style="width: 100%">
          <el-option
            v-for="m in supportedMetrics"
            :key="m.key"
            :label="`${m.label} (${m.key})`"
            :value="m.key"
          />
        </el-select>
      </el-form-item>
      <el-form-item label="触发条件" required prop="threshold">
        <div class="mon-condition-row">
          <el-select v-model="localRuleForm.operator" style="width: 100px">
            <el-option v-for="op in operators" :key="op" :label="op" :value="op" />
          </el-select>
          <el-input-number v-model="localRuleForm.threshold" :step="0.01" style="flex: 1" />
        </div>
      </el-form-item>
      <el-form-item label="检查频率">
        <el-radio-group v-model="localRuleForm.frequency">
          <el-radio value="realtime">实时</el-radio>
          <el-radio value="daily">每日</el-radio>
          <el-radio value="weekly">每周</el-radio>
        </el-radio-group>
      </el-form-item>
      <el-form-item label="通知渠道">
        <el-checkbox-group v-model="localRuleForm.channels">
          <el-checkbox value="email"><i class="ri-mail-line"></i> 邮件</el-checkbox>
          <el-checkbox value="wechat"><i class="ri-wechat-line"></i> 微信</el-checkbox>
          <el-checkbox value="sms"><i class="ri-message-3-line"></i> SMS</el-checkbox>
        </el-checkbox-group>
      </el-form-item>
      <el-form-item
        v-if="localRuleForm.channels.includes('email')"
        label="邮件地址"
        required
        prop="channel_config.email"
      >
        <el-input
          v-model="localRuleForm.channel_config.email"
          placeholder="请输入邮箱，如 alert@example.com"
        />
      </el-form-item>
      <el-form-item
        v-if="localRuleForm.channels.includes('wechat')"
        label="微信通知"
        required
        prop="channel_config.wechat"
      >
        <el-input
          v-model="localRuleForm.channel_config.wechat"
          placeholder="请输入企业微信 webhook 或接收标识"
        />
      </el-form-item>
      <el-form-item
        v-if="localRuleForm.channels.includes('sms')"
        label="短信号码"
        required
        prop="channel_config.sms"
      >
        <el-input
          v-model="localRuleForm.channel_config.sms"
          placeholder="请输入手机号，如 13800000000"
        />
      </el-form-item>
      <el-form-item label="说明">
        <el-input
          v-model="localRuleForm.description"
          type="textarea"
          :rows="2"
          placeholder="可选，描述此规则的用途"
          maxlength="200"
        />
      </el-form-item>
      <el-form-item label="启用状态">
        <el-switch v-model="localRuleForm.enabled" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="$emit('update:ruleDialogVisible', false)">取消</el-button>
      <el-button type="primary" :loading="savingRule" @click="handleSave">保存</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
  import { ref, computed } from 'vue'
  import type { FormInstance, FormRules } from 'element-plus'
  import { required, EMAIL_RULES, PHONE_RULES } from '@/views/quant-analysis/form-rules'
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

  import { reactive, watch } from 'vue'

  const props = defineProps<Props>()

  const emit = defineEmits<{
    'update:ruleDialogVisible': [value: boolean]
    save: [form: Record<string, unknown>]
  }>()

  // ruleForm prop 只读：本地可编辑副本，父级变更时同步（vue/no-mutating-props 修复）
  const localRuleForm = reactive({ ...props.ruleForm })
  watch(
    () => props.ruleForm,
    (v) => Object.assign(localRuleForm, v ?? {}),
    { deep: true }
  )

  const formRef = ref<FormInstance>()
  const ruleFormRules = computed<FormRules>(() => {
    const channels: string[] = Array.isArray(localRuleForm.channels) ? localRuleForm.channels : []
    return {
      name: [required('请输入规则名称')],
      metric: [required('请选择监控指标', 'change')],
      threshold: [
        { required: true, message: '请输入触发阈值', trigger: 'change' },
        { type: 'number', message: '阈值必须为数字', trigger: 'change' }
      ],
      'channel_config.email': channels.includes('email') ? EMAIL_RULES : [],
      'channel_config.wechat': channels.includes('wechat')
        ? [required('请输入企业微信 webhook 或接收标识')]
        : [],
      'channel_config.sms': channels.includes('sms') ? PHONE_RULES : []
    }
  })

  async function handleSave() {
    const valid = await formRef.value?.validate().catch(() => false)
    if (!valid) return
    emit('save', { ...localRuleForm })
  }
</script>
