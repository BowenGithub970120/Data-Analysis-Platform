/**
 * 数据字典枚举
 *
 * 定义系统中使用的所有字典类型
 * 使用枚举可以提供类型安全和代码提示
 *
 * 颜色策略：优先从后端 dict_items.color 读取，DictTagColorMap 仅作兜底
 *
 * @module enums/dictEnum
 */

import type { TagProps } from '@/utils/element'

/**
 * 字典类型枚举
 * 对应数据库中 dict_type 表的 code 字段
 */
export enum DictType {
  /** 性别 */
  SEX = 'sex',

  /** 状态 */
  STATUS = 'status',

  /** 国际化范围 */
  I18N_SCOPE = 'i18nScope',

  /** 角色状态 */
  ROLE_STATUS = 'roleStatus',

  /** 部门状态 */
  DEPT_STATUS = 'deptStatus',

  /** 菜单类型 */
  MENU_TYPE = 'menuType',

  /** 菜单状态 */
  MENU_STATUS = 'menuStatus',

  /** 登录状态 */
  LOGIN_STATUS = 'loginStatus',

  /** 文章状态 */
  ARTICLE_STATUS = 'articleStatus',

  /** 文章分类 */
  ARTICLE_CATEGORY = 'articleCategory',

  /** 日志类型 */
  LOG_TYPE = 'logType',

  /** 日志级别 */
  LOG_LEVEL = 'logLevel',

  /** 操作类型 */
  OPERATION_TYPE = 'operationType',

  /** 是否 */
  YES_NO = 'yesNo',

  /** 显示隐藏 */
  SHOW_HIDE = 'showHide',

  /** 爬虫状态 */
  CRAWLER_STATUS = 'crawlerStatus',

  /** 客户类型 */
  CUSTOMER_TYPE = 'customerType',

  /** 产品分类（市场数据） */
  PRODUCT_CATEGORY = 'productCategory',

  /** 供货类型（市场数据） */
  SUPPLY_TYPE = 'supplyType',

  /** 产地（市场数据） */
  ORIGIN = 'origin',

  /** 厂号（市场数据） */
  FACTORY_CODE = 'factoryCode',

  /** 部位（市场数据） */
  PART = 'part',

  /** 饲养方式（市场数据） */
  FEEDING_MODE = 'feedingMode',

  /** 货币类型（市场数据 v1.2） */
  CURRENCY_TYPE = 'currencyType',

  /** 等级（市场数据 v1.2） */
  GRADE = 'grade',

  /** 价格类型（市场数据 v1.2） */
  PRICE_TYPE = 'priceType'
}

/**
 * 字典标签颜色映射（兜底）
 *
 * 当后端 dict_items.color 为空或前端未加载 dictMap 时，使用此映射作为 fallback。
 * 新增字典类型应优先在后端 dict_items 表中设置 color，不要在此处追加硬编码。
 */
export const DictTagColorMap: Record<string, Record<string, TagProps['type']>> = {
  // ── 系统字典 ──────────────────────────────────────────────────────────────
  [DictType.STATUS]: {
    '1': 'success',
    '2': 'danger',
    '0': 'info'
  },
  [DictType.SEX]: {
    '1': 'primary',
    '2': 'danger',
    '0': 'info'
  },
  [DictType.I18N_SCOPE]: {
    '1': 'primary',
    '2': 'success',
    '3': 'warning'
  },
  [DictType.ROLE_STATUS]: {
    '1': 'success',
    '0': 'danger'
  },
  [DictType.DEPT_STATUS]: {
    '1': 'success',
    '0': 'danger'
  },
  [DictType.MENU_TYPE]: {
    '1': 'primary',
    '2': 'success',
    '3': 'warning'
  },
  [DictType.MENU_STATUS]: {
    '1': 'success',
    '0': 'danger'
  },
  [DictType.LOGIN_STATUS]: {
    success: 'success',
    failed: 'danger',
    blocked: 'warning'
  },
  [DictType.ARTICLE_STATUS]: {
    published: 'success',
    draft: 'warning',
    archived: 'danger'
  },
  [DictType.LOG_LEVEL]: {
    info: 'info',
    warn: 'warning',
    error: 'danger',
    debug: 'primary'
  },
  [DictType.OPERATION_TYPE]: {
    create: 'success',
    update: 'primary',
    delete: 'danger',
    query: 'info'
  },
  [DictType.YES_NO]: {
    '1': 'success',
    '0': 'info'
  },
  [DictType.SHOW_HIDE]: {
    '1': 'success',
    '0': 'info'
  },
  [DictType.CRAWLER_STATUS]: {
    running: 'success',
    stopped: 'info',
    completed: 'primary',
    failed: 'danger'
  },
  [DictType.CUSTOMER_TYPE]: {
    potential: 'info',
    formal: 'success',
    vip: 'warning',
    lost: 'danger'
  }
  // ── 市场数据字典：颜色由后端 dict_items.color 提供，不再硬编码 ──────────
}

/**
 * 从后端 dictMap 中查找颜色
 *
 * 优先使用后端 dict_items.color 字段，实现"在 /data-center/dict 页面改颜色，前端自动生效"。
 *
 * @param dictMap   后端加载的字典映射（key = typeCode, value = DictListItem[]）
 * @param dictType  字典类型 code
 * @param value     字典值
 * @returns ElTag type，未找到返回空字符串（由调用方 fallback）
 */
export function getDictColorFromMap(
  dictMap: Record<string, Api.DataCenter.DictListItem[]>,
  dictType: DictType | string,
  value: string | number
): TagProps['type'] | '' {
  if (!dictMap || !value) return ''
  const items = dictMap[dictType]
  if (!items || !items.length) return ''
  const item = items.find((i) => String(i.value) === String(value))
  if (item?.color) return item.color as TagProps['type']
  return ''
}

/**
 * 获取字典标签颜色
 *
 * 纯函数版本（不依赖 Store），仅从 DictTagColorMap 兜底读取。
 * 在需要 Store 优先的场景，应使用 getDictColorFromMap + 此函数组合。
 *
 * @param dictType 字典类型
 * @param value 字典值
 * @returns ElTag type
 */
export function getDictTagColor(dictType: DictType, value: string | number): string {
  const colorMap = DictTagColorMap[dictType]
  if (!colorMap) return 'info'

  const color = colorMap[String(value)]
  return color || 'info'
}
