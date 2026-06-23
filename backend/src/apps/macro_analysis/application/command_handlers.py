"""宏观分析命令处理器"""

from __future__ import annotations

import logging

from ..domain.interfaces import IMacroSourceRepository
from ..domain.services import MacroAnalysisService
from .commands import TrainAndForecastCommand, UploadSourceCommand

logger = logging.getLogger(__name__)


class MacroCommandHandler:
    def __init__(self, service: MacroAnalysisService, repository: IMacroSourceRepository):
        self._service = service
        self._repo = repository

    def handle_upload_source(self, command: UploadSourceCommand):
        # 新数据上传时清除旧模型缓存
        self._service.clear_model_cache()
        df = self._repo.load_excel_from_bytes(command.file_content, command.filename)
        self._service.load_data(df)

    def handle_train_and_forecast(self, command: TrainAndForecastCommand):
        return self._service.run_forecast(command.config)
