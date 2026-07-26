"""
节点间数据传递模块
====================

提供工作流节点间的数据序列化/反序列化能力：
- 小数据（< 100KB）：直接 JSON 序列化
- 大数据（>= 100KB）：写入 Parquet 文件，传递文件路径

数据传递格式：
    小数据：{"type": "json", "data": {...}}
    大数据：{"type": "parquet", "path": "/tmp/workflow_runs/{run_id}/{node_id}_output.parquet"}

依赖：pyarrow（已在 requirements_quant.txt 中添加）
"""

import json
import logging
import os
from typing import Any

logger = logging.getLogger(__name__)

# 小数据阈值：100KB
SMALL_DATA_THRESHOLD = 100_000

# 项目根目录
_PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

# Parquet 文件根目录（持久化到项目 data/ 目录）
_PARQUET_ROOT = os.path.join(_PROJECT_ROOT, "data", "workflow_parquets")


def serialize_output(data: Any, run_id: str = "", node_id: str = "") -> dict:
    """序列化节点输出数据

    小数据（JSON 序列化后 < 100KB）直接返回 JSON 字符串，
    大数据写入 Parquet 文件并返回文件路径。

    Args:
        data: 要序列化的数据。支持以下类型：
            - pandas.DataFrame: 大数据写入 Parquet
            - dict/list/str/int/float: JSON 序列化
            - 其他类型: 尝试 JSON 序列化
        run_id: 工作流运行 ID（用于 Parquet 文件路径）
        node_id: 节点 ID（用于 Parquet 文件路径）

    Returns:
        序列化后的字典：
        - {"type": "json", "data": "<json_string>"} — 小数据
        - {"type": "parquet", "path": "<file_path>"} — 大数据
    """
    import pandas as pd

    # 处理 DataFrame：检查大小后决定存储方式
    if isinstance(data, pd.DataFrame):
        if _estimate_dataframe_size(data) >= SMALL_DATA_THRESHOLD:
            parquet_path = _to_parquet_file(data, run_id, node_id)
            return {"type": "parquet", "path": parquet_path}
        # 小 DataFrame 转为 dict 再 JSON 序列化
        data = data.to_dict(orient="list")

    # 尝试 JSON 序列化
    try:
        json_str = json.dumps(data, default=str, ensure_ascii=False)
    except (TypeError, ValueError) as e:
        logger.error("DataPassthrough: JSON serialization failed: %s", e)
        raise ValueError(f"数据序列化失败: {e}") from e

    # 检查 JSON 大小
    if len(json_str.encode("utf-8")) >= SMALL_DATA_THRESHOLD:
        # 大数据：尝试转为 Parquet
        if isinstance(data, dict):
            try:
                df = pd.DataFrame(data)
                parquet_path = _to_parquet_file(df, run_id, node_id)
                return {"type": "parquet", "path": parquet_path}
            except Exception as e:
                logger.warning("DataPassthrough: Parquet conversion failed, falling back to JSON: %s", e)

    return {"type": "json", "data": json_str}


def deserialize_input(payload: dict) -> Any:
    """反序列化节点输入数据

    根据 payload 中的 type 字段决定反序列化方式：
    - "json": 直接 JSON 反序列化
    - "parquet": 从 Parquet 文件读取 DataFrame

    Args:
        payload: 序列化后的数据字典，格式：
            {"type": "json", "data": "<json_string>"}
            或 {"type": "parquet", "path": "<file_path>"}

    Returns:
        反序列化后的数据对象

    Raises:
        ValueError: payload 格式无效或数据损坏
        FileNotFoundError: Parquet 文件不存在
    """
    payload_type = payload.get("type")

    if payload_type == "json":
        json_str = payload.get("data")
        if json_str is None:
            raise ValueError("JSON payload missing 'data' field")
        try:
            return json.loads(json_str)
        except (json.JSONDecodeError, TypeError) as e:
            raise ValueError(f"JSON 反序列化失败: {e}") from e

    if payload_type == "parquet":
        path = payload.get("path")
        if path is None:
            raise ValueError("Parquet payload missing 'path' field")
        return _from_parquet_file(path)

    raise ValueError(f"Unknown payload type: {payload_type}")


def _estimate_dataframe_size(df: object) -> int:
    """估算 DataFrame 的内存大小

    Args:
        df: pandas DataFrame 对象

    Returns:
        估算的字节数
    """
    try:
        return int(df.memory_usage(deep=True).sum())  # type: ignore[union-attr]
    except Exception as _exc:
        # 降级估算：行数 × 列数 × 8 字节
        logger.exception("Suppressed error in data_passthrough")
        try:
            return df.shape[0] * df.shape[1] * 8  # type: ignore[union-attr]
        except Exception as _exc:
            logger.exception("Suppressed error in data_passthrough")
            return 0


def _to_parquet_file(df: object, run_id: str, node_id: str) -> str:
    """将 DataFrame 写入 Parquet 文件

    Args:
        df: pandas DataFrame 对象
        run_id: 工作流运行 ID
        node_id: 节点 ID

    Returns:
        Parquet 文件路径
    """
    dir_path = os.path.join(_PARQUET_ROOT, run_id)
    os.makedirs(dir_path, exist_ok=True)

    filename = f"{node_id}_output.parquet" if node_id else "output.parquet"
    file_path = os.path.join(dir_path, filename)

    try:
        df.to_parquet(file_path, engine="pyarrow", index=False)  # type: ignore[union-attr]
        logger.info("DataPassthrough: wrote Parquet file %s (%d rows)", file_path, len(df))  # type: ignore[arg-type]
    except Exception as e:
        logger.error("DataPassthrough: failed to write Parquet file %s: %s", file_path, e)
        raise RuntimeError(f"Parquet 文件写入失败: {e}") from e

    return file_path


def _from_parquet_file(path: str) -> object:
    """从 Parquet 文件读取 DataFrame

    Args:
        path: Parquet 文件路径

    Returns:
        pandas DataFrame 对象

    Raises:
        FileNotFoundError: 文件不存在
        RuntimeError: 文件读取失败
    """
    if not os.path.exists(path):
        raise FileNotFoundError(f"Parquet 文件不存在: {path}")

    try:
        import pandas as pd

        df = pd.read_parquet(path, engine="pyarrow")
        logger.info("DataPassthrough: read Parquet file %s (%d rows)", path, len(df))
        return df
    except Exception as e:
        logger.error("DataPassthrough: failed to read Parquet file %s: %s", path, e)
        raise RuntimeError(f"Parquet 文件读取失败: {e}") from e
