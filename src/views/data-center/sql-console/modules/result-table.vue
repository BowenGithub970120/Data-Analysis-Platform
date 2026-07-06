<template>
  <div class="result-table-container h-full">
    <div v-if="isHugeResult" class="result-table-toolbar">
      <el-tag type="warning" size="small" effect="light">
        大结果集模式（仅渲染前 {{ renderLimit }} 行）
      </el-tag>
    </div>

    <ArtTable
      ref="tableRef"
      table-layout="auto"
      :loading="loading"
      :data="tableData"
      :columns="tableColumns"
      :cell-class-name="cellClassName"
      class="h-full"
      @cell-click="handleCellClick"
      @cell-contextmenu="handleCellContextMenu"
    />

    <!-- Context Menu -->
    <ArtMenuRight
      ref="menuRef"
      :menu-items="menuItems"
      :menu-width="180"
      :submenu-width="140"
      :border-radius="12"
      @select="handleMenuSelect"
    />

    <!-- Cell Content Drawer -->
    <CellContentView
      v-model="drawerVisible"
      :content="currentCellContent"
      :column-name="currentColumnName"
    />
  </div>
</template>

<script setup lang="ts">
  import { ref, computed, nextTick } from 'vue'
  import { isObject } from 'lodash-es'
  import ArtTable from '@/components/core/tables/art-table/index.vue'
  import ArtMenuRight, {
    type MenuItemType
  } from '@/components/core/others/art-menu-right/index.vue'
  import CellContentView from './cell-content-view.vue'
  import { useClipboard } from '@vueuse/core'

  interface Props {
    loading?: boolean
    data?: Record<string, unknown>[]
    columns?: { name: string; type?: string }[] // Metadata columns
  }

  const props = withDefaults(defineProps<Props>(), {
    loading: false,
    data: () => [],
    columns: () => []
  })

  const menuRef = ref()
  const tableRef = ref()
  const drawerVisible = ref(false)
  const currentCellContent = ref('')
  const currentColumnName = ref('')
  const { copy } = useClipboard()

  const HUGE_RESULT_THRESHOLD = 3000
  const renderLimit = 1000

  // Selected cell info
  const selectedCell = ref<{
    row: Record<string, unknown>
    column: { property?: string; [key: string]: unknown }
    event: MouseEvent
  } | null>(null)

  // Compute table columns
  const tableColumns = computed(() => {
    if (!props.columns || props.columns.length === 0) {
      return []
    }

    return props.columns.map((column) => ({
      prop: column.name,
      label: column.name,
      minWidth: 120,
      formatter: (row: Record<string, unknown>) => {
        const value = row[column.name]
        if (isObject(value)) {
          return JSON.stringify(value)
        }
        return value
      }
    }))
  })

  const isHugeResult = computed(() => (props.data?.length || 0) > HUGE_RESULT_THRESHOLD)

  const tableData = computed(() => {
    if (!isHugeResult.value) {
      return props.data
    }
    return props.data.slice(0, renderLimit)
  })

  // Menu Items
  const menuItems = computed((): MenuItemType[] => [
    {
      key: 'copy',
      label: '复制',
      icon: 'ri-file-copy-line'
    },
    {
      key: 'view',
      label: '查看',
      icon: 'ri-eye-line'
    }
  ])

  // Handle Cell Click (Left Click)
  const handleCellClick = (
    row: Record<string, unknown>,
    column: { property?: string; [key: string]: unknown },
    _cell: unknown,
    event: MouseEvent
  ) => {
    selectedCell.value = { row, column, event }
    currentColumnName.value = column.property ?? ''
    const value = row[column.property ?? '']
    currentCellContent.value = isObject(value) ? JSON.stringify(value) : String(value ?? '')
  }

  // Handle Cell Context Menu (Right Click)
  const handleCellContextMenu = (
    row: Record<string, unknown>,
    column: { property?: string; [key: string]: unknown },
    _cell: unknown,
    event: MouseEvent
  ) => {
    // Prevent default browser menu
    event.preventDefault()

    // Update selected cell info
    selectedCell.value = { row, column, event }
    currentColumnName.value = column.property ?? ''

    // Get content
    const rawValue = row[column.property ?? '']
    currentCellContent.value = isObject(rawValue)
      ? JSON.stringify(rawValue)
      : String(rawValue ?? '')

    // Show menu
    nextTick(() => {
      menuRef.value?.show(event)
    })
  }

  // Handle Menu Selection
  const handleMenuSelect = (item: MenuItemType) => {
    if (!selectedCell.value) return

    if (item.key === 'copy') {
      copy(currentCellContent.value)
    } else if (item.key === 'view') {
      openDrawer()
    }
  }

  const openDrawer = () => {
    drawerVisible.value = true
  }

  const cellClassName = ({
    row,
    column
  }: {
    row: Record<string, unknown>
    column: { property?: string; [key: string]: unknown }
  }) => {
    if (
      selectedCell.value &&
      selectedCell.value.row === row &&
      selectedCell.value.column.property === column.property
    ) {
      return 'selected-cell'
    }
    return ''
  }
</script>

<style scoped lang="scss">
  .result-table-container {
    .result-table-toolbar {
      padding: 8px 12px 0;
    }

    :deep(.el-table) {
      height: 100%;

      // Add selection style if needed
      .el-table__cell {
        // cursor: default;
      }

      .selected-cell {
        position: relative;
        z-index: 1;
        box-shadow: inset 0 0 0 2px var(--el-color-primary);
      }
    }
  }
</style>
