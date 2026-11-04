<template>
  <el-dialog
    :model-value="modelValue"
    title="连接交易网关"
    width="min(480px, calc(100vw - 32px))"
    :close-on-click-modal="false"
    @update:model-value="$emit('update:modelValue', $event)"
    @closed="$emit('exchangeChange')"
  >
    <el-form ref="formRef" :model="connectForm" :rules="connectRules" label-width="100px">
      <el-form-item label="交易所" prop="exchange_type">
        <el-select
          :model-value="connectForm.exchange_type"
          placeholder="选择交易所"
          style="width: 100%"
          @update:model-value="
            $emit('update:connectForm', { ...connectForm, exchange_type: $event as string })
          "
          @change="$emit('exchangeChange')"
        >
          <el-option label="QMT (宽睿)" value="QMT" />
          <el-option label="XTQuant (迅投)" value="XTQUANT" />
          <el-option label="CTP (期货)" value="CTP" />
          <el-option label="IB Web (盈透)" value="IB_WEB" />
          <el-option label="Binance (币安)" value="BINANCE" />
          <el-option label="OKX" value="OKX" />
        </el-select>
      </el-form-item>
      <el-form-item
        v-if="connectForm.exchange_type === 'QMT' || connectForm.exchange_type === 'XTQUANT'"
        label="QMT 路径"
      >
        <el-input
          :model-value="connectForm.credentials.qmt_path"
          placeholder="QMT 客户端路径（可选）"
          @update:model-value="
            $emit('update:connectForm', {
              ...connectForm,
              credentials: { ...connectForm.credentials, qmt_path: $event as string }
            })
          "
        />
      </el-form-item>
      <el-form-item
        v-if="connectForm.exchange_type === 'QMT' || connectForm.exchange_type === 'XTQUANT'"
        label="账户 ID"
        prop="credentials.account_id"
      >
        <el-input
          :model-value="connectForm.credentials.account_id"
          placeholder="交易账户 ID"
          @update:model-value="
            $emit('update:connectForm', {
              ...connectForm,
              credentials: { ...connectForm.credentials, account_id: $event as string }
            })
          "
        />
      </el-form-item>
      <el-form-item
        v-if="connectForm.exchange_type === 'BINANCE' || connectForm.exchange_type === 'OKX'"
        label="API Key"
        prop="credentials.api_key"
      >
        <el-input
          :model-value="connectForm.credentials.api_key"
          placeholder="API Key"
          @update:model-value="
            $emit('update:connectForm', {
              ...connectForm,
              credentials: { ...connectForm.credentials, api_key: $event as string }
            })
          "
        />
      </el-form-item>
      <el-form-item
        v-if="connectForm.exchange_type === 'BINANCE' || connectForm.exchange_type === 'OKX'"
        label="Secret"
        prop="credentials.api_secret"
      >
        <el-input
          :model-value="connectForm.credentials.api_secret"
          type="password"
          placeholder="API Secret"
          show-password
          @update:model-value="
            $emit('update:connectForm', {
              ...connectForm,
              credentials: { ...connectForm.credentials, api_secret: $event as string }
            })
          "
        />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="$emit('update:modelValue', false)">取消</el-button>
      <el-button
        type="primary"
        :loading="connecting"
        :disabled="!connectForm.exchange_type"
        @click="requestConnect"
      >
        连接
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
  import { ref, computed } from 'vue'
  import type { FormInstance, FormRules } from 'element-plus'
  import { required } from '@/views/quant-analysis/form-rules'

  const formRef = ref<FormInstance>()
  // 不同网关要求不同凭证：QMT 要账户 ID，BINANCE/OKX 要 API Key + Secret
  const connectRules = computed<FormRules>(() => {
    const type = props.connectForm.exchange_type
    const needsApi = type === 'BINANCE' || type === 'OKX'
    const needsQmt = type === 'QMT' || type === 'XTQUANT'
    return {
      exchange_type: [required('请选择交易所', 'change')],
      'credentials.api_key': needsApi ? [required('请输入 API Key')] : [],
      'credentials.api_secret': needsApi ? [required('请输入 API Secret')] : [],
      'credentials.account_id': needsQmt ? [required('请输入交易账户 ID')] : []
    }
  })

  async function requestConnect() {
    const valid = await formRef.value?.validate().catch(() => false)
    if (!valid) return
    emit('connect')
  }
  const props = defineProps<{
    modelValue: boolean
    connectForm: { exchange_type: string; credentials: Record<string, string> }
    connecting: boolean
  }>()

  const emit = defineEmits<{
    'update:modelValue': [value: boolean]
    'update:connectForm': [form: { exchange_type: string; credentials: Record<string, string> }]
    exchangeChange: []
    connect: []
  }>()
</script>
