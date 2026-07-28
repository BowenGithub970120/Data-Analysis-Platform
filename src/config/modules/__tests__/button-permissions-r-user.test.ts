/**
 * 验证 getUnifiedButtonPermissionRoleMap() 中 R_USER 角色包含 view-config
 * 以及 config/export 等被正确过滤
 */
import { describe, it, expect } from 'vitest'
import { getUnifiedButtonPermissionRoleMap } from '../button-permissions'

describe('R_USER 角色按钮权限验证', () => {
  const roleMap = getUnifiedButtonPermissionRoleMap()
  const rUserPermissions = roleMap.get('R_USER')

  it('R_USER 角色存在于 roleMap 中', () => {
    expect(rUserPermissions).toBeDefined()
  })

  const rUserSet = rUserPermissions || new Set<string>()

  it('R_USER 包含 view-config（应被保留）', () => {
    expect(rUserSet.has('market-analysis:macro-analysis:view-config')).toBe(true)
  })

  it('R_USER 不包含 config（应被 DENY_PATTERNS 过滤）', () => {
    expect(rUserSet.has('market-analysis:macro-analysis:config')).toBe(false)
  })

  it('R_USER 不包含 upload（应被 DENY_PATTERNS 过滤）', () => {
    expect(rUserSet.has('market-analysis:macro-analysis:upload')).toBe(false)
  })

  it('R_USER 不包含 export（应被 DENY_PATTERNS 过滤）', () => {
    expect(rUserSet.has('market-analysis:macro-analysis:export')).toBe(false)
  })

  it('R_USER 不包含 download（应被 DENY_PATTERNS 过滤）', () => {
    expect(rUserSet.has('market-analysis:macro-analysis:download')).toBe(false)
  })
})
