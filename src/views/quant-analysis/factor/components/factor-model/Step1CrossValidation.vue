<template>
  <!-- eslint-disable vue/no-mutating-props -->
  <div class="fmp-step-content">
    <!-- 选股池 + 参数 -->
    <div class="glass-card fmp-params-card">
      <div class="fmp-params-row">
        <div class="fmp-param-field fmp-param-field--symbols">
          <span class="fmp-param-label">多标的选股池</span>
          <el-select
            :model-value="symbols"
            multiple
            filterable
            collapse-tags
            collapse-tags-tooltip
            size="small"
            placeholder="输入标的代码"
            class="fmp-symbols-select"
            @update:model-value="$emit('update:symbols', $event)"
          >
            <el-option v-for="s in symbols" :key="s" :label="s" :value="s" />
          </el-select>
          <el-input
            v-model="newSymbol"
            size="small"
            placeholder="000001.SZ"
            class="fmp-symbol-input"
            @keydown.enter="addSymbol"
          >
            <template #append>
              <el-button :icon="Plus" @click="addSymbol" />
            </template>
          </el-input>
        </div>

        <div class="fmp-param-field">
          <span class="fmp-param-label">分组数</span>
          <el-select
            :model-value="quantiles"
            size="small"
            class="fmp-select--sm"
            @update:model-value="$emit('update:quantiles', $event)"
          >
            <el-option label="3组" :value="3" />
            <el-option label="5组" :value="5" />
            <el-option label="10组" :value="10" />
          </el-select>
        </div>

        <div class="fmp-param-field">
          <span class="fmp-param-label">前向收益期</span>
          <el-checkbox-group
            :model-value="periods"
            size="small"
            @update:model-value="$emit('update:periods', $event as number[])"
          >
            <el-checkbox :value="1">1日</el-checkbox>
            <el-checkbox :value="5">5日</el-checkbox>
            <el-checkbox :value="10">10日</el-checkbox>
          </el-checkbox-group>
        </div>

        <div class="fmp-actions">
          <el-button type="primary" size="small" :loading="loading" @click="$emit('run')">
            <i :class="loading ? 'ri-loader-4-line animate-spin' : 'ri-play-circle-line'" />
            {{ loading ? '分析中...' : '运行截面分析' }}
          </el-button>
        </div>
      </div>
    </div>

    <!-- Step 1 KPI -->
    <div v-if="result && icSummaryCards.length > 0" class="glass-card fmp-kpi-row">
      <div class="fmp-kpi-grid">
        <ResultKpiCard
          v-for="(card, idx) in icSummaryCards"
          :key="idx"
          :label="card.label"
          :value="card.value"
          :hint="card.hint"
          :bg-class="card.bgClass"
          :hint-class="card.hintClass"
        />
      </div>
      <div class="fmp-step1-done">
        <el-button type="success" size="small" @click="$emit('proceed')">
          <i class="ri-arrow-right-circle-line" />
          截面验证完成，进入因子模型 →
        </el-button>
      </div>
    </div>

    <!-- 空状态 -->
    <FactorEmptyState
      v-if="!result && !loading"
      icon="ri-node-tree"
      title="截面验证（Step 1/2）"
      desc="添加多个标的，运行截面分析后，可进入 Step 2 因子模型"
    />
  </div>
</template>

<script setup lang="ts">
  /* eslint-disable vue/no-mutating-props */
  import { ref } from 'vue'
  import { Plus } from '@element-plus/icons-vue'
  import FactorEmptyState from '../shared/FactorEmptyState.vue'
  import ResultKpiCard from '../shared/ResultKpiCard.vue'

  const props = defineProps<{
    symbols: string[]
    quantiles: number
    periods: number[]
    loading: boolean
    result: unknown
    icSummaryCards: Array<{
      label: string
      value: string
      hint: string
      bgClass: string
      hintClass: string
    }>
  }>()

  defineEmits<{
    run: []
    proceed: []
    'update:symbols': [value: string[]]
    'update:quantiles': [value: number]
    'update:periods': [value: number[]]
  }>()

  const newSymbol = ref('')

  function addSymbol() {
    const sym = newSymbol.value.trim().toUpperCase()
    if (sym && !props.symbols.includes(sym)) {
      props.symbols.push(sym)
    }
    newSymbol.value = ''
  }
</script>

<style lang="scss" scoped>
  @use '../factor-model/factor-model-shared' as *;
</style>
