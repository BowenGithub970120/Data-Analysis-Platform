/**
 * console-price-sub — 核心价格域子源映射（呈现层覆盖表）
 *
 * 契约红线：`composables/` 12 文件只读不改。
 * `console-domain-catalog.ts:88` 里 `mooket.settingsDomain = 'mooket-auth'`，
 * 导致状态表牧集行「配置」打开的是**授权域**（改了半天配置存到了错的地方，界面上看不出异常）。
 *
 * → 本表在**呈现层**覆盖该落点：牧集行「配置」→ `core-price` 域 + 「牧集」子源。
 * → 「授权」入口**不受本表影响**，仍走 `mooket-auth` 域（同一功能不许有两个落点）。
 *
 * 本表必须有单测锁定（SPEC 3.10 原则②）：
 * 1. 牧集行 config → ('core-price', '牧集')
 * 2. 牧集行 auth → ('mooket-auth')，不得被覆盖表污染
 */

/** 核心价格域 6 子源（设置中心 price 域子源 tab 顺序） */
export const PRICE_SUB_SOURCES = [
  '肉交所',
  '必孚',
  '牧集',
  '牧集宏观',
  '公众号价格',
  '牛小号'
] as const

export type PriceSubSource = (typeof PRICE_SUB_SOURCES)[number]

/** 源 nativeKey → 核心价格子源名 */
export const PRICE_SUB_OF: Record<string, PriceSubSource> = {
  roujiaosuo: '肉交所',
  beeftochina: '必孚',
  mooket: '牧集',
  wechat_price: '公众号价格',
  niuxiaohao: '牛小号'
}

/** 核心价格源设置域 key */
export const PRICE_SETTINGS_DOMAIN = 'core-price'
/** 牧集授权设置域 key */
export const MOOKET_AUTH_DOMAIN = 'mooket-auth'

export interface ConsoleConfigTarget {
  /** 设置域 key */
  domainKey: string
  /** 子源名；null 表示不锁定子源（域级入口走默认子源） */
  sub: string | null
}

/**
 * 行级「配置」的目标域。
 * 覆盖表优先；未覆盖的源回落到自身 settingsDomain；两者皆无则返回 null（配置动作应被禁用）。
 */
export function resolveConfigTarget(
  nativeKey: string | undefined,
  settingsDomain: string | undefined
): ConsoleConfigTarget | null {
  const sub = nativeKey ? PRICE_SUB_OF[nativeKey] : undefined
  if (sub) return { domainKey: PRICE_SETTINGS_DOMAIN, sub }
  if (settingsDomain) return { domainKey: settingsDomain, sub: null }
  return null
}

/**
 * 「授权」入口的目标域：固定 mooket-auth，不得被 PRICE_SUB_OF 污染。
 * 授权状态 / 扫码登录 / 短信验证码登录三块都在这个域里。
 */
export function resolveAuthTarget(): ConsoleConfigTarget {
  return { domainKey: MOOKET_AUTH_DOMAIN, sub: null }
}

/**
 * 源行「配置」/「授权」打开设置中心时的上下文（drawer / body / index 共用契约）。
 */
export interface ConsoleSourceContext {
  domainKey?: string
  nativeKey?: string
  group?: string
  anchor?: string
  /** 呈现层覆盖表解析出的子源名（core-price 域 6 子源）；未指定则走默认子源 */
  sub?: string
}
