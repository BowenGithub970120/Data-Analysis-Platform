"""
行情洞察路由 — 共享辅助函数 & 常量 & Pydantic 模型
=================================================
拆分自 market_insight_router.py，供 core_data_router / execution_state_router 共用。

包含：
  - 限流 & 上传限制常量
  - Pydantic 请求/响应模型
  - Excel 结构分析结果转换器
  - 用户状态持久化（Redis + JSON 文件兜底）
  - 训练锁（进程级线程锁 + 文件级 fcntl 锁双层互斥）
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time as _time
from pathlib import Path

try:
    import fcntl
except ImportError:
    fcntl = None  # type: ignore[assignment]

import pandas as pd
from pydantic import BaseModel

from backend.src.shared.core.cache import CacheManager
from backend.src.shared.core.middleware.rate_limit import rate_limit_dependency
from backend.src.shared.core.paths import DATA_DIR

logger = logging.getLogger(__name__)


# ── 限流 & 上传限制常量 ─────────────────────────────────────────────────────
_INSIGHT_UPLOAD_LIMIT_BYTES = 10 * 1024 * 1024  # 10MB
_INSIGHT_UPLOAD_RATE_LIMIT = rate_limit_dependency(rate=5, burst=10, ttl=300)  # 5次/秒


# ── Pydantic 请求/响应模型 ─────────────────────────────────────────────────


class SaveForecastVersionPayload(BaseModel):
    version: dict


class SaveRuntimeConfigPayload(BaseModel):
    runtime_config: dict


class UpdateTargetConfigPayload(BaseModel):
    target_col: str
    target_label: str


class UserStateRequest(BaseModel):
    """用户状态载荷"""

    state: dict = {}


# ── 内部辅助：Excel 结构分析结果转换 ─────────────────────────────────────


def _transform_sheet_analysis(
    analysis: dict,
    service,
    excel_path: str | None = None,
) -> dict:
    """为分析结果附加数据行数与日期范围信息。"""
    transformed = dict(analysis)
    total_rows = transformed.get("row_count")
    header_row_index = transformed.get("header_row_index")

    if isinstance(total_rows, int) and isinstance(header_row_index, int):
        transformed["data_row_count"] = max(total_rows - header_row_index - 1, 0)
    else:
        transformed["data_row_count"] = 0

    transformed["date_range"] = ""
    segments = transformed.get("segments")
    if transformed.get("error") or not transformed.get("sheet_name"):
        return transformed

    try:
        source_path = str(excel_path or "").strip()
        raw_sheet_name = transformed.get("raw_sheet_name") or transformed.get("sheet_name")
        if not source_path:
            config = service.get_source_config()
            source_path = str(config.get("excel_path") or "").strip()
        if not source_path or not Path(source_path).exists():
            return transformed

        df = pd.read_excel(source_path, sheet_name=raw_sheet_name, header=None)
        if df.empty or not isinstance(header_row_index, int) or df.shape[1] == 0:
            return transformed

        date_series = pd.to_datetime(df.iloc[header_row_index + 1 :, 0], errors="coerce").dropna()
        if not date_series.empty:
            transformed["date_range"] = (
                f"{date_series.iloc[0].strftime('%Y-%m')} ~ {date_series.iloc[-1].strftime('%Y-%m')}"
            )
    except Exception as _exc:
        logger.exception("Suppressed error in _insight_helpers")
        pass

    if segments is None:
        transformed["segments"] = []
    return transformed


# ── 用户状态持久化（迁移至 Redis 缓存）────────────────────────────────────

_TRAINING_LOCK_DIR = DATA_DIR / "training_locks"
_TRAINING_LOCK_TTL_SEC = 600  # 10 分钟无心跳即视为僵尸锁，自动清理

# ── 训练锁：进程级 + 文件级双层互斥 ──
# 线程/协程锁（同一进程内互斥，避免 asyncio 协程交错导致 TOCTOU）
_training_lock_map: dict[str, threading.Lock] = {}
_training_lock_map_lock = threading.Lock()  # 保护 _training_lock_map 自身

# 初始化专门用于用户状态的 CacheManager 实例
# 默认 TTL 设为 7 天 (604800 秒)，可根据需要调整
_state_cache = CacheManager(config={"cache": {"enable_cache": True, "ttl": 604800, "key_prefix": "insight_state:"}})

# ── JSON 文件持久化（兜底内存缓存在后端重启后丢失）──────────────────────
_STATE_FILE = DATA_DIR / "market_insight_user_states.json"
# 状态文件写锁（进程内互斥 read-modify-write）
_state_file_lock = threading.Lock()


def _load_state_from_disk(user_id: str) -> dict | None:
    """从 JSON 文件读取用户状态（内存缓存 miss 时的 fallback）。"""
    try:
        if not _STATE_FILE.exists():
            return None
        with _state_file_lock:
            all_states = json.loads(_STATE_FILE.read_text(encoding="utf-8"))
        return all_states.get(user_id)
    except Exception:
        logger.exception("Unexpected error in _insight_helpers")
        return None


def _save_state_to_disk(user_id: str, state: dict) -> None:
    """将用户状态写入 JSON 文件（原子写：临时文件 + os.replace）。"""
    try:
        _STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        with _state_file_lock:
            all_states: dict = {}
            if _STATE_FILE.exists():
                all_states = json.loads(_STATE_FILE.read_text(encoding="utf-8"))
            all_states[user_id] = state
            # 原子写入：先写临时文件，再 os.replace 原子重命名
            tmp_path = _STATE_FILE.with_suffix(".tmp")
            tmp_path.write_text(json.dumps(all_states, ensure_ascii=False, default=str), encoding="utf-8")
            os.replace(tmp_path, _STATE_FILE)
    except Exception:
        logger.exception("Unexpected error in _insight_helpers")
        pass  # 落盘失败不影响主流程


def _read_all_states() -> dict:
    """兼容旧接口，但实际不再读取所有状态，仅在需要时按需获取"""
    return {}


def _write_all_states(states: dict) -> None:
    """兼容旧接口，不再使用"""
    pass


# ── 训练锁辅助 ──────────────────────────────────────────────────────────


def _get_training_lock(user_id: str) -> threading.Lock:
    """获取或创建用户专属的进程内互斥锁。"""
    with _training_lock_map_lock:
        if user_id not in _training_lock_map:
            _training_lock_map[user_id] = threading.Lock()
        return _training_lock_map[user_id]


def _training_lock_path(user_id: str) -> Path:
    """每个用户一个锁文件，文件名 URL 化避免特殊字符问题。"""
    safe = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in str(user_id))
    return _TRAINING_LOCK_DIR / f"{safe}.json"


def _read_training_lock(user_id: str) -> dict | None:
    """原子读取训练锁（fcntl.flock 共享锁 + 进程内互斥锁）。"""
    path = _training_lock_path(user_id)
    if not path.exists():
        return None

    lock = _get_training_lock(user_id)
    with lock:
        if fcntl is None:
            # Windows: 无 fcntl，直接读取（仅进程内互斥锁保护）
            try:
                raw = path.read_bytes()
                payload = json.loads(raw.decode("utf-8")) if raw else None
            except (json.JSONDecodeError, OSError, FileNotFoundError):
                return None
        else:
            try:
                fd = os.open(path, os.O_RDONLY)
                fcntl.flock(fd, fcntl.LOCK_SH)  # 共享锁（允许并发读，阻止写）
                try:
                    raw = os.read(fd, 4096 * 16)  # 最多 64KB
                    payload = json.loads(raw.decode("utf-8")) if raw else None
                finally:
                    fcntl.flock(fd, fcntl.LOCK_UN)
                    os.close(fd)
            except (json.JSONDecodeError, OSError, FileNotFoundError):
                return None

    if payload is None:
        return None

    started_at = float(payload.get("started_at") or 0)
    if started_at and (_time.time() - started_at) > _TRAINING_LOCK_TTL_SEC:
        # 僵尸锁（用户关闭浏览器、训练被卡死等），自动清理
        _clear_training_lock(user_id)
        return None
    return payload


def _write_training_lock(user_id: str, payload: dict) -> None:
    """原子写入训练锁（fcntl.flock 排他锁 + 进程内互斥锁）。"""
    _TRAINING_LOCK_DIR.mkdir(parents=True, exist_ok=True)
    path = _training_lock_path(user_id)

    lock = _get_training_lock(user_id)
    with lock:
        if fcntl is None:
            # Windows: 无 fcntl，直接写入（仅进程内互斥锁保护）
            raw = json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")
            path.write_bytes(raw)
        else:
            fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o644)
            fcntl.flock(fd, fcntl.LOCK_EX)  # 排他锁（阻止其他读/写）
            try:
                raw = json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")
                os.ftruncate(fd, 0)
                os.write(fd, raw)
            finally:
                fcntl.flock(fd, fcntl.LOCK_UN)
                os.close(fd)


def _clear_training_lock(user_id: str) -> None:
    """原子清理训练锁（fcntl.flock 排他锁 + 进程内互斥锁）。"""
    path = _training_lock_path(user_id)

    lock = _get_training_lock(user_id)
    with lock:
        if fcntl is None:
            # Windows: 无 fcntl，直接删除文件
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
        else:
            try:
                fd = os.open(path, os.O_RDWR)
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                try:
                    os.ftruncate(fd, 0)
                    os.unlink(path)
                finally:
                    fcntl.flock(fd, fcntl.LOCK_UN)
                    os.close(fd)
            except (OSError, FileNotFoundError):
                pass
