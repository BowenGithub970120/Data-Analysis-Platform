"""
ART 平台基线性能测试 — Locust 脚本

运行方式：
  # 本地测试（需要后端运行在 8002 端口）
  cd tests/performance
  pip install -r requirements.txt
  locust -f locustfile.py --host=http://localhost:8002

  # 无头模式（CI 中运行）
  locust -f locustfile.py --host=http://localhost:8002 \
    --headless --users 50 --spawn-rate 10 --run-time 60s \
    --csv=baseline --html=baseline-report.html

  # 分布式
  locust -f locustfile.py --master  # 主节点
  locust -f locustfile.py --worker --master-host=localhost  # 工作节点
"""

import random

from locust import HttpUser, between, events, task
from locust.runners import MasterRunner

# ━━━ 测试数据 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
TEST_SYMBOLS = ["sh600519", "sz000001", "sh601318", "sz000858", "sh600036"]
TEST_DATES = ["2024-01-01", "2024-06-01", "2025-01-01"]


class PlatformUser(HttpUser):
    """模拟平台用户行为"""

    wait_time = between(1, 3)
    host = "http://localhost:8002"

    def on_start(self):
        """用户启动时获取 token（如果启用了认证测试）"""
        self.token = None
        self.headers = {}

    # ━━━ 权重: 健康检查（低频，验证基础设施）━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    @task(1)
    def health_check(self):
        self.client.get("/api/system/health", name="/api/system/health")

    # ━━━ 权重: 认证相关 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    @task(2)
    def auth_me(self):
        """获取当前用户信息（可能返回 401）"""
        self.client.get("/api/v1/auth/me", name="/api/v1/auth/me", headers=self.headers)

    # ━━━ 权重: 市场数据查询（高频核心路径）━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    @task(5)
    def market_insight(self):
        symbol = random.choice(TEST_SYMBOLS)
        self.client.get(
            f"/api/v1/market/insight?symbol={symbol}",
            name="/api/v1/market/insight",
        )

    @task(3)
    def market_kline(self):
        symbol = random.choice(TEST_SYMBOLS)
        self.client.get(
            f"/api/v1/market/kline?symbol={symbol}&period=day&limit=60",
            name="/api/v1/market/kline",
        )

    @task(2)
    def market_quote(self):
        symbols = ",".join(random.sample(TEST_SYMBOLS, 3))
        self.client.get(
            f"/api/v1/market/quote?symbols={symbols}",
            name="/api/v1/market/quote",
        )

    # ━━━ 权重: 策略/回测 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    @task(2)
    def list_strategies(self):
        self.client.get("/api/v1/strategies", name="/api/v1/strategies", headers=self.headers)

    @task(1)
    def list_backtests(self):
        self.client.get(
            "/api/v1/backtest/history?page=1&page_size=10",
            name="/api/v1/backtest/history",
            headers=self.headers,
        )

    # ━━━ 权重: 数据中心 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    @task(2)
    def dict_list(self):
        self.client.get("/api/v1/dict/types", name="/api/v1/dict/types", headers=self.headers)

    @task(1)
    def beef_articles(self):
        self.client.get(
            "/api/v1/beef/articles?page=1&page_size=20",
            name="/api/v1/beef/articles",
        )

    # ━━━ 权重: 系统指标 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    @task(1)
    def system_metrics(self):
        self.client.get("/api/system/metrics", name="/api/system/metrics", headers=self.headers)


# ━━━ 测试结果收集 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@events.test_stop.add_listener
def on_test_stop(environment, **kwargs):
    """测试结束时输出基线摘要"""
    if isinstance(environment.runner, MasterRunner):
        return  # Worker 不输出

    stats = environment.runner.stats
    print("\n" + "=" * 70)
    print("📊 性能基线报告")
    print("=" * 70)

    print(f"\n总请求数: {stats.total.num_requests}")
    print(f"失败数:   {stats.total.num_failures}")
    print(f"RPS:      {stats.total.total_rps:.1f}")

    print("\n📋 接口 P50/P95/P99 延迟（ms）：")
    print("-" * 70)
    print(f"{'接口':<35} {'P50':>8} {'P95':>8} {'P99':>8} {'失败率':>8}")
    print("-" * 70)

    for entry in stats.entries.values():
        name = entry.name[:35]
        p50 = entry.get_response_time_percentile(0.5)
        p95 = entry.get_response_time_percentile(0.95)
        p99 = entry.get_response_time_percentile(0.99)
        fail_rate = (entry.num_failures / entry.num_requests * 100) if entry.num_requests > 0 else 0
        print(f"{name:<35} {p50:>8.1f} {p95:>8.1f} {p99:>8.1f} {fail_rate:>7.1f}%")

    print("=" * 70)
