import request from '@/utils/request'

// {{ table_comment }} API 接口定义
const BASE_URL = '/api/code-gen'

/** 获取{{ table_comment }}列表 */
export function list{{ class_name }}(params?: Record<string, any>) {
  return request.get(`${BASE_URL}/list`, { params })
}

/** 获取{{ table_comment }}详情 */
export function get{{ class_name }}(id: string) {
  return request.get(`${BASE_URL}/view`, { params: { id } })
}

/** 保存{{ table_comment }} */
export function save{{ class_name }}(data: Record<string, any>) {
  return request.post(`${BASE_URL}/edit`, data)
}

/** 删除{{ table_comment }} */
export function delete{{ class_name }}(id: string) {
  return request.post(`${BASE_URL}/delete`, { id } )
}
