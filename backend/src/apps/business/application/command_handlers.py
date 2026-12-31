"""经营分析上下文 - 命令处理器"""

from typing import TYPE_CHECKING

from ..domain.entities import BusinessRecord, Draft
from ..domain.repositories import (
    BusinessRecordRepository,
    DraftRepository,
)
from .commands import (
    CreateBusinessRecordCommand,
    DeleteBusinessRecordCommand,
    DeleteDraftCommand,
    SaveDraftCommand,
    UpdateBusinessRecordCommand,
)

if TYPE_CHECKING:
    pass


class BusinessCommandHandler:
    """业务记录命令处理器"""

    def __init__(self, record_repo: BusinessRecordRepository):
        self._record_repo = record_repo

    def handle_create(self, command: CreateBusinessRecordCommand) -> dict:
        """处理创建业务记录"""
        record = BusinessRecord(
            user_id=command.user_id,
            user_email=command.user_email,
            user_name=command.user_name,
            business_data=command.business_data,
        )
        record_id = self._record_repo.create_record(record)
        return {"data": {"id": record_id}, "message": "创建成功", "success": True}

    def handle_update(self, command: UpdateBusinessRecordCommand) -> dict:
        """处理更新业务记录"""
        if not command.is_admin and command.record_user_id != command.request_user_id:
            return {"success": False, "error": "无权限操作他人记录", "code": 403}
        self._record_repo.update_record(command.record_id, command.business_data)
        return {"message": "更新成功", "success": True}

    def handle_delete(self, command: DeleteBusinessRecordCommand) -> dict:
        """处理删除业务记录"""
        if not command.is_admin and command.record_user_id != command.request_user_id:
            return {"success": False, "error": "无权限操作他人记录", "code": 403}
        self._record_repo.delete_record(command.record_id)
        return {"message": "删除成功", "success": True}


class DraftCommandHandler:
    """草稿命令处理器"""

    def __init__(self, draft_repo: DraftRepository):
        self._draft_repo = draft_repo

    def handle_save(self, command: SaveDraftCommand) -> dict:
        """处理保存草稿"""
        draft = Draft(
            user_id=command.user_id,
            email=command.email,
            draft_data=command.draft_data,
            current_step=command.current_step,
        )
        self._draft_repo.save_draft(draft)
        return {"data": {}, "message": "草稿保存成功", "success": True}

    def handle_delete(self, command: DeleteDraftCommand) -> dict:
        """处理删除草稿"""
        self._draft_repo.delete_draft(command.user_id)
        return {"message": "草稿已删除", "success": True}
