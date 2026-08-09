<template>
  <el-dialog
    :model-value="modelValue"
    title="添加交易所账户"
    width="460px"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <el-form :model="accountForm" label-width="100px" size="default">
      <el-form-item label="交易所" required>
        <el-select
          :model-value="accountForm.exchange"
          style="width: 100%"
          placeholder="选择交易所"
          @update:model-value="
            $emit('update:accountForm', { ...accountForm, exchange: $event as string })
          "
        >
          <el-option label="Binance" value="binance" />
          <el-option label="OKX" value="okx" />
          <el-option label="Bybit" value="bybit" />
          <el-option label="Gate.io" value="gate" />
        </el-select>
      </el-form-item>
      <el-form-item label="标签">
        <el-input
          :model-value="accountForm.label"
          placeholder="如：主账户"
          @update:model-value="
            $emit('update:accountForm', { ...accountForm, label: $event as string })
          "
        />
      </el-form-item>
      <el-form-item label="API Key" required>
        <el-input
          :model-value="accountForm.api_key"
          placeholder="输入 API Key"
          @update:model-value="
            $emit('update:accountForm', { ...accountForm, api_key: $event as string })
          "
        />
      </el-form-item>
      <el-form-item label="Secret" required>
        <el-input
          :model-value="accountForm.api_secret"
          type="password"
          show-password
          placeholder="输入 API Secret"
          @update:model-value="
            $emit('update:accountForm', { ...accountForm, api_secret: $event as string })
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
          :model-value="accountForm.testnet"
          @update:model-value="
            $emit('update:accountForm', { ...accountForm, testnet: $event as boolean })
          "
        />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="$emit('update:modelValue', false)">取消</el-button>
      <el-button type="primary" :loading="saving" @click="$emit('submit')">添加</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
  defineProps<{
    modelValue: boolean
    accountForm: {
      exchange: string
      label: string
      api_key: string
      api_secret: string
      passphrase: string
      testnet: boolean
    }
    saving: boolean
  }>()

  defineEmits<{
    'update:modelValue': [value: boolean]
    'update:accountForm': [
      form: {
        exchange: string
        label: string
        api_key: string
        api_secret: string
        passphrase: string
        testnet: boolean
      }
    ]
    submit: []
  }>()
</script>
