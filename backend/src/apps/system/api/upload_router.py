"""
文件上传 API（使用 service_role key 上传到 Supabase Storage，绕过 RLS）

安全措施：
- 扩展名白名单校验（防止 .html/.svg/.exe 等危险文件上传）
- 文件大小限制
- 用户路径前缀（防止跨用户访问）
- 删除路径遍历校验
"""

import logging
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from backend.src.shared.common.storage import delete_from_storage, upload_to_storage
from backend.src.shared.core.auth import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/upload", tags=["upload"])

# ═══════════════════════════════════════════════════════════
# 安全配置
# ═══════════════════════════════════════════════════════════

# 头像上传允许的扩展名白名单（仅安全的图片格式）
ALLOWED_AVATAR_EXTENSIONS = frozenset({"jpg", "jpeg", "png", "gif", "webp"})

# 允许删除的路径前缀（防止路径遍历删除任意文件）
ALLOWED_DELETE_PREFIXES = ("avatars/",)


def _validate_extension(filename: str | None, allowed: frozenset[str]) -> str:
    """校验文件扩展名是否在白名单中，返回小写扩展名。"""
    if not filename or "." not in filename:
        raise HTTPException(400, "文件名必须包含扩展名")
    ext = filename.rsplit(".", 1)[-1].lower()
    if ext not in allowed:
        raise HTTPException(400, f"不支持的文件类型 .{ext}，允许: {', '.join('.' + e for e in sorted(allowed))}")
    return ext


def _validate_path_prefix(path: str, allowed_prefixes: tuple[str, ...]) -> None:
    """校验路径是否在允许的前缀范围内，防止路径遍历。"""
    # 规范化路径（去除 ./ 和 ../ 等）
    normalized = path.replace("\\", "/")
    if ".." in normalized.split("/"):
        raise HTTPException(400, "路径中不允许包含 '..'")
    if not any(normalized.startswith(prefix) for prefix in allowed_prefixes):
        raise HTTPException(400, f"路径必须在以下前缀范围内: {', '.join(allowed_prefixes)}")


# ═══════════════════════════════════════════════════════════
# 头像上传
# ═══════════════════════════════════════════════════════════


@router.post("/avatar")
async def upload_avatar(
    file: UploadFile = File(...),
    _user: dict = Depends(get_current_user),
):
    """
    上传用户头像到 Supabase Storage（使用 service role key，绕过 RLS）。

    返回：{ "url": str, "path": str }
    """
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(400, "仅支持图片文件")

    # 扩展名白名单校验
    ext = _validate_extension(file.filename, ALLOWED_AVATAR_EXTENSIONS)

    # 限制文件大小（5MB）
    MAX_SIZE = 5 * 1024 * 1024
    content = await file.read()
    if len(content) > MAX_SIZE:
        raise HTTPException(400, "图片大小不能超过 5MB")

    # 生成唯一文件名：avatars/{user_id}/{uuid}.{ext}
    user_id = _user.get("sub", "unknown")
    filename = f"avatars/{user_id}/{uuid.uuid4().hex}.{ext}"

    result = await upload_to_storage(content, filename, file.content_type or "image/jpeg")

    if result["error"]:
        logger.error(f"[Upload] 头像上传失败: {result['error']}")
        raise HTTPException(500, f"上传失败: {result['error']}")

    return {"url": result["url"], "path": result["path"]}


@router.delete("/file")
async def delete_uploaded_file(
    path: str,
    _user: dict = Depends(get_current_user),
):
    """
    删除已上传的文件（通过 service role key，绕过 RLS）。

    参数：path — Supabase Storage 中的 object path（如 avatars/xxx.jpg）
    """
    # 路径遍历校验
    _validate_path_prefix(path, ALLOWED_DELETE_PREFIXES)

    # 归属校验：avatars/ 路径下只允许删除自己的文件
    user_id = _user.get("sub", "")
    if path.startswith("avatars/"):
        expected_prefix = f"avatars/{user_id}/"
        if not path.startswith(expected_prefix):
            raise HTTPException(403, "只能删除自己上传的文件")

    result = await delete_from_storage(path)

    if not result["success"]:
        logger.error(f"[Upload] 文件删除失败: {result['error']}")
        raise HTTPException(500, f"删除失败: {result['error']}")

    return {"success": True, "path": path}
