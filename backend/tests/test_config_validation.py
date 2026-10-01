"""C12：启动期配置校验单元测试。

锁死规则：非法的 PROCESS_ROLE / JOB_BACKEND 取值，或与入口不匹配的组合，
必须在进程启动前抛 ``ConfigValidationError``（响亮失败），而非静默回落默认。
"""

import pytest

from backend.src.shared.core.config_validation import (
    ConfigValidationError,
    validate_startup_config,
)


@pytest.fixture(autouse=True)
def _reset_switch_state():
    from backend.src.shared.core import process_role
    from backend.src.shared.core.jobs import backend as job_backend

    process_role.reset_state_for_tests()
    job_backend.reset_state_for_tests()
    yield
    process_role.reset_state_for_tests()
    job_backend.reset_state_for_tests()


def test_api_entry_default_no_role_ok(monkeypatch):
    monkeypatch.delenv("PROCESS_ROLE", raising=False)
    monkeypatch.delenv("JOB_BACKEND", raising=False)
    validate_startup_config("api")  # 不应抛


def test_api_entry_explicit_api_role_ok(monkeypatch):
    monkeypatch.setenv("PROCESS_ROLE", "api")
    monkeypatch.delenv("JOB_BACKEND", raising=False)
    validate_startup_config("api")


def test_worker_entry_all_role_with_db_backend_ok(monkeypatch):
    monkeypatch.setenv("PROCESS_ROLE", "all")
    monkeypatch.setenv("JOB_BACKEND", "db")
    validate_startup_config("worker")  # all + db 在 worker 入口合法


def test_invalid_process_role_raises(monkeypatch):
    monkeypatch.setenv("PROCESS_ROLE", "bogus")
    monkeypatch.delenv("JOB_BACKEND", raising=False)
    with pytest.raises(ConfigValidationError):
        validate_startup_config("api")


def test_role_entry_mismatch_raises(monkeypatch):
    monkeypatch.setenv("PROCESS_ROLE", "scheduler")
    monkeypatch.delenv("JOB_BACKEND", raising=False)
    with pytest.raises(ConfigValidationError):
        validate_startup_config("api")


def test_invalid_job_backend_raises(monkeypatch):
    monkeypatch.delenv("PROCESS_ROLE", raising=False)
    monkeypatch.setenv("JOB_BACKEND", "redis")
    with pytest.raises(ConfigValidationError):
        validate_startup_config("worker")


def test_db_backend_with_scheduler_entry_raises(monkeypatch):
    monkeypatch.delenv("PROCESS_ROLE", raising=False)
    monkeypatch.setenv("JOB_BACKEND", "db")
    # scheduler 入口不跑 job 消费循环，db 后端会变成死配置
    with pytest.raises(ConfigValidationError):
        validate_startup_config("scheduler")


def test_db_backend_with_api_entry_ok(monkeypatch):
    monkeypatch.delenv("PROCESS_ROLE", raising=False)
    monkeypatch.setenv("JOB_BACKEND", "db")
    validate_startup_config("api")  # api 入口在 lifespan 内起进程内消费线程


def test_memory_backend_with_scheduler_ok(monkeypatch):
    monkeypatch.delenv("PROCESS_ROLE", raising=False)
    monkeypatch.setenv("JOB_BACKEND", "memory")
    validate_startup_config("scheduler")
