"""宏观分析查询处理器"""

from __future__ import annotations

import logging

from ..domain.interfaces import IMacroSourceRepository
from .queries import GetAvailableColumnsQuery, GetRuntimeConfigQuery, GetSourceConfigQuery

logger = logging.getLogger(__name__)


class MacroQueryHandler:
    def __init__(self, repository: IMacroSourceRepository):
        self._repo = repository

    def handle_get_source_config(self, _query: GetSourceConfigQuery) -> dict:
        return {
            "data_source_mode": "upload",
            "uploaded_filename": self._repo.filename,
            "row_count": len(self._repo.dataframe) if self._repo.dataframe is not None else None,
            "column_count": len(self._repo.dataframe.columns) if self._repo.dataframe is not None else None,
        }

    def handle_get_available_columns(self, _query: GetAvailableColumnsQuery) -> list[dict]:
        return self._repo.get_available_columns()

    def handle_get_runtime_config(self, _query: GetRuntimeConfigQuery) -> dict:
        return {}
