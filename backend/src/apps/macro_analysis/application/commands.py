"""宏观分析命令对象"""

from __future__ import annotations

from dataclasses import dataclass

from ..domain.entities import MacroForecastConfig


@dataclass
class UploadSourceCommand:
    file_content: bytes
    filename: str


@dataclass
class TrainAndForecastCommand:
    config: MacroForecastConfig
