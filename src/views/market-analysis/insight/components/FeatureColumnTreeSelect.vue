<template>
  <div class="feature-column-select">
    <!-- 始终渲染 ElPopover，避免 v-if 切换时 v-model 绑定丢失 -->
    <ElPopover
      v-model="showDropdown"
      trigger="click"
      placement="bottom-start"
      :teleported="true"
      :show-arrow="false"
      popper-class="feature-tree-popover"
      :width="popoverWidth"
      :disabled="treeData.length === 0"
    >
      <template #reference>
        <div
          class="el-select__wrapper feature-select-wrapper"
          :class="{ 'is-focus': showDropdown, 'is-disabled': treeData.length === 0 }"
          tabindex="0"
        >
          <!-- 无数据提示 -->
          <template v-if="treeData.length === 0">
            <span class="feature-select__placeholder feature-select__placeholder--empty">
              {{ mode === 'custom' ? '上传 Excel 后自动识别特征列' : '暂无可选特征列' }}
            </span>
          </template>
          <!-- 已选标签区 -->
          <template v-else>
            <div class="el-select__selection feature-select__selection">
              <template v-if="modelValue.length === 0">
                <span class="feature-select__placeholder">请选择特征列</span>
              </template>
              <template v-else>
                <span
                  v-for="label in displayLabels"
                  :key="label"
                  class="el-select__selected-item feature-select__tag"
                >
                  <span>{{ label }}</span>
                  <span class="feature-select__tag-close" @click.stop="removeTag(label)"
                    >&times;</span
                  >
                </span>
                <span v-if="overflowCount > 0" class="feature-select__overflow">
                  +{{ overflowCount }}
                </span>
              </template>
            </div>
            <!-- 后缀箭头 -->
            <div class="el-select__suffix">
              <ElIcon class="el-select__caret" :class="{ 'is-reverse': showDropdown }">
                <ArrowDown />
              </ElIcon>
            </div>
          </template>
        </div>
      </template>

      <!-- 下拉面板内容 -->
      <div v-if="treeData.length > 0" class="feature-tree-panel">
        <!-- 搜索输入框 -->
        <div class="feature-tree-search">
          <ElInput
            ref="searchInputRef"
            v-model="searchText"
            placeholder="搜索特征列..."
            :prefix-icon="Search"
            clearable
            size="small"
            @input="onSearchInput"
          />
        </div>
        <ElTree
          ref="treeRef"
          :data="treeData"
          :default-checked-keys="modelValue"
          :props="treeProps"
          :filter-node-method="filterNode"
          show-checkbox
          node-key="value"
          check-on-click-node
          :expand-on-click-node="false"
          default-expand-all
          class="feature-tree"
          @check="onTreeCheck"
        >
          <template #default="{ node, data }">
            <span class="feature-tree__node" :class="{ 'is-target': data.value === targetCol }">
              <span v-if="data.isDataSource" class="feature-tree__ds-icon">📊</span>
              <span class="feature-tree__label">{{ node.label }}</span>
              <span v-if="data.value === targetCol" class="feature-tree__target-tag">目标</span>
              <span v-if="data.isGroup || data.isDataSource" class="feature-tree__count">
                {{ countLeaves(data) }}
              </span>
            </span>
          </template>
        </ElTree>
      </div>
    </ElPopover>
  </div>
</template>

<script setup lang="ts">
  // @ts-nocheck
  import { computed, ref, watch, nextTick, onMounted } from 'vue'
  import { ArrowDown, Search } from '@element-plus/icons-vue'
  import type { MarketInsightFeatureTreeNode } from '@/api/market/market-insight'

  export interface FeatureTreeNode {
    value: string
    label: string
    children?: FeatureTreeNode[]
    isDataSource?: boolean
    isGroup?: boolean
  }

  type ColItem = {
    col_key: string
    col_label: string
    source?: string
    product_category?: string
    metric_name?: string
    caliber?: string
    region_name?: string
    region_scope?: string
  }

  // ── 引入共享树构建器 ─────────────────────────────────────
  import { buildInsightFeatureColumnTree } from '../composables/useFeatureColumnTree'

  const props = withDefaults(
    defineProps<{
      mode: 'preset' | 'custom'
      availableColumns?: ColItem[]
      schemaTree?: MarketInsightFeatureTreeNode[]
      targetCol?: string
      modelValue?: string[]
    }>(),
    {
      availableColumns: () => [],
      schemaTree: () => [],
      targetCol: '',
      modelValue: () => []
    }
  )

  const emit = defineEmits<{
    (e: 'update:modelValue', val: string[]): void
  }>()

  // ── 下拉面板显隐（由 ElPopover v-model 管理）─────────
  const showDropdown = ref(false)

  // ── Popover 宽度：与触发器宽度一致 ────────────────────────
  const popoverWidth = ref(320)

  // ── 搜索 / 过滤 ──────────────────────────────────────────────────
  const searchText = ref('')
  const searchInputRef = ref<InstanceType<(typeof import('element-plus'))['ElInput']>>()

  function filterNode(value: string, data: FeatureTreeNode): boolean {
    if (!value) return true
    const lower = value.toLowerCase()
    return data.label.toLowerCase().includes(lower)
  }

  function filterTree() {
    if (!treeRef.value) return
    treeRef.value.filter(searchText.value)
  }

  function onSearchInput() {
    filterTree()
  }

  // 下拉打开后清空搜索文本 + 执行过滤 + 聚焦搜索框
  watch(showDropdown, (isOpen) => {
    if (isOpen) {
      searchText.value = ''
      nextTick(() => {
        filterTree()
        searchInputRef.value?.focus()
      })
    }
  })

  // ── 标签展示配置 ─────────────────────────────────────────────────
  const MAX_VISIBLE_TAGS = 3

  // 已选叶子节点标签列表
  const selectedLabels = computed(() => {
    const values = props.modelValue || []
    return values
      .map((v) => {
        function findLabel(nodes: FeatureTreeNode[]): string | undefined {
          for (const n of nodes) {
            if (n.value === v && !n.value.startsWith('__')) return n.label
            if (n.children) {
              const found = findLabel(n.children)
              if (found) return found
            }
          }
          return undefined
        }
        return findLabel(treeData.value)
      })
      .filter(Boolean) as string[]
  })

  // 最多展示 N 个标签，多余折叠为 +N
  const displayLabels = computed(() => {
    return selectedLabels.value.slice(0, MAX_VISIBLE_TAGS)
  })

  const overflowCount = computed(() => {
    return Math.max(0, selectedLabels.value.length - MAX_VISIBLE_TAGS)
  })

  function removeTag(label: string) {
    const values = props.modelValue || []
    const idx = selectedLabels.value.indexOf(label)
    if (idx === -1) return
    const newVal = [...values]
    newVal.splice(idx, 1)
    emit('update:modelValue', newVal)
  }

  // ── 分组标签映射（自定义模式用） ─────────────────────────────
  const GROUP_LABELS: Record<string, string> = {
    total: '总量指标',
    brazil: '巴西',
    argentina: '阿根廷',
    uruguay: '乌拉圭',
    australia: '澳大利亚',
    new_zealand: '新西兰',
    usa: '美国',
    price: '价格指标',
    calendar: '日历指标',
    arrive: '到港指标',
    ship: '装船指标',
    import_: '进口指标',
    进口数量: '进口数量',
    进口金额: '进口金额',
    单价: '单价'
  }

  // ── 构建树数据 ────────────────────────────────────────────────────
  const treeData = computed<FeatureTreeNode[]>(() => {
    if (props.mode === 'preset') {
      const schemaTree = (props.schemaTree || []) as FeatureTreeNode[]
      if (schemaTree.length) {
        return filterOutTarget(schemaTree, props.targetCol)
      }
      const cols = props.availableColumns || []
      if (!cols.length) return []
      const filteredCols = cols.filter((c) => c.col_key !== props.targetCol)
      return buildInsightFeatureColumnTree(filteredCols)
    }

    // 自定义模式：从可用列构建
    const cols = props.availableColumns || []
    if (!cols.length) return []

    const groups = new Map<string, ColItem[]>()
    for (const col of cols) {
      const prefix = getCustomGroupPrefix(col.col_key, col.col_label)
      const bucket = groups.get(prefix) || []
      bucket.push(col)
      groups.set(prefix, bucket)
    }

    if (groups.size <= 1) {
      return cols.map((col) => ({ value: col.col_key, label: col.col_label }))
    }

    const tree: FeatureTreeNode[] = []
    for (const [prefix, items] of groups) {
      const safePrefix = prefix === 'import' ? 'import_' : prefix
      tree.push({
        value: `__group_${safePrefix}`,
        label: GROUP_LABELS[safePrefix] || GROUP_LABELS[prefix] || prefix,
        isGroup: true,
        children: items.map((col) => ({ value: col.col_key, label: col.col_label }))
      })
    }
    return tree
  })

  function filterOutTarget(nodes: FeatureTreeNode[], targetCol?: string): FeatureTreeNode[] {
    return nodes
      .map((node) => {
        const next: FeatureTreeNode = { ...node }
        if (next.children?.length) {
          next.children = filterOutTarget(next.children, targetCol)
        }
        return next
      })
      .filter((node) => {
        if (!node.children?.length) return node.value !== targetCol
        return node.children.length > 0
      })
  }

  function getCustomGroupPrefix(colKey: string, _colLabel: string): string {
    if (colKey.includes('_')) {
      return colKey.split('_')[0]
    }
    if (colKey.includes(':')) {
      const parts = colKey.split(':')
      if (parts.length >= 2) {
        return parts[1]
      }
    }
    return '__other__'
  }

  function countLeaves(node: FeatureTreeNode): number {
    if (!node.children) return 0
    let count = 0
    for (const child of node.children) {
      if (child.children && child.children.length > 0) count += countLeaves(child)
      else if (!child.value.startsWith('__')) count++
    }
    return count
  }

  // ── ElTree ref & props ────────────────────────────────────────
  const treeRef = ref<InstanceType<(typeof import('element-plus'))['ElTree']>>()
  const treeProps = { label: 'label', children: 'children' }

  function onTreeCheck() {
    if (!treeRef.value) return
    const checkedKeys = treeRef.value.getCheckedKeys(false) as (string | number)[]
    const leafKeys = checkedKeys
      .filter((k): k is string => typeof k === 'string')
      .filter((k) => !k.startsWith('__') && k !== props.targetCol)
    emit('update:modelValue', leafKeys)
  }

  // ── 外部 modelValue 变化时同步树的选中状态 ──────────────────────
  watch(
    () => props.modelValue,
    (val) => {
      if (!treeRef.value) return
      const leafKeys = (val || []).filter((v) => !v.startsWith('__'))
      treeRef.value.setCheckedKeys(leafKeys, false)
    },
    { deep: false }
  )

  // ── 可用列变化时同步选中（处理首次加载/切换模式） ──────────────
  watch(
    () => props.availableColumns?.length,
    () => {
      if (treeRef.value && props.modelValue?.length) {
        const leafKeys = props.modelValue.filter((v) => !v.startsWith('__'))
        treeRef.value.setCheckedKeys(leafKeys, false)
      }
    }
  )

  // ── 组件挂载后测量触发器宽度 ──────────────────────────────────
  onMounted(() => {
    updatePopoverWidth()
  })

  // 树数据变化时更新 popover 宽度
  watch(
    () => treeData.value.length,
    () => {
      nextTick(() => updatePopoverWidth())
    }
  )

  function updatePopoverWidth() {
    const el = document.querySelector('.feature-column-select .feature-select-wrapper')
    if (el) {
      const rect = el.getBoundingClientRect()
      if (rect.width > 100) {
        popoverWidth.value = Math.round(rect.width)
      }
    }
  }
</script>

<style lang="scss" scoped>
  .feature-column-select {
    position: relative;
    display: flex;
    flex-direction: column;
    width: 100%;
    min-width: 0;
  }

  /* ── 折叠容器：模拟 el-select__wrapper ──────────────────────────── */
  .feature-select-wrapper {
    cursor: pointer;
    min-height: 32px;
    display: flex;
    align-items: center;
    padding: 2px 12px;
    user-select: none;
    width: 100%;
    box-sizing: border-box;

    &:hover {
      border-color: var(--el-border-color-hover);
    }

    &.is-focus {
      border-color: var(--el-color-primary) !important;
      box-shadow: 0 0 0 1px var(--el-color-primary) inset !important;
    }

    &.is-disabled {
      cursor: not-allowed;
      background: var(--el-fill-color-light);
    }
  }

  .feature-select__selection {
    flex: 1;
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    align-items: center;
    min-height: 24px;
  }

  .feature-select__placeholder {
    color: var(--el-text-color-placeholder);
    font-size: 13px;
    line-height: 28px;

    &--empty {
      font-size: 12px;
      font-style: italic;
    }
  }

  /* 选中标签 */
  .feature-select__tag {
    display: inline-flex !important;
    align-items: center;
    gap: 2px;
    font-size: 12px;
    height: 24px;
    line-height: 22px;
    padding: 0 6px;
    border-radius: 4px;
    background: var(--el-color-primary-light-9);
    color: var(--el-color-primary);
    border: 1px solid var(--el-color-primary-light-7);
    white-space: nowrap;
  }

  .feature-select__tag-close {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 14px;
    height: 14px;
    font-size: 10px;
    cursor: pointer;
    border-radius: 50%;
    color: var(--el-color-primary);
    transition: background 0.15s;

    &:hover {
      background: var(--el-color-primary-light-5);
      color: #fff;
    }
  }

  .feature-select__overflow {
    font-size: 12px;
    color: var(--el-text-color-secondary);
    padding: 0 4px;
    white-space: nowrap;
  }
</style>

<!-- 非 scoped：ElPopover Teleport 到 body 后 scoped 不生效 -->
<style lang="scss">
  .feature-tree-popover {
    background: var(--el-bg-color) !important;
    border: 1px solid var(--el-border-color) !important;
    border-radius: 8px !important;
    box-shadow: 0 4px 16px rgba(0, 0, 0, 0.1) !important;
    padding: 0 !important;
  }

  .feature-tree-panel {
    display: flex;
    flex-direction: column;
    max-height: 420px;
    overflow-y: auto;
  }

  /* 搜索输入区域 */
  .feature-tree-search {
    padding: 8px 10px 4px;
    flex-shrink: 0;
    border-bottom: 1px solid var(--el-border-color-lighter);
    position: sticky;
    top: 0;
    background: var(--el-bg-color);
    z-index: 1;

    .el-input__wrapper {
      border-radius: 6px;
    }
  }

  /* ── 统一 ElTree 样式 ──────────────────────────────────────── */
  .feature-tree-popover .feature-tree {
    border: none;
    border-radius: 0;
    background: transparent;

    .el-tree-node__content {
      height: 32px;
      border-radius: 0;
      padding-right: 8px;

      &:hover {
        background: color-mix(in srgb, var(--el-fill-color-light) 70%, transparent);
      }
    }

    .el-tree > .el-tree-node > .el-tree-node__content {
      height: 36px;
      font-weight: 600;
      font-size: 13px;
      background: color-mix(in srgb, var(--el-fill-color-light) 60%, transparent);
      border-bottom: 1px solid var(--el-border-color-lighter);
    }

    .el-tree > .el-tree-node > .el-tree-node__children > .el-tree-node > .el-tree-node__content {
      font-weight: 500;
      font-size: 12px;
      color: var(--el-text-color-regular);
    }

    .el-tree-node__expand-icon {
      padding: 4px;
    }

    .el-checkbox {
      margin-right: 4px;
    }

    .el-tree-node.is-checked .el-checkbox.is-disabled .el-checkbox__inner {
      background-color: var(--el-color-primary-light-5);
      border-color: var(--el-color-primary-light-5);
    }
  }

  .feature-tree__node {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    min-width: 0;
    max-width: 100%;
    overflow: hidden;

    &.is-target .feature-tree__label {
      color: var(--el-color-primary);
      font-weight: 500;
    }
  }

  .feature-tree__ds-icon {
    font-size: 14px;
    flex-shrink: 0;
  }

  .feature-tree__label {
    flex: 1;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    font-size: 12px;
  }

  .feature-tree__target-tag {
    font-size: 10px;
    padding: 0 5px;
    border-radius: 3px;
    background: var(--el-color-primary);
    color: #fff;
    font-weight: 500;
    line-height: 1.6;
    flex-shrink: 0;
  }

  .feature-tree__count {
    font-size: 11px;
    color: var(--el-text-color-secondary);
    font-weight: 400;
    flex-shrink: 0;
    background: color-mix(in srgb, var(--el-fill-color) 80%, transparent);
    padding: 0 5px;
    border-radius: 8px;
    line-height: 1.6;
  }
</style>
