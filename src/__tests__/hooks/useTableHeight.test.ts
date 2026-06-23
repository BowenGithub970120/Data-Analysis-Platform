/**
 * useTableHeight - 表格高度计算 Hook 单元测试
 *
 * 测试策略：
 * - 纯 Vue Composition API 函数，使用 withSetup + effectScope 测试
 * - 不依赖 DOM，无需 mount 组件
 *
 * 设计说明：
 * - containerHeight 只减去 ArtTableHeader（header + spacing）
 * - 分页器偏移由 .art-table 的 flex 布局自动处理，不再手动减去
 */
import { describe, it, expect } from 'vitest'
import { ref, effectScope } from 'vue'
import { useTableHeight } from '@/hooks/core/useTableHeight'

/** 辅助：在 setup 上下文中执行 composable */
function withSetup<T>(setup: () => T): T {
  let result!: T
  const scope = effectScope()
  scope.run(() => {
    result = setup()
  })
  return result
}

describe('useTableHeight', () => {
  describe('无表头 → 返回 100%', () => {
    it('showTableHeader=false → height: 100%（分页器由 flex 处理）', () => {
      const { containerHeight } = withSetup(() =>
        useTableHeight({
          showTableHeader: ref(false),
          paginationHeight: ref(0),
          tableHeaderHeight: ref(0),
          paginationSpacing: ref(8)
        })
      )
      expect(containerHeight.value.height).toBe('100%')
    })

    it('showTableHeader=false, paginationHeight=32 → 仍为 100%（分页器由 flex 处理）', () => {
      const { containerHeight } = withSetup(() =>
        useTableHeight({
          showTableHeader: ref(false),
          paginationHeight: ref(32),
          tableHeaderHeight: ref(44),
          paginationSpacing: ref(8)
        })
      )
      expect(containerHeight.value.height).toBe('100%')
    })
  })

  describe('有表头', () => {
    it('tableHeaderHeight=44 → height: calc(100% - 56px)', () => {
      // offset = 44 (header) + 12 (spacing) = 56
      const { containerHeight } = withSetup(() =>
        useTableHeight({
          showTableHeader: ref(true),
          paginationHeight: ref(0),
          tableHeaderHeight: ref(44),
          paginationSpacing: ref(8)
        })
      )
      expect(containerHeight.value.height).toBe('calc(100% - 56px)')
    })

    it('tableHeaderHeight=0 → 使用默认值 44', () => {
      const { containerHeight } = withSetup(() =>
        useTableHeight({
          showTableHeader: ref(true),
          paginationHeight: ref(0),
          tableHeaderHeight: ref(0),
          paginationSpacing: ref(8)
        })
      )
      expect(containerHeight.value.height).toBe('calc(100% - 56px)')
    })

    it('有分页器不影响 containerHeight（flex 处理分页）', () => {
      // 即使 paginationHeight=32，offset 仍然是 44 + 12 = 56
      const { containerHeight } = withSetup(() =>
        useTableHeight({
          showTableHeader: ref(true),
          paginationHeight: ref(32),
          tableHeaderHeight: ref(44),
          paginationSpacing: ref(8)
        })
      )
      expect(containerHeight.value.height).toBe('calc(100% - 56px)')
    })
  })

  describe('响应式更新', () => {
    it('修改 paginationHeight 不影响 containerHeight', () => {
      const paginationHeight = ref(0)
      const { containerHeight } = withSetup(() =>
        useTableHeight({
          showTableHeader: ref(true),
          paginationHeight,
          tableHeaderHeight: ref(44),
          paginationSpacing: ref(8)
        })
      )
      expect(containerHeight.value.height).toBe('calc(100% - 56px)')

      paginationHeight.value = 32
      // 分页器高度变化不影响 containerHeight（flex 自动处理）
      expect(containerHeight.value.height).toBe('calc(100% - 56px)')
    })

    it('修改 showTableHeader 后 containerHeight 自动更新', () => {
      const showTableHeader = ref(true)
      const { containerHeight } = withSetup(() =>
        useTableHeight({
          showTableHeader,
          paginationHeight: ref(32),
          tableHeaderHeight: ref(44),
          paginationSpacing: ref(8)
        })
      )
      expect(containerHeight.value.height).toBe('calc(100% - 56px)')

      showTableHeader.value = false
      expect(containerHeight.value.height).toBe('100%')
    })
  })

  describe('自定义间距', () => {
    it('paginationSpacing=0 时只减去 header 高度', () => {
      // offset = 44 (header) + 12 (TABLE_HEADER_SPACING) = 56
      const { containerHeight } = withSetup(() =>
        useTableHeight({
          showTableHeader: ref(true),
          paginationHeight: ref(32),
          tableHeaderHeight: ref(44),
          paginationSpacing: ref(0)
        })
      )
      expect(containerHeight.value.height).toBe('calc(100% - 56px)')
    })
  })
})
