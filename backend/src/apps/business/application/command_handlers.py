"""经营分析上下文 - 命令处理器"""

from typing import TYPE_CHECKING

from ..domain.entities import BreakEvenScenario, BusinessRecord, Draft
from ..domain.repositories import (
    BreakEvenScenarioRepository,
    BusinessRecordRepository,
    DraftRepository,
)
from .commands import (
    CreateBreakEvenScenarioCommand,
    CreateBusinessRecordCommand,
    DeleteBreakEvenScenarioCommand,
    DeleteBusinessRecordCommand,
    DeleteDraftCommand,
    SaveDraftCommand,
    UpdateBreakEvenScenarioCommand,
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


class BreakEvenCommandHandler:
    """盈亏平衡命令处理器"""

    def __init__(self, scenario_repo: BreakEvenScenarioRepository):
        self._scenario_repo = scenario_repo

    def handle_create_scenario(self, command: CreateBreakEvenScenarioCommand) -> dict:
        """处理创建方案"""
        import uuid

        scenario = BreakEvenScenario(
            id=str(uuid.uuid4()),
            user_id=command.user_id,
            name=command.name,
            params=command.params,
        )
        scenario_id = self._scenario_repo.create_scenario(scenario)
        return {"data": {"id": scenario_id}, "message": "创建成功", "success": True}

    def handle_update_scenario(self, command: UpdateBreakEvenScenarioCommand) -> dict:
        """处理更新方案"""
        data = {}
        if command.name is not None:
            data["name"] = command.name
        if command.params is not None:
            data["params"] = command.params
        if command.results is not None:
            data["results"] = command.results

        self._scenario_repo.update_scenario(command.user_id, command.scenario_id, data)
        return {"message": "更新成功", "success": True}

    def handle_delete_scenario(self, command: DeleteBreakEvenScenarioCommand) -> dict:
        """处理删除方案"""
        self._scenario_repo.delete_scenario(command.user_id, command.scenario_id)
        return {"message": "删除成功", "success": True}
