import { ElMessage } from '@/utils/element'

/**
 * 统一错误处理函数
 * 替代面板中不一致的 catch 处理（ElMessage.error / console.warn / 静默）
 */
export function handleAnalysisError(err: unknown, source: string) {
  const msg = err instanceof Error ? err.message : String(err)
  console.error(`[${source}]`, err)
  ElMessage.error(`${source}失败: ${msg}`)
}

/**
 * 提取错误信息（不弹窗，用于需要自定义处理的场景）
 */
export function extractErrorMessage(err: unknown): string {
  return err instanceof Error ? err.message : String(err)
}
