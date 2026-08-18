/**
 * 统一「合并记录」层（进口牛肉分析专用）
 *
 * 作用：
 * 1. 统一定义 `MergedRecord` 接口，作为 4 张图（件套套利 / K线 / 部位价差 / 同厂号部位 /
 *    每日涨跌统计）共用的记录形态，消除 useSameFactoryPart / usePartSpreadArbitrage 中
 *    各自重复定义的 `MergedRecord` / `extractDate`。
 * 2. 提供 `toMergedRecords(records)`：把原始 `MarketPriceRecord[]` 过滤 + 映射成
 *    `MergedRecord[]`（部位经 `normalizePart` 归一、日期经 `extractDate` 归一、价格保留
 *    原始元/吨级，仅在聚合时 `/1000` 转元/公斤）。
 * 3. 重导出 `normalizePart` / `extractOptions`，供旧有 composable 直接引用，避免重复代码。
 *
 * 维护：新增厂家/产地/部位无需改这里，映射规则在 `usePartNameMap` 中维护。
 */
import dayjs from 'dayjs'
import { normalizePartName as normalizePart, extractOptions } from '../usePartNameMap'
import { type MarketPriceRecord } from '@/api/market/market-price'

/** 重导出：部位归一并、级联筛选选项提取（保持旧调用点不变） */
export { normalizePart, extractOptions }

/**
 * 合并后的单条价格记录（牛产品，已做基础清洗/归一）
 *
 * - `price` 仍为原始口径（元/吨级），与现有两张图一致；
 *   仅在前向填充 / 每日均价聚合时才 `/1000` 转元/公斤。
 * - `date` 已归一到 `YYYY-MM-DD`。
 */
export interface MergedRecord {
  /** 数据来源 */
  dataSource: string
  /** 产地 */
  origin: string
  /**
   * 供货类型（如「现货」/「期货」）
   * —— 可选：K 线 composable 走自己的 transformRecords/mergeRecords，不设置此字段。
   */
  supplyType?: string
  /**
   * 饲养方式
   * —— 可选：K 线 composable 不设置此字段。
   */
  feedingMode?: string
  /** 部位 */
  part: string
  /** 厂号 */
  factoryCode: string
  /** 价格 */
  price: number
  /** 日期 (YYYY-MM-DD) */
  date: string
  /**
   * 更新时间（用于时间戳去重 / 最近更新展示）
   * —— 可选：K 线 composable 设置此字段；其余 composable 由 toMergedRecords 产出，不设置。
   */
  updatedAt?: string
}

/**
 * 把任意日期字符串（支持 ISO / 纯数字 / 带分隔符）归一为 `YYYY-MM-DD`。
 * 与 useSameFactoryPart / usePartSpreadArbitrage 中原有实现保持一致。
 */
export function extractDate(raw: string): string {
  if (!raw) return ''
  const d = dayjs(raw)
  if (d.isValid()) return d.format('YYYY-MM-DD')
  const m = raw.match(/(\d{4})-?(\d{2})-?(\d{2})/)
  if (m) return `${m[1]}-${m[2]}-${m[3]}`
  return ''
}

/**
 * 把原始市场价记录列表映射为统一的 `MergedRecord[]`。
 *
 * 过滤规则（与现有两张图一致）：只保留 `product_category` 含「牛」的记录
 * （含「牛产品」/ 空 / 任意含「牛」的字符串）。
 *
 * 字段映射与清洗：
 * - `feedingMode` 空 → 补 `'未标注'`
 * - `factoryCode` 空 → 补 `'随机'`
 * - `part` 经 `normalizePart` 归一（前端展示统一）
 * - `price` → `Number`
 * - `date` 经 `extractDate` 归一
 * 末尾过滤掉非法记录（无日期或价格 <= 0）。
 *
 * @param records 原始 API 记录（`MarketPriceRecord[]`）
 * @returns 清洗后的合并记录数组
 */
export function toMergedRecords(records: MarketPriceRecord[]): MergedRecord[] {
  return records
    .filter((r: MarketPriceRecord) => {
      const cat = String(r.product_category ?? '')
      return cat === '牛产品' || !cat || cat.includes('牛')
    })
    .map(
      (r: MarketPriceRecord): MergedRecord => ({
        dataSource: String(r.data_source ?? ''),
        origin: String(r.origin ?? ''),
        supplyType: String(r.supply_type ?? ''),
        feedingMode: String(r.feeding_mode ?? '').trim() || '未标注',
        part: normalizePart(String(r.product_name ?? '')),
        factoryCode: String(r.factory_code ?? '').trim() || '随机',
        price: Number(r.price ?? 0),
        date: extractDate(String(r.date ?? ''))
      })
    )
    .filter((r) => r.date && r.price > 0)
}
