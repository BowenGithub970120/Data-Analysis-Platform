<template>
  <el-dialog
    :model-value="modelValue"
    title="添加交易所账户"
    width="min(460px, calc(100vw - 32px))"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <el-form
      ref="formRef"
      :model="accountForm"
      :rules="accountRules"
      label-width="110px"
      size="default"
    >
      <el-form-item label="交易所" required prop="exchange_id">
        <el-select
          :model-value="accountForm.exchange_id"
          style="width: 100%"
          placeholder="选择交易所"
          @update:model-value="
            $emit('update:accountForm', { ...accountForm, exchange_id: $event as string })
          "
        >
          <el-option label="Binance" value="binance" />
          <el-option label="OKX" value="okx" />
          <el-option label="Bybit" value="bybit" />
          <el-option label="Bitget" value="bitget" />
        </el-select>
      </el-form-item>
      <el-form-item label="标签" prop="label">
        <el-input
          :model-value="accountForm.label"
          placeholder="如：主账户"
          @update:model-value="
            $emit('update:accountForm', { ...accountForm, label: $event as string })
          "
        />
      </el-form-item>
      <el-form-item label="API Key" required prop="api_key">
        <el-input
          :model-value="accountForm.api_key"
          placeholder="输入 API Key"
          @update:model-value="
            $emit('update:accountForm', { ...accountForm, api_key: $event as string })
          "
        />
      </el-form-item>
      <el-form-item label="Secret" required prop="secret">
        <el-input
          :model-value="accountForm.secret"
          type="password"
          show-password
          placeholder="输入 API Secret"
          @update:model-value="
            $emit('update:accountForm', { ...accountForm, secret: $event as string })
          "
        />
      </el-form-item>
      <el-form-item label="Passphrase">
        <el-input
          :model-value="accountForm.passphrase"
          type="password"
          show-password
          placeholder="OKX 等需要"
          @update:model-value="
            $emit('update:accountForm', { ...accountForm, passphrase: $event as string })
          "
        />
      </el-form-item>
      <el-form-item label="测试网">
        <el-switch
          :model-value="accountForm.is_testnet"
          @update:model-value="
            $emit('update:accountForm', { ...accountForm, is_testnet: $event as boolean })
          "
        />
        <span class="lt-hint">默认测试网；关闭即实盘账户</span>
      </el-form-item>

      <!-- ADR-056：实盘账户限额必填，缺失则下单一律被拒 -->
      <template v-if="!accountForm.is_testnet">
        <el-form-item label="单笔限额" required prop="max_order_amount">
          <el-input-number
            :model-value="accountForm.max_order_amount"
            :step="100"
            :min="0"
            style="width: 100%"
            @update:model-value="
              $emit('update:accountForm', { ...accountForm, max_order_amount: $event as number })
            "
          />
        </el-form-item>
        <el-form-item label="日累计限额" required prop="max_daily_amount">
          <el-input-number
            :model-value="accountForm.max_daily_amount"
            :step="1000"
            :min="0"
            style="width: 100%"
            @update:model-value="
              $emit('update:accountForm', { ...accountForm, max_daily_amount: $event as number })
            "
          />
        </el-form-item>
        <el-alert
          type="warning"
          :closable="false"
          show-icon
          title="实盘账户：限额为必填项，未配置将拒绝一切下单；下单还需在请求中显式确认（live_ack）。"
        />
      </template>
    </el-form>
    <template #footer>
      <el-button @click="$emit('update:modelValue', false)">取消</el-button>
      <el-button type="primary" :loading="saving" @click="requestSubmit">添加</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
  import { ref, computed } from 'vue'
  import type { FormInstance, FormRules } from 'element-plus'
  import { required, positiveNumber } from '@/views/quant-analysis/form-rules'

  const formRef = ref<FormInstance>()
  // 测试网可不填限额；关闭「测试网」即实盘账户，限额必须大于 0（ADR-056）
  const accountRules = computed<FormRules>(() => ({
    exchange_id: [required('请选择交易所', 'change')],
    label: [required('请输入账户标签')],
    api_key: [required('请输入 API Key')],
    secret: [required('请输入 API Secret')],
    max_order_amount: props.accountForm.is_testnet ? [] : positiveNumber('单笔限额'),
    max_daily_amount: props.accountForm.is_testnet ? [] : positiveNumber('日累计限额')
  }))

  async function requestSubmit() {
    const valid = await formRef.value?.validate().catch(() => false)
    if (!valid) return
    emit('submit')
  }
  interface AccountForm {
    exchange_id: string
    label: string
    api_key: string
    secret: string
    passphrase: string
    is_testnet: boolean
    max_order_amount: number
    max_daily_amount: number
  }

  const props = defineProps<{
    modelValue: boolean
    accountForm: AccountForm
    saving: boolean
  }>()

  const emit = defineEmits<{
    'update:modelValue': [value: boolean]
    'update:accountForm': [form: AccountForm]
    submit: []
  }>()
</script>

<style scoped lang="scss">
  .lt-hint {
    margin-left: 10px;
    font-size: 12px;
    color: var(--quant-text-muted, var(--art-gray-600));
  }
</style>
