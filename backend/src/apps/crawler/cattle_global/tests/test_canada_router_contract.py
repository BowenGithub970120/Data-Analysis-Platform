"""Canada 专用 API 端点契约测试（2026-09-02 端到端审计补）。

锁定 2 张高量表面表（farm_prices / cattle_inventory）的专用端点已注册，
防止回归误删端点。无需数据库，仅校验路由注册。
（cattle_slaughter_pid 已由 2026-09-02 修复剔除：StatCan PID 32100021 实为盆栽
植物统计 cube，数据错误；牛屠宰以 AAFC canada_federal_slaughter_monthly 为准。）
"""

from backend.src.apps.crawler.cattle_global.api.canada_router import router


def test_canada_high_volume_endpoints_registered() -> None:
    paths = {route.path for route in router.routes}
    # 路由在 router 上已带 prefix="/canada"，用 endswith 兼容前缀有无两种形态
    for expected in ("/farm-prices-raw", "/cattle-inventory"):
        assert any(p.endswith(expected) for p in paths), (
            f"缺失加拿大专用端点: {expected}（已注册路径: {sorted(paths)}）"
        )
