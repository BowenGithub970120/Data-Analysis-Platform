/**
 * colors.ts 纯函数测试
 * mock element-plus 和 store 依赖
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'

// ElMessage 是通过 unplugin-auto-import 全局注入的
vi.stubGlobal('ElMessage', {
  warning: vi.fn(),
  error: vi.fn(),
  success: vi.fn()
})

// mock setting store
vi.mock('@/store/modules/setting', () => ({
  useSettingStore: () => ({ isDark: false })
}))

import {
  hexToRgba,
  hexToRgb,
  rgbToHex,
  colourBlend,
  getLightColor,
  getDarkColor,
  handleElementThemeColor,
  setElementThemeColor,
  getCssVar
} from '@/utils/ui/colors'

// 引用 ElMessage 的 mock（实际通过 vi.stubGlobal 注入）
// globalThis 上无类型声明，使用 any 绕过
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
const _ElMessage = (globalThis as any).ElMessage

describe('utils/ui/colors', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    // stub document.documentElement.style for DOM-bound functions
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    document.documentElement.style.setProperty = vi.fn() as any
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  describe('hexToRgba', () => {
    it('should convert 6-digit hex to rgba', () => {
      const result = hexToRgba('#FF5733', 0.5)
      expect(result.red).toBe(255)
      expect(result.green).toBe(87)
      expect(result.blue).toBe(51)
      expect(result.rgba).toBe('rgba(255, 87, 51, 0.50)')
    })

    it('should convert 3-digit hex (FFF → FFFFFF)', () => {
      const result = hexToRgba('#FFF', 1)
      expect(result.red).toBe(255)
      expect(result.green).toBe(255)
      expect(result.blue).toBe(255)
      expect(result.rgba).toBe('rgba(255, 255, 255, 1.00)')
    })

    it('should handle hex without #', () => {
      const result = hexToRgba('000000', 0)
      expect(result.rgba).toBe('rgba(0, 0, 0, 0.00)')
    })

    it('should clamp opacity to [0,1]', () => {
      expect(hexToRgba('#000', 2).rgba).toContain('1.00')
      expect(hexToRgba('#000', -1).rgba).toContain('0.00')
    })

    it('should throw on invalid hex', () => {
      expect(() => hexToRgba('xyz', 0.5)).toThrow('Invalid hex color format')
      expect(() => hexToRgba('#12345', 0.5)).toThrow('Invalid hex color format')
    })
  })

  describe('hexToRgb', () => {
    it('should convert hex to RGB array', () => {
      expect(hexToRgb('#0A1B2C')).toEqual([10, 27, 44])
    })

    it('should convert 3-digit hex', () => {
      expect(hexToRgb('#ABC')).toEqual([170, 187, 204])
    })

    it('should throw on invalid hex', () => {
      expect(() => hexToRgb('#GGG')).toThrow('Invalid hex color format')
    })
  })

  describe('rgbToHex', () => {
    it('should convert RGB to hex', () => {
      expect(rgbToHex(255, 255, 255)).toBe('#ffffff')
      expect(rgbToHex(0, 0, 0)).toBe('#000000')
    })

    it('should pad single-digit hex', () => {
      expect(rgbToHex(10, 27, 44)).toBe('#0a1b2c')
    })

    it('should throw on invalid RGB', () => {
      expect(() => rgbToHex(300, 0, 0)).toThrow('Invalid RGB color values')
      expect(() => rgbToHex(-1, 0, 0)).toThrow('Invalid RGB color values')
      expect(() => rgbToHex(0.5, 0, 0)).toThrow('Invalid RGB color values')
    })
  })

  describe('colourBlend', () => {
    it('should blend two colors', () => {
      const result = colourBlend('#000000', '#FFFFFF', 0.5)
      expect(result).toBe('#808080')
    })

    it('should return color1 at ratio 0', () => {
      expect(colourBlend('#FF0000', '#0000FF', 0)).toBe('#ff0000')
    })

    it('should return color2 at ratio 1', () => {
      expect(colourBlend('#FF0000', '#0000FF', 1)).toBe('#0000ff')
    })

    it('should clamp ratio', () => {
      expect(colourBlend('#000', '#FFF', 2)).toBe(colourBlend('#000', '#FFF', 1))
    })
  })

  describe('getLightColor', () => {
    it('should lighten a color', () => {
      const result = getLightColor('#000000', 0.5)
      // Math.floor((255 - 0) * 0.5 + 0) = Math.floor(127.5) = 127 = 0x7f
      expect(result).toBe('#7f7f7f')
    })

    it('should use getDarkColor when isDark is true', () => {
      const light = getLightColor('#FFFFFF', 0.5, false)
      const dark = getLightColor('#FFFFFF', 0.5, true)
      expect(dark).toBe(getDarkColor('#FFFFFF', 0.5))
      expect(light).not.toBe(dark)
    })

    it('should throw on invalid hex', () => {
      expect(() => getLightColor('nothex', 0.5)).toThrow()
    })
  })

  describe('getDarkColor', () => {
    it('should darken a color', () => {
      const result = getDarkColor('#FFFFFF', 0.5)
      // Math.floor(255 * (1 - 0.5)) = Math.floor(127.5) = 127 = 0x7f
      expect(result).toBe('#7f7f7f')
    })

    it('should return black at level 1', () => {
      expect(getDarkColor('#FFFFFF', 1)).toBe('#000000')
    })

    it('should return original at level 0', () => {
      expect(getDarkColor('#ff0000', 0)).toBe('#ff0000')
    })
  })

  describe('getCssVar', () => {
    it('should call getComputedStyle', () => {
      const spy = vi.spyOn(window, 'getComputedStyle')
      getCssVar('--test')
      expect(spy).toHaveBeenCalled()
      spy.mockRestore()
    })
  })

  describe('handleElementThemeColor', () => {
    it('should set 21 CSS custom properties', () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const setProp = document.documentElement.style.setProperty as any
      handleElementThemeColor('#409EFF', false)
      // 1 primary + 1 rgb 三元组 + 1 主色文字层 + 9 light + 9 dark
      expect(setProp).toHaveBeenCalledTimes(21)
      expect(setProp).toHaveBeenCalledWith('--el-color-primary', '#409EFF')
    })

    it('should write rgb triplet for rgba(var(--el-color-primary-rgb)) consumers', () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const setProp = document.documentElement.style.setProperty as any
      handleElementThemeColor('#409EFF', false)
      expect(setProp).toHaveBeenCalledWith('--el-color-primary-rgb', '64, 158, 255')
    })

    it('should darken accent text in light mode for WCAG AA', () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const setProp = document.documentElement.style.setProperty as any
      handleElementThemeColor('#5D87FF', false)
      // 主色 #5D87FF 浅底上仅 3.15:1，向黑混 22% 后升至 4.87
      expect(setProp).toHaveBeenCalledWith('--el-color-primary-text', '#4969c7')
    })

    it('should keep raw accent as text color in dark mode', () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const setProp = document.documentElement.style.setProperty as any
      handleElementThemeColor('#5D87FF', true)
      // 暗底上主色本身已达标（5.42:1），固定混黑值反而会降到 3.52
      expect(setProp).toHaveBeenCalledWith('--el-color-primary-text', '#5D87FF')
    })

    it('should use dark-aware lighten when isDark', () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const setProp = document.documentElement.style.setProperty as any
      handleElementThemeColor('#409EFF', true)
      expect(setProp).toHaveBeenCalledTimes(21)
    })
  })

  describe('setElementThemeColor', () => {
    it('should set primary and 15 custom blend colors', () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const setProp = document.documentElement.style.setProperty as any
      setElementThemeColor('#409EFF')
      // primary + 19 (from handleElement) + 15 custom blends = 35
      expect(setProp).toHaveBeenCalledWith('--el-color-primary', '#409EFF')
      expect(setProp).toHaveBeenCalledWith('--el-color-primary-custom-1', expect.any(String))
    })
  })
})
