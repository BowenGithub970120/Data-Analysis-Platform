/**
 * 因子子 Store — 管理因子库、因子 CRUD、收藏/置顶
 *
 * 从 quant-analysis.ts 拆分而来（P1-3）
 */
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { safeRandomId } from '@/utils/id'
import type { FactorData } from '@/types/quant-analysis'
import { quantEventBus } from './quant-event-bus'

const MAX_FACTOR_LIBRARY = 100

export const useQuantFactorStore = defineStore(
  'quantFactor',
  () => {
    const factorLibrary = ref<FactorData[]>([])

    const favoriteFactors = computed(() =>
      factorLibrary.value.filter((factor) => factor.isFavorite)
    )
    const topFactors = computed(() => factorLibrary.value.filter((factor) => factor.isTop))

    const addFactor = (factor: Omit<FactorData, 'id' | 'createdAt' | 'isFavorite' | 'isTop'>) => {
      const newFactor: FactorData = {
        ...factor,
        id: safeRandomId('factor'),
        createdAt: new Date().toISOString(),
        isFavorite: false,
        isTop: false
      }
      factorLibrary.value = [newFactor, ...factorLibrary.value].slice(0, MAX_FACTOR_LIBRARY)

      if (newFactor.linkedStrategyId) {
        quantEventBus.emit('factorLinkedToStrategy', {
          factorId: newFactor.id,
          factorName: newFactor.name,
          strategyId: newFactor.linkedStrategyId,
          researchNote: newFactor.researchConclusion,
          createdAt: newFactor.createdAt
        })
      }
      return newFactor.id
    }

    const deleteFactor = (id: string) => {
      factorLibrary.value = factorLibrary.value.filter((factor) => factor.id !== id)
    }

    const updateFactor = (id: string, updates: Partial<FactorData>) => {
      const index = factorLibrary.value.findIndex((factor) => factor.id === id)
      if (index !== -1) {
        factorLibrary.value[index] = { ...factorLibrary.value[index], ...updates }
      }
    }

    const toggleFactorFavorite = (id: string) => {
      const factor = factorLibrary.value.find((item) => item.id === id)
      if (factor) {
        factor.isFavorite = !factor.isFavorite
      }
    }

    const toggleFactorTop = (id: string) => {
      const factor = factorLibrary.value.find((item) => item.id === id)
      if (factor) {
        factor.isTop = !factor.isTop
      }
    }

    const getFactor = (id: string) => factorLibrary.value.find((factor) => factor.id === id)

    const clearFactorLibrary = () => {
      factorLibrary.value = []
    }

    return {
      factorLibrary,
      favoriteFactors,
      topFactors,
      addFactor,
      deleteFactor,
      updateFactor,
      toggleFactorFavorite,
      toggleFactorTop,
      getFactor,
      clearFactorLibrary
    }
  },
  {
    persist: {
      pick: ['factorLibrary']
    }
  }
)
