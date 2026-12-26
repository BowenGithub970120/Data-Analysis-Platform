/**
 * customs-schedule — 海关双源读写映射（SPEC §3.14 第 4 条：断言两源互不覆盖）
 *
 * 缺陷②：现网 saveCiferConfig / saveMeatConfig 都写 `enabled`、load*Config 又都读
 * `data.enabled` → 后写的覆盖先写的。修复后的映射必须满足：
 * - 读回：cifer 读 `cifer_enabled ?? enabled`，meat 读 `meat_enabled ?? enabled`
 * - 写入：各自双写（enabled + cifer_enabled / enabled + meat_enabled）
 * - 两源的 payload 写入互不携带对方键 → 后端合并时互不覆盖
 */

import { describe, it, expect } from 'vitest'
import {
  CIFER_CATEGORY_OPTIONS,
  CUSTOMS_INTERVAL_OPTIONS,
  readCiferSchedule,
  readMeatSchedule,
  writeCiferPayload,
  writeMeatPayload
} from '../customs-schedule'

describe('customs-schedule · 双开关独立读写（§3.14 第 4 条）', () => {
  it('读回：cifer_enabled 优先于 enabled（兼容回落）', () => {
    expect(readCiferSchedule({ cifer_enabled: true, enabled: false }).enabled).toBe(true)
    expect(readCiferSchedule({ cifer_enabled: false, enabled: true }).enabled).toBe(false)
    expect(readCiferSchedule({ enabled: true }).enabled).toBe(true)
    expect(readCiferSchedule(null).enabled).toBe(false)
  })

  it('读回：meat_enabled 优先于 enabled（兼容回落）', () => {
    expect(readMeatSchedule({ meat_enabled: true, enabled: false }).enabled).toBe(true)
    expect(readMeatSchedule({ meat_enabled: false, enabled: true }).enabled).toBe(false)
    expect(readMeatSchedule({ enabled: true }).enabled).toBe(true)
  })

  it('写入：CIFER 双写 enabled + cifer_enabled，间隔/类别落在各自键', () => {
    const payload = writeCiferPayload({
      enabled: true,
      interval_hours: 6,
      categories: ['0101', '18']
    })
    expect(payload.enabled).toBe(true)
    expect(payload.cifer_enabled).toBe(true)
    expect(payload.cifer_interval_hours).toBe(6)
    expect(payload.cifer_categories).toEqual(['0101', '18'])
  })

  it('写入：meat 双写 enabled + meat_enabled', () => {
    const payload = writeMeatPayload({ enabled: false, interval_hours: 24 })
    expect(payload.enabled).toBe(false)
    expect(payload.meat_enabled).toBe(false)
    expect(payload.meat_interval_hours).toBe(24)
  })

  it('核心断言：两源 payload 互不携带对方键 → 合并后互不覆盖', () => {
    const cifer = writeCiferPayload({ enabled: true, interval_hours: 3, categories: ['0102'] })
    const meat = writeMeatPayload({ enabled: false, interval_hours: 12 })
    expect(cifer).not.toHaveProperty('meat_enabled')
    expect(meat).not.toHaveProperty('cifer_enabled')
    // 模拟后端合并两份 payload：meat 后写不覆盖 cifer 的开关
    const merged = { ...cifer, ...meat }
    expect(merged.cifer_enabled).toBe(true)
    expect(merged.meat_enabled).toBe(false)
  })

  it('C4 裁定：间隔为小时制 6 档下拉（0.5/1/3/6/12/24），无自由输入', () => {
    expect(CUSTOMS_INTERVAL_OPTIONS.map((o) => o.value)).toEqual([0.5, 1, 3, 6, 12, 24])
    expect(CUSTOMS_INTERVAL_OPTIONS.map((o) => o.label)).toEqual([
      '30分钟',
      '1小时',
      '3小时',
      '6小时',
      '12小时',
      '24小时'
    ])
  })

  it('C4 裁定：爬取类别为多选 4 项 code（0101/0102/0103/18），无非法 code', () => {
    expect(CIFER_CATEGORY_OPTIONS.map((c) => c.code)).toEqual(['0101', '0102', '0103', '18'])
    expect(CIFER_CATEGORY_OPTIONS.map((c) => c.label)).toEqual([
      '牛肉产品',
      '猪肉产品',
      '羊肉产品',
      '水产品'
    ])
  })
})
