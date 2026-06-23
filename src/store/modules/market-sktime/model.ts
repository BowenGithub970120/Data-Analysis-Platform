import { computed, ref, watch } from 'vue'
import { defineStore } from 'pinia'
import { useMarketSktimeRepository } from '@/repositories/market-sktime'
import type {
  SktimeLeaderboardRow,
  SktimeModelInfo,
  SktimeModelSchemaResult,
  SktimeOverview,
  SktimeScenarioGuidance
} from '@/api/market/market-sktime'

const normalizeText = (value: unknown) =>
  String(value ?? '')
    .trim()
    .toLowerCase()

const inferFrequencyTags = (frequency: string) => {
  const freq = String(frequency || 'M').toUpperCase()
  if (freq.startsWith('D')) return ['daily']
  if (freq.startsWith('W')) return ['weekly']
  if (freq.startsWith('Q')) return ['quarterly']
  return ['monthly']
}

export const useMarketSktimeModelStore = defineStore(
  'marketSktimeModel',
  () => {
    const repo = useMarketSktimeRepository()
    const models = ref<SktimeModelInfo[]>([])
    const overview = ref<SktimeOverview | null>(null)
    const health = ref<Record<string, unknown> | null>(null)
    const currentSchema = ref<SktimeModelSchemaResult | null>(null)
    const formValues = ref<Record<string, unknown>>({})
    const selectedModel = ref<string>('naive')
    const keyword = ref('')

    const currentModel = computed(
      () => models.value.find((item) => item.key === selectedModel.value) || null
    )
    const currentModelLabel = computed(() => currentModel.value?.label || '未选择')
    const currentModelDescription = computed(() => currentModel.value?.description || '请选择模型')
    const recommendedModels = computed(() => models.value.slice(0, 4))
    const quickSwitchModels = computed(() => models.value.slice(0, 6))
    const filteredModels = computed(() => {
      const term = keyword.value.trim().toLowerCase()
      if (!term) return models.value
      return models.value.filter(
        (item) =>
          item.label.toLowerCase().includes(term) ||
          item.category.toLowerCase().includes(term) ||
          item.description.toLowerCase().includes(term)
      )
    })

    const loadSchema = async (modelKey: string) => {
      const result = await repo.getModelSchema(modelKey)
      if (result.data) {
        currentSchema.value = result.data
        formValues.value = { ...result.data.defaults, ...formValues.value }
      }
      return result
    }

    const loadOverview = async () => {
      const [modelsRes, overviewRes, healthRes] = await Promise.all([
        repo.getModels(),
        repo.getOverview(),
        repo.getHealth()
      ])
      const fallbackModels = Array.isArray(overviewRes.data?.models) ? overviewRes.data.models : []
      const resolvedModels =
        Array.isArray(modelsRes.data) && modelsRes.data.length ? modelsRes.data : fallbackModels
      models.value = resolvedModels
      if (overviewRes.data) overview.value = overviewRes.data
      if (healthRes.data) health.value = healthRes.data
      if (selectedModel.value && models.value.some((item) => item.key === selectedModel.value)) {
        // loadSchema will be called by the watch(selectedModel) if needed
        // Only call explicitly when the model hasn't been loaded yet
        if (!currentSchema.value || currentSchema.value.model_key !== selectedModel.value) {
          await loadSchema(selectedModel.value)
        }
      } else if (models.value.length) {
        selectedModel.value = models.value[0].key
        // Do NOT call loadSchema here — the watch(selectedModel) already fires
        // when selectedModel changes, avoiding double-invocation and potential
        // recursive reactive update conflicts
      } else {
        currentSchema.value = null
      }
      return { error: modelsRes.error || overviewRes.error || healthRes.error }
    }

    const updateField = (key: string, value: unknown) => {
      formValues.value[key] = value
    }

    /** 批量设置模型选择与表单值（替代外部直接写 ref） */
    const setSelectedModelAndFormValues = (modelKey: string, values: Record<string, unknown>) => {
      selectedModel.value = modelKey
      formValues.value = { ...values }
    }

    const rankModel = (
      model: SktimeModelInfo,
      sampleSize: number,
      frequency: string,
      seasonalityDetected = false,
      currentLeaderboard: SktimeLeaderboardRow[] = []
    ) => {
      let score = 0
      const modelTags = new Set((model.scenario_tags || []).map(normalizeText))
      const textPool = [
        model.label,
        model.description,
        model.category,
        ...(model.recommended_for || []),
        ...(model.scenario_tags || [])
      ]
        .map(normalizeText)
        .filter(Boolean)
      const frequencyTags = inferFrequencyTags(frequency)

      if (
        sampleSize <= 24 &&
        (modelTags.has('short_series') ||
          textPool.some(
            (item) => item.includes('短序列') || item.includes('轻量') || item.includes('快速')
          ))
      )
        score += 4
      if (
        sampleSize >= 60 &&
        (modelTags.has('long_series') ||
          textPool.some(
            (item) => item.includes('长周期') || item.includes('长期') || item.includes('稳定')
          ))
      )
        score += 4
      if (
        seasonalityDetected &&
        (modelTags.has('seasonal') ||
          textPool.some((item) => item.includes('季节') || item.includes('周期')))
      )
        score += 5
      if (!seasonalityDetected && modelTags.has('baseline')) score += 2
      if (textPool.some((item) => item.includes('趋势') || item.includes('平滑'))) score += 2
      if (frequencyTags.some((tag) => modelTags.has(tag))) score += 3

      const preferredRange = model.preferred_sample_range || {}
      if (typeof preferredRange.min === 'number' && sampleSize >= preferredRange.min) score += 1
      if (typeof preferredRange.max === 'number' && sampleSize <= preferredRange.max) score += 1

      const leaderboardRow = currentLeaderboard.find((item) => item.model_key === model.key)
      if (leaderboardRow) {
        const mape = Number(leaderboardRow.metrics?.mape ?? Infinity)
        if (Number.isFinite(mape)) score += Math.max(0, 6 - Math.min(5, Math.floor(mape / 5)))
      }

      return score
    }

    const getScenarioRecommendations = (
      sampleSize: number,
      frequency = 'M',
      seasonalityDetected = false,
      currentLeaderboard: SktimeLeaderboardRow[] = []
    ) => {
      return [...models.value]
        .map((model) => ({
          model,
          score: rankModel(model, sampleSize, frequency, seasonalityDetected, currentLeaderboard)
        }))
        .sort((a, b) => b.score - a.score || a.model.label.localeCompare(b.model.label))
        .map((item) => item.model)
    }

    const applyScenarioGuidance = (guidance: SktimeScenarioGuidance | null) => {
      if (!guidance) return []
      return guidance.recommended_model_keys
        .map((key) => models.value.find((item) => item.key === key))
        .filter((item): item is SktimeModelInfo => Boolean(item))
    }

    watch(selectedModel, async (value) => {
      if (!value) return
      await loadSchema(value)
    })

    return {
      models,
      overview,
      health,
      currentSchema,
      formValues,
      selectedModel,
      keyword,
      currentModel,
      currentModelLabel,
      currentModelDescription,
      recommendedModels,
      quickSwitchModels,
      filteredModels,
      loadSchema,
      loadOverview,
      updateField,
      setSelectedModelAndFormValues,
      getScenarioRecommendations,
      applyScenarioGuidance
    }
  },
  {
    persist: {
      pick: ['selectedModel', 'formValues']
    }
  }
)
