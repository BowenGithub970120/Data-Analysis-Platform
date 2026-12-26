/**
 * console-price-defaults — core-price 域配置归一化（语义自 CrawlerConfig.vue 迁移）
 *
 * 兼容旧 config.json 缺失 wechat_price / niuxiaohao key、旧字段 max_pages → max_records。
 * 迁移时逐项保真：默认账号/关键词清单与克隆语义不变（数据契约不动）。
 */
import type { CrawlerConfig, CrawlerName } from '@/api/system/crawler-core'

// 公众号价格爬虫默认配置（首次打开时预填）
// 注意：此列表仅包含公司/品牌名称，不包含个人身份信息 (PII)
export const DEFAULT_WECHAT_ACCOUNTS = [
  '国际冷链',
  '临鋆国际',
  '鑫雪进出口',
  '中仓国际',
  '天津宝润德',
  '上海一骥',
  '牛小号',
  '食心食意刘舸ge',
  '福瑞牛供应链',
  '冻师傅牧和-徐帅',
  '冻师傅-查理',
  '蔡金素牧和牛羊肉',
  '牧伦食心食意'
]

export const DEFAULT_WECHAT_KEYWORDS = [
  '期货',
  '现货',
  '报盘',
  '报价',
  '价格表',
  '价格单',
  '报价单',
  '成交价',
  '参考价',
  '指导价',
  '市场价',
  '出厂价',
  '批发价',
  '调价',
  '涨价',
  '跌价',
  '降价',
  '今日价',
  '最新价',
  '行情价'
]

/** 深克隆 + 兼容旧 config.json 缺失 key / 旧字段迁移 */
export function normalizeCrawlerConfig(raw: CrawlerConfig): CrawlerConfig {
  const cloned = JSON.parse(JSON.stringify(raw)) as CrawlerConfig
  if (!cloned.wechat_price) {
    cloned.wechat_price = {
      enabled: false,
      schedule: ['09:30', '14:00', '18:00'],
      accounts: [...DEFAULT_WECHAT_ACCOUNTS],
      keywords: [...DEFAULT_WECHAT_KEYWORDS],
      max_articles: 5000,
      after_date: '2026-06-20',
      output_dir: '',
      incremental: false
    }
  }
  if (!cloned.niuxiaohao) {
    cloned.niuxiaohao = {
      enabled: false,
      schedule: ['09:00', '12:00', '15:00', '18:00'],
      max_records: 0,
      start_date: '',
      end_date: ''
    }
  }
  // 兼容旧字段 max_pages → max_records
  if (cloned.niuxiaohao.max_pages !== undefined && cloned.niuxiaohao.max_records === undefined) {
    cloned.niuxiaohao.max_records = cloned.niuxiaohao.max_pages * 20
    delete cloned.niuxiaohao.max_pages
  }
  return cloned
}

/** 设置中心 6 子源 → CrawlerName（tab 顺序 = PRICE_SUB_SOURCES） */
export const PRICE_SUB_NAME_OF: Record<string, CrawlerName> = {
  肉交所: 'roujiaosuo',
  必孚: 'beeftochina',
  牧集: 'mooket',
  牧集宏观: 'mooket_macro',
  公众号价格: 'wechat_price',
  牛小号: 'niuxiaohao'
}
