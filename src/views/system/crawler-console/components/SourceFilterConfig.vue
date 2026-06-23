<template>
  <div class="filter-card">
    <div class="filter-card__header">
      <div>
        <h2 class="filter-card__title">数据源过滤配置</h2>
        <p class="filter-card__desc">为每个数据源独立设置过滤规则和关键词组</p>
      </div>
      <button class="btn-ghost btn-xs" @click="$emit('openTest')">测试标题</button>
    </div>

    <div v-if="configs.length === 0" class="filter-empty">加载中...</div>
    <div v-else class="spider-config-list">
      <div
        v-for="cfg in configs"
        :key="cfg.spider_name"
        class="spider-row"
        :class="{ 'spider-row--disabled': !cfg.enabled }"
      >
        <div class="spider-row__top">
          <div class="spider-row__info">
            <ElSwitch
              :model-value="cfg.enabled"
              size="small"
              @change="$emit('toggleEnabled', cfg)"
            />
            <div>
              <div class="spider-row__title">{{ cfg.spider_title }}</div>
              <div class="spider-row__slug">{{ cfg.spider_name }}</div>
            </div>
          </div>
          <div class="spider-row__threshold">
            <span class="text-xs text-text-muted">阈值</span>
            <select
              :value="cfg.min_score"
              class="select-sm"
              @change="$emit('updateMinScore', cfg, +($event.target as HTMLSelectElement).value)"
            >
              <option v-for="n in [1, 2, 3, 5, 8]" :key="n" :value="n">{{ n }}</option>
            </select>
          </div>
        </div>

        <!-- 关联关键词组 -->
        <div class="spider-row__groups">
          <template v-if="allGroups.length === 0">
            <span class="text-xs text-text-muted">暂无关键词组</span>
          </template>
          <template v-else>
            <button
              v-for="g in allGroups"
              :key="g.id"
              class="spider-group-chip"
              :class="{
                'is-active': cfg.group_ids.includes(g.id),
                'is-exclude': cfg.group_ids.includes(g.id) && g.is_exclude,
                'is-include': cfg.group_ids.includes(g.id) && !g.is_exclude
              }"
              @click="$emit('toggleGroup', cfg, g.id)"
            >
              <span
                class="spider-group-chip__dot"
                :class="g.is_exclude ? 'dot-danger' : 'dot-primary'"
              />
              {{ g.name }}
            </button>
          </template>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { type PropType } from 'vue'
  import { ElSwitch } from 'element-plus'

  interface FilterKeywordGroup {
    id: number
    name: string
    description?: string
    weight?: number
    is_exclude?: boolean
    keywords: string[]
  }

  interface FilterSpiderConfig {
    spider_name: string
    spider_title: string
    enabled: boolean
    min_score: number
    group_ids: number[]
  }

  defineProps<{
    configs: FilterSpiderConfig[]
    allGroups: FilterKeywordGroup[]
  }>()

  defineEmits<{
    (e: 'toggleEnabled', cfg: FilterSpiderConfig): void
    (e: 'updateMinScore', cfg: FilterSpiderConfig, val: number): void
    (e: 'toggleGroup', cfg: FilterSpiderConfig, groupId: number): void
    (e: 'openTest'): void
  }>()
</script>

<style scoped>
  .filter-card {
    padding: 16px;
    background: var(--bg-panel, rgba(255, 255, 255, 0.03));
    border: 1px solid rgba(255, 255, 255, 0.07);
    border-radius: 14px;
  }

  .filter-card__header {
    display: flex;
    gap: 12px;
    align-items: flex-start;
    justify-content: space-between;
    margin-bottom: 14px;
  }

  .filter-card__title {
    margin-bottom: 2px;
    font-size: 0.875rem;
    font-weight: 600;
    color: var(--text-primary);
  }

  .filter-card__desc {
    font-size: 0.75rem;
    color: var(--text-muted);
  }

  .filter-empty {
    padding: 32px 0;
    font-size: 0.8125rem;
    color: var(--text-muted);
    text-align: center;
  }

  /* 数据源配置列表 */
  .spider-config-list {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .spider-row {
    padding: 12px;
    background: rgba(255, 255, 255, 0.02);
    border: 1px solid rgba(255, 255, 255, 0.06);
    border-radius: 10px;
    transition: all 0.15s ease;
  }

  .spider-row--disabled {
    opacity: 0.5;
  }

  .spider-row__top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
  }

  .spider-row__info {
    display: flex;
    align-items: center;
    gap: 10px;
    min-width: 0;
  }

  .spider-row__title {
    font-size: 0.8125rem;
    font-weight: 500;
    color: var(--text-primary);
  }

  .spider-row__slug {
    font-size: 0.6875rem;
    color: var(--text-muted);
  }

  .spider-row__threshold {
    display: flex;
    align-items: center;
    gap: 6px;
  }

  .select-sm {
    padding: 4px 8px;
    font-size: 0.8125rem;
    color: var(--text-primary);
    background: var(--bg-panel, rgba(255, 255, 255, 0.05));
    border: 1px solid rgba(255, 255, 255, 0.15);
    border-radius: 6px;
  }

  .spider-row__groups {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin-top: 10px;
    padding-top: 10px;
    border-top: 1px solid rgba(255, 255, 255, 0.05);
  }

  .spider-group-chip {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 3px 10px;
    font-size: 0.75rem;
    color: var(--text-muted);
    background: rgba(255, 255, 255, 0.04);
    border: 1px solid rgba(255, 255, 255, 0.1);
    border-radius: 9999px;
    cursor: pointer;
    transition: all 0.15s ease;
  }

  .spider-group-chip:hover {
    background: rgba(255, 255, 255, 0.08);
    border-color: rgba(255, 255, 255, 0.2);
  }

  .spider-group-chip.is-active {
    color: var(--text-primary);
    background: rgba(64, 158, 255, 0.08);
    border-color: rgba(64, 158, 255, 0.3);
  }

  .spider-group-chip.is-exclude {
    color: var(--danger, #f56c6c);
    background: rgba(245, 108, 108, 0.08);
    border-color: rgba(245, 108, 108, 0.3);
  }

  .spider-group-chip.is-include {
    color: var(--success, #67c23a);
    background: rgba(103, 194, 58, 0.08);
    border-color: rgba(103, 194, 58, 0.3);
  }

  .spider-group-chip__dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
  }

  .spider-group-chip__dot.dot-primary {
    background: var(--primary, #409eff);
  }

  .spider-group-chip__dot.dot-danger {
    background: var(--danger, #f56c6c);
  }

  /* 通用工具类 */
  .text-xs {
    font-size: 0.75rem;
  }
  .text-text-muted {
    color: var(--text-muted);
  }
  .btn-ghost {
    padding: 4px 10px;
    font-size: 0.75rem;
    color: var(--text-muted);
    background: none;
    border: 1px solid rgba(255, 255, 255, 0.15);
    border-radius: 6px;
    cursor: pointer;
  }
  .btn-ghost:hover {
    color: var(--text-primary);
    border-color: rgba(255, 255, 255, 0.3);
  }
  .btn-xs {
    padding: 4px 10px;
    font-size: 0.75rem;
  }
</style>
