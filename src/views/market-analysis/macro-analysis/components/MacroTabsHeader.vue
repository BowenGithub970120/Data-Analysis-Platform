<template>
  <header class="macro-tabs-header">
    <!-- 中：Tab 按钮组（无图标，仅文字） -->
    <nav class="macro-tabs-nav" aria-label="宏观分析导航">
      <button
        v-for="tab in tabs"
        :key="tab.name"
        class="macro-tab-btn"
        :class="{ 'macro-tab-btn--active': activeTab === tab.name }"
        @click="onTabClick(tab.name)"
      >
        {{ tab.label }}
      </button>
    </nav>

    <!-- 右：数据周期 + 导出操作 -->
    <div class="macro-header-tools">
      <div class="macro-date-range">
        <span class="macro-date-range__label">数据周期：</span>
        <ElDatePicker
          :model-value="dateRange"
          type="monthrange"
          range-separator="至"
          start-placeholder="开始月份"
          end-placeholder="结束月份"
          format="YYYY-MM"
          value-format="YYYY-MM"
          :clearable="true"
          :disabled-date="disabledDate"
          size="small"
          style="width: 220px"
          popper-class="macro-date-popper"
          @update:model-value="onUpdateDate"
        />
      </div>
      <!-- 导出操作插槽：由父级按当前 tab 渲染导出按钮 -->
      <slot name="export-action" />
    </div>
  </header>
</template>

<script setup lang="ts">
  /**
   * MacroTabsHeader 组件
   *
   * 宏观分析页头部：按钮式 Tab 导航 + 数据周期选择器 + 导出操作插槽。
   * 设计对齐 CattleGlobalHeader（cgh-header），但不含左侧"当前"区域与时间戳，Tab 不带图标。
   *
   * Props:
   *   activeTab - 当前激活的 tab name
   *   dateRange - 数据周期 [开始月份, 结束月份]（YYYY-MM），可为 null
   *
   * Emits:
   *   update:activeTab - tab 切换（父级同步 activeTab 并触发懒加载分派）
   *   update:dateRange - 日期值变化（父级同步 dateRange 并更新 store）
   *
   * Slots:
   *   export-action - 数据周期选择器右侧的导出操作区（父级按当前 tab 渲染导出按钮）
   */

  defineOptions({ name: 'MacroTabsHeader' })

  interface MacroTab {
    name: string
    label: string
  }

  const tabs: MacroTab[] = [
    { name: 'cpi', label: '国内市场分析' },
    { name: 'beef-market', label: '海外市场分析' },
    { name: 'beef-import', label: '进口数据分析' },
    { name: 'imported-beef', label: '进口牛肉分析' }
  ]

  defineProps<{
    activeTab: string
    dateRange: [string, string] | null
  }>()

  const emit = defineEmits<{
    'update:activeTab': [value: string]
    'update:dateRange': [value: [string, string] | null]
  }>()

  // ── 事件处理 ──

  function onTabClick(tabName: string): void {
    emit('update:activeTab', tabName)
  }

  function onUpdateDate(val: [string, string] | null): void {
    emit('update:dateRange', val)
  }

  // 禁止选择未来月份
  function disabledDate(date: Date): boolean {
    return date > new Date()
  }
</script>

<style scoped lang="scss">
  // ── 页面头部：对齐 .cgh-header ──

  .macro-tabs-header {
    display: flex;
    flex-wrap: wrap;
    gap: 16px;
    align-items: center;
    justify-content: space-between;
    padding: 12px 16px;
    margin-bottom: 16px;
    background: var(--default-box-color);
    border-radius: var(--radius-lg);
    box-shadow: var(--shadow-xs);
  }

  // ── Tab 按钮组：对齐 .cgh-tab-btn（无图标） ──

  .macro-tabs-nav {
    display: flex;
    flex: 1;
    flex-wrap: wrap;
    gap: 6px;
    justify-content: flex-start;
  }

  .macro-tab-btn {
    display: inline-flex;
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

  // ── 数据周期 + 导出操作：右对齐容器 ──

  .macro-header-tools {
    display: flex;
    flex-shrink: 0;
    gap: 12px;
    align-items: center;
  }

  // ── 数据周期：对齐 .cgh-date-range ──

  .macro-date-range {
    display: flex;
    flex-shrink: 0;
    gap: 6px;
    align-items: center;

    &__label {
      font-size: 12px;
      color: var(--text-muted);
      white-space: nowrap;
    }
  }

  // ── 响应式：对齐 cgh 断点 ──

  @media (width <= 1023.98px) {
    .macro-date-range {
      gap: 8px;
    }

    .macro-date-range__label {
      display: none;
    }
  }

  @media (width <= 767.98px) {
    .macro-tabs-header {
      flex-direction: column;
      gap: 8px;
      align-items: stretch;
      padding: 8px 12px;
    }

    .macro-tabs-nav {
      justify-content: flex-start;
    }

    .macro-header-tools {
      flex-wrap: wrap;
      justify-content: flex-end;
      width: 100%;
    }

    .macro-date-range {
      flex-wrap: wrap;
      justify-content: flex-end;
      width: 100%;

      .el-date-editor {
        flex: 1;
        max-width: none;
      }
    }
  }
</style>
