<template>
  <el-form :model="localParams" label-width="140px" class="param-form">
    <el-row :gutter="20">
      <el-col :span="12">
        <el-form-item label="预付款天数">
          <el-input-number
            v-model="localParams.advancePaymentDays"
            :min="0"
            :precision="0"
            @change="onChange"
          />
        </el-form-item>
      </el-col>
      <el-col :span="12">
        <el-form-item label="尾款天数">
          <el-input-number
            v-model="localParams.finalPaymentDays"
            :min="0"
            :precision="0"
            @change="onChange"
          />
        </el-form-item>
      </el-col>
    </el-row>
    <el-row :gutter="20">
      <el-col :span="12">
        <el-form-item label="税金天数">
          <el-input-number
            v-model="localParams.taxDays"
            :min="0"
            :precision="0"
            @change="onChange"
          />
        </el-form-item>
      </el-col>
      <el-col :span="12">
        <el-form-item label="仓储天数">
          <el-input-number
            v-model="localParams.storageDays"
            :min="0"
            :precision="0"
            @change="onChange"
          />
        </el-form-item>
      </el-col>
    </el-row>
    <el-row :gutter="20">
      <el-col :span="12">
        <el-form-item label="分红比例">
          <el-input-number
            v-model="localParams.dividendRatio"
            :min="0"
            :max="1"
            :precision="4"
            :step="0.01"
            @change="onChange"
          />
        </el-form-item>
      </el-col>
      <el-col :span="12">
        <el-form-item label="联营费率">
          <el-input-number
            v-model="localParams.jointVentureRate"
            :min="0"
            :max="1"
            :precision="4"
            :step="0.001"
            @change="onChange"
          />
        </el-form-item>
      </el-col>
    </el-row>
    <el-row :gutter="20">
      <el-col :span="12">
        <el-form-item label="委托业务考核费率">
          <el-input-number
            v-model="localParams.entrustedRate"
            :min="0"
            :max="1"
            :precision="4"
            :step="0.001"
            @change="onChange"
          />
        </el-form-item>
      </el-col>
      <el-col :span="12">
        <el-form-item label="联营保证金比例">
          <el-input-number
            v-model="localParams.jointMarginRatio"
            :min="0"
            :max="1"
            :precision="4"
            :step="0.01"
            @change="onChange"
          />
        </el-form-item>
      </el-col>
    </el-row>
    <el-row :gutter="20">
      <el-col :span="12">
        <el-form-item label="委托保证金比例">
          <el-input-number
            v-model="localParams.entrustedMarginRatio"
            :min="0"
            :max="1"
            :precision="4"
            :step="0.01"
            @change="onChange"
          />
        </el-form-item>
      </el-col>
      <el-col :span="12">
        <el-form-item label="供应商预付比例">
          <el-input-number
            v-model="localParams.supplierAdvanceRatio"
            :min="0"
            :max="1"
            :precision="4"
            :step="0.01"
            @change="onChange"
          />
        </el-form-item>
      </el-col>
    </el-row>
    <el-row :gutter="20">
      <el-col :span="12">
        <el-form-item label="关税增值税比例">
          <el-input-number
            v-model="localParams.taxRate"
            :min="0"
            :max="1"
            :precision="4"
            :step="0.01"
            @change="onChange"
          />
        </el-form-item>
      </el-col>
      <el-col :span="12">
        <el-form-item label="清关仓储利润">
          <el-input-number
            v-model="localParams.customsStorageProfit"
            :min="0"
            :precision="2"
            :step="1000"
            @change="onChange"
          />
        </el-form-item>
      </el-col>
    </el-row>
  </el-form>
</template>

<script setup lang="ts">
  import { reactive, watch } from 'vue'
  import type { BreakEvenBaseParams } from '../utils/calculations/types'

  const props = defineProps<{
    modelValue: BreakEvenBaseParams
  }>()

  const emit = defineEmits<{
    (e: 'update:modelValue', value: BreakEvenBaseParams): void
    (e: 'calculate'): void
  }>()

  const localParams = reactive<BreakEvenBaseParams>({ ...props.modelValue })

  watch(
    () => props.modelValue,
    (val) => {
      Object.assign(localParams, val)
    },
    { deep: true }
  )

  function onChange() {
    emit('update:modelValue', { ...localParams })
    emit('calculate')
  }
</script>
