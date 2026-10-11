/**
 * 公共 API
 * 提供唯一性校验等通用接口
 */
import { useSupabase } from '@/composables'
import { authFetch } from '@/utils/http/auth-fetch'

const { supabase } = useSupabase()

export interface CheckUniqueParams {
  table: string
  field: string
  value: string | number
  excludeId?: string | number
}

/**
 * 上传附件（通过后端 API 中转，使用 service role key 绕过 RLS）
 * 使用 authFetch 自动携带 JWT token，避免 401 被拒
 */
export async function uploadAttachment(
  file: File
): Promise<{ url: string; objectName: string; originName: string; suffix: string }> {
  const ext = file.name.split('.').pop() ?? 'bin'
  const formData = new FormData()
  formData.append('file', file, file.name)

  // 使用 authFetch（自动带 JWT token），不手动设置 Content-Type（浏览器自动处理 multipart boundary）
  const res = await authFetch('/api/v1/upload/avatar', {
    method: 'POST',
    body: formData,
    withAuth: true
  })

  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(err.detail || `上传失败: ${res.status}`)
  }

  const { url, path } = await res.json()
  return { url, objectName: path || '', originName: file.name, suffix: ext }
}

/**
 * 校验字段唯一性
 * @param params - 校验参数
 * @returns true 表示唯一（不存在重复），false 表示已存在
 */
export async function checkUnique(params: CheckUniqueParams): Promise<boolean> {
  let query = supabase
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- Supabase .from() requires literal string union, dynamic table name needs any
    .from(params.table as any)
    .select('id', { count: 'exact', head: true })
    .eq(params.field, params.value)

  if (params.excludeId !== undefined) {
    query = query.neq('id', String(params.excludeId))
  }

  const { count, error } = await query
  if (error) throw error
  return (count ?? 0) === 0
}

/**
 * 删除附件（通过后端 API 中转，使用 service role key 绕过 RLS）
 */
export async function deleteAttachment(pathOrUrl: string): Promise<void> {
  if (!pathOrUrl) return

  let objectName = pathOrUrl
  if (pathOrUrl.startsWith('http')) {
    const marker = '/storage/v1/object/public/attachments/'
    const idx = pathOrUrl.indexOf(marker)
    if (idx >= 0) {
      objectName = pathOrUrl.slice(idx + marker.length)
    }
  }

  const res = await authFetch(`/api/v1/upload/file?path=${encodeURIComponent(objectName)}`, {
    method: 'DELETE',
    withAuth: true
  })

  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(err.detail || `删除失败: ${res.status}`)
  }
}
