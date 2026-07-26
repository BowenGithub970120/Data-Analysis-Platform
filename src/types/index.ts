/**
 * 类型定义统一导出模块
 * 提供全局类型定义的统一导出入口
 *
 * @module types/index
 */

/** 通用类型定义（基础类型、工具类型等） */
export * from './common'

/** 组件相关类型定义 */
export * from './component'

/** 状态管理相关类型定义 */
export * from './store'

/** 路由相关类型定义 */
export * from './router'

/** 配置相关类型定义 */
export * from './config'

/** Supabase 业务类型（前端 camelCase） */
export * from './supabase'

/** 认证相关类型 */
export * from './auth'

/** 统一 API 响应类型（对齐后端 responses.py） */
export * from './api'
