<template>
  <el-dialog
    :model-value="modelValue"
    title="连接交易网关"
    width="480px"
    :close-on-click-modal="false"
    @update:model-value="$emit('update:modelValue', $event)"
    @closed="$emit('exchangeChange')"
  >
    <el-form label-width="100px">
      <el-form-item label="交易所">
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
        @click="$emit('connect')"
      >
        连接
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
  defineProps<{
    modelValue: boolean
    connectForm: { exchange_type: string; credentials: Record<string, string> }
    connecting: boolean
  }>()

  defineEmits<{
    'update:modelValue': [value: boolean]
    'update:connectForm': [form: { exchange_type: string; credentials: Record<string, string> }]
    exchangeChange: []
    connect: []
  }>()
</script>
