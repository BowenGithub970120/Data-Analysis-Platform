/** * 虚拟滚动表格组件 * 用于渲染大量数据而不卡顿 */
<template>
  <div ref="containerRef" class="virtual-table" @scroll="handleScroll">
    <div class="virtual-table-phantom" :style="{ height: `${totalHeight}px` }"></div>
    <div class="virtual-table-content" :style="{ transform: `translateY(${offsetY}px)` }">
      <table class="virtual-table-inner">
        <thead v-if="showHeader">
          <tr>
            <th v-for="column in columns" :key="column.prop" :style="{ width: column.width }">
              {{ column.label }}
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(item, index) in visibleData" :key="getRowKey(item, index)">
            <td v-for="column in columns" :key="column.prop">
              <slot :name="column.prop" :row="item" :index="index">
                {{ item[column.prop] }}
              </slot>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ref, computed, onMounted, onUnmounted, watch } from 'vue'

  type TableRow = Record<string, unknown>

  interface Column {
    prop: string
    label: string
    width?: string
  }

  interface Props {
    data: TableRow[]
    columns: Column[]
    rowHeight?: number
    bufferSize?: number
    showHeader?: boolean
    rowKey?: string | ((row: TableRow) => string | number)
  }

  const props = withDefaults(defineProps<Props>(), {
    rowHeight: 50,
    bufferSize: 5,
    showHeader: true,
    rowKey: 'id'
  })

  const containerRef = ref<HTMLElement | null>(null)
  const scrollTop = ref(0)
  const containerHeight = ref(0)

  // 计算总高度
  const totalHeight = computed(() => props.data.length * props.rowHeight)

  // 计算可见区域的起始和结束索引
  const visibleRange = computed(() => {
    const start = Math.floor(scrollTop.value / props.rowHeight)
    const end = Math.ceil((scrollTop.value + containerHeight.value) / props.rowHeight)

    return {
      start: Math.max(0, start - props.bufferSize),
      end: Math.min(props.data.length, end + props.bufferSize)
    }
  })

  // 可见数据
  const visibleData = computed(() => {
    return props.data.slice(visibleRange.value.start, visibleRange.value.end)
  })

  // 偏移量
  const offsetY = computed(() => {
    return visibleRange.value.start * props.rowHeight
  })

  // 滚动处理
  const handleScroll = (e: Event) => {
    const target = e.target as HTMLElement
    scrollTop.value = target.scrollTop
  }

  // 获取行 key
  const getRowKey = (row: TableRow, index: number): string | number => {
    if (typeof props.rowKey === 'function') {
      return props.rowKey(row)
    }

    const key = row[props.rowKey]
    return typeof key === 'string' || typeof key === 'number' ? key : index
  }

  // 更新容器高度
  const updateContainerHeight = () => {
    if (containerRef.value) {
      containerHeight.value = containerRef.value.clientHeight
    }
  }

  // 监听窗口大小变化
  let resizeObserver: ResizeObserver | null = null

  onMounted(() => {
    updateContainerHeight()

    if (containerRef.value) {
      resizeObserver = new ResizeObserver(updateContainerHeight)
      resizeObserver.observe(containerRef.value)
    }
  })

  onUnmounted(() => {
    if (resizeObserver && containerRef.value) {
      resizeObserver.unobserve(containerRef.value)
    }
  })

  // 监听数据变化，重置滚动位置
  watch(
    () => props.data,
    () => {
      if (containerRef.value) {
        containerRef.value.scrollTop = 0
        scrollTop.value = 0
      }
    }
  )
</script>

<style scoped lang="scss">
  .virtual-table {
    position: relative;
    height: 100%;
    overflow: auto;

    .virtual-table-phantom {
      position: absolute;
      left: 0;
      top: 0;
      right: 0;
      z-index: -1;
    }

    .virtual-table-content {
      position: absolute;
      left: 0;
      right: 0;
      top: 0;
    }

    .virtual-table-inner {
      width: 100%;
      border-collapse: collapse;

      thead {
        position: sticky;
        top: 0;
        z-index: 10;
        background: var(--el-bg-color);

        th {
          padding: 12px;
          text-align: left;
          font-weight: 600;
          border-bottom: 1px solid var(--el-border-color);
          background: var(--el-fill-color-light);
        }
      }

      tbody {
        tr {
          border-bottom: 1px solid var(--el-border-color-lighter);

          &:hover {
            background: var(--el-fill-color-light);
          }

          td {
            padding: 12px;
          }
        }
      }
    }
  }
</style>
