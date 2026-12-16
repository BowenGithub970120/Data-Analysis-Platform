"""Experiment application handler —— 对 ExperimentService 的薄包装。

API 层只依赖此 handler，不需要知道 infrastructure.experiment_service。
"""

from ..infrastructure.experiment_service import ExperimentService


class ExperimentHandler:
    """实验管道 application handler。"""

    def __init__(self, service: ExperimentService):
        self._service = service

    async def run_experiment(self, user_id: str, payload: dict) -> dict:
        return await self._service.run_experiment(user_id, payload)

    async def detect_regime(self, user_id: str, payload: dict) -> dict:
        return await self._service.detect_regime(user_id, payload)

    async def score_strategy(self, user_id: str, payload: dict) -> dict:
        return await self._service.score_strategy(user_id, payload)

    async def list_experiments(self, user_id: str, limit: int = 50, offset: int = 0) -> dict:
        return await self._service.list_experiments(user_id, limit, offset)

    async def get_experiment(self, user_id: str, experiment_id: str) -> dict:
        return await self._service.get_experiment(user_id, experiment_id)

    async def delete_experiment(self, user_id: str, experiment_id: str) -> dict:
        return await self._service.delete_experiment(user_id, experiment_id)

    async def run_ai_pipeline(self, user_id: str, payload: dict) -> dict:
        return await self._service.run_ai_pipeline(user_id, payload)

    async def run_ai_pipeline_streaming(
        self,
        user_id: str,
        payload: dict,
        on_progress=None,
    ) -> dict:
        return await self._service.run_ai_pipeline_streaming(user_id, payload, on_progress=on_progress)
