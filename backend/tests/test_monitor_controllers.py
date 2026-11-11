"""监控上下文 - API 控制器测试"""

import os
from contextlib import ExitStack
from unittest.mock import AsyncMock, patch

import pytest

os.environ.setdefault("AUTH_SKIP_AUTH_IN_DEV", "1")
from fastapi.testclient import TestClient

from backend.src.apps.monitor.api.controllers import get_repos, router
from backend.src.apps.monitor.infrastructure.repositories import SqliteAlertRepository, SqliteMetricRepository

# 模拟认证用户
_MOCK_USER = {"sub": "test", "email": "test@test.com", "role": "admin", "app_metadata": {"role": "admin"}}


@pytest.fixture(autouse=True)
def _bypass_perm_check():
    """绕过 @require_perm_async 装饰器的权限校验（TestClient 调用路由时无真实用户上下文）。

    与 backend/tests/test_src_apps_boost.py 中的处理方式保持一致。
    """
    perm_patch = patch(
        "backend.src.shared.core.permissions.check_perm_or_raise_async",
        new_callable=AsyncMock,
    )
    perm_patch.start()
    yield
    perm_patch.stop()


@pytest.fixture(autouse=True)
def _clear_monitor_tables():
    """测试前清空 monitor 表，确保断言不受历史数据影响。"""
    import os
    import sqlite3
    from pathlib import Path

    from backend.src.apps.monitor.infrastructure.repositories import _ensure_monitor_alert_table
    from backend.src.shared.core.config import settings

    # 防呆（2026-11-11 实证）：确认连的是**本进程数据根**下的库。
    # 历史上 backend/tests/test_iam_field_perm.py 用仓储类属性去恢复全局单例
    # settings.DB_DIR，把它永久改到了 tmp_path/mktemp 目录 —— 那里没有
    # unified.db，sqlite 会静默建一个空库，于是这里 DELETE 撞
    # "no such table: monitor_alerts"。断言把这类污染**显式暴露**，
    # 而不是被下面的"按需建表"悄悄掩盖。
    data_root = os.environ.get("ART_DATA_DIR")
    if data_root:
        assert Path(settings.DB_DIR).resolve().is_relative_to(Path(data_root).resolve()), (
            f"settings.DB_DIR 被污染：{settings.DB_DIR} 不在本次进程数据根 {data_root} 下"
        )

    # monitor_alerts 由仓储模块在**导入期**建表（进程内仅一次）；monitor_metrics
    # 由 SqliteMetricRepository.save 按需创建。两者都不保证在"清表时刻"存在
    # —— 干净临时库里就没有，DB 路径一旦被改写更是彻底找不到。
    # 这里显式复用生产侧的按需建表入口（不重复 DDL：ADR-036 规定建表权归
    # migrations/），让本 fixture 不依赖任何导入顺序副作用。
    _ensure_monitor_alert_table()

    conn = sqlite3.connect(str(settings.DB_DIR / "unified.db"), timeout=30)
    try:
        # monitor_metrics 由 SqliteMetricRepository.save 按需创建，干净库中不存在，
        # 清空前需确保建表，否则 DELETE 报 no such table。
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS monitor_metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                value REAL NOT NULL,
                unit TEXT NOT NULL DEFAULT '',
                timestamp TEXT NOT NULL
            )
            """
        )
        conn.execute("DELETE FROM monitor_alerts")
        conn.execute("DELETE FROM monitor_metrics")
        conn.execute("DELETE FROM sqlite_sequence WHERE name IN ('monitor_alerts', 'monitor_metrics')")
        conn.commit()
    finally:
        conn.close()
    yield


@pytest.fixture
def client():
    """创建测试客户端（自动绕过认证）"""
    from fastapi import FastAPI

    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[
        __import__("backend.src.shared.core.auth", fromlist=["get_current_user"]).get_current_user
    ] = lambda: _MOCK_USER
    return TestClient(app)


@pytest.fixture
def alert_repo():
    """创建告警仓储"""
    return SqliteAlertRepository()


@pytest.fixture
def metric_repo():
    """创建指标仓储"""
    return SqliteMetricRepository()


class TestMonitorControllers:
    """监控控制器测试"""

    def test_create_alert_success(self, client, alert_repo, metric_repo):
        """测试创建告警成功"""
        with patch("backend.src.apps.monitor.api.controllers.get_repos", return_value=(alert_repo, metric_repo)):
            response = client.post(
                "/api/monitor/alerts",
                json={
                    "name": "Test Alert",
                    "level": "warning",
                    "message": "Test message",
                    "metric_name": "cpu_usage",
                    "metric_value": 85.5,
                    "threshold": 80.0,
                },
            )

        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Test Alert"
        assert data["level"] == "warning"
        # 85.5 > 80.0，所以告警应该被触发
        assert data["status"] == "triggered"
        assert data["metric_name"] == "cpu_usage"
        assert data["metric_value"] == 85.5
        assert data["threshold"] == 80.0

    def test_create_alert_minimal_fields(self, client, alert_repo, metric_repo):
        """测试创建最小字段的告警"""
        with patch("backend.src.apps.monitor.api.controllers.get_repos", return_value=(alert_repo, metric_repo)):
            response = client.post(
                "/api/monitor/alerts",
                json={"name": "Minimal Alert"},
            )

        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Minimal Alert"
        assert data["level"] == "info"  # 默认值
        # metric_value=0.0，threshold=0.0，0.0不>0.0，所以状态是pending
        assert data["status"] == "pending"

    def test_create_alert_with_preset_fields(self, client, alert_repo, metric_repo):
        """测试创建带有预设字段的告警"""
        with patch("backend.src.apps.monitor.api.controllers.get_repos", return_value=(alert_repo, metric_repo)):
            response = client.post(
                "/api/monitor/alerts",
                json={
                    "name": "Critical Alert",
                    "level": "critical",
                    "message": "System failure",
                    "metric_name": "error_rate",
                    "metric_value": 99.9,
                    "threshold": 95.0,
                },
            )

        assert response.status_code == 200
        data = response.json()
        assert data["level"] == "critical"
        assert data["message"] == "System failure"
        # 99.9 > 95.0，所以告警应该被触发
        assert data["status"] == "triggered"

    def test_list_active_alerts_empty(self, client, alert_repo, metric_repo):
        """测试获取告警列表 - 空"""
        with patch("backend.src.apps.monitor.api.controllers.get_repos", return_value=(alert_repo, metric_repo)):
            response = client.get("/api/monitor/alerts")

        assert response.status_code == 200
        assert response.json() == []

    def test_list_active_alerts_with_data(self, client, alert_repo, metric_repo):
        """测试获取告警列表 - 有数据"""
        # 先创建告警（某些会触发，某些不会）
        with patch("backend.src.apps.monitor.api.controllers.get_repos", return_value=(alert_repo, metric_repo)):
            # 这个会触发 (85 > 80)
            client.post(
                "/api/monitor/alerts",
                json={"name": "Alert 1", "level": "warning", "metric_value": 85.0, "threshold": 80.0},
            )
            # 这个不会触发 (50 < 80)
            client.post(
                "/api/monitor/alerts",
                json={"name": "Alert 2", "level": "error", "metric_value": 50.0, "threshold": 80.0},
            )

            # 再查询
            response = client.get("/api/monitor/alerts")

        assert response.status_code == 200
        data = response.json()
        # 两个告警都应该被列出（都是active的）
        assert len(data) == 2

    def test_list_active_alerts_filter_by_level(self, client, alert_repo, metric_repo):
        """测试按级别过滤告警"""
        # 创建多个告警
        with patch("backend.src.apps.monitor.api.controllers.get_repos", return_value=(alert_repo, metric_repo)):
            client.post(
                "/api/monitor/alerts",
                json={"name": "Warning Alert", "level": "warning", "metric_value": 85.0, "threshold": 80.0},
            )
            client.post(
                "/api/monitor/alerts",
                json={"name": "Error Alert", "level": "error", "metric_value": 50.0, "threshold": 80.0},
            )

            # 按warning级别过滤
            response = client.get("/api/monitor/alerts?level=warning")

        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 1
        assert all(a["level"] == "warning" for a in data)

    def test_record_metric_success(self, client, alert_repo, metric_repo):
        """测试记录指标成功"""
        with patch("backend.src.apps.monitor.api.controllers.get_repos", return_value=(alert_repo, metric_repo)):
            response = client.post(
                "/api/monitor/metrics",
                json={
                    "name": "cpu_usage",
                    "value": 75.5,
                    "unit": "%",
                },
            )

        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "cpu_usage"
        assert data["value"] == 75.5
        assert data["unit"] == "%"
        assert "timestamp" in data

    def test_record_metric_minimal_fields(self, client, alert_repo, metric_repo):
        """测试记录最小字段的指标"""
        with patch("backend.src.apps.monitor.api.controllers.get_repos", return_value=(alert_repo, metric_repo)):
            response = client.post(
                "/api/monitor/metrics",
                json={
                    "name": "request_count",
                    "value": 1000,
                },
            )

        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "request_count"
        assert data["value"] == 1000
        assert data["unit"] == ""  # 默认空字符串

    def test_record_metric_with_different_units(self, client, alert_repo, metric_repo):
        """测试记录不同单位的指标"""
        units = ["%", "ms", "bytes", "count"]

        for unit in units:
            with patch("backend.src.apps.monitor.api.controllers.get_repos", return_value=(alert_repo, metric_repo)):
                response = client.post(
                    "/api/monitor/metrics",
                    json={
                        "name": f"metric_{unit}",
                        "value": 50.0,
                        "unit": unit,
                    },
                )

            assert response.status_code == 200
            data = response.json()
            assert data["unit"] == unit

    def test_get_repos_returns_instances(self):
        """测试 get_repos 函数返回正确的实例"""
        alert_repo, metric_repo = get_repos()
        assert isinstance(alert_repo, SqliteAlertRepository)
        assert isinstance(metric_repo, SqliteMetricRepository)

    def test_alert_response_schema_fields(self, client, alert_repo, metric_repo):
        """测试告警响应schema包含所有必需字段"""
        with patch("backend.src.apps.monitor.api.controllers.get_repos", return_value=(alert_repo, metric_repo)):
            response = client.post(
                "/api/monitor/alerts",
                json={"name": "Schema Test", "level": "info", "metric_value": 0.0, "threshold": 100.0},
            )

        data = response.json()
        # 验证所有必需字段
        assert "id" in data
        assert "name" in data
        assert "level" in data
        assert "status" in data
        assert "message" in data
        assert "metric_name" in data
        assert "metric_value" in data
        assert "threshold" in data
        assert "created_at" in data
        assert "triggered_at" in data

    def test_metric_response_schema_fields(self, client, alert_repo, metric_repo):
        """测试指标响应schema包含所有必需字段"""
        with patch("backend.src.apps.monitor.api.controllers.get_repos", return_value=(alert_repo, metric_repo)):
            response = client.post(
                "/api/monitor/metrics",
                json={"name": "test_metric", "value": 10.0},
            )

        data = response.json()
        # 验证所有必需字段
        assert "name" in data
        assert "value" in data
        assert "unit" in data
        assert "timestamp" in data

    def test_multiple_alerts_different_levels(self, client, alert_repo, metric_repo):
        """测试创建多个不同级别的告警"""
        levels = ["info", "warning", "error", "critical"]

        for i, level in enumerate(levels):
            with patch("backend.src.apps.monitor.api.controllers.get_repos", return_value=(alert_repo, metric_repo)):
                response = client.post(
                    "/api/monitor/alerts",
                    json={"name": f"Alert {i}", "level": level, "metric_value": 0.0, "threshold": 100.0},
                )

            assert response.status_code == 200
            assert response.json()["level"] == level

    def test_alert_name_required(self, client):
        """测试告警名称为必填字段"""
        from fastapi import FastAPI

        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[
            __import__("backend.src.shared.core.auth", fromlist=["get_current_user"]).get_current_user
        ] = lambda: _MOCK_USER
        test_client = TestClient(app)

        response = test_client.post(
            "/api/monitor/alerts",
            json={"level": "warning"},  # 缺少 name
        )
        # Pydantic验证应该失败
        assert response.status_code == 422

    def test_metric_name_and_value_required(self, client):
        """测试指标名称和值为必填字段"""
        from fastapi import FastAPI

        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[
            __import__("backend.src.shared.core.auth", fromlist=["get_current_user"]).get_current_user
        ] = lambda: _MOCK_USER
        test_client = TestClient(app)

        # 缺少name
        response = test_client.post(
            "/api/monitor/metrics",
            json={"value": 10.0},
        )
        assert response.status_code == 422

        # 缺少value
        response = test_client.post(
            "/api/monitor/metrics",
            json={"name": "test"},
        )
        assert response.status_code == 422


class TestDashboardMetrics:
    """监控大盘指标测试（真实数据对接）"""

    EMPTY_PROM_DATA = {
        "http_requests": [],
        "http_latencies": [],
        "slow_requests": [],
        "cache_hits": {},
        "cache_misses": {},
        "cache_hit_rates": [],
        "db_query_durations": [],
        "db_query_errors": {},
    }

    ZERO_SYS_RESOURCE = {"cpu": 0, "memory": 0, "disk": 0, "network_in": 0, "network_out": 0}

    @pytest.fixture
    def client(self):
        from fastapi import FastAPI

        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[
            __import__("backend.src.shared.core.auth", fromlist=["get_current_user"]).get_current_user
        ] = lambda: _MOCK_USER
        return TestClient(app)

    def _mock_dashboard_deps(self, prom_data=None, cb_data=None, sys_data=None):
        """创建统一的 mock context，返回 (stack, mock_sys_build_fn)"""
        stack = ExitStack()
        stack.enter_context(
            patch(
                "backend.src.apps.monitor.api.controllers._parse_prometheus_metrics",
                return_value=prom_data if prom_data is not None else self.EMPTY_PROM_DATA,
            )
        )
        stack.enter_context(
            patch(
                "backend.src.apps.monitor.api.controllers._build_circuit_breaker",
                return_value=cb_data if cb_data is not None else [],
            )
        )
        mock_sys = stack.enter_context(
            patch(
                "backend.src.apps.monitor.api.controllers._build_system_resource",
                return_value=sys_data if sys_data is not None else self.ZERO_SYS_RESOURCE,
            )
        )
        return stack, mock_sys

    def test_dashboard_metrics_returns_valid_structure(self, client):
        """测试大盘指标返回正确的结构"""
        ctx, _ = self._mock_dashboard_deps()
        with ctx:
            response = client.get("/api/monitor/metrics")

        assert response.status_code == 200
        data = response.json()
        assert "http_latency" in data
        assert "slow_requests" in data
        assert "cache_hit_rate" in data
        assert "db_query_duration" in data
        assert "circuit_breaker" in data
        assert "system_resource" in data

    def test_dashboard_metrics_system_resource_from_real_data(self, client):
        """测试系统资源使用真实数据"""
        custom_sys = {"cpu": 45.5, "memory": 62.3, "disk": 55.0, "network_in": 128.5, "network_out": 64.2}
        ctx, _ = self._mock_dashboard_deps(sys_data=custom_sys)
        with ctx:
            response = client.get("/api/monitor/metrics")

        data = response.json()
        assert data["system_resource"]["cpu"] == 45.5
        assert data["system_resource"]["memory"] == 62.3
        assert data["system_resource"]["disk"] == 55.0

    def test_dashboard_metrics_with_prometheus_data(self, client):
        """测试 Prometheus 数据正确解析"""
        prom_data = {
            "http_requests": [
                {"method": "GET", "endpoint": "/api/users", "status_code": "200", "count": 100},
            ],
            "http_latencies": [
                {"method": "GET", "endpoint": "/api/users", "latency_sum": 5.0, "latency_count": 100},
            ],
            "slow_requests": [
                {"method": "GET", "endpoint": "/api/analytics", "severity": "warn", "count": 15},
            ],
            "cache_hits": {"memory": 800, "redis": 950},
            "cache_misses": {"memory": 200, "redis": 50},
            "cache_hit_rates": [],
            "db_query_durations": [
                {"operation": "select", "table": "users", "sum": 2.5, "count": 100},
            ],
            "db_query_errors": {},
        }
        ctx, _ = self._mock_dashboard_deps(prom_data=prom_data)
        with ctx:
            response = client.get("/api/monitor/metrics")

        data = response.json()
        # HTTP latency: avg = 5.0/100 * 1000 = 50ms
        assert len(data["http_latency"]) == 1
        assert data["http_latency"][0]["latency"] == 50.0

        # Slow requests
        assert len(data["slow_requests"]) == 1
        assert data["slow_requests"][0]["count"] == 15

        # Cache hit rate: memory=800/1000=0.8, redis=950/1000=0.95
        assert len(data["cache_hit_rate"]) == 2
        rates = data["cache_hit_rate"]
        assert rates[0]["memory"] == 0.8
        assert rates[1]["redis"] == 0.95

        # DB query duration: avg = 2.5/100 * 1000 = 25ms
        assert len(data["db_query_duration"]) == 1
        assert data["db_query_duration"][0]["avg_duration"] == 25.0

    def test_dashboard_metrics_circuit_breaker_states(self, client):
        """测试熔断器状态数据"""
        cb_data = [
            {
                "name": "MarketDataAPI",
                "state": "closed",
                "failure_count": 2,
                "success_count": 98,
                "last_failure_time": None,
                "total_requests": 100,
            },
            {
                "name": "ExternalStockAPI",
                "state": "open",
                "failure_count": 15,
                "success_count": 50,
                "last_failure_time": 1700000000.0,
                "total_requests": 65,
            },
        ]
        ctx, _ = self._mock_dashboard_deps(cb_data=cb_data)
        with ctx:
            response = client.get("/api/monitor/metrics")

        data = response.json()
        assert len(data["circuit_breaker"]) == 2
        assert data["circuit_breaker"][0]["name"] == "MarketDataAPI"
        assert data["circuit_breaker"][0]["state"] == "closed"
        assert data["circuit_breaker"][1]["state"] == "open"

    def test_slow_requests_endpoint(self, client):
        """测试慢请求 Top N 端点"""
        prom_data = {
            "http_requests": [],
            "http_latencies": [],
            "slow_requests": [
                {"method": "GET", "endpoint": "/api/a", "severity": "critical", "count": 50},
                {"method": "POST", "endpoint": "/api/b", "severity": "warn", "count": 20},
                {"method": "GET", "endpoint": "/api/c", "severity": "error", "count": 30},
            ],
            "cache_hits": {},
            "cache_misses": {},
            "cache_hit_rates": [],
            "db_query_durations": [],
            "db_query_errors": {},
        }
        ctx, _ = self._mock_dashboard_deps(prom_data=prom_data)
        with ctx:
            response = client.get("/api/monitor/slow-requests?limit=2")

        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2
        # Should be sorted by count desc
        assert data[0]["count"] >= data[1]["count"]

    def test_circuit_breaker_endpoint(self, client):
        """测试熔断器状态端点"""
        with patch("backend.src.apps.monitor.api.controllers._build_circuit_breaker") as mock_cb:
            mock_cb.return_value = [
                {
                    "name": "TestCB",
                    "state": "half-open",
                    "failure_count": 5,
                    "success_count": 45,
                    "last_failure_time": None,
                    "total_requests": 50,
                }
            ]
            response = client.get("/api/monitor/circuit-breaker")

        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["name"] == "TestCB"
        assert data[0]["state"] == "half-open"

    def test_system_resources_endpoint(self, client):
        """测试系统资源端点"""
        with patch("backend.src.apps.monitor.api.controllers._build_system_resource") as mock_sys:
            mock_sys.return_value = {
                "cpu": 33.3,
                "memory": 55.5,
                "disk": 42.0,
                "network_in": 100.0,
                "network_out": 50.0,
            }
            response = client.get("/api/monitor/system-resources")

        assert response.status_code == 200
        data = response.json()
        assert data["cpu"] == 33.3
        assert data["memory"] == 55.5
        assert data["disk"] == 42.0
        assert data["network_in"] == 100.0
        assert data["network_out"] == 50.0

    def test_dashboard_metrics_graceful_degradation(self, client):
        """测试 Prometheus 解析失败时的优雅降级"""
        with ExitStack() as stack:
            stack.enter_context(
                patch(
                    "backend.src.apps.monitor.api.controllers._parse_prometheus_metrics",
                    side_effect=Exception("Prometheus not available"),
                )
            )
            stack.enter_context(
                patch(
                    "backend.src.apps.monitor.api.controllers._build_circuit_breaker",
                    return_value=[],
                )
            )
            stack.enter_context(
                patch(
                    "backend.src.apps.monitor.api.controllers._build_system_resource",
                    return_value=self.ZERO_SYS_RESOURCE,
                )
            )
            response = client.get("/api/monitor/metrics")

        # Should still return 200 with empty data, not 500
        assert response.status_code == 200
        data = response.json()
        assert data["http_latency"] == []
        assert data["slow_requests"] == []
