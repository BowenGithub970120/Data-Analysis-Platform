"""
Supabase Storage 上传工具（使用 service_role key 绕过 RLS）

[WARN] 安全提示：
  service_role key 绕过 RLS，因此文件归属校验必须在调用方完成。
  调用方应确保：
  1. 上传路径包含用户标识前缀（如 avatars/{user_id}/xxx.jpg）
  2. 删除时校验路径归属（只能删自己的文件）
  3. 禁止路径遍历（不含 '..'）
"""

import logging
import os

from supabase import Client, create_client

logger = logging.getLogger(__name__)

_BUCKET = "attachments"


def get_service_supabase() -> Client | None:
    """使用 service_role key 创建 Supabase 客户端（绕过 RLS）。"""
    url = os.getenv("SUPABASE_URL", "")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    if not url or not key:
        logger.warning("[SupabaseStorage] SUPABASE_URL 或 SUPABASE_SERVICE_ROLE_KEY 未配置")
        return None
    return create_client(url, key)


async def upload_to_storage(file_bytes: bytes, filename: str, content_type: str = "image/webp") -> dict:
    """
    上传文件到 Supabase Storage（使用 service role key，绕过 RLS）。

    Returns:
        { "url": str, "path": str, "error": str | None }
    """
    supabase = get_service_supabase()
    if supabase is None:
        return {"url": "", "path": "", "error": "Supabase service client 未配置"}

    try:
        # 上传（service role 不受 RLS 限制）
        result = supabase.storage.from_(_BUCKET).upload(
            file=file_bytes,
            path=filename,
            file_options={"content-type": content_type, "upsert": "true"},
        )
        # upload 返回列表或字典，取决于 supabase-py 版本
        path = filename
        if isinstance(result, list) and result:
            path = result[0].get("Key") or result[0].get("path") or filename
        elif isinstance(result, dict):
            path = result.get("Key") or result.get("path") or filename

        # 获取公开 URL
        public_url = supabase.storage.from_(_BUCKET).get_public_url(path)
        # get_public_url 返回字符串或 { "publicUrl": ... }
        if isinstance(public_url, dict):
            url = public_url.get("publicUrl") or public_url.get("url", "")
        else:
            url = str(public_url)

        logger.info(f"[SupabaseStorage] 上传成功: {path} -> {url}")
        return {"url": url, "path": path, "error": None}

    except Exception as e:
        logger.error(f"[SupabaseStorage] 上传失败: {e}")
        return {"url": "", "path": "", "error": str(e)}


async def delete_from_storage(object_name: str) -> dict:
    """
    从 Supabase Storage 删除文件（使用 service role key，绕过 RLS）。

    Returns:
        { "success": bool, "error": str | None }
    """
    supabase = get_service_supabase()
    if supabase is None:
        return {"success": False, "error": "Supabase service client 未配置"}

    try:
        supabase.storage.from_(_BUCKET).remove([object_name])
        logger.info(f"[SupabaseStorage] 删除成功: {object_name}")
        return {"success": True, "error": None}
    except Exception as e:
        logger.error(f"[SupabaseStorage] 删除失败: {e}")
        return {"success": False, "error": str(e)}
