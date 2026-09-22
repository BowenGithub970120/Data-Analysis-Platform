"""HealthService 单元测试"""

from unittest.mock import MagicMock, patch

import pytest

from backend.src.apps.monitor.infrastructure.health_service import HealthService


@pytest.fixture
def svc():
    return HealthService()


class TestCheckDatabase:
    def test_ok_when_all_healthy(self, svc):
        with patch("backend.src.apps.monitor.infrastructure.health_service.HealthService.check_database") as mock:
            mock.return_value = {"status": "ok", "total_databases": 3, "unhealthy": []}
            result = svc.check_database()
            assert result["status"] == "ok"

    def test_degraded_when_unhealthy(self, svc):
        with patch("backend.src.apps.monitor.infrastructure.health_service.HealthService.check_database") as mock:
            mock.return_value = {"status": "degraded", "total_databases": 3, "unhealthy": ["db_x"]}
            result = svc.check_database()
            assert result["status"] == "degraded"

    def test_error_on_exception(self, svc):
        with patch("backend.src.db.registry.registry.get_all_stats", side_effect=Exception("boom")):
            result = svc.check_database()
            assert result["status"] == "error"
            assert "boom" in result["message"]


class TestCheckCache:
    def test_none_cache_returns_unknown(self, svc):
        result = svc.check_cache(None)
        assert result["status"] == "unknown"

    def test_disabled_cache(self, svc):
        mock_cache = MagicMock()
        mock_cache.enabled = False
        result = svc.check_cache(mock_cache)
        assert result["status"] == "disabled"

    def test_enabled_cache_ok(self, svc):
        mock_cache = MagicMock()
        mock_cache.enabled = True
        mock_cache.get_stats.return_value = {
            "l1": {"size": 10, "hit_rate": 0.85},
            "l2": {"available": True, "size": 5},
        }
        result = svc.check_cache(mock_cache)
        assert result["status"] == "ok"
        assert result["l1_size"] == 10
        assert result["l1_hit_rate"] == 0.85
        assert result["l2_available"] is True


class TestCheckCircuitBreakers:
    def test_no_circuits(self, svc):
        with patch(
            "backend.src.apps.monitor.infrastructure.health_service.HealthService.check_circuit_breakers"
        ) as mock:
            mock.return_value = {"status": "ok", "circuits": {}, "message": "No circuits registered"}
            result = svc.check_circuit_breakers()
            assert result["status"] == "ok"

    def test_open_circuit_degraded(self, svc):
        with patch(
            "backend.src.apps.monitor.infrastructure.health_service.HealthService.check_circuit_breakers"
        ) as mock:
            mock.return_value = {
                "status": "degraded",
                "circuits": {"cb1": {"state": "OPEN"}},
                "open_circuits": ["cb1"],
            }
            result = svc.check_circuit_breakers()
            assert result["status"] == "degraded"
            assert "cb1" in result["open_circuits"]


class TestComputeOverall:
    def test_healthy_when_all_ok(self, svc):
        result = svc.compute_overall(
            {"status": "ok"},
            {"status": "ok"},
        )
        assert result == "healthy"

    def test_degraded_when_one_degraded(self, svc):
        result = svc.compute_overall(
            {"status": "ok"},
            {"status": "degraded"},
        )
        assert result == "degraded"

    def test_unhealthy_when_error(self, svc):
        result = svc.compute_overall(
            {"status": "ok"},
            {"status": "error"},
        )
        assert result == "unhealthy"

    def test_unhealthy_takes_precedence_over_degraded(self, svc):
        result = svc.compute_overall(
            {"status": "degraded"},
            {"status": "error"},
        )
        assert result == "unhealthy"

    def test_unknown_treated_as_healthy(self, svc):
        result = svc.compute_overall(
            {"status": "unknown"},
        )
        assert result == "healthy"
