<template>
  <header class="cgh-header">
    <!-- 左：当前区域（标签 + 国家下拉） -->
    <div class="cgh-header__current">
      <span class="cgh-header__current-label">当前</span>
      <ElSelect
        :model-value="activeTab"
        class="cgh-country-select"
        popper-class="cgv2-country-popper"
        @update:model-value="onSelectChange"
      >
        <ElOptionGroup label="主要出口国">
          <ElOption
            v-for="tab in countryTabs"
            :key="tab.name"
            :label="tab.label"
            :value="tab.name"
          />
        </ElOptionGroup>
        <ElOptionGroup label="专题分析">
          <ElOption
            v-for="tab in specialTabs"
            :key="tab.name"
            :label="tab.label"
            :value="tab.name"
          />
        </ElOptionGroup>
      </ElSelect>
    </div>

    <!-- 中：全部 Tab 横向铺开（国家用国旗 icon） -->
    <nav class="cgh-header__nav" aria-label="区域导航">
      <button
        v-for="tab in outerTabs"
        :key="tab.name"
        class="cgh-tab-btn"
        :class="{ 'cgh-tab-btn--active': activeTab === tab.name }"
        @click="onTabClick(tab.name)"
      >
        <span v-if="countryFlagMap[tab.name as CountryId]" class="cgh-tab-btn__icon">
          {{ countryFlagMap[tab.name as CountryId] }}
        </span>
        <span v-else-if="tab.name === TAB_KEYS.CLIMATE" class="cgh-tab-btn__icon">🌤️</span>
        <span v-else-if="tab.name === TAB_KEYS.PASTURE" class="cgh-tab-btn__icon">🌿</span>
        <span v-else-if="tab.name === TAB_KEYS.GLOBAL" class="cgh-tab-btn__icon">🌍</span>
        <span v-else-if="tab.name === TAB_KEYS.SHIPPING" class="cgh-tab-btn__icon">
          <i class="ri-ship-line"></i>
        </span>
        <span class="cgh-tab-btn__label">{{ tab.shortLabel }}</span>
      </button>
    </nav>

    <!-- 右：数据周期 + 时间戳 -->
    <div class="cgh-header__controls">
      <div class="cgh-date-range">
        <span class="cgh-date-range__label">数据周期：</span>
        <ElDatePicker
          :model-value="dateRange"
          type="monthrange"
          range-separator="至"
          start-placeholder="开始月份"
          end-placeholder="结束月份"
          format="YYYY-MM"
          value-format="YYYY-MM"
          :clearable="true"
          size="small"
          style="width: 220px"
          popper-class="cgv2-date-popper"
          @update:model-value="onDateChange"
        />
      </div>
      <div class="cgh-header__timestamp">
        <span
          v-if="lastUpdated"
          class="cgh-timestamp"
          :class="{ 'cgh-timestamp--stale': isDataStale }"
        >
          <span class="cgh-timestamp__dot" />
          <span class="cgh-timestamp__text"> 更新于 {{ formatRelativeTime(lastUpdated) }} </span>
          <button
            v-if="isDataStale"
            class="cgh-timestamp__refresh"
            title="刷新数据"
            @click="$emit('refresh')"
          >
            刷新
          </button>
        </span>
        <span v-else class="cgh-timestamp cgh-timestamp--loading">
          <span class="cgh-timestamp__dot" />
          加载中...
        </span>
      </div>
    </div>
  </header>
</template>

<script setup lang="ts">
  /**
   * Cattle Global Header 组件
   *
   * 包含：ElSelect 国家下拉、nav 横向 Tab 按钮组、ElDatePicker 日期选择器、时间戳
   *
   * Props:
   *   activeTab   - 当前激活的 tab
   *   lastUpdated - 最后更新时间（ISO 字符串或 null）
   *   isDataStale - 数据是否过期
   *   dateRange   - 日期选择器的值
   *
   * Emits:
   *   update:activeTab  - tab 切换
   *   update:dateRange  - 日期范围变化
   *   refresh           - 手动刷新
   */

  import type { CountryId } from '@/types/cattle-global'
  import { formatRelativeTime } from '@/utils/cattle-global/formatters'
  import { outerTabs, countryTabs, specialTabs, countryFlagMap } from '../../config/tabs'
  import { TAB_KEYS } from '../../constants'

  defineOptions({ name: 'CattleGlobalHeader' })

  // ── Props ──

  defineProps<{
    activeTab: string
    lastUpdated: string | null
    isDataStale: boolean
    dateRange: [string, string] | null
  }>()

  // ── Emits ──

  const emit = defineEmits<{
    'update:activeTab': [value: string]
    'update:dateRange': [value: [string, string] | null]
    refresh: []
  }>()

  // ── 事件处理 ──

  function onSelectChange(val: string): void {
    emit('update:activeTab', val)
  }

  function onTabClick(tabName: string): void {
    emit('update:activeTab', tabName)
  }

  function onDateChange(val: [string, string] | null): void {
    emit('update:dateRange', val)
  }
</script>

<style scoped lang="scss">
  // ── 页面头部 ──

  .cgh-header {
    display: flex;
    flex-wrap: wrap;
    gap: 16px;
    align-items: center;
    justify-content: space-between;
    padding: 12px 16px;
    background: var(--default-box-color);
    border-radius: var(--radius-lg);
    box-shadow: var(--shadow-xs);
  }

  .cgh-header__current {
    display: flex;
    gap: 8px;
    align-items: center;
  }

  .cgh-header__current-label {
    font-size: 12px;
    color: var(--text-muted);
    white-space: nowrap;
  }

  .cgh-header__country-select {
    min-width: 150px;
  }

  .cgh-country-select {
    width: 100%;
    min-width: 150px;

    :deep(.el-input__wrapper) {
      background: var(--bg-secondary, #f5f7fa);
      border-radius: var(--radius-sm);
      box-shadow: none;
      transition: box-shadow 0.2s ease;

      &:hover {
        box-shadow: 0 0 0 1px var(--art-primary, #5b8def) inset;
      }
    }
  }

  // ── 桌面端导航：全部 Tab 横向铺开 ──

  .cgh-header__nav {
    display: flex;
    flex: 1;
    flex-wrap: wrap;
    gap: 6px;
    justify-content: center;
  }

  .cgh-tab-btn {
    display: inline-flex;
    gap: 4px;
    align-items: center;
    padding: 6px 12px;
    font-size: 13px;
    color: var(--text-secondary);
    white-space: nowrap;
    cursor: pointer;
    background: transparent;
    border: 1px solid var(--default-border);
    border-radius: var(--radius-sm);
    transition: all 0.2s ease;

    &:hover {
      color: var(--art-primary, #5b8def);
      background: rgb(91 141 239 / 8%);
      border-color: rgb(91 141 239 / 30%);
    }

    &--active {
      font-weight: 600;
      color: #fff;
      background: var(--art-primary, #5b8def);
      border-color: var(--art-primary, #5b8def);
      box-shadow: 0 2px 6px rgb(91 141 239 / 25%);
    }
  }

  .cgh-tab-btn__icon {
    font-size: 14px;
    line-height: 1;
  }

  .cgh-tab-btn__label {
    line-height: 1;
  }

  // ── 移动端标签栏 ──

  .cgh-mobile-tabs {
    display: flex;
    gap: 0;
    overflow-x: auto;
    scrollbar-width: none;
    -ms-overflow-style: none;
    -webkit-overflow-scrolling: touch;

    &::-webkit-scrollbar {
      display: none;
    }
  }

  .cgh-mobile-tab {
    flex-shrink: 0;
    padding: 8px 14px;
    font-size: 13px;
    font-weight: 500;
    color: var(--text-secondary);
    white-space: nowrap;
    cursor: pointer;
    background: transparent;
    border: none;
    border-bottom: 2px solid transparent;
    transition: all 0.2s ease;

    &:hover {
      color: var(--text-primary);
    }

    &--active {
      color: var(--art-primary, #5b8def);
      border-bottom-color: var(--art-primary, #5b8def);
    }
  }

  // ── 数据时间戳 + 日期选择器 ──

  .cgh-header__controls {
    display: flex;
    flex-shrink: 0;
    gap: 12px;
    align-items: center;
  }

  .cgh-date-range {
    display: flex;
    gap: 6px;
    align-items: center;
  }

  .cgh-date-range__label {
    font-size: 12px;
    color: var(--text-muted);
    white-space: nowrap;
  }

  .cgh-header__timestamp {
    flex-shrink: 0;
  }

  .cgh-timestamp {
    display: inline-flex;
    gap: 6px;
    align-items: center;
    padding: 4px 10px;
    font-size: 12px;
    color: var(--text-muted);
    background: var(--bg-secondary, #f5f7fa);
    border-radius: var(--radius-sm);

    &--stale {
      color: var(--art-warning, #f59e0b);
      background: rgb(245 158 11 / 8%);
    }

    &--loading {
      color: var(--text-muted);
    }
  }

  .cgh-timestamp__dot {
    flex-shrink: 0;
    width: 6px;
    height: 6px;
    background: var(--art-success, #22c55e);
    border-radius: 50%;

    .cgh-timestamp--stale & {
      background: var(--art-warning, #f59e0b);
    }

    .cgh-timestamp--loading & {
      background: var(--text-muted);
      animation: pulse 1.5s ease-in-out infinite;
    }
  }

  .cgh-timestamp__text {
    white-space: nowrap;
  }

  .cgh-timestamp__refresh {
    padding: 2px 8px;
    font-size: 11px;
    color: inherit;
    cursor: pointer;
    background: transparent;
    border: 1px solid currentcolor;
    border-radius: var(--radius-xs);
    transition: all 0.15s ease;

    &:hover {
      color: #fff;
      background: var(--art-warning, #f59e0b);
      border-color: var(--art-warning, #f59e0b);
    }
  }

  // ── 响应式 ──

  @media (width <= 1023.98px) {
    .cgh-header__current {
      flex: 1;
    }

    .cgh-header__controls {
      gap: 8px;
    }

    .cgh-date-range__label {
      display: none;
    }
  }

  @media (width <= 767.98px) {
    .cgh-header {
      flex-direction: column;
      gap: 8px;
      align-items: stretch;
      padding: 8px 12px;
    }

    .cgh-header__controls {
      flex-wrap: wrap;
      gap: 6px;
      justify-content: flex-end;
    }

    .cgh-header__timestamp {
      align-self: flex-end;
    }

    .cgh-date-range {
      flex: 1;
      min-width: 0;
    }
  }

  // ── 动画 ──

  @keyframes pulse {
    0%,
    100% {
      opacity: 1;
    }

    50% {
      opacity: 0.4;
    }
  }
</style>
