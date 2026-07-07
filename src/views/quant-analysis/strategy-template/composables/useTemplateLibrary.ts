/**
 * useTemplateLibrary — 策略模板库 API 交互
 *
 * 封装模板列表获取和克隆操作的 HTTP 调用。
 * 使用 API_PREFIX.STRATEGY_TEMPLATE 统一管理端点。
 * T04 P1-3
 */
import { ref, type Ref } from 'vue'
import { createApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'
import { ElMessage } from '@/utils/element'
import type {
  StrategyTemplate,
  ApiResponse,
  TemplateCloneResponse
} from '../types'

const { get: httpGet, post: httpPost } = createApi(API_PREFIX.STRATEGY_TEMPLATE)

export interface UseTemplateLibraryReturn {
  /** 模板列表 */
  templates: Ref<StrategyTemplate[]>
  /** 加载状态 */
  loading: Ref<boolean>
  /** 获取模板列表（支持按分类/难度筛选） */
  fetchTemplates: (category?: string, difficulty?: string) => Promise<void>
  /** 克隆模板为新策略 */
  cloneTemplate: (templateId: string, newStrategyName: string) => Promise<TemplateCloneResponse | null>
}

/**
 * 策略模板库 composable
 *
 * 用法：
 *   const { templates, loading, fetchTemplates, cloneTemplate } = useTemplateLibrary()
 *   await fetchTemplates('trend', 'beginner')
 */
export function useTemplateLibrary(): UseTemplateLibraryReturn {
  const templates = ref<StrategyTemplate[]>([]) as Ref<StrategyTemplate[]>
  const loading = ref<boolean>(false)

  /**
   * 获取模板列表
   * @param category - 分类筛选（可选）
   * @param difficulty - 难度筛选（可选）
   */
  async function fetchTemplates(category?: string, difficulty?: string): Promise<void> {
    loading.value = true
    try {
      const params = new URLSearchParams()
      if (category) params.set('category', category)
      if (difficulty) params.set('difficulty', difficulty)

      const queryString = params.toString()
      const url = queryString ? `?${queryString}` : ''

      const response = await httpGet<ApiResponse<StrategyTemplate[]>>(url)
      // createApi 内部已通过 parseResponse 提取 data，所以 response 是 ApiResponse
      const data = response as unknown as ApiResponse<StrategyTemplate[]>
      if (data.code === 0 && Array.isArray(data.data)) {
        templates.value = data.data
      } else {
        templates.value = []
      }
    } catch (error: unknown) {
      console.error('[useTemplateLibrary->fetchTemplates] error:', error)
      templates.value = []
      ElMessage.error('获取策略模板列表失败')
    } finally {
      loading.value = false
    }
  }

  /**
   * 克隆模板为新策略
   * @param templateId - 源模板 ID
   * @param newStrategyName - 新策略名称
   * @returns 克隆结果（含新策略 ID），失败时返回 null
   */
  async function cloneTemplate(
    templateId: string,
    newStrategyName: string
  ): Promise<TemplateCloneResponse | null> {
    try {
      const response = await httpPost<ApiResponse<TemplateCloneResponse>>(
        `/${templateId}/clone`,
        {
          template_id: templateId,
          new_strategy_name: newStrategyName
        }
      )
      const data = response as unknown as ApiResponse<TemplateCloneResponse>
      if (data.code === 0) {
        // 克隆成功后刷新列表以更新 usageCount
        await fetchTemplates()
        return data.data
      }
      ElMessage.error(data.message || '克隆模板失败')
      return null
    } catch (error: unknown) {
      console.error('[useTemplateLibrary->cloneTemplate] error:', error)
      ElMessage.error('克隆模板失败，请稍后重试')
      return null
    }
  }

  return {
    templates,
    loading,
    fetchTemplates,
    cloneTemplate
  }
}
