/**
 * Cattle Global Tab 配置常量
 *
 * 从 index.vue 拆分出来，避免巨石组件。
 * 导出：outerTabs、countryFlagMap、countryTabs、specialTabs
 */

import { computed } from 'vue'
import type { CountryId, OuterTabConfig } from '@/types/cattle-global'

/** 全部外层 Tab 配置（9 个国家 + 中国 + 气候 + 全球供需平衡表） */
export const outerTabs: OuterTabConfig[] = [
  { name: 'brazil', label: '巴西', shortLabel: '巴西', countryId: 'brazil', hasSubTabs: true },
  {
    name: 'argentina',
    label: '阿根廷',
    shortLabel: '阿根廷',
    countryId: 'argentina',
    hasSubTabs: true
  },
  {
    name: 'uruguay',
    label: '乌拉圭',
    shortLabel: '乌拉圭',
    countryId: 'uruguay',
    hasSubTabs: true
  },
  { name: 'usa', label: '美国', shortLabel: '美国', countryId: 'usa', hasSubTabs: true },
  {
    name: 'canada',
    label: '加拿大',
    shortLabel: '加拿大',
    countryId: 'canada',
    hasSubTabs: true
  },
  {
    name: 'australia',
    label: '澳大利亚',
    shortLabel: '澳大利亚',
    countryId: 'australia',
    hasSubTabs: true
  },
  {
    name: 'new_zealand',
    label: '新西兰',
    shortLabel: '新西兰',
    countryId: 'new_zealand',
    hasSubTabs: true
  },
  { name: 'europe', label: '欧盟', shortLabel: '欧盟', countryId: 'europe', hasSubTabs: true },
  { name: 'uk', label: '英国', shortLabel: '英国', countryId: 'uk', hasSubTabs: true },
  { name: 'china', label: '中国', shortLabel: '中国', countryId: 'china', hasSubTabs: false },
  { name: 'climate', label: '气候分析', shortLabel: '气候', countryId: null, hasSubTabs: false },
  {
    name: 'global',
    label: '全球供需平衡表',
    shortLabel: '全球供需平衡表',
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
  brazil: '🇧🇷',
  argentina: '🇦🇷',
  uruguay: '🇺🇾',
  usa: '🇺🇸',
  canada: '🇨🇦',
  australia: '🇦🇺',
  new_zealand: '🇳🇿',
  europe: '🇪🇺',
  uk: '🇬🇧'
}
