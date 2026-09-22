"""
Logs Service Layer
=================
Logs 业务域的服务层。

层级：Service 层
"""

from __future__ import annotations

from backend.src.shared.repositories.logs_repository import LogsRepository


class LogsService:
    """Logs 业务逻辑编排层。"""

    def __init__(self) -> None:
        self._repo = LogsRepository()

    def init_db(self) -> None:
        """初始化数据库。"""
        self._repo.init_db()

    # ── 操作日志 ──────────────────────────────────────────────────────────

    def list_operation_logs(
        self,
        user_email: str | None = None,
        module: str | None = None,
        operation_type: str | None = None,
        start_time: str | None = None,
        end_time: str | None = None,
        page: int = 1,
        size: int = 20,
    ) -> dict:
        """获取操作日志列表。"""
        records, total = self._repo.list_operation_logs(
            user_email, module, operation_type, start_time, end_time, page, size
        )
        return {"records": records, "total": total, "current": page, "size": size}

    def create_operation_log(self, data: dict) -> dict:
        """创建操作日志。"""
        log_id = self._repo.create_operation_log(data)
        return {"data": {"id": log_id}, "message": "日志记录成功"}

    def clear_operation_logs(self) -> dict:
        """清空操作日志。"""
        deleted_op, deleted_access = self._repo.clear_operation_logs()
        total = deleted_op + deleted_access
        return {
            "message": f"已清空 {total} 条操作日志",
            "deleted": {"operation_logs": deleted_op, "api_access_logs": deleted_access, "total": total},
        }

    # ── 系统日志 ──────────────────────────────────────────────────────────

    def list_system_logs(
        self,
        log_level: str | None = None,
        log_type: str | None = None,
        module: str | None = None,
        start_time: str | None = None,
        end_time: str | None = None,
        page: int = 1,
        size: int = 20,
    ) -> dict:
        """获取系统日志列表。"""
        records, total = self._repo.list_system_logs(log_level, log_type, module, start_time, end_time, page, size)
        return {"records": records, "total": total, "current": page, "size": size}

    def create_system_log(self, data: dict) -> dict:
        """创建系统日志。"""
        log_id = self._repo.create_system_log(data)
        return {"data": {"id": log_id}, "message": "日志记录成功"}

    def clear_system_logs(self) -> dict:
        """清空系统日志。"""
        deleted_sys, deleted_err, deleted_mon = self._repo.clear_system_logs()
        total = deleted_sys + deleted_err + deleted_mon
        return {
            "message": f"已清空 {total} 条系统日志",
            "deleted": {
                "system_logs": deleted_sys,
                "error_logs": deleted_err,
                "system_monitor_logs": deleted_mon,
                "total": total,
            },
        }

    def vacuum(self) -> dict:
        """压缩日志数据库。"""
        return self._repo.vacuum()

    # ── 登录日志 ──────────────────────────────────────────────────────────

    def list_login_logs(
        self,
        user_email: str | None = None,
        ip_address: str | None = None,
        login_status: str | None = None,
        start_time: str | None = None,
        end_time: str | None = None,
        page: int = 1,
        size: int = 20,
    ) -> dict:
        """获取登录日志列表。"""
        records, total = self._repo.list_login_logs(
            user_email, ip_address, login_status, start_time, end_time, page, size
        )
        return {"records": records, "total": total, "current": page, "size": size}

    def create_login_log(self, data: dict) -> dict:
        """创建登录日志。"""
        log_id = self._repo.create_login_log(data)
        return {"data": {"id": log_id}, "message": "登录日志记录成功"}

    def clear_login_logs(self) -> dict:
        """清空登录日志。"""
        count = self._repo.clear_login_logs()
        return {"message": f"已清空 {count} 条登录日志"}

    # ── 在线用户 ──────────────────────────────────────────────────────────

    def list_online_users(
        self,
        user_email: str | None = None,
        status: str | None = None,
        page: int = 1,
        size: int = 20,
    ) -> dict:
        """获取在线用户列表。"""
        records, total = self._repo.list_online_users(user_email, status, page, size)
        return {"records": records, "total": total, "current": page, "size": size}

    def upsert_online_user(self, data: dict, ip_address: str | None = None) -> dict:
        """创建/更新在线用户。"""
        result = self._repo.upsert_online_user(data, ip_address)
        if result:
            return {"data": result, "message": "在线用户更新成功"}
        return {"data": None, "message": "在线用户记录成功"}

    def update_online_user_status(self, session_id: str, data: dict) -> dict:
        """更新在线用户状态。"""
        success = self._repo.update_online_user_status(session_id, data)
        if success:
            return {"message": "状态更新成功"}
        return {"message": "session 不存在，已忽略"}

    def force_offline(self, session_id: str) -> tuple[bool, int]:
        """强制用户下线。"""
        success = self._repo.force_offline(session_id)
        return success, 1 if success else 0

    def cleanup_offline_users(self) -> dict:
        """清理离线用户。"""
        count = self._repo.cleanup_offline_users()
        return {"message": f"已清理 {count} 个离线用户", "changes": count}


# ── 依赖注入单例 ───────────────────────────────────────────────────────────


_logs_service: LogsService | None = None


def get_logs_service() -> LogsService:
    """LogsService 单例。"""
    global _logs_service
    if _logs_service is None:
        _logs_service = LogsService()
    return _logs_service


# ── 迁移辅助 ───────────────────────────────────────────────────────────────


def init_logs_db() -> None:
    """初始化数据库（向后兼容）。"""
    repo = LogsRepository()
    repo.init_db()
