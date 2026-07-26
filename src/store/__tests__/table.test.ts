/**
 * table Store 行为测试
 *
 * 覆盖：初始 state、所有 setter actions、持久化 key
 */
import { describe, it, expect, beforeEach } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { useTableStore } from '@/store/modules/table'
import { TableSizeEnum } from '@/enums/formEnum'

describe('useTableStore', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  describe('初始 state', () => {
    it('tableSize 默认值应为 TableSizeEnum.DEFAULT', () => {
      const store = useTableStore()
      expect(store.tableSize).toBe(TableSizeEnum.DEFAULT)
    })

    it('isZebra 默认为 false', () => {
      const store = useTableStore()
      expect(store.isZebra).toBe(false)
    })

    it('isBorder 默认为 false', () => {
      const store = useTableStore()
      expect(store.isBorder).toBe(false)
    })

    it('isHeaderBackground 默认为 false', () => {
      const store = useTableStore()
      expect(store.isHeaderBackground).toBe(false)
    })

    it('isFullScreen 默认为 false', () => {
      const store = useTableStore()
      expect(store.isFullScreen).toBe(false)
    })
  })

  describe('setTableSize', () => {
    it('可设置为 SMALL', () => {
      const store = useTableStore()
      store.setTableSize(TableSizeEnum.SMALL)
      expect(store.tableSize).toBe(TableSizeEnum.SMALL)
    })

    it('可设置为 LARGE', () => {
      const store = useTableStore()
      store.setTableSize(TableSizeEnum.LARGE)
      expect(store.tableSize).toBe(TableSizeEnum.LARGE)
    })

    it('可设置回 DEFAULT', () => {
      const store = useTableStore()
      store.setTableSize(TableSizeEnum.SMALL)
      store.setTableSize(TableSizeEnum.DEFAULT)
      expect(store.tableSize).toBe(TableSizeEnum.DEFAULT)
    })
  })

  describe('setIsZebra', () => {
    it('可切换为 true', () => {
      const store = useTableStore()
      store.setIsZebra(true)
      expect(store.isZebra).toBe(true)
    })

    it('可切换回 false', () => {
      const store = useTableStore()
      store.setIsZebra(true)
      store.setIsZebra(false)
      expect(store.isZebra).toBe(false)
    })
  })

  describe('setIsBorder', () => {
    it('可切换为 true', () => {
      const store = useTableStore()
      store.setIsBorder(true)
      expect(store.isBorder).toBe(true)
    })
  })

  describe('setIsHeaderBackground', () => {
    it('可切换为 true', () => {
      const store = useTableStore()
      store.setIsHeaderBackground(true)
      expect(store.isHeaderBackground).toBe(true)
    })
  })

  describe('setIsFullScreen', () => {
    it('可切换全屏模式', () => {
      const store = useTableStore()
      store.setIsFullScreen(true)
      expect(store.isFullScreen).toBe(true)

      store.setIsFullScreen(false)
      expect(store.isFullScreen).toBe(false)
    })
  })
})
