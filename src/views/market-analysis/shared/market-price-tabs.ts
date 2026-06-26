export const MARKET_PRICE_TABS = [
  { label: '肉交所数据', name: 'roujiaosuo' },
  { label: '必孚数据', name: 'beefo' },
  { label: '牧集数据', name: 'mooket' },
  { label: '宏观数据', name: 'mooket-macro' },
  { label: '微信小程序', name: 'wechat' },
  { label: '微信公众号', name: 'wechat-oa' },
  { label: '牛肉进口', name: 'import-data' },
  { label: 'CIFER查询', name: 'cifer' },
  { label: '输华肉类', name: 'meat' }
] as const

export type MarketPriceTabName = (typeof MARKET_PRICE_TABS)[number]['name']
