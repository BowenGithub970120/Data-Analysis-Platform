<template>
  <div v-if="editingRules" class="fe-rules-card glass-card">
    <h4 class="fe-props-title"> <i class="ri-shield-check-line"></i> 编辑规则 </h4>
    <template v-if="codeType === '公式'">
      <div class="fe-rule-section">
        <span class="fe-rule-label">可用算子</span>
        <span class="fe-rule-value"
          >{{ editingRules.formula?.allowed_operators?.length || 0 }} 个</span
        >
      </div>
      <div class="fe-rule-section">
        <span class="fe-rule-label">可用列名</span>
        <span class="fe-rule-value"
          >{{ editingRules.formula?.allowed_columns?.length || 0 }} 个</span
        >
      </div>
      <div
        v-for="rule in editingRules.formula?.forbidden_patterns || []"
        :key="rule.name"
        class="fe-rule-forbidden"
      >
        <i class="ri-close-circle-line"></i> {{ rule.message }}
      </div>
    </template>
    <template v-else>
      <div class="fe-rule-section">
        <span class="fe-rule-label">允许导入</span>
        <span class="fe-rule-value">{{
          editingRules.python?.allowed_imports?.join(', ')
        }}</span>
      </div>
      <div class="fe-rule-section">
        <span class="fe-rule-label">必须继承</span>
        <span class="fe-rule-value">FactorBase</span>
      </div>
      <div
        v-for="rule in editingRules.python?.forbidden_imports || []"
        :key="rule.name"
        class="fe-rule-forbidden"
      >
        <i class="ri-close-circle-line"></i> {{ rule.message }}
      </div>
      <div
        v-for="rule in editingRules.python?.forbidden_builtins || []"
        :key="rule.name"
        class="fe-rule-forbidden"
      >
        <i :class="rule.severity === 'error' ? 'ri-close-circle-line' : 'ri-alert-line'"></i>
        {{ rule.message }}
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
  interface EditingRules {
    formula?: {
      allowed_operators?: string[]
      allowed_columns?: string[]
      forbidden_patterns?: Array<{ name: string; message: string }>
    }
    python?: {
      allowed_imports?: string[]
      forbidden_imports?: Array<{ name: string; message: string }>
      forbidden_builtins?: Array<{ name: string; message: string; severity?: string }>
    }
  }

  defineProps<{
    editingRules: EditingRules | null
    codeType: string
  }>()
</script>

<style lang="scss" scoped>
  @use '../../factor-common';

  .fe-rules-card {
    padding: 14px 16px;
  }

  .fe-props-title {
    display: flex;
    gap: 6px;
    align-items: center;
    margin: 0 0 12px;
    font-size: 14px;
    font-weight: 700;
    color: var(--qa-text, #0f172a);
  }

  .fe-rule-section {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 4px 0;
    font-size: 12px;
  }

  .fe-rule-label {
    color: var(--qa-text-sub, #64748b);
  }

  .fe-rule-value {
    font-weight: 600;
    color: var(--qa-text, #0f172a);
  }

  .fe-rule-forbidden {
    display: flex;
    gap: 4px;
    align-items: center;
    padding: 2px 0;
    font-size: 12px;
    color: var(--art-error);
  }
</style>
