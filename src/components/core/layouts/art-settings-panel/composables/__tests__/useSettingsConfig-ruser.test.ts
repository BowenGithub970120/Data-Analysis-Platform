/**
 * useSettingsConfig - R_USER 水印开关 disabled 功能测试
 *
 * 验证：
 * 1. R_USER 时 watermarkVisible 配置项的 disabled 回调返回 true
 * 2. 非 R_USER 时 disabled 回调返回 false
 * 3. 空值防御
 */
import { describe, it, expect, beforeEach, vi } from 'vitest'
import { ref, computed } from 'vue'
import { setActivePinia, createPinia } from 'pinia'

// ── 可动态控制的 userStore.info ──────────────────────────────────────────────
const mockUserInfo = ref<Partial<{ roles: string[] }>>({})

// ── Mock @/store/modules/user ────────────────────────────────────────────────
// 注意：Pinia store 会自动解包 ref，所以 userStore.info 返回的是 .value 的值。
// Mock 中使用 getter 模拟此行为。
vi.mock('@/store/modules/user', () => ({
  useUserStore: () => ({
    get info() {
      return mockUserInfo.value
    }
  })
}))

// ── Mock @/config ────────────────────────────────────────────────────────────
vi.mock('@/config', () => ({
  default: {
    systemInfo: { name: '测试系统' },
    systemMainColor: [],
    settingThemeList: [],
    menuLayoutList: []
  }
}))

// ── Mock config/modules/header-bar ───────────────────────────────────────────
vi.mock('@/config/modules/header-bar', () => ({
  headerBarConfig: {}
}))

// ── Mock vue-i18n ────────────────────────────────────────────────────────────
vi.mock('vue-i18n', () => ({
  useI18n: () => ({
    t: (key: string) => key
  })
}))

// ── 导入被测函数 ──────────────────────────────────────────────────────────────
import { useSettingsConfig } from '../useSettingsConfig'

describe('useSettingsConfig - R_USER 水印开关 disabled', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    mockUserInfo.value = {}
  })

  describe('场景: watermarkVisible 的 disabled 回调', () => {
    function getWatermarkConfig() {
      const { basicSettingsConfig } = useSettingsConfig()
      return basicSettingsConfig.value.find((item) => item.key === 'watermarkVisible')
    }

    it('配置项存在且 key 为 watermarkVisible', () => {
      const config = getWatermarkConfig()
      expect(config).toBeDefined()
      expect(config!.key).toBe('watermarkVisible')
    })

    it('配置项类型为 switch', () => {
      const config = getWatermarkConfig()
      expect(config!.type).toBe('switch')
    })

    it('配置项包含 disabled 回调', () => {
      const config = getWatermarkConfig()
      expect(config!.disabled).toBeDefined()
      expect(typeof config!.disabled).toBe('function')
    })

    it('R_USER 时 disabled 回调返回 true', () => {
      mockUserInfo.value = { roles: ['R_USER'] }
      const config = getWatermarkConfig()
      expect(config!.disabled!()).toBe(true)
    })

    it('R_SUPER 时 disabled 回调返回 false', () => {
      mockUserInfo.value = { roles: ['R_SUPER'] }
      const config = getWatermarkConfig()
      expect(config!.disabled!()).toBe(false)
    })

    it('R_ADMIN 时 disabled 回调返回 false', () => {
      mockUserInfo.value = { roles: ['R_ADMIN'] }
      const config = getWatermarkConfig()
      expect(config!.disabled!()).toBe(false)
    })

    it('info 为空对象时 disabled 回调返回 false（不报错）', () => {
      mockUserInfo.value = {}
      const config = getWatermarkConfig()
      expect(() => config!.disabled!()).not.toThrow()
      expect(config!.disabled!()).toBe(false)
    })

    it('info.roles 为 undefined 时 disabled 回调不报错', () => {
      mockUserInfo.value = { roles: undefined as unknown as string[] }
      const config = getWatermarkConfig()
      expect(() => config!.disabled!()).not.toThrow()
      expect(config!.disabled!()).toBe(false)
    })

    it('info.roles 为 null 时 disabled 回调不报错', () => {
      mockUserInfo.value = { roles: null as unknown as string[] }
      const config = getWatermarkConfig()
      expect(() => config!.disabled!()).not.toThrow()
      expect(config!.disabled!()).toBe(false)
    })

    it('info.roles 不是数组时 disabled 回调不报错', () => {
      mockUserInfo.value = { roles: 'R_USER' as unknown as string[] }
      const config = getWatermarkConfig()
      expect(() => config!.disabled!()).not.toThrow()
      expect(config!.disabled!()).toBe(false)
    })

    it('info.roles 是空数组时 disabled 回调返回 false', () => {
      mockUserInfo.value = { roles: [] }
      const config = getWatermarkConfig()
      expect(config!.disabled!()).toBe(false)
    })

    it('响应性：动态切换角色后 disabled 回调结果随之变化', () => {
      const config = getWatermarkConfig()

      mockUserInfo.value = { roles: ['R_SUPER'] }
      expect(config!.disabled!()).toBe(false)

      mockUserInfo.value = { roles: ['R_USER'] }
      expect(config!.disabled!()).toBe(true)

      mockUserInfo.value = { roles: ['R_ADMIN'] }
      expect(config!.disabled!()).toBe(false)
    })
  })

  describe('场景: 其他设置项不受影响', () => {
    it('非 watermarkVisible 的设置项没有 disabled 回调', () => {
      const { basicSettingsConfig } = useSettingsConfig()
      const otherSettings = basicSettingsConfig.value.filter(
        (item) => item.key !== 'watermarkVisible'
      )
      for (const setting of otherSettings) {
        expect(setting.disabled).toBeUndefined()
      }
    })
  })
})
