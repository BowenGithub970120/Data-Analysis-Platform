/**
 * =============================================================================
 * IP 地址获取工具
 * =============================================================================
 */

import { logger } from './logger'

class IPHelper {
  /**
   * 获取客户端 IP 地址
   *
   * 安全说明：
   * - IP 白名单与安全校验必须在服务端执行。
   * - 前端优先尝试从会话存储获取后端传递的IP（后端更可靠），若无则回退到第三方服务获取
   */
  async getClientIP(): Promise<string> {
    try {
      // 优先从会话存储获取后端传递的IP（后端通过请求头传递，更可靠）
      const storedIP = sessionStorage.getItem('client_ip')
      if (storedIP) {
        return storedIP
      }

      // 回退：调用第三方API获取真实客户端IP（多服务 fallback）
      const ipServices = [
        { url: 'https://api.ipify.org?format=json', key: 'ip' },
        { url: 'https://ipapi.co/json/', key: 'ip' }
      ]
      for (const svc of ipServices) {
        try {
          const response = await fetch(svc.url, {
            method: 'GET',
            headers: { Accept: 'application/json' }
          })
          if (response.ok) {
            const data = await response.json()
            const ip = data?.[svc.key] || ''
            if (ip) {
              sessionStorage.setItem('client_ip', ip)
              return ip
            }
          }
        } catch (error: unknown) {
          console.error('[ip-helper->ip] error:', error)
          // 单个服务失败，尝试下一个
        }
      }
      return ''
    } catch (error) {
      logger.warn('获取客户端IP失败', error)
      return ''
    }
  }

  /**
   * 清除缓存
   */
  clearCache(): void {
    sessionStorage.removeItem('client_ip')
  }

  /**
   * 获取用户代理
   */
  getUserAgent(): string {
    return navigator.userAgent || 'unknown'
  }
}

export const ipHelper = new IPHelper()
