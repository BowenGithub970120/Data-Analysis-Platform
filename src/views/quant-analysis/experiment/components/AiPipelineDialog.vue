<template>
  <el-dialog
    :model-value="visible"
    title="AI Pipeline 策略优化"
    width="520px"
    @update:model-value="(v) => $emit('update:visible', v)"
  >
    <el-form :model="form" label-width="100px" size="default">
      <el-form-item label="运行模式">
        <el-radio-group v-model="form.mode">
          <el-radio value="ai_pipeline">AI Pipeline</el-radio>
          <el-radio value="evolution">策略进化</el-radio>
        </el-radio-group>
      </el-form-item>
      <el-form-item label="策略 ID" required>
        <el-input v-model="form.strategy_id" placeholder="输入策略 ID" />
      </el-form-item>
      <el-form-item label="优化目标">
        <el-select v-model="form.objective" style="width: 100%">
          <el-option label="总收益" value="total_return" />
          <el-option label="夏普比率" value="sharpe_ratio" />
          <el-option label="综合评分" value="score" />
        </el-select>
      </el-form-item>
      <el-form-item label="最大轮次">
        <el-input-number v-model="form.max_rounds" :min="1" :max="50" />
      </el-form-item>
      <el-form-item label="初始参数">
        <el-input
          v-model="form.initial_params"
          type="textarea"
          :rows="2"
          placeholder='如 {"period": 20}'
        />
      </el-form-item>
      <template v-if="form.mode === 'evolution'">
        <el-divider content-position="left">进化参数</el-divider>
        <el-form-item label="种群大小">
          <el-input-number v-model="form.population_size" :min="5" :max="100" />
        </el-form-item>
        <el-form-item label="变异率">
          <el-input-number
            v-model="form.mutation_rate"
            :min="0"
            :max="1"
            :step="0.01"
            :precision="2"
          />
        </el-form-item>
        <el-form-item label="进化代数">
          <el-input-number v-model="form.generations" :min="1" :max="100" />
        </el-form-item>
      </template>
    </el-form>
    <template #footer>
      <el-button @click="$emit('update:visible', false)">取消</el-button>
      <el-button type="primary" :loading="submitting" @click="$emit('submit')">启动优化</el-button>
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

  defineProps<{
    visible: boolean
    form: AiPipelineForm
    submitting: boolean
  }>()

  defineEmits<{
    'update:visible': [val: boolean]
    submit: []
  }>()
</script>
