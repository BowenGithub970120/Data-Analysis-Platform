"""C9 测试：执行器池饱和度指标 + 可配。

覆盖：
- 默认池大小（api=4 / job=16）；
- 通过环境变量可配（API_EXECUTOR_WORKERS / JOB_EXECUTOR_WORKERS）；
- report_executor_metrics 把待处理任务数同步到 EXECUTOR_QUEUE_DEPTH 且不抛。
"""

from __future__ import annotations

import importlib

import pytest
from prometheus_client import Gauge

import backend.src.shared.core.executors as ex
from backend.src.shared.core.prometheus_metrics import EXECUTOR_QUEUE_DEPTH


def test_default_pool_sizes():
    """未设环境变量时，api=4 / job=16（与 executors.py 默认值一致）。"""
    assert ex.api_executor._max_workers == 4
    assert ex.job_executor._max_workers == 16


def test_executor_queue_depth_is_gauge():
    """EXECUTOR_QUEUE_DEPTH 必须是 prometheus Gauge（指标基础设施就绪）。"""
    assert isinstance(EXECUTOR_QUEUE_DEPTH, Gauge)


def test_report_executor_metrics_does_not_raise():
    """指标同步函数对任意池状态都不应抛（空池时 qsize=0）。"""
    # 触达 api + job 两个 label，确认内部 labels(pool=...).set 路径可用
    ex.report_executor_metrics()
    assert EXECUTOR_QUEUE_DEPTH.labels(pool="api")._value.get() == 0
    assert EXECUTOR_QUEUE_DEPTH.labels(pool="job")._value.get() == 0


def test_pool_sizes_configurable_via_env(monkeypatch):
    """C9：池大小读环境变量，运维可按机器规格调。"""
    monkeypatch.setenv("API_EXECUTOR_WORKERS", "2")
    monkeypatch.setenv("JOB_EXECUTOR_WORKERS", "7")
    importlib.reload(ex)
    try:
        assert ex.api_executor._max_workers == 2
        assert ex.job_executor._max_workers == 7
    finally:
        # 复原默认，避免污染后续测试的全局实例
        monkeypatch.setenv("API_EXECUTOR_WORKERS", "4")
        monkeypatch.setenv("JOB_EXECUTOR_WORKERS", "16")
        importlib.reload(ex)
    assert ex.api_executor._max_workers == 4
    assert ex.job_executor._max_workers == 16


def test_invalid_env_falls_back_to_default(monkeypatch):
    """非法值（非整数）时 int() 抛 ValueError —— 由启动期配置校验（C12）兜底，
    这里仅确认运行时不会静默回落成奇怪的池大小（int('x') 直接报错是预期行为）。"""
    monkeypatch.setenv("API_EXECUTOR_WORKERS", "not-an-int")
    with pytest.raises(ValueError):
        importlib.reload(ex)
    # 还原，确保全局实例健康
    monkeypatch.setenv("API_EXECUTOR_WORKERS", "4")
    importlib.reload(ex)
