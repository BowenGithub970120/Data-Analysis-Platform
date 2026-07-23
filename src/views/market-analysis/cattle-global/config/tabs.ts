/**
 * Cattle Global Tab 配置常量
 *
 * 从 index.vue 拆分出来，避免巨石组件。
 * 导出：outerTabs、countryFlagMap、countryTabs、specialTabs
 */

import { computed } from 'vue'
import type { CountryId, OuterTabConfig } from '@/types/cattle-global'
import { TAB_KEYS } from '../constants'

/** 全部外层 Tab 配置（8 个国家 + 气候 + 全球供需平衡表） */
export const outerTabs: OuterTabConfig[] = [
  {
    name: TAB_KEYS.BRAZIL,
    label: '巴西',
    shortLabel: '巴西',
    countryId: TAB_KEYS.BRAZIL,
    hasSubTabs: true
  },
  {
    name: TAB_KEYS.ARGENTINA,
    label: '阿根廷',
    shortLabel: '阿根廷',
    countryId: TAB_KEYS.ARGENTINA,
    hasSubTabs: true
  },
  {
    name: TAB_KEYS.URUGUAY,
    label: '乌拉圭',
    shortLabel: '乌拉圭',
    countryId: TAB_KEYS.URUGUAY,
    hasSubTabs: true
  },
  {
    name: TAB_KEYS.USA,
    label: '美国',
    shortLabel: '美国',
    countryId: TAB_KEYS.USA,
    hasSubTabs: true
  },
  {
    name: TAB_KEYS.CANADA,
    label: '加拿大',
    shortLabel: '加拿大',
    countryId: TAB_KEYS.CANADA,
    hasSubTabs: true
  },
  {
    name: TAB_KEYS.AUSTRALIA,
    label: '澳大利亚',
    shortLabel: '澳大利亚',
    countryId: TAB_KEYS.AUSTRALIA,
    hasSubTabs: true
  },
  {
    name: TAB_KEYS.NEW_ZEALAND,
    label: '新西兰',
    shortLabel: '新西兰',
    countryId: TAB_KEYS.NEW_ZEALAND,
    hasSubTabs: true
  },
  {
    name: TAB_KEYS.EUROPE,
    label: '欧盟',
    shortLabel: '欧盟',
    countryId: TAB_KEYS.EUROPE,
    hasSubTabs: true
  },
  {
    name: TAB_KEYS.MEXICO,
    label: '墨西哥',
    shortLabel: '墨西哥',
    countryId: TAB_KEYS.MEXICO,
    hasSubTabs: true
  },
  {
    name: TAB_KEYS.PARAGUAY,
    label: '巴拉圭',
    shortLabel: '巴拉圭',
    countryId: TAB_KEYS.PARAGUAY,
    hasSubTabs: true
  },
  {
    name: TAB_KEYS.INDIA,
    label: '印度',
    shortLabel: '印度',
    countryId: TAB_KEYS.INDIA,
    hasSubTabs: true
  },
  {
    name: TAB_KEYS.JAPAN,
    label: '日本',
    shortLabel: '日本',
    countryId: TAB_KEYS.JAPAN,
    hasSubTabs: true
  },
  {
    name: TAB_KEYS.KOREA,
    label: '韩国',
    shortLabel: '韩国',
    countryId: TAB_KEYS.KOREA,
    hasSubTabs: true
  },
  {
    name: TAB_KEYS.SOUTH_AFRICA,
    label: '南非',
    shortLabel: '南非',
    countryId: TAB_KEYS.SOUTH_AFRICA,
    hasSubTabs: true
  },
  {
    name: TAB_KEYS.UK,
    label: '英国',
    shortLabel: '英国',
    countryId: TAB_KEYS.UK,
    hasSubTabs: true
  },
  {
    name: TAB_KEYS.CLIMATE,
    label: '气候分析',
    shortLabel: '气候',
    countryId: null,
    hasSubTabs: false
  },
  {
    name: TAB_KEYS.PASTURE,
    label: '牧区分析',
    shortLabel: '牧区',
    countryId: null,
    hasSubTabs: false
  },
  {
    name: TAB_KEYS.GLOBAL,
    label: '全球供需平衡表',
    shortLabel: '全球供需平衡表',
    countryId: null,
    hasSubTabs: false
  },
  {
    name: TAB_KEYS.SHIPPING,
    label: '海运运价',
    shortLabel: '海运',
    countryId: null,
    hasSubTabs: false
  }
]

/** 国家 Tab（不含气候和全球） */
export const countryTabs = computed(() => outerTabs.filter((t) => t.countryId !== null))

/** 专题 Tab（气候 + 全球） */
export const specialTabs = computed(() => outerTabs.filter((t) => t.countryId === null))

/** 国家 Tab 的国旗 emoji 映射 */
export const countryFlagMap: Record<CountryId, string> = {
  [TAB_KEYS.BRAZIL]: '🇧🇷',
  [TAB_KEYS.ARGENTINA]: '🇦🇷',
  [TAB_KEYS.URUGUAY]: '🇺🇾',
  [TAB_KEYS.USA]: '🇺🇸',
  [TAB_KEYS.CANADA]: '🇨🇦',
  [TAB_KEYS.AUSTRALIA]: '🇦🇺',
  [TAB_KEYS.NEW_ZEALAND]: '🇳🇿',
  [TAB_KEYS.EUROPE]: '🇪🇺',
  [TAB_KEYS.MEXICO]: '🇲🇽',
  [TAB_KEYS.PARAGUAY]: '🇵🇾',
  [TAB_KEYS.INDIA]: '🇮🇳',
  [TAB_KEYS.JAPAN]: '🇯🇵',
  [TAB_KEYS.KOREA]: '🇰🇷',
  [TAB_KEYS.SOUTH_AFRICA]: '🇿🇦',
  [TAB_KEYS.UK]: '🇬🇧'
}
