/**
 * 统一错误信息提取工具
 * 替代各 API 文件中重复定义的 getErrorMessage
 */
import { logger } from './logger'

export function getErrorMessage(error: unknown): string {
  if (error instanceof Error) return error.message
  if (typeof error === 'string') return error
  try {
    return JSON.stringify(error)
  } catch (error: unknown) {
    logger.error('[error->getErrorMessage] error:', error)
    return String(error)
  }
}
