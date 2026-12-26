/**
 * customs-schedule — 海关双源定时配置的读写映射（纯函数）
 *
 * 缺陷② 修复（SPEC §3.8 / §3.14 第 4 条）：现网 saveCiferConfig / saveMeatConfig 都写
 * `enabled`、load*Config 又都读 `data.enabled` → 两个不同源的数据写进同一键，读回时
 * 后写的覆盖先写的。修法：读回优先各自的 `cifer_enabled` / `meat_enabled`，写入时
 * 双写（`enabled` + 各自键）保证旧后端兼容，两源互不覆盖。
 */
export interface CustomsScheduleInput {
  enabled?: boolean
  interval_hours?: number
  cifer_enabled?: boolean
  cifer_interval_hours?: number
  cifer_categories?: string[]
  meat_enabled?: boolean
  meat_interval_hours?: number
  [key: string]: unknown
}

export interface CiferSchedule {
  enabled: boolean
  interval_hours: number
  categories: string[]
}

export interface MeatSchedule {
  enabled: boolean
  interval_hours: number
}

/** 读回 CIFER：cifer_enabled 优先，兼容回落 data.enabled（CustomsCrawlerPanel.vue:500 语义） */
export function readCiferSchedule(data: CustomsScheduleInput | null | undefined): CiferSchedule {
  return {
    enabled: Boolean(data?.cifer_enabled ?? data?.enabled ?? false),
    interval_hours: data?.cifer_interval_hours ?? data?.interval_hours ?? 24,
    categories: data?.cifer_categories ?? ['0101']
  }
}

/** 读回输华肉类：meat_enabled 优先，兼容回落 data.enabled（:541 语义） */
export function readMeatSchedule(data: CustomsScheduleInput | null | undefined): MeatSchedule {
  return {
    enabled: Boolean(data?.meat_enabled ?? data?.enabled ?? false),
    interval_hours: data?.meat_interval_hours ?? data?.interval_hours ?? 24
  }
}

/** 写 CIFER：双写 enabled + cifer_enabled（:515/:517 语义），两源互不覆盖 */
export function writeCiferPayload(schedule: CiferSchedule): Record<string, unknown> {
  return {
    enabled: schedule.enabled,
    interval_hours: schedule.interval_hours,
    cifer_enabled: schedule.enabled,
    cifer_interval_hours: schedule.interval_hours,
    cifer_categories: schedule.categories
  }
}

/** 写输华肉类：双写 enabled + meat_enabled（:555/:557 语义） */
export function writeMeatPayload(schedule: MeatSchedule): Record<string, unknown> {
  return {
    enabled: schedule.enabled,
    interval_hours: schedule.interval_hours,
    meat_enabled: schedule.enabled,
    meat_interval_hours: schedule.interval_hours
  }
}

/** 监听间隔 6 档（C4 裁定：沿用现网小时制档位，存储仍是小时） */
export const CUSTOMS_INTERVAL_OPTIONS: Array<{ label: string; value: number }> = [
  { label: '30分钟', value: 0.5 },
  { label: '1小时', value: 1 },
  { label: '3小时', value: 3 },
  { label: '6小时', value: 6 },
  { label: '12小时', value: 12 },
  { label: '24小时', value: 24 }
]

/** 爬取类别 4 code（C4 裁定：多选 code，不照效果稿改分钟/单选） */
export const CIFER_CATEGORY_OPTIONS = [
  { code: '0101', label: '牛肉产品' },
  { code: '0102', label: '猪肉产品' },
  { code: '0103', label: '羊肉产品' },
  { code: '18', label: '水产品' }
] as const
