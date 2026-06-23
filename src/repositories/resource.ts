/**
 * Resource Repository — 资源管理领域数据访问层
 * 封装 @/api/system/common 调用，解耦 Store 与 API 直连
 */
import { uploadAttachment as apiUploadAttachment } from '@/api/system/common'

export class ResourceRepository {
  /** 上传附件 */
  async uploadAttachment(file: File) {
    return await apiUploadAttachment(file)
  }
}

let _instance: ResourceRepository | null = null
export const useResourceRepository = () => {
  if (!_instance) _instance = new ResourceRepository()
  return _instance
}
