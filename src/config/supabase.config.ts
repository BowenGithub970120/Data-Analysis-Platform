/* eslint-disable no-console */
/**
 * =============================================================================
 * Supabase 配置文件
 * 项目：数据分析平台
 * 角色类型：超级管理员（R_SUPER）、管理员（R_ADMIN）、用户（R_USER）
 *
 * 安全说明：
 *   所有密钥均从环境变量读取，配置在项目根目录的 .env.local 文件中。
 *   .env.local 已在 .gitignore 中，不会提交到 Git。
 *   禁止在此文件中硬编码任何密钥、UUID 或敏感邮箱。
 * =============================================================================
 */

export const SUPABASE_CONFIG = {
  // 从环境变量读取，在 .env.local 中配置
  url: import.meta.env.VITE_SUPABASE_URL as string,
  anonKey: import.meta.env.VITE_SUPABASE_KEY as string,

  // 超级管理员邮箱：仅用于展示，运行时权限由数据库角色决定
  superAdmin: {
    email: import.meta.env.VITE_SUPER_ADMIN_EMAIL as string
  }
} as const

/**
 * 角色类型枚举
 */
export enum RoleType {
  SUPER_ADMIN = 'super_admin',
  ADMIN = 'admin',
  USER = 'user'
}

/**
 * 角色代码枚举
 */
export enum RoleCode {
  SUPER = 'R_SUPER',
  ADMIN = 'R_ADMIN',
  USER = 'R_USER'
}

/**
 * 角色配置（静态兜底配置）
 *
 * ⚠️ 重要：以下 id 字段为占位 UUID，作为兜底配置。
 * 应用初始化时会通过 loadRolesFromDatabase() 从数据库动态加载真实角色配置并覆盖此处的 id。
 * 部署前请确保数据库 roles 表中已初始化角色数据。
 */
export const ROLES: Record<
  RoleCode,
  {
    id: string
    code: RoleCode
    name: string
    type: RoleType
    description: string
    permissions: readonly string[]
  }
> = {
  [RoleCode.SUPER]: {
    id: '00000000-0000-0000-0000-000000000001', // 占位符，运行时由 loadRolesFromDatabase() 覆盖
    code: RoleCode.SUPER,
    name: '超级管理员',
    type: RoleType.SUPER_ADMIN,
    description: '拥有系统所有权限，可管理所有用户和配置',
    permissions: ['*'] // 所有权限
  },
  [RoleCode.ADMIN]: {
    id: '00000000-0000-0000-0000-000000000002', // 占位符，运行时由 loadRolesFromDatabase() 覆盖
    code: RoleCode.ADMIN,
    name: '管理员',
    type: RoleType.ADMIN,
    description: '拥有大部分管理权限，可管理普通用户',
    permissions: [
      'user:read',
      'user:create',
      'user:update',
      'user:delete',
      'dept:read',
      'dept:create',
      'dept:update',
      'dept:delete',
      'menu:read'
    ]
  },
  [RoleCode.USER]: {
    id: '00000000-0000-0000-0000-000000000003', // 占位符，运行时由 loadRolesFromDatabase() 覆盖
    code: RoleCode.USER,
    name: '用户',
    type: RoleType.USER,
    description: '普通用户，只能访问基础功能',
    permissions: ['dashboard:read', 'profile:read', 'profile:update']
  }
}

/**
 * 从数据库动态加载角色配置
 *
 * 在应用初始化时调用，将数据库 roles 表中的真实 UUID 覆盖到 ROLES 配置中。
 * 若数据库加载失败，保留静态兜底配置，并在控制台输出警告。
 *
 * @param supabaseClient Supabase 客户端实例
 */
export async function loadRolesFromDatabase(supabaseClient: {
  from: (table: string) => {
    select: (fields: string) => Promise<{
      data: Array<{ id: string; role_code: string; role_name: string }> | null
      error: unknown
    }>
  }
}): Promise<void> {
  try {
    const { data, error } = await supabaseClient.from('roles').select('id, role_code, role_name')

    if (error) {
      console.warn('[ROLES] 从数据库加载角色配置失败，使用兜底配置:', error)
      return
    }

    if (!data || data.length === 0) {
      console.warn('[ROLES] 数据库 roles 表为空，使用兜底配置。请确认数据库已完成初始化。')
      return
    }

    // 用数据库真实 UUID 覆盖静态配置
    let updatedCount = 0
    for (const row of data) {
      const code = row.role_code as RoleCode
      if (ROLES[code]) {
        ROLES[code] = { ...ROLES[code], id: row.id }
        updatedCount++
      }
    }

    if (updatedCount > 0) {
      console.info(`[ROLES] 已从数据库加载 ${updatedCount} 个角色配置`)
    } else {
      console.warn(
        '[ROLES] 数据库中未匹配到已知角色代码（R_SUPER/R_ADMIN/R_USER），请核对 roles 表数据'
      )
    }
  } catch (e) {
    console.warn('[ROLES] 加载角色配置时发生异常，使用兜底配置:', e)
  }
}

/**
 * 数据库表名
 */
export const TABLES = {
  ROLES: 'roles',
  APP_USERS: 'app_users',
  SYS_MENU: 'sys_menu',
  SYS_ROLE_MENU: 'sys_role_menu',
  IP_WHITELIST: 'ip_whitelist',
  DEPARTMENTS: 'departments'
} as const

/**
 * RPC 函数名
 */
export const RPC_FUNCTIONS = {
  GET_MENUS_FOR_CURRENT_USER: 'get_menus_for_current_user',
  SET_ROLE_MENUS: 'set_role_menus'
} as const

/**
 * 用户状态
 */
export enum UserStatus {
  ENABLED = '1',
  DISABLED = '0'
}

/**
 * 登录状态
 */
export enum LoginStatus {
  SUCCESS = 'success',
  FAILED = 'failed',
  BLOCKED = 'blocked'
}

/**
 * 菜单类型
 */
export enum MenuType {
  MENU = 'menu',
  BUTTON = 'button',
  PAGE = 'page'
}

/**
 * 性别类型
 */
export enum Gender {
  MALE = 'male',
  FEMALE = 'female',
  OTHER = 'other'
}

/**
 * 权限检查辅助函数
 */
export const hasPermission = (userPermissions: string[], requiredPermission: string): boolean => {
  // 超级管理员拥有所有权限
  if (userPermissions.includes('*')) {
    return true
  }

  return userPermissions.includes(requiredPermission)
}

/**
 * 角色检查辅助函数
 */
export const hasRole = (userRoleCode: string, requiredRoleCodes: RoleCode[]): boolean => {
  return requiredRoleCodes.includes(userRoleCode as RoleCode)
}

/**
 * 是否为超级管理员
 */
export const isSuperAdmin = (roleCode: string): boolean => {
  return roleCode === RoleCode.SUPER
}

/**
 * 是否为管理员（包括超级管理员）
 */
export const isAdmin = (roleCode: string): boolean => {
  return roleCode === RoleCode.SUPER || roleCode === RoleCode.ADMIN
}

/**
 * 获取角色信息
 */
export const getRoleInfo = (roleCode: RoleCode) => {
  return ROLES[roleCode]
}
