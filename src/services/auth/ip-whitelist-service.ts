/**
 * =============================================================================
 * IP 白名单服务
 * 职责：管理 IP 白名单，检查 IP 访问权限
 *
 * @deprecated 自 2026-07 起，IP 白名单的 CRUD 操作已迁移到后端 API。
 *             请使用 src/api/monitor/ip-whitelist.ts 中的 ipWhitelistApi。
 *             此服务仅保留 checkAccess() 用于路由守卫中的 IP 访问检查。
 * =============================================================================
 */

import { supabase } from '@/plugins/supabase'
import { logger } from '@/utils/logger'
import { RoleCode } from '@/config/supabase.config'
import { authFetch } from '@/utils/http/auth-fetch'

async function sha256(input: string): Promise<string> {
  const data = new TextEncoder().encode(input)
  let hashBuffer: ArrayBufferLike
  if (crypto.subtle) {
    hashBuffer = await crypto.subtle.digest('SHA-256', data)
  } else {
    // Fallback：非 Secure Context（如局域网 HTTP）下 crypto.subtle 不可用，
    // 使用原始数据作为替代，跳过 SHA-256 哈希计算
    hashBuffer = data.buffer
  }
  return Array.from(new Uint8Array(hashBuffer as ArrayBuffer))
    .map((b) => b.toString(16).padStart(2, '0'))
    .join('')
}

export interface IPWhitelistItem {
  id?: string
  ip_address: string
  description?: string
  enabled: boolean
  created_by?: string
  created_at?: string
  updated_at?: string
}

export class IPWhitelistService {
  private enabled = false
  private configLoaded = false

  private cache = new Map<string, { allowed: boolean; timestamp: number }>()
  private readonly CACHE_DURATION = 5 * 60 * 1000 // 5分钟缓存

  /**
   * 从后端 API 加载 IP 白名单配置
   */
  private async loadConfig(): Promise<void> {
    if (this.configLoaded) return

    try {
      const res = await authFetch('/api/v1/monitor/ip-whitelist/config')
      if (res.ok) {
        const json = await res.json()
        const data = json?.data ?? json
        this.enabled = data?.enabled ?? false
      }
      this.configLoaded = true
    } catch (error) {
      logger.warn('加载 IP 白名单配置失败，使用默认值（关闭）', error)
      this.enabled = false
    }
  }

  /**
   * 检查 IP 是否允许访问（带缓存）
   * @param ipAddress IP 地址
   * @param userEmail 用户邮箱（用于判断是否为超级管理员）
   */
  async checkAccess(ipAddress: string, userEmail?: string): Promise<boolean> {
    // 先加载配置
    await this.loadConfig()

    // 如果未启用 IP 白名单，直接允许
    if (!this.enabled) {
      logger.debug('IP白名单未启用，允许所有 IP 访问')
      return true
    }

    // 检查缓存
    const cacheKey = `${ipAddress}:${await sha256(userEmail || '')}`
    const cached = this.cache.get(cacheKey)
    if (cached && Date.now() - cached.timestamp < this.CACHE_DURATION) {
      logger.debug('使用缓存的 IP 白名单结果', { ipAddress, allowed: cached.allowed })
      return cached.allowed
    }

    logger.debug('检查 IP 白名单', { ipAddress, userEmail })

    try {
      // 1. 检查是否为超级管理员（超级管理员不受限制）
      if (userEmail) {
        const isSuperAdmin = await this.checkIsSuperAdmin(userEmail)
        if (isSuperAdmin) {
          logger.debug('超级管理员，跳过 IP 限制')
          this.updateCache(cacheKey, true)
          return true
        }
      }

      // 2. 调用后端 API 检查 IP 是否在白名单中
      const res = await authFetch(
        `/api/v1/monitor/ip-whitelist/check?ip=${encodeURIComponent(ipAddress)}`
      )
      if (!res.ok) {
        logger.error('IP白名单检查 API 调用失败，默认拒绝访问（failClosed策略）')
        return false
      }
      const json = await res.json()
      const data = json?.data ?? json
      const isAllowed = data?.allowed ?? false

      logger.debug('IP白名单检查结果', { isAllowed })
      this.updateCache(cacheKey, isAllowed)
      return isAllowed
    } catch (error) {
      logger.error('IP白名单检查异常，默认拒绝访问（failClosed策略）', error)
      return false
    }
  }

  /**
   * 更新缓存
   */
  private updateCache(key: string, allowed: boolean): void {
    this.cache.set(key, { allowed, timestamp: Date.now() })
  }

  /**
   * 清除缓存
   */
  clearCache(): void {
    this.cache.clear()
    logger.debug('IP 白名单缓存已清除')
  }

  /**
   * 检查用户是否为超级管理员
   */
  private async checkIsSuperAdmin(userEmail: string): Promise<boolean> {
    try {
      const { data, error } = await supabase
        .from('app_users')
        .select('role_id, roles(role_code)')
        .eq('user_email', userEmail)
        .maybeSingle()

      if (error || !data) {
        return false
      }

      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const roles = (data as any).roles
      return roles?.role_code === RoleCode.SUPER
    } catch (error) {
      logger.error('检查超级管理员失败', error)
      return false
    }
  }

  /**
   * 启用 IP 白名单检查
   * @deprecated 请使用 ipWhitelistApi.setConfig(true)
   */
  enable(): void {
    this.enabled = true
    logger.info('IP白名单已启用')
  }

  /**
   * 禁用 IP 白名单检查
   * @deprecated 请使用 ipWhitelistApi.setConfig(false)
   */
  disable(): void {
    this.enabled = false
    logger.info('IP白名单已禁用')
  }

  /**
   * 获取 IP 白名单是否启用
   * @deprecated 请使用 ipWhitelistApi.fetchConfig()
   */
  async isEnabled(): Promise<boolean> {
    await this.loadConfig()
    return this.enabled ?? false
  }

  /**
   * 设置 IP 白名单开关状态
   * @deprecated 请使用 ipWhitelistApi.setConfig(enabled)
   */
  async setEnabled(enabled: boolean): Promise<void> {
    try {
      const res = await authFetch('/api/v1/monitor/ip-whitelist/config', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ enabled })
      })
      if (!res.ok) throw new Error(`HTTP ${res.status}`)

      this.enabled = enabled
      this.configLoaded = true
      this.clearCache()
      logger.info(`IP白名单已${enabled ? '启用' : '禁用'}`)
    } catch (error) {
      logger.error('更新 IP 白名单配置失败', error)
      throw error
    }
  }
}

// 导出单例
export const ipWhitelistService = new IPWhitelistService()
