<template>
  <div class="fe-saved-card glass-card">
    <h4 class="fe-props-title">已保存因子</h4>
    <div v-if="savedFactors.length === 0" class="fe-empty">暂无已保存因子</div>
    <div
      v-for="f in savedFactors"
      :key="f.id"
      class="fe-saved-item"
      @click="$emit('load-factor', f.id)"
    >
      <div class="fe-saved-left">
        <span class="fe-saved-name">{{ f.name }}</span>
        <span class="fe-saved-meta">{{ f.category }} · {{ f.direction }}</span>
      </div>
      <el-tag
        :type="f.code_type === 'Python' ? 'warning' : 'info'"
        size="small"
        class="fe-code-type-tag"
      >
        {{ f.code_type || '公式' }}
      </el-tag>
    </div>
  </div>
</template>

<script setup lang="ts">
  interface SavedFactor {
    id: string
    name: string
    category?: string
    direction?: string
    code_type?: string
  }

  defineProps<{
    savedFactors: SavedFactor[]
  }>()

  defineEmits<{
    'load-factor': [id: string]
  }>()
</script>

<style lang="scss" scoped>
  @use '../../factor-common';

  .fe-saved-card {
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

  .fe-empty {
    padding: 12px;
    font-size: 13px;
    color: var(--qa-text-sub, #64748b);
    text-align: center;
  }

  .fe-saved-item {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 8px 10px;
    cursor: pointer;
    border-radius: 8px;
    transition: background 0.15s;

    &:hover {
      background: rgb(59 130 246 / 8%);
    }
  }

  .fe-saved-left {
    display: flex;
    flex-direction: column;
    gap: 2px;
  }

  .fe-saved-name {
    font-size: 13px;
    font-weight: 600;
    color: var(--qa-text, #0f172a);
  }

  .fe-saved-meta {
    font-size: 11px;
    color: var(--qa-text-sub, #64748b);
  }

  .fe-code-type-tag {
    font-size: 10px;
  }
</style>
