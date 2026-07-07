/**
 * 牛全球行情分析 Pinia Store
 *
 * 管理全局显示日期范围，所有 Tab（国家/气候/全球）共用。
 * 持久化到 localStorage，切换 Tab 时保持日期范围。
 */
import { defineStore } from 'pinia'
import { ref } from 'vue'

export const useCattleGlobalStore = defineStore(
  'cattleGlobal',
  () => {
    /** 显示日期范围起始（YYYY-MM-DD） */
    const displayDateStart = ref<string | null>(null)
    /** 显示日期范围结束（YYYY-MM-DD） */
    const displayDateEnd = ref<string | null>(null)

    return {
      displayDateStart,
      displayDateEnd,
    }
  },
  {
    persist: {
      pick: ['displayDateStart', 'displayDateEnd'],
    },
  }
)
