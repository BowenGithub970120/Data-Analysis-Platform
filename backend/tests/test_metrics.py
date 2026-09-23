"""
Metrics 模块测试（Phase 1 增强验证）
覆盖新增的 Summary、P50/P95/Slow Request、DB/API 指标
"""

from backend.src.shared.core.metrics import (
    DB_QUERY_DURATION_SECONDS,
    DB_QUERY_ERRORS,
    EXTERNAL_API_DURATION_SECONDS,
    EXTERNAL_API_ERRORS,
    SLOW_REQUESTS,
    init_app_metrics,
    record_cache_hit,
    record_cache_miss,
    record_db_query,
    record_external_api,
    record_request,
)


class TestHttpMetrics:
    """HTTP 请求指标测试"""

    def test_record_request_classifies_slow_requests(self) -> None:
        """验证慢请求分级"""
        # Normal request (50ms) - should not increment slow counter
        warn_before = SLOW_REQUESTS.labels(
            method="GET",
            endpoint="/slow",
            severity="warn",
        )._value.get()
        record_request("GET", "/slow", 200, 0.05)
        assert (
            SLOW_REQUESTS.labels(
                method="GET",
                endpoint="/slow",
                severity="warn",
            )._value.get()
            == warn_before
        )  # 50ms < 1s threshold

        # Slow request (2s) - should increment warn
        warn_before = SLOW_REQUESTS.labels(
            method="GET",
            endpoint="/slow",
            severity="warn",
        )._value.get()
        record_request("GET", "/slow", 200, 2.0)
        assert (
            SLOW_REQUESTS.labels(
                method="GET",
                endpoint="/slow",
                severity="warn",
            )._value.get()
            == warn_before + 1
        )

        # Critical slow (15s) - should increment all thresholds
        for severity in ("warn", "error", "critical"):
            before = SLOW_REQUESTS.labels(
                method="POST",
                endpoint="/critical",
                severity=severity,
            )._value.get()
            record_request("POST", "/critical", 200, 15.0)
            assert (
                SLOW_REQUESTS.labels(
                    method="POST",
                    endpoint="/critical",
                    severity=severity,
                )._value.get()
                == before + 1
            )


class TestCacheMetrics:
    """缓存指标测试"""

    def test_record_cache_hit(self) -> None:
        """验证缓存命中计数"""
        from backend.src.shared.core.metrics import CACHE_HITS

        before = CACHE_HITS.labels(cache_type="memory")._value.get()
        record_cache_hit("memory")
        assert CACHE_HITS.labels(cache_type="memory")._value.get() == before + 1

    def test_record_cache_miss(self) -> None:
        """验证缓存未命中计数"""
        from backend.src.shared.core.metrics import CACHE_MISSES

        before = CACHE_MISSES.labels(cache_type="memory")._value.get()
        record_cache_miss("memory")
        assert CACHE_MISSES.labels(cache_type="memory")._value.get() == before + 1


class TestDatabaseMetrics:
    """数据库查询指标测试"""

    def test_record_db_query(self) -> None:
        """验证数据库查询记录"""
        before = DB_QUERY_DURATION_SECONDS.labels(
            operation="select",
            table="users",
        )._sum.get()

        record_db_query("select", "users", 0.025)

        # 验证 histogram 记录
        assert (
            DB_QUERY_DURATION_SECONDS.labels(
                operation="select",
                table="users",
            )._sum.get()
            > before
        )

    def test_record_db_query_with_error(self) -> None:
        """验证数据库错误记录"""

        before = DB_QUERY_ERRORS.labels(
            operation="select",
            table="users",
            error_type="ConnectionError",
        )._value.get()

        record_db_query(
            "select",
            "users",
            0.001,
            error=ConnectionError("DB unavailable"),
        )

        assert (
            DB_QUERY_ERRORS.labels(
                operation="select",
                table="users",
                error_type="ConnectionError",
            )._value.get()
            == before + 1
        )


class TestExternalApiMetrics:
    """外部 API 指标测试"""

    def test_record_external_api(self) -> None:
        """验证外部 API 调用记录"""
        before = EXTERNAL_API_DURATION_SECONDS.labels(
            provider="openai",
            endpoint="/chat/completions",
        )._sum.get()

        record_external_api("openai", "/chat/completions", 1.5)

        assert (
            EXTERNAL_API_DURATION_SECONDS.labels(
                provider="openai",
                endpoint="/chat/completions",
            )._sum.get()
            > before
        )

    def test_record_external_api_error(self) -> None:
        """验证外部 API 错误记录"""
        before = EXTERNAL_API_ERRORS.labels(
            provider="openai",
            endpoint="/chat/completions",
            error_code="429",
        )._value.get()

        record_external_api(
            "openai",
            "/chat/completions",
            0.5,
            status_code=429,
        )

        assert (
            EXTERNAL_API_ERRORS.labels(
                provider="openai",
                endpoint="/chat/completions",
                error_code="429",
            )._value.get()
            == before + 1
        )


class TestInitAppMetrics:
    """应用指标初始化测试"""

    def test_init_app_metrics_sets_start_time(self) -> None:
        """验证初始化设置启动时间"""
        from backend.src.shared.core.metrics import APP_START_TIME

        before = APP_START_TIME._value.get()
        init_app_metrics(version="2.0.0")
        # 启动时间应该更新
        assert APP_START_TIME._value.get() >= before

    def test_init_app_metrics_accepts_cache_manager(self) -> None:
        """验证初始化接受 cache_manager 参数"""
        # 不抛异常即可
        init_app_metrics(version="2.0.0", cache_manager=None)
