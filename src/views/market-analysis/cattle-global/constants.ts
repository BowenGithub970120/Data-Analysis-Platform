import { COUNTRY_IDS } from '@/types/cattle-global'

// Tab keys — 从 COUNTRY_IDS 推导（单一真相来源），外加非国家 Tab
// 注：COUNTRY_IDS 顺序 = ['brazil','argentina','uruguay','usa','canada','australia','new_zealand','europe']
export const TAB_KEYS = {
  BRAZIL: COUNTRY_IDS[0],
  ARGENTINA: COUNTRY_IDS[1],
  URUGUAY: COUNTRY_IDS[2],
  USA: COUNTRY_IDS[3],
  CANADA: COUNTRY_IDS[4],
  AUSTRALIA: COUNTRY_IDS[5],
  NEW_ZEALAND: COUNTRY_IDS[6],
  EUROPE: COUNTRY_IDS[7],
  CLIMATE: 'climate' as const,
  GLOBAL: 'global' as const,
  PASTURE: 'pasture' as const,
  SHIPPING: 'shipping' as const
} as const

// Section keys — 产业链段标识
export const SECTION_KEYS = {
  FEED: 'feed',
  LIVE_CATTLE: 'live-cattle',
  SLAUGHTER: 'slaughter',
  BEEF_PRICE: 'beef-price',
  EXPORT: 'export'
} as const

// Chain types
export const CHAIN_TYPES = {
  FEED: 'feed',
  LIVE_CATTLE: 'live-cattle',
  SLAUGHTER: 'slaughter',
  BEEF_PRICE: 'beef-price',
  EXPORT: 'export'
} as const
