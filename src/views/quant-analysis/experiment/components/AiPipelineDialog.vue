<template>
  <el-dialog
    :model-value="visible"
    title="AI Pipeline 策略优化"
    width="min(520px, calc(100vw - 32px))"
    @update:model-value="(v) => $emit('update:visible', v)"
  >
    <el-form :model="form" label-width="100px" size="default">
      <el-form-item label="运行模式">
        <el-radio-group v-model="localForm.mode">
          <el-radio value="ai_pipeline">AI Pipeline</el-radio>
          <el-radio value="evolution">策略进化</el-radio>
        </el-radio-group>
      </el-form-item>
      <el-form-item label="策略 ID" required>
        <el-input v-model="localForm.strategy_id" placeholder="输入策略 ID" />
      </el-form-item>
      <el-form-item label="优化目标">
        <el-select v-model="localForm.objective" style="width: 100%">
          <el-option label="总收益" value="total_return" />
          <el-option label="夏普比率" value="sharpe_ratio" />
          <el-option label="综合评分" value="score" />
        </el-select>
      </el-form-item>
      <el-form-item label="最大轮次">
        <el-input-number v-model="localForm.max_rounds" :min="1" :max="50" />
      </el-form-item>
      <el-form-item label="初始参数">
        <el-input
          v-model="localForm.initial_params"
          type="textarea"
          :rows="2"
          placeholder='如 {"period": 20}'
        />
      </el-form-item>
      <template v-if="localForm.mode === 'evolution'">
        <el-divider content-position="left">进化参数</el-divider>
        <el-form-item label="种群大小">
          <el-input-number v-model="localForm.population_size" :min="5" :max="100" />
        </el-form-item>
        <el-form-item label="变异率">
          <el-input-number
            v-model="localForm.mutation_rate"
            :min="0"
            :max="1"
            :step="0.01"
            :precision="2"
          />
        </el-form-item>
        <el-form-item label="进化代数">
          <el-input-number v-model="localForm.generations" :min="1" :max="100" />
        </el-form-item>
      </template>
    </el-form>
    <template #footer>
      <el-button @click="$emit('update:visible', false)">取消</el-button>
      <el-button type="primary" :loading="submitting" @click="handleSubmit">启动优化</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
  interface AiPipelineForm {
    strategy_id: string
    objective: string
    max_rounds: number
    initial_params: string
    mode: 'ai_pipeline' | 'evolution'
    population_size: number
    mutation_rate: number
    generations: number
  }

  import { reactive, watch } from 'vue'

  const props = defineProps<{
    visible: boolean
    form: AiPipelineForm
    submitting: boolean
  }>()

  const emit = defineEmits<{
    'update:visible': [val: boolean]
    submit: [form: AiPipelineForm]
  }>()

  // props.form 只读：本地可编辑副本，父级变更时同步（vue/no-mutating-props 修复）
  const localForm = reactive<AiPipelineForm>({ ...props.form })
  watch(
    () => props.form,
    (v) => Object.assign(localForm, v),
    { deep: true }
  )

  const handleSubmit = () => emit('submit', { ...localForm })
</script>
