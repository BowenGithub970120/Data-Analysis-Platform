/**
 * useStrategyShare.ts
 * 策略社区分享逻辑共享
 *
 * 提供：
 *  - shareStrategy        分享策略（复制 JSON + 摘要到剪贴板）
 *  - importStrategy       导入策略（解析 + 校验 JSON）
 *  - buildShareCard       构建分享卡片数据
 *  - exportStrategyFile   导出策略为 .json 文件下载
 */
import { ref } from 'vue'
import { ElMessage } from '@/utils/element'

/** 分享卡片数据 */
export interface ShareCardData {
  name: string
  author: string
  createdAt: string
  return?: number
  maxDrawdown?: number
  sharpe?: number
  description: string
  tags: string[]
}

/** 分享操作结果 */
export interface ShareResult {
  success: boolean
  shareText: string
  jsonConfig: string
}

/** 导入操作结果 */
export interface ImportResult {
  success: boolean
  strategy: SharedStrategyConfig | null
  error?: string
}

/** 可分享的策略配置（兼容 QuantStrategy 与 StrategyCodeTemplate） */
export interface SharedStrategyConfig {
  name: string
  description?: string
  params?: Record<string, unknown>
  entryRules?: string[]
  exitRules?: string[]
  tags?: string[]
  code?: string
  category?: string
  author?: string
  createdAt?: string
}

/** 可选的回测绩效数据 */
export interface StrategyPerformance {
  return?: number
  maxDrawdown?: number
  sharpe?: number
}

/** 分享配置 JSON 的外层结构 */
interface ShareEnvelope {
  version: string
  exportedAt: string
  strategy: SharedStrategyConfig
}

const SHARE_VERSION = '1.0.0'

/**
 * 从任意策略对象提取可分享配置
 * 兼容 QuantStrategy（来自 API）与 StrategyCodeTemplate（来自模板库）
 */
function toShareable(
  strategy: SharedStrategyConfig | Record<string, unknown>
): SharedStrategyConfig {
  const s = strategy as Record<string, unknown>
  return {
    name: String(s.name ?? ''),
    description: s.description != null ? String(s.description) : undefined,
    params: (s.params as Record<string, unknown> | undefined) ?? undefined,
    entryRules: Array.isArray(s.entryRules) ? (s.entryRules as string[]) : undefined,
    exitRules: Array.isArray(s.exitRules) ? (s.exitRules as string[]) : undefined,
    tags: Array.isArray(s.tags) ? (s.tags as string[]) : undefined,
    code: s.code != null ? String(s.code) : undefined,
    category: s.category != null ? String(s.category) : undefined,
    author: s.author != null ? String(s.author) : undefined,
    createdAt: s.createdAt != null ? String(s.createdAt) : undefined
  }
}

/** 生成策略分享的短摘要文本 */
function buildShareText(config: SharedStrategyConfig, perf?: StrategyPerformance): string {
  const lines: string[] = []
  lines.push(`【策略分享】${config.name}`)
  if (config.description) {
    lines.push(config.description)
  }
  if (config.tags && config.tags.length > 0) {
    lines.push(`标签: ${config.tags.join(' / ')}`)
  }
  if (perf) {
    const parts: string[] = []
    if (perf.return != null) parts.push(`收益 ${(perf.return * 100).toFixed(2)}%`)
    if (perf.maxDrawdown != null) parts.push(`最大回撤 ${(perf.maxDrawdown * 100).toFixed(2)}%`)
    if (perf.sharpe != null) parts.push(`夏普 ${perf.sharpe.toFixed(2)}`)
    if (parts.length > 0) lines.push(`回测: ${parts.join('，')}`)
  } else {
    lines.push('回测: 未回测')
  }
  lines.push(`导出时间: ${new Date().toLocaleString('zh-CN')}`)
  return lines.join('\n')
}

/** 校验导入的策略配置必填字段 */
function validateConfig(config: SharedStrategyConfig): string | null {
  if (!config.name || !config.name.trim()) {
    return '策略名称(name)不能为空'
  }
  if (!config.params || typeof config.params !== 'object') {
    return '策略参数(params)缺失或格式错误'
  }
  if (!config.entryRules || !Array.isArray(config.entryRules) || config.entryRules.length === 0) {
    return '入场规则(entryRules)不能为空'
  }
  return null
}

export function useStrategyShare() {
  const sharing = ref(false)
  const importing = ref(false)

  /**
   * 分享策略：生成配置 JSON + 摘要文本，复制到剪贴板
   * @param strategy 策略对象（QuantStrategy / StrategyCodeTemplate / 任意含 name 的配置）
   * @param performance 可选回测绩效
   */
  async function shareStrategy(
    strategy: SharedStrategyConfig | Record<string, unknown>,
    performance?: StrategyPerformance
  ): Promise<ShareResult> {
    sharing.value = true
    try {
      const config = toShareable(strategy)
      const envelope: ShareEnvelope = {
        version: SHARE_VERSION,
        exportedAt: new Date().toISOString(),
        strategy: config
      }
      const jsonConfig = JSON.stringify(envelope, null, 2)
      const shareText = buildShareText(config, performance)

      // 复制到剪贴板
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(shareText)
      } else {
        // 降级方案：使用 textarea
        const textarea = document.createElement('textarea')
        textarea.value = shareText
        textarea.style.position = 'fixed'
        textarea.style.opacity = '0'
        document.body.appendChild(textarea)
        textarea.select()
        document.execCommand('copy')
        document.body.removeChild(textarea)
      }

      ElMessage.success('策略分享内容已复制到剪贴板')
      return { success: true, shareText, jsonConfig }
    } catch (error) {
      const msg = error instanceof Error ? error.message : '未知错误'
      ElMessage.error('分享策略失败: ' + msg)
      return { success: false, shareText: '', jsonConfig: '' }
    } finally {
      sharing.value = false
    }
  }

  /**
   * 导入策略：解析 JSON 字符串并校验
   * @param jsonString 策略配置 JSON 字符串
   */
  async function importStrategy(jsonString: string): Promise<ImportResult> {
    importing.value = true
    try {
      let parsed: unknown
      try {
        parsed = JSON.parse(jsonString)
      } catch {
        return { success: false, strategy: null, error: 'JSON 格式错误，无法解析' }
      }

      // 兼容两种结构：{ strategy: {...} } 或裸 {...}
      let config: SharedStrategyConfig
      if (
        parsed &&
        typeof parsed === 'object' &&
        'strategy' in parsed &&
        (parsed as Record<string, unknown>).strategy
      ) {
        config = toShareable((parsed as ShareEnvelope).strategy)
      } else {
        config = toShareable(parsed as Record<string, unknown>)
      }

      const error = validateConfig(config)
      if (error) {
        return { success: false, strategy: null, error }
      }

      ElMessage.success(`策略「${config.name}」导入成功`)
      return { success: true, strategy: config }
    } catch (error) {
      const msg = error instanceof Error ? error.message : '未知错误'
      ElMessage.error('导入策略失败: ' + msg)
      return { success: false, strategy: null, error: msg }
    } finally {
      importing.value = false
    }
  }

  /**
   * 构建分享卡片展示数据
   * @param strategy 策略对象
   * @param performance 可选回测绩效，无则显示"未回测"
   */
  function buildShareCard(
    strategy: SharedStrategyConfig | Record<string, unknown>,
    performance?: StrategyPerformance
  ): ShareCardData {
    const config = toShareable(strategy)
    const card: ShareCardData = {
      name: config.name || '未命名策略',
      author: config.author || '匿名',
      createdAt: config.createdAt || new Date().toISOString(),
      description: config.description || '',
      tags: config.tags ?? []
    }

    if (performance) {
      if (performance.return != null) card.return = performance.return
      if (performance.maxDrawdown != null) card.maxDrawdown = performance.maxDrawdown
      if (performance.sharpe != null) card.sharpe = performance.sharpe
    }

    return card
  }

  /**
   * 导出策略为 .json 文件下载
   * @param strategy 策略对象
   */
  function exportStrategyFile(strategy: SharedStrategyConfig | Record<string, unknown>): void {
    try {
      const config = toShareable(strategy)
      const envelope: ShareEnvelope = {
        version: SHARE_VERSION,
        exportedAt: new Date().toISOString(),
        strategy: config
      }
      const jsonConfig = JSON.stringify(envelope, null, 2)

      const blob = new Blob([jsonConfig], { type: 'application/json;charset=utf-8' })
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      const safeName = (config.name || 'strategy').replace(/[\\/:*?"<>|]/g, '_')
      link.href = url
      link.download = `${safeName}.json`
      link.style.display = 'none'
      document.body.appendChild(link)
      link.click()
      document.body.removeChild(link)
      URL.revokeObjectURL(url)

      ElMessage.success(`策略文件「${safeName}.json」已下载`)
    } catch (error) {
      const msg = error instanceof Error ? error.message : '未知错误'
      ElMessage.error('导出策略文件失败: ' + msg)
    }
  }

  return {
    sharing,
    importing,
    shareStrategy,
    importStrategy,
    buildShareCard,
    exportStrategyFile
  }
}

export default useStrategyShare
