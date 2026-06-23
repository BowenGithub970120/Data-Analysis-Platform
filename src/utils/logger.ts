/* eslint-disable no-console -- logger utility intentionally uses console for logging */
/**
 * =============================================================================
 * 日志工具类
 * 开发环境显示日志，生产环境自动禁用
 * =============================================================================
 */

type LogLevel = 'log' | 'info' | 'warn' | 'error' | 'debug'

class Logger {
  private isDev = import.meta.env.DEV
  private prefix = '[App]'

  private formatMessage(level: LogLevel, ...args: unknown[]): unknown[] {
    const timestamp = new Date().toLocaleTimeString()
    return [`${this.prefix} [${timestamp}] [${level.toUpperCase()}]`, ...args]
  }

  log(...args: unknown[]) {
    if (this.isDev) {
      console.log(...this.formatMessage('log', ...args))
    }
  }

  info(...args: unknown[]) {
    if (this.isDev) {
      console.info(...this.formatMessage('info', ...args))
    }
  }

  warn(...args: unknown[]) {
    if (this.isDev) {
      console.warn(...this.formatMessage('warn', ...args))
    }
  }

  error(...args: unknown[]) {
    // 错误始终显示
    console.error(...this.formatMessage('error', ...args))
  }

  debug(...args: unknown[]) {
    if (this.isDev) {
      console.debug(...this.formatMessage('debug', ...args))
    }
  }

  group(label: string) {
    if (this.isDev) {
      console.group(label)
    }
  }

  groupEnd() {
    if (this.isDev) {
      console.groupEnd()
    }
  }
}

export const logger = new Logger()
