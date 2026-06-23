/**
 * 实验管道 Store — 管理实验列表、当前实验、实验执行
 * 类型安全版本，替换 Record<string, unknown>
 */

import { defineStore } from 'pinia'
import { ref } from 'vue'
import { useQuantExperimentRepository } from '@/repositories/quant-experiment'
import type { Experiment } from '@/views/quant-analysis/experiment/types'

export const useQuantExperimentStore = defineStore(
  'quantExperiment',
  () => {
    const repo = useQuantExperimentRepository()
    const experimentList = ref<Experiment[]>([])
    const currentExperiment = ref<Experiment | null>(null)
    const loading = ref(false)

    async function fetchExperiments() {
      loading.value = true
      try {
        experimentList.value = await repo.listExperiments()
      } catch (error: unknown) {
        console.error('[quant-experiment->fetchExperiments] error:', error)
        experimentList.value = []
      } finally {
        loading.value = false
      }
    }

    async function fetchExperiment(id: string): Promise<Experiment | null> {
      loading.value = true
      try {
        currentExperiment.value = await repo.getExperiment(id)
        return currentExperiment.value
      } catch (error: unknown) {
        console.error('[quant-experiment->fetchExperiment] error:', error)
        currentExperiment.value = null
        return null
      } finally {
        loading.value = false
      }
    }

    /**
     * 运行实验。payload 可以是 CreateExperimentPayload 或 Record<string, unknown>，
     * 底层 API 层接受 Record<string, unknown>。
     */
    async function runExperiment(data: Record<string, unknown>) {
      loading.value = true
      try {
        const result = await repo.runExperiment(data)
        await fetchExperiments()
        return result
      } finally {
        loading.value = false
      }
    }

    /**
     * 运行 AI Pipeline。payload 可以是 AiPipelinePayload 或 Record<string, unknown>。
     */
    async function runAiPipeline(data: Record<string, unknown>) {
      loading.value = true
      try {
        const result = await repo.runAiPipeline(data)
        await fetchExperiments()
        return result
      } finally {
        loading.value = false
      }
    }

    async function deleteExperiment(id: string) {
      loading.value = true
      try {
        await repo.deleteExperiment(id)
        await fetchExperiments()
      } finally {
        loading.value = false
      }
    }

    return {
      experimentList,
      currentExperiment,
      loading,
      fetchExperiments,
      fetchExperiment,
      runExperiment,
      runAiPipeline,
      deleteExperiment
    }
  },
  {
    persist: {
      pick: ['experimentList']
    }
  }
)
