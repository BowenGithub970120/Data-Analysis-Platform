/**
 * 验证 getMergedButtonPermissionConfig() 的 AUTH_MARK_META extraActions 注入修复
 *
 * 测试用例：
 *  1. market-analysis:macro-analysis:view-config
 *  2. market-analysis:macro-analysis:config
 *  3. market-analysis:macro-analysis:upload
 *  4. market-analysis:macro-analysis:download
 *  5. market-analysis:macro-analysis:train
 *  6. market-analysis:insight:config
 *  7. market-analysis:insight:save-settings
 *  8. market-analysis:insight:exog
 *  9. market-analysis:insight:version
 */
import { describe, it, expect } from 'vitest'
import { getAllUnifiedButtonPermissionKeys } from '../button-permissions'

const REQUIRED_KEYS = [
  'market-analysis:macro-analysis:view-config',
  'market-analysis:macro-analysis:config',
  'market-analysis:macro-analysis:upload',
  'market-analysis:macro-analysis:download',
  'market-analysis:macro-analysis:train',
  'market-analysis:insight:config',
  'market-analysis:insight:save-settings',
  'market-analysis:insight:exog',
  'market-analysis:insight:version'
] as const

describe('AUTH_MARK_META extraActions 注入修复验证', () => {
  // 一次性获取所有 unified keys，避免重复调用
  const allKeys = getAllUnifiedButtonPermissionKeys()
  const keySet = new Set(allKeys)

  it('getAllUnifiedButtonPermissionKeys() 返回非空数组', () => {
    expect(allKeys.length).toBeGreaterThan(0)
  })

  for (const requiredKey of REQUIRED_KEYS) {
    it(`包含 "${requiredKey}"`, () => {
      expect(keySet.has(requiredKey)).toBe(true)
    })
  }
})
