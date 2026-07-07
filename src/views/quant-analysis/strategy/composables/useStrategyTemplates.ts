/**
 * useStrategyTemplates.ts
 * 策略模板 Tab 逻辑共享（StrategyLibraryDrawer 模板区）
 */
import { computed, nextTick, ref } from 'vue'
import { ElMessage } from '@/utils/element'
import { useRouter } from 'vue-router'
import { strategyApi } from '@/api/quant/strategy'
import {
  STRATEGY_CODE_TEMPLATES,
  STRATEGY_CATEGORIES,
  type StrategyCodeTemplate
} from '../constants/strategy-templates'

export interface UseStrategyTemplatesOptions {
  /** 克隆成功后关闭抽屉 */
  onClose?: () => void
}

export function useStrategyTemplates(options: UseStrategyTemplatesOptions = {}) {
  const router = useRouter()
  const templateKeyword = ref('')
  const templateCategory = ref('')
  const templateDifficulty = ref('')
  const templateDetailVisible = ref(false)
  const templateDetail = ref<StrategyCodeTemplate | null>(null)

  const filteredTemplates = computed(() => {
    let list = [...STRATEGY_CODE_TEMPLATES]
    if (templateKeyword.value) {
      const kw = templateKeyword.value.toLowerCase()
      list = list.filter(
        (t) =>
          t.name.toLowerCase().includes(kw) ||
          t.description.toLowerCase().includes(kw) ||
          t.tags.some((tag) => tag.toLowerCase().includes(kw))
      )
    }
    if (templateCategory.value) {
      list = list.filter((t) => t.category === templateCategory.value)
    }
    if (templateDifficulty.value) {
      list = list.filter((t) => t.difficulty === templateDifficulty.value)
    }
    return list
  })

  function getTemplateCategoryColor(category: string): string {
    const found = STRATEGY_CATEGORIES.find((c) => c.value === category)
    return found?.color ?? '#6b7280'
  }

  function getTemplateCategoryLabel(category: string): string {
    const found = STRATEGY_CATEGORIES.find((c) => c.value === category)
    return found?.label ?? category
  }

  function getTemplateCodeLines(tpl: StrategyCodeTemplate): number {
    return tpl.code.split('\n').length
  }

  function showTemplateDetail(tpl: StrategyCodeTemplate) {
    templateDetail.value = tpl
    templateDetailVisible.value = true
  }

  async function cloneTemplate(tpl: StrategyCodeTemplate) {
    try {
      const newStrategy = await strategyApi.create({
        name: `模板: ${tpl.name}`,
        description: tpl.description,
        code: tpl.code,
        tags: ['from-template', tpl.category, ...tpl.tags]
      })
      ElMessage.success(`策略「${newStrategy.name}」已克隆到我的策略`)
      options.onClose?.()
      await nextTick()
      await router.push({
        path: '/quant-analysis/strategy',
        query: { fromTemplate: newStrategy.id }
      })
    } catch (error) {
      ElMessage.error(
        '克隆模板失败: ' + (error instanceof Error ? error.message : '未知错误')
      )
    }
  }

  return {
    templateKeyword,
    templateCategory,
    templateDifficulty,
    templateDetailVisible,
    templateDetail,
    filteredTemplates,
    getTemplateCategoryColor,
    getTemplateCategoryLabel,
    getTemplateCodeLines,
    showTemplateDetail,
    cloneTemplate
  }
}
