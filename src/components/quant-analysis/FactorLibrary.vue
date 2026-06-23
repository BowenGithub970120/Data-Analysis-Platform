<template>
  <el-drawer
    :model-value="modelValue"
    :size="drawerSize"
    direction="rtl"
    append-to-body
    class="fl-library-drawer"
    destroy-on-close
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <template #header>
      <div class="fl-drawer-header">
        <i class="ri-flashlight-line"></i>
        <span>因子库</span>
        <span class="fl-drawer-subtitle">WorldQuant Alpha101 内置因子 + 自定义因子</span>
      </div>
    </template>

    <!-- 搜索工具栏 -->
    <div class="fl-toolbar">
      <el-input
        v-model="searchKeyword"
        placeholder="搜索因子名称 / 描述 / 分类"
        clearable
        size="small"
      >
        <template #prefix><i class="ri-search-line"></i></template>
      </el-input>
      <el-select
        v-model="activeCategory"
        placeholder="全部分类"
        clearable
        size="small"
        class="fl-toolbar-select"
      >
        <el-option v-for="cat in allCategories" :key="cat" :label="cat" :value="cat" />
      </el-select>
      <el-select v-model="activeFilter" size="small" class="fl-toolbar-select">
        <el-option label="全部" value="all" />
        <el-option label="已实现" value="implemented" />
      </el-select>
      <span class="fl-toolbar-count">{{ filteredFactors.length }} 个</span>
    </div>

    <!-- 因子列表 -->
    <div class="fl-factor-list">
      <template v-for="factor in filteredFactors" :key="factor.value">
        <div
          class="fl-factor-item"
          :class="{ 'is-active': selectedValue === factor.value }"
          @click="handleSelect(factor)"
        >
          <!-- 左侧色带 -->
          <span
            class="fl-factor-item__stripe"
            :class="`stripe--${getCategoryColor(factor.category)}`"
          ></span>

          <div class="fl-factor-item__body">
            <!-- 顶部徽章行 -->
            <div class="fl-factor-item__banner">
              <span class="fl-badge fl-badge--alpha"
                ><i class="ri-function-line"></i> Alpha101</span
              >
              <span class="fl-badge fl-badge--cat">{{ factor.category }}</span>
              <span v-if="factor.implemented" class="fl-badge fl-badge--ready"
                ><i class="ri-checkbox-circle-line"></i> 已实现</span
              >
            </div>

            <!-- 名称 -->
            <div class="fl-factor-item__name">
              <strong>{{ factor.label }}</strong>
              <code class="fl-factor-item__code">{{ factor.value }}</code>
            </div>

            <!-- 描述 -->
            <p class="fl-factor-item__desc">{{ factor.description }}</p>

            <!-- 公式（可选展示） -->
            <div v-if="factor.formula" class="fl-factor-item__formula">
              <i class="ri-functions"></i>
              <span class="fl-formula-text">{{ factor.formula }}</span>
            </div>

            <!-- 底部操作行 -->
            <div class="fl-factor-item__footer">
              <el-tooltip content="选择此因子进行分析">
                <el-button size="small" type="primary" text @click.stop="handleSelect(factor)">
                  <i class="ri-play-line"></i> 选择
                </el-button>
              </el-tooltip>
            </div>
          </div>
        </div>
      </template>

      <!-- 空状态 -->
      <div v-if="filteredFactors.length === 0" class="fl-empty">
        <i class="ri-function-line"></i>
        <p>未找到匹配因子</p>
        <el-button
          size="small"
          @click="
            searchKeyword = ''
            activeCategory = ''
          "
          >清除筛选</el-button
        >
      </div>
    </div>
  </el-drawer>
</template>

<script setup lang="ts">
  import { computed, ref } from 'vue'
  import type { FactorCatalogItem } from '@/constants/factor-catalog'
  import type { FactorData } from '@/types/quant-analysis'

  const props = defineProps<{
    modelValue: boolean
    builtinFactors?: FactorCatalogItem[]
  }>()

  const emit = defineEmits<{
    'update:modelValue': [value: boolean]
    'select-factor': [factor: FactorData]
    'create-factor': []
  }>()

  // ── State ─────────────────────────────────────────────────────────────
  const searchKeyword = ref('')
  const activeCategory = ref('')
  const activeFilter = ref<'all' | 'implemented'>('all')
  const selectedValue = ref('')

  // ── Computed ──────────────────────────────────────────────────────────
  const drawerSize = computed(() => '76%')

  const factors = computed(() => (Array.isArray(props.builtinFactors) ? props.builtinFactors : []))

  const allCategories = computed(() => {
    const cats = new Set(factors.value.map((f) => f.category).filter(Boolean))
    return Array.from(cats).sort()
  })

  const filteredFactors = computed(() => {
    let list = factors.value

    if (activeFilter.value === 'implemented') {
      list = list.filter((f) => f.implemented)
    }

    if (activeCategory.value) {
      list = list.filter((f) => f.category === activeCategory.value)
    }

    if (searchKeyword.value.trim()) {
      const kw = searchKeyword.value.trim().toLowerCase()
      list = list.filter(
        (f) =>
          f.label.toLowerCase().includes(kw) ||
          f.description.toLowerCase().includes(kw) ||
          f.value.toLowerCase().includes(kw) ||
          (f.category || '').toLowerCase().includes(kw)
      )
    }

    return list
  })

  // ── Helpers ───────────────────────────────────────────────────────────
  const CATEGORY_COLOR_MAP: Record<string, string> = {
    动量类: 'blue',
    量价类: 'purple',
    趋势类: 'green',
    波动类: 'orange'
  }

  function getCategoryColor(category: string): string {
    return CATEGORY_COLOR_MAP[category] || 'gray'
  }

  // ── Actions ───────────────────────────────────────────────────────────
  function handleSelect(factor: FactorCatalogItem) {
    selectedValue.value = factor.value
    emit('select-factor', {
      factorName: factor.value,
      name: factor.label
    } as unknown as FactorData)
    emit('update:modelValue', false)
  }
</script>

<style scoped lang="scss">
  // ── 抽屉 header ──────────────────────────────────────────────────────
  .fl-drawer-header {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 16px;
    font-weight: 700;
    color: var(--art-gray-900, var(--art-gray-900));

    i {
      font-size: 20px;
      color: var(--el-color-primary, var(--art-primary));
    }

    .fl-drawer-subtitle {
      font-size: 12px;
      font-weight: 400;
      color: var(--art-gray-500, var(--art-gray-700));
      margin-left: 8px;
    }
  }

  // ── 工具栏 ───────────────────────────────────────────────────────────
  .fl-toolbar {
    display: flex;
    align-items: center;
    gap: 10px;
    margin-bottom: 14px;
    flex-wrap: wrap;

    .el-input {
      flex: 1;
      min-width: 180px;
    }

    .fl-toolbar-count {
      margin-left: auto;
      font-size: 12px;
      color: var(--art-gray-500, var(--art-gray-700));
      white-space: nowrap;
    }

    .fl-toolbar-select {
      width: 120px;
    }
    .fl-toolbar-select + .fl-toolbar-select {
      width: 100px;
    }
    @media (max-width: ($breakpoint-sm - 1px)) {
      .fl-toolbar-select,
      .fl-toolbar-select + .fl-toolbar-select {
        width: 100%;
      }
    }
  }

  // ── 列表容器 ─────────────────────────────────────────────────────────
  .fl-factor-list {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
    gap: 12px;
    max-height: calc(100vh - 180px);
    overflow-y: auto;
    padding-right: 4px;

    &::-webkit-scrollbar {
      width: 4px;
    }
    &::-webkit-scrollbar-thumb {
      background: rgba(148, 163, 184, 0.3);
      border-radius: 4px;
    }
  }

  // ── 因子卡片 ─────────────────────────────────────────────────────────
  .fl-factor-item {
    position: relative;
    display: flex;
    border: 1px solid rgba(148, 163, 184, 0.2);
    border-radius: 16px;
    background: linear-gradient(180deg, rgba(255, 255, 255, 0.96), rgba(248, 250, 252, 0.98));
    box-shadow: 0 4px 16px rgba(15, 23, 42, 0.05);
    overflow: hidden;
    cursor: pointer;
    transition:
      transform 0.18s ease,
      box-shadow 0.18s ease,
      border-color 0.18s ease;

    &:hover {
      transform: translateY(-2px);
      box-shadow: 0 12px 28px rgba(37, 99, 235, 0.12);
    }

    &.is-active {
      border-color: rgba(37, 99, 235, 0.45);
      background: linear-gradient(180deg, rgba(239, 246, 255, 0.98), rgba(219, 234, 254, 0.95));
      box-shadow: 0 12px 28px rgba(37, 99, 235, 0.16);
    }
  }

  // 左侧色带
  .fl-factor-item__stripe {
    flex-shrink: 0;
    width: 4px;
    border-radius: 0;

    &.stripe--blue {
      background: linear-gradient(180deg, var(--art-primary), var(--art-primary));
    }
    &.stripe--purple {
      background: linear-gradient(180deg, var(--chart-4), var(--chart-4));
    }
    &.stripe--green {
      background: linear-gradient(180deg, var(--art-success), var(--art-success));
    }
    &.stripe--orange {
      background: linear-gradient(180deg, var(--art-warning), var(--art-warning));
    }
    &.stripe--gray {
      background: linear-gradient(180deg, var(--art-gray-600), var(--art-gray-800));
    }
  }

  // 卡片主体
  .fl-factor-item__body {
    flex: 1;
    padding: 14px 16px 12px;
    display: flex;
    flex-direction: column;
    gap: 8px;
    min-width: 0;
  }

  // 徽章行
  .fl-factor-item__banner {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }

  .fl-badge {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 0 8px;
    min-height: 22px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 700;
    border: 1px solid transparent;

    &--alpha {
      background: rgba(37, 99, 235, 0.08);
      color: var(--el-color-primary, var(--art-primary));
      border-color: rgba(37, 99, 235, 0.16);
    }
    &--cat {
      background: rgba(124, 58, 237, 0.08);
      color: var(--chart-4);
      border-color: rgba(124, 58, 237, 0.16);
    }
    &--ready {
      background: rgba(34, 197, 94, 0.08);
      color: var(--el-color-success, var(--art-success));
      border-color: rgba(34, 197, 94, 0.18);
    }
  }

  // 名称行
  .fl-factor-item__name {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;

    strong {
      font-size: 14px;
      color: var(--art-gray-900, var(--art-gray-900));
      line-height: 1.4;
    }

    .fl-factor-item__code {
      font-size: 11px;
      font-family: 'JetBrains Mono', 'Fira Code', monospace;
      color: var(--el-color-primary, var(--art-primary));
      background: rgba(37, 99, 235, 0.06);
      padding: 1px 6px;
      border-radius: 6px;
      border: 1px solid rgba(37, 99, 235, 0.12);
    }
  }

  // 描述
  .fl-factor-item__desc {
    margin: 0;
    font-size: 12px;
    line-height: 1.6;
    color: var(--art-gray-600, var(--art-gray-700));
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }

  // 公式
  .fl-factor-item__formula {
    display: flex;
    align-items: flex-start;
    gap: 6px;
    padding: 6px 8px;
    border-radius: 8px;
    background: rgba(248, 250, 252, 0.95);
    border: 1px solid rgba(148, 163, 184, 0.14);

    i {
      font-size: 13px;
      color: var(--art-gray-500, var(--art-gray-700));
      flex-shrink: 0;
      margin-top: 2px;
    }

    .fl-formula-text {
      font-size: 10px;
      font-family: 'JetBrains Mono', 'Fira Code', monospace;
      color: var(--art-gray-500, var(--art-gray-700));
      word-break: break-all;
      display: -webkit-box;
      -webkit-line-clamp: 2;
      -webkit-box-orient: vertical;
      overflow: hidden;
    }
  }

  // 底部操作
  .fl-factor-item__footer {
    display: flex;
    align-items: center;
    justify-content: flex-end;
    padding-top: 6px;
    border-top: 1px solid rgba(148, 163, 184, 0.1);
  }

  // ── 空状态 ───────────────────────────────────────────────────────────
  .fl-empty {
    grid-column: 1 / -1;
    min-height: 220px;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 12px;
    border: 1px dashed rgba(148, 163, 184, 0.3);
    border-radius: 18px;
    color: var(--art-gray-400, var(--art-gray-600));

    i {
      font-size: 40px;
    }
    p {
      font-size: 14px;
      margin: 0;
    }
  }

  // ── 暗黑模式 ─────────────────────────────────────────────────────────
  :global(html.dark) & {
    .fl-drawer-header {
      color: var(--art-gray-100, var(--art-gray-100));
      .fl-drawer-subtitle {
        color: var(--art-gray-400, var(--art-gray-600));
      }
    }

    .fl-toolbar-count {
      color: var(--art-gray-400, var(--art-gray-600));
    }

    .fl-factor-item {
      border-color: rgba(148, 163, 184, 0.15);
      background: linear-gradient(180deg, rgba(30, 41, 59, 0.95), rgba(15, 23, 42, 0.98));
      box-shadow: 0 4px 16px rgba(0, 0, 0, 0.2);

      &:hover {
        box-shadow: 0 12px 28px rgba(59, 130, 246, 0.15);
      }

      &.is-active {
        border-color: rgba(59, 130, 246, 0.5);
        background: linear-gradient(180deg, rgba(30, 58, 138, 0.5), rgba(30, 41, 59, 0.95));
      }
    }

    .fl-factor-item__name strong {
      color: var(--art-gray-100, var(--art-gray-100));
    }
    .fl-factor-item__desc {
      color: var(--art-gray-300, var(--art-gray-800));
    }

    .fl-factor-item__code {
      color: var(--art-primary);
      background: rgba(59, 130, 246, 0.1);
      border-color: rgba(59, 130, 246, 0.2);
    }

    .fl-factor-item__formula {
      background: rgba(15, 23, 42, 0.6);
      border-color: rgba(71, 85, 105, 0.3);
      .fl-formula-text {
        color: var(--art-gray-400, var(--art-gray-600));
      }
    }

    .fl-factor-item__footer {
      border-top-color: rgba(148, 163, 184, 0.08);
    }

    .fl-badge {
      &--alpha {
        background: rgba(59, 130, 246, 0.12);
        color: var(--art-primary);
        border-color: rgba(59, 130, 246, 0.22);
      }
      &--cat {
        background: rgba(167, 139, 250, 0.12);
        color: var(--chart-4);
        border-color: rgba(167, 139, 250, 0.22);
      }
      &--ready {
        background: rgba(34, 197, 94, 0.12);
        color: var(--art-success);
        border-color: rgba(34, 197, 94, 0.2);
      }
    }

    .fl-empty {
      border-color: rgba(148, 163, 184, 0.18);
      color: var(--art-gray-400, var(--art-gray-600));
    }

    .fl-factor-list::-webkit-scrollbar-thumb {
      background: rgba(148, 163, 184, 0.18);
    }
  }
</style>
