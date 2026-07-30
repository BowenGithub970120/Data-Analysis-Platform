/**
 * =============================================================================
 * IP 白名单服务
 * 职责：管理 IP 白名单，检查 IP 访问权限
 * =============================================================================
 */

import { supabase } from '@/plugins/supabase'
import { getUser as getAuthUser } from '@/services/auth/auth-service'
import { logger } from '@/utils/logger'
import { RoleCode } from '@/config/supabase.config'
import { ErrorHandler } from '@/utils/error-handler'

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
  // 是否启用 IP 白名单检查
  // 从数据库 system_configs 表读取配置
  // 默认关闭，需要手动开启
  private enabled = false
  private configLoaded = false

  /**
   * 从数据库加载 IP 白名单配置
   */
  private async loadConfig(): Promise<void> {
    if (this.configLoaded) return

    try {
      const { data, error } = await supabase
        .from('system_configs')
        .select('config_value')
        .eq('config_key', 'ip_whitelist_config')
        .maybeSingle()

      if (data?.config_value) {
        this.enabled = (data.config_value as { enabled: boolean }).enabled ?? false
      }
      this.configLoaded = true
    } catch (error) {
      logger.warn('加载 IP 白名单配置失败，使用默认值（关闭）', error)
      this.enabled = false
    }
  }
  private cache = new Map<string, { allowed: boolean; timestamp: number }>()
  private readonly CACHE_DURATION = 5 * 60 * 1000 // 5分钟缓存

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
    // 对邮箱做 SHA-256 哈希后再拼接进缓存键，避免明文存储用户邮箱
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

      // 2. 检查 IP 是否在白名单中
      const { data, error } = await supabase
        .from('ip_whitelist')
        .select('*')
        .eq('ip_address', ipAddress)
        .eq('enabled', true)
        .limit(1)

      if (error) {
        logger.error('IP白名单查询失败，默认拒绝访问（failClosed策略）', error)
        // failClosed：查询失败时默认拒绝访问，防止攻击者通过制造数据库错误绕过白名单
        return false
      }

      const isAllowed = data && data.length > 0
      logger.debug('IP白名单检查结果', { isAllowed, count: data?.length || 0 })

      this.updateCache(cacheKey, isAllowed)
      return isAllowed
    } catch (error) {
      logger.error('IP白名单检查异常，默认拒绝访问（failClosed策略）', error)
      // failClosed：出现异常时默认拒绝访问，安全优先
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

      const roles = (data as any).roles
      return roles?.role_code === RoleCode.SUPER
    } catch (error) {
      logger.error('检查超级管理员失败', error)
      return false
    }
  }

  /**
   * 启用 IP 白名单检查
   */
  enable(): void {
    this.enabled = true
    logger.info('IP白名单已启用')
  }

  /**
   * 禁用 IP 白名单检查
   */
  disable(): void {
    this.enabled = false
    logger.info('IP白名单已禁用')
  }

  /**
   * 禁用 IP 白名单检查
   */
  async isEnabled(): Promise<boolean> {
    await this.loadConfig()
    return this.enabled ?? false
  }

  /**
   * 设置 IP 白名单开关状态（同步到数据库）
   */
  async setEnabled(enabled: boolean): Promise<void> {
    try {
      const { error } = await supabase.from('system_configs').upsert({
        config_key: 'ip_whitelist_config',
        config_value: { enabled }
      })

      if (error) throw error

      this.enabled = enabled
      this.configLoaded = true
      this.clearCache()
      logger.info(`IP白名单已${enabled ? '启用' : '禁用'}`)
    } catch (error) {
      logger.error('更新 IP 白名单配置失败', error)
      throw error
    }
  }

  /**
   * 获取 IP 白名单列表
   */
  async getList(params: {
    ip_address?: string
    enabled?: boolean
    page?: number
    pageSize?: number
  }) {
    try {
      const { page = 1, pageSize = 20, ...filters } = params
      const from = (page - 1) * pageSize
      const to = from + pageSize - 1

      let query = supabase
        .from('ip_whitelist')
        .select('*', { count: 'exact' })
        .order('created_at', { ascending: false })
        .range(from, to)

      // 只有当 ip_address 有值且不为空字符串时才添加过滤
      if (filters.ip_address && filters.ip_address.trim()) {
        query = query.ilike('ip_address', `%${filters.ip_address}%`)
      }

      // 只有当 enabled 是明确的 true 或 false 时才添加过滤
      if (
        filters.enabled !== undefined &&
        filters.enabled !== null &&
        (filters.enabled as unknown) !== ''
      ) {
        query = query.eq('enabled', filters.enabled)
      }

      const { data, error, count } = await query

      if (error) {
        throw error
      }

      return {
        records: data || [], // 使用 records 字段以匹配 useTable 的期望
        total: count || 0,
        current: page,
        size: pageSize
      }
    } catch (error) {
      const appError = ErrorHandler.handle(error)
      logger.error('获取 IP 白名单失败', appError.message)
      throw appError
    }
  }

  /**
   * 添加 IP 到白名单
   */
  async add(item: IPWhitelistItem): Promise<void> {
    try {
      const {
        data: { user }
      } = await getAuthUser()

      const { error } = await supabase.from('ip_whitelist').insert({
        ip_address: item.ip_address,
        description: item.description,
        enabled: item.enabled,
        created_by: user?.id
      })

      if (error) {
        throw error
      }

      this.clearCache()
      logger.info('IP 已添加到白名单', item.ip_address)
    } catch (error) {
      const appError = ErrorHandler.handle(error)
      logger.error('添加 IP 白名单失败', appError.message)
      throw appError
    }
  }

  /**
   * 更新 IP 白名单
   */
  async update(id: string, item: IPWhitelistItem): Promise<void> {
    try {
      const { error } = await supabase
        .from('ip_whitelist')
        .update({
          ip_address: item.ip_address,
          description: item.description,
          enabled: item.enabled,
          updated_at: new Date().toISOString()
        })
        .eq('id', id)

      if (error) {
        throw error
      }

      this.clearCache()
      logger.info('IP 白名单更新成功', id)
    } catch (error) {
      const appError = ErrorHandler.handle(error)
      logger.error('更新 IP 白名单失败', appError.message)
      throw appError
    }
  }

  /**
   * 删除 IP 白名单
   */
  async delete(id: string): Promise<void> {
    try {
      const { error } = await supabase.from('ip_whitelist').delete().eq('id', id)

      if (error) {
        throw error
      }

      this.clearCache()
      logger.info('IP 白名单删除成功', id)
    } catch (error) {
      const appError = ErrorHandler.handle(error)
      logger.error('删除 IP 白名单失败', appError.message)
      throw appError
    }
  }

  /**
   * 批量删除 IP 白名单
   */
  async batchDelete(ids: string[]): Promise<void> {
    try {
      const { error } = await supabase.from('ip_whitelist').delete().in('id', ids)

      if (error) {
        throw error
      }

      this.clearCache()
      logger.info('IP 白名单批量删除成功', ids.length)
    } catch (error) {
      const appError = ErrorHandler.handle(error)
      logger.error('批量删除 IP 白名单失败', appError.message)
      throw appError
    }
  }
}

// 导出单例
export const ipWhitelistService = new IPWhitelistService()
