"""IP 白名单管理 - API 控制器"""

import logging

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.core.auth import get_current_user
from backend.core.helpers import get_supabase

logger = logging.getLogger(__name__)

from backend.src.apps import ROUTER_PREFIX

router = APIRouter(
    prefix=f"{ROUTER_PREFIX}/monitor",
    tags=["IP白名单"],
    dependencies=[Depends(get_current_user)],
)


# ── 列表查询 ───────────────────────────────────────────────────────────────────


@router.get("/ip-whitelist")
async def list_ip_whitelist(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    keyword: str | None = Query(None, description="IP 地址模糊搜索"),
    enabled: bool | None = Query(None),
):
    """分页查询 IP 白名单列表"""
    sb = get_supabase()
    try:
        # 基础查询
        base_query = sb.table("ip_whitelist").select("*", count="exact")

        if keyword:
            base_query = base_query.ilike("ip_address", f"%{keyword}%")
        if enabled is not None:
            base_query = base_query.eq("enabled", enabled)

        # 分页
        from_idx = (page - 1) * size
        to_idx = from_idx + size - 1

        resp = (
            base_query
            .order("created_at", ascending=False)
            .range(from_idx, to_idx)
            .execute()
        )

        records = resp.data or []
        total = resp.count or 0

        return {"data": {"records": records, "total": total, "current": page, "size": size}}

    except Exception as exc:
        logger.error("查询 IP 白名单列表失败: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="查询 IP 白名单列表失败") from exc


# ── 添加 IP ────────────────────────────────────────────────────────────────────


@router.post("/ip-whitelist")
async def create_ip_whitelist(
    body: dict,
    user: dict = Depends(get_current_user),
):
    """添加 IP 到白名单"""
    sb = get_supabase()
    try:
        ip_address = body.get("ip_address", "").strip()
        if not ip_address:
            raise HTTPException(status_code=400, detail="IP 地址不能为空")

        description = body.get("description", "")
        enabled_val = body.get("enabled", True)

        resp = (
            sb.table("ip_whitelist")
            .insert({
                "ip_address": ip_address,
                "description": description,
                "enabled": enabled_val,
                "created_by": user.get("id", ""),
            })
            .execute()
        )

        data = resp.data
        if data and len(data) > 0:
            return {"data": data[0]}
        return {"data": None}

    except HTTPException:
        raise
    except Exception as exc:
        logger.error("添加 IP 白名单失败: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="添加 IP 白名单失败") from exc


# ── 更新 IP ────────────────────────────────────────────────────────────────────


@router.put("/ip-whitelist/{item_id}")
async def update_ip_whitelist(item_id: str, body: dict):
    """更新 IP 白名单记录"""
    sb = get_supabase()
    try:
        update_data: dict = {}
        if "ip_address" in body:
            val = body["ip_address"]
            if isinstance(val, str) and val.strip():
                update_data["ip_address"] = val.strip()
            else:
                raise HTTPException(status_code=400, detail="IP 地址不能为空")
        if "description" in body:
            update_data["description"] = body["description"]
        if "enabled" in body:
            update_data["enabled"] = bool(body["enabled"])

        if not update_data:
            raise HTTPException(status_code=400, detail="没有要更新的字段")

        resp = (
            sb.table("ip_whitelist")
            .update(update_data)
            .eq("id", item_id)
            .execute()
        )

        data = resp.data
        if data and len(data) > 0:
            return {"data": data[0]}
        raise HTTPException(status_code=404, detail="IP 白名单记录不存在")

    except HTTPException:
        raise
    except Exception as exc:
        logger.error("更新 IP 白名单失败: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="更新 IP 白名单失败") from exc


# ── 删除 IP ────────────────────────────────────────────────────────────────────


@router.delete("/ip-whitelist/{item_id}")
async def delete_ip_whitelist(item_id: str):
    """删除 IP 白名单记录"""
    sb = get_supabase()
    try:
        resp = sb.table("ip_whitelist").delete().eq("id", item_id).execute()
        return {"data": None}

    except Exception as exc:
        logger.error("删除 IP 白名单失败: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="删除 IP 白名单失败") from exc


# ── 批量删除 ───────────────────────────────────────────────────────────────────


@router.post("/ip-whitelist/batch-delete")
async def batch_delete_ip_whitelist(body: dict):
    """批量删除 IP 白名单"""
    sb = get_supabase()
    try:
        ids = body.get("ids", [])
        if not ids or not isinstance(ids, list):
            raise HTTPException(status_code=400, detail="ids 必须是非空数组")

        resp = sb.table("ip_whitelist").delete().in_("id", ids).execute()
        return {"data": None}

    except HTTPException:
        raise
    except Exception as exc:
        logger.error("批量删除 IP 白名单失败: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="批量删除 IP 白名单失败") from exc


# ── 检查 IP ────────────────────────────────────────────────────────────────────


@router.get("/ip-whitelist/check")
async def check_ip_whitelist(ip: str = Query(..., description="要检查的 IP 地址")):
    """检查指定 IP 是否在白名单中"""
    sb = get_supabase()
    try:
        resp = (
            sb.table("ip_whitelist")
            .select("id")
            .eq("ip_address", ip)
            .eq("enabled", True)
            .limit(1)
            .execute()
        )

        allowed = bool(resp.data and len(resp.data) > 0)
        return {"data": {"allowed": allowed}}

    except Exception as exc:
        logger.error("检查 IP 白名单失败: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="检查 IP 白名单失败") from exc


# ── 开关配置 ───────────────────────────────────────────────────────────────────


@router.get("/ip-whitelist/config")
async def get_ip_whitelist_config():
    """获取 IP 白名单开关状态"""
    sb = get_supabase()
    try:
        resp = (
            sb.table("system_configs")
            .select("config_value")
            .eq("config_key", "ip_whitelist_config")
            .maybe_single()
            .execute()
        )

        config_val = resp.data.get("config_value") if resp.data else None
        enabled = False
        if isinstance(config_val, dict):
            enabled = config_val.get("enabled", False)

        return {"data": {"enabled": enabled}}

    except Exception as exc:
        logger.error("获取 IP 白名单配置失败: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="获取 IP 白名单配置失败") from exc


@router.put("/ip-whitelist/config")
async def set_ip_whitelist_config(body: dict):
    """设置 IP 白名单开关状态"""
    sb = get_supabase()
    try:
        enabled = body.get("enabled", False)

        resp = (
            sb.table("system_configs")
            .upsert({
                "config_key": "ip_whitelist_config",
                "config_value": {"enabled": enabled},
            })
            .execute()
        )

        return {"data": {"enabled": enabled}}

    except Exception as exc:
        logger.error("设置 IP 白名单配置失败: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="设置 IP 白名单配置失败") from exc
