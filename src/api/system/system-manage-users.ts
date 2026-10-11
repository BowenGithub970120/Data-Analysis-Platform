/**
 * system-manage 用户管理 API
 */
import { ElMessage } from '@/utils/element'
import { logger } from '@/utils/logger'
import { useSupabase } from '@/composables'
import { getErrorMessage } from '@/utils/error'
import { authEventBus } from '@/logic/authEventManager'
import { getAccessToken, signUp as authSignUp } from '@/services/auth/auth-service'
const { supabase, keysToSnakeDeep, responseHandle } = useSupabase()

/** 用户数据库行 — 字段多为可选（DB 查询结果不保证字段完整性） */
type DbUserRow = Record<string, unknown> & {
  id?: string
  auth_user_id?: string
  user_email?: string
  user_name?: string
  nick_name?: string
  user_phone?: string
  user_gender?: string
  avatar?: string
  status?: string
  role_id?: string
  dept_id?: string
  remark?: string
  created_at?: string
  updated_at?: string
  roles?: unknown
  departments?: unknown
}

/**
 * 调用 Edge Function，将非 2xx 时的抛错转为返回值并解析 body.error，便于 responseHandle 显示具体错误信息
 */
async function invokeEdgeFunction<T = unknown>(
  name: string,
  options: { body?: Record<string, unknown> | string }
): Promise<{
  data: T | null
  error: unknown
  count?: number
  response?: { json: () => Promise<Record<string, unknown>> }
}> {
  try {
    const token = await getAccessToken()
    const headers: Record<string, string> = {
      'Content-Type': 'application/json'
    }

    if (token) {
      headers['Authorization'] = `Bearer ${token}`
    }

    const result = await supabase.functions.invoke(name, {
      ...options,
      headers
    })

    if (result.error) {
      throw result.error
    }

    return { data: result.data, error: null, response: undefined }
  } catch (e: unknown) {
    const err = e as { message?: string; context?: Response; status?: number }
    const res = err?.context
    let message = err?.message ?? 'Edge Function 返回错误'

    if (err?.status === 401 || message.includes('401')) {
      message =
        '认证失败：请确保已登录并且 Edge Function 已正确部署。如果问题持续，请检查 Supabase 项目设置中的 JWT Secret 配置。'
      try {
        authEventBus.emit('auth:logout')
      } catch (__logoutErr) {
        // 登出失败不阻断后续错误处理流程
      }
    }

    let responseJson: Record<string, unknown> | undefined
    if (res && typeof (res as Response).json === 'function') {
      try {
        responseJson = (await (res as Response).json()) as Record<string, unknown>
        if (responseJson && typeof responseJson.error === 'string') message = responseJson.error
      } catch (__) {
        responseJson = { error: message }
      }
    } else {
      responseJson = { error: message }
    }
    return {
      data: null,
      error: { message },
      response: { json: async () => responseJson ?? { error: message } }
    }
  }
}

// 获取用户列表
export async function fetchGetUserList(params: Api.SystemManage.UserSearchParams) {
  const { userName, userPhone, userGender, userEmail, status, from = 0, to = 9 } = params

  let query = supabase
    .from('app_users')
    .select(
      `
      *,
      roles:role_id (
        id,
        role_name,
        role_code
      ),
      departments:dept_id (
        id,
        dept_name
      )
    `,
      { count: 'exact' }
    )
    .order('created_at', { ascending: false })
    .range(from, to)

  if (userName && userName.trim()) {
    query = query.ilike('user_name', `%${userName}%`)
  }
  if (userPhone && userPhone.trim()) {
    query = query.eq('user_phone', userPhone)
  }
  if (userEmail && userEmail.trim()) {
    query = query.eq('user_email', userEmail)
  }
  if (userGender && userGender !== '') {
    query = query.eq('user_gender', userGender)
  }
  if (status && status !== '') {
    query = query.eq('status', status)
  }

  const result = await responseHandle<DbUserRow[]>(
    () =>
      query as unknown as Promise<{
        data: DbUserRow[] | null
        error: { message: string } | null
        count: number | null
      }>,
    {
      ignoreCheck: true,
      convertToCamel: true
    }
  )

  return {
    data: result.data || [],
    total: result.total || 0,
    error: result.error
  }
}

/*重置密码*/
export async function resetUser(params: Api.SystemManage.UserListItem) {
  const { userEmail, password } = params
  const invokeResp = () =>
    invokeEdgeFunction('admin_reset_password', {
      body: { email: userEmail, password }
    })
  return await responseHandle(invokeResp, {
    showMessage: true,
    message: '密码初始化成功，重新登录后生效'
  })
}

/*删除用户 - 直接操作数据库，不依赖 Edge Function*/
export async function deleteUser(params: Api.SystemManage.UserListItem) {
  const { id, authUserId } = params

  if (!id) {
    ElMessage.error('用户 ID 不能为空')
    throw new Error('用户 ID 不能为空')
  }

  try {
    const { error: dbError } = await supabase.from('app_users').delete().eq('id', id)

    if (dbError) {
      logger.error('删除用户记录失败:', dbError.message)
      ElMessage.error(`删除用户失败: ${dbError.message}`)
      throw dbError
    }

    if (authUserId) {
      logger.warn('⚠️ 认证用户未删除，请在 Supabase Dashboard 中手动删除或部署 Edge Function')
      ElMessage.warning('用户记录已删除，但认证账户需要在 Supabase Dashboard 中手动删除')
    } else {
      ElMessage.success('用户删除成功')
    }

    return { data: { id }, error: null }
  } catch (error: unknown) {
    const errorMsg = getErrorMessage(error)
    logger.error('删除用户失败:', errorMsg)
    throw new Error(errorMsg)
  }
}

/*新增用户 - 直接操作数据库，不依赖触发器*/
export async function addUser(params: Api.SystemManage.UserListItem) {
  const {
    userEmail,
    password,
    userName,
    nickName,
    userPhone,
    userGender,
    avatar,
    status,
    roleId,
    remark
  } = params

  try {
    const { data: authData, error: authError } = await authSignUp({
      email: userEmail,
      password: password,
      options: {
        data: {
          user_name: userName,
          nick_name: nickName || ''
        },
        emailRedirectTo: undefined
      }
    })

    if (authError) {
      ElMessage.error(`创建用户失败: ${authError.message}`)
      throw authError
    }

    const authUserId = authData.user?.id

    if (!authUserId) {
      ElMessage.error('创建用户失败：未获取到用户 ID')
      throw new Error('未获取到用户 ID')
    }

    const insertPayload = {
      auth_user_id: authUserId,
      user_email: userEmail,
      user_name: userName || userEmail.split('@')[0],
      nick_name: nickName || null,
      user_phone: userPhone || null,
      user_gender: userGender || null,
      avatar: avatar || null,
      status: status || '1',
      role_id: roleId || null,
      remark: remark || null,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString()
    }

    const { error: dbError } = await supabase.from('app_users').insert(insertPayload)

    if (dbError) {
      logger.error('插入 app_users 失败:', dbError.message)
      ElMessage.error(`创建用户记录失败: ${dbError.message}`)
      throw dbError
    }

    ElMessage.success('用户添加成功')
    return { data: { auth_user_id: authUserId }, error: null }
  } catch (error: unknown) {
    const errorMsg = getErrorMessage(error)
    logger.error('添加用户失败:', errorMsg)
    throw new Error(errorMsg)
  }
}

/*编辑用户（仅更新 app_users 表，不依赖 Edge Function；如需同步 auth.users 请部署 sync-user）*/
export async function editUser(params: Api.SystemManage.UserListItem) {
  const { id } = params
  if (!id) {
    ElMessage.error('用户 id 不能为空')
    throw new Error('用户 id 不能为空')
  }

  const allowed = [
    'user_name',
    'nick_name',
    'user_phone',
    'user_email',
    'user_gender',
    'avatar',
    'status',
    'role_id',
    'dept_id',
    'remark'
  ] as const

  const raw = keysToSnakeDeep<Record<string, unknown>>(params as unknown as Record<string, unknown>)
  const updatePayload: Record<string, unknown> = { updated_at: new Date().toISOString() }
  allowed.forEach((key) => {
    if (raw[key] !== undefined) {
      updatePayload[key] = raw[key]
    }
  })

  const { data: updatedRows, error: updateError } = await supabase
    .from('app_users')
    .update(updatePayload as never)
    .eq('id', id)
    .select('id')

  if (updateError) {
    ElMessage.error(`更新失败: ${updateError.message}`)
    throw updateError
  }

  if (!updatedRows || updatedRows.length === 0) {
    ElMessage.error('更新失败：权限不足或数据不存在')
    throw new Error('没有行被更新，可能是 RLS 策略阻止了更新')
  }

  const { data: userData, error: selectError } = await supabase
    .from('app_users')
    .select(
      `
      *,
      roles:role_id (
        id,
        role_name,
        role_code
      ),
      departments:dept_id (
        id,
        dept_name
      )
    `
    )
    .eq('id', id)
    .single()

  if (selectError) {
    logger.warn('⚠️ [编辑用户] 查询失败，但更新已成功:', selectError.message)
  }

  return await responseHandle(
    () =>
      Promise.resolve({
        data: userData ? [userData as DbUserRow] : [],
        error: null,
        count: null
      }),
    {
      showMessage: true,
      message: '用户更新成功',
      convertToCamel: true
    }
  )
}
