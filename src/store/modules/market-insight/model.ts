import { computed, ref, watch } from 'vue'
import { defineStore } from 'pinia'
import {
  getMarketInsightModels,
  getMarketInsightModelSchema,
  type InsightModelInfo,
  type InsightModelSchemaResult
} from '@/api/market/market-insight'

const normalizeText = (value: unknown) =>
  String(value ?? '')
    .trim()
    .toLowerCase()

export const useMarketInsightModelStore = defineStore(
  'marketInsightModel',
  () => {
    const models = ref<InsightModelInfo[]>([])
    const currentSchema = ref<InsightModelSchemaResult | null>(null)
    const formValues = ref<Record<string, unknown>>({})
    const selectedModel = ref<string>('')
    const keyword = ref('')
    const loadingModels = ref(false)

    const currentModel = computed(
      () => models.value.find((m) => m.key === selectedModel.value) || null
    )
    const currentModelLabel = computed(() => currentModel.value?.label || '未选择')
    const currentModelDescription = computed(() => currentModel.value?.description || '请选择模型')
    const filteredModels = computed(() => {
      const term = keyword.value.trim().toLowerCase()
      if (!term) return models.value
      return models.value.filter(
        (m) =>
          m.label.toLowerCase().includes(term) ||
          m.category.toLowerCase().includes(term) ||
          m.description.toLowerCase().includes(term)
      )
    })
    const modelCategories = computed(() => {
      const cats = new Map<string, InsightModelInfo[]>()
      for (const m of models.value) {
        const list = cats.get(m.category) || []
        list.push(m)
        cats.set(m.category, list)
      }
      return cats
    })

    const loadModels = async () => {
      loadingModels.value = true
      try {
        const result = await getMarketInsightModels()
        if (result.data) {
          models.value = result.data
          // 如果当前选中模型不在列表中，清空
          if (selectedModel.value && !models.value.some((m) => m.key === selectedModel.value)) {
            selectedModel.value = ''
            currentSchema.value = null
          }
        }
        return result
      } finally {
        loadingModels.value = false
      }
    }

    const loadSchema = async (modelKey: string) => {
      const result = await getMarketInsightModelSchema(modelKey)
      if (result.data) {
        currentSchema.value = result.data
        // 合并默认值和用户已修改的值
        const defaults: Record<string, unknown> = {}
        for (const group of result.data.schema.groups) {
          for (const field of group.fields) {
            if (field.default !== undefined) defaults[field.key] = field.default
          }
        }
        formValues.value = { ...defaults, ...formValues.value }
      }
      return result
    }

    const updateField = (key: string, value: unknown) => {
      formValues.value[key] = value
    }

    /** 基于场景推荐模型排序（简化版，与 Sktime model store 同构） */
    const getScenarioRecommendations = (
      sampleSize: number,
      _frequency = 'M',
      seasonalityDetected = false
    ) => {
      return [...models.value]
        .map((model) => {
          let score = 0
          const tags = new Set((model.scenario_tags || []).map(normalizeText))
          const textPool = [
            model.label,
            model.description,
            model.category,
            ...(model.recommended_for || []),
            ...(model.scenario_tags || [])
          ]
            .map(normalizeText)
            .filter(Boolean)

          if (
            sampleSize <= 24 &&
            (tags.has('short_series') ||
              textPool.some((t) => t.includes('短序列') || t.includes('轻量')))
          )
            score += 4
          if (
            sampleSize >= 60 &&
            (tags.has('long_series') ||
              textPool.some((t) => t.includes('长周期') || t.includes('稳定')))
          )
            score += 4
          if (
            seasonalityDetected &&
            (tags.has('seasonal') || textPool.some((t) => t.includes('季节') || t.includes('周期')))
          )
            score += 5
          if (!seasonalityDetected && tags.has('baseline')) score += 2
          if (textPool.some((t) => t.includes('趋势') || t.includes('平滑'))) score += 2

          const range = model.preferred_sample_range || {}
          if (typeof range.min === 'number' && sampleSize >= range.min) score += 1
          if (typeof range.max === 'number' && sampleSize <= range.max) score += 1

          return { model, score }
        })
        .sort((a, b) => b.score - a.score || a.model.label.localeCompare(b.model.label))
        .map((item) => item.model)
    }

    watch(selectedModel, async (value) => {
      if (!value) return
      await loadSchema(value)
    })

    return {
      models,
      currentSchema,
      formValues,
      selectedModel,
      keyword,
      loadingModels,
      currentModel,
      currentModelLabel,
      currentModelDescription,
      filteredModels,
      modelCategories,
      loadModels,
      loadSchema,
      updateField,
      getScenarioRecommendations
    }
  },
  {
    persist: {
      pick: ['selectedModel', 'formValues']
    }
  }
)
