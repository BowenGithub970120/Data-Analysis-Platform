#!/usr/bin/env python3
"""
路由注册校验脚本
检查所有路由是否在正确的路径下注册，捕获 prefix 错配问题。

使用方式：
    python scripts/validate_routes.py [monolith|market|quant|system]

若不指定目标，默认检查单体 main.py。
"""

from __future__ import annotations

import sys
from pathlib import Path

# 确保项目根目录在 path
_ROOT = Path(__file__).parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

# 静默日志
import logging

logging.disable(logging.CRITICAL)


def _get_routes_from_app(app) -> list[tuple[str, str]]:
    """获取 app 中所有路由的 (method, path) 列表"""
    results = []
    for r in app.routes:
        if hasattr(r, "path"):
            methods = list(getattr(r, "methods", ["GET"]))
            for m in methods:
                if m not in ("HEAD", "OPTIONS"):
                    results.append((m, r.path))
    return results


def check_monolith() -> bool:
    """检查单体 main.py"""
    from backend.src.bootstrap.app_factory import create_app
    from backend.src.bootstrap.router_registry import _ROUTER_GROUPS

    app = create_app()
    all_routes = _get_routes_from_app(app)

    # 检查 _ROUTER_GROUPS 中的每个 router 的实际 prefix
    # 注意：register_routers 使用 prefix=_prefix 覆盖 router 自己的 prefix，
    # 因此 router.file_prefix 与 expected_prefix 的差异是预期的，不算错误
    # 只要 app 中存在 expected_prefix 开头的路由就算正确
    errors = []
    for _domain, expected_prefix, router in _ROUTER_GROUPS:
        actual_prefix = getattr(router, "prefix", "") or ""
        # 构建期望的路由基础路径
        expected_base = expected_prefix.rstrip("/")
        # 从 app 中找该 router 的路由（按 expected_prefix 找）
        router_paths = [p for m, p in all_routes if p.startswith(expected_base)]
        if not router_paths:
            # 尝试从 actual_prefix 找
            if actual_prefix:
                alt_base = actual_prefix.rstrip("/")
                alt_paths = [p for m, p in all_routes if p.startswith(alt_base)]
                if alt_paths:
                    # router 自带的 prefix 与 registry 不一致，且 expected_prefix 下无路由
                    # 这种情况说明 registry 配置错误（不是框架 bug）
                    errors.append(
                        f"  [{_domain}] registry expects prefix='{expected_prefix}' "
                        f"but router has prefix='{actual_prefix}'\n"
                        f"    -> Found routes: {alt_paths[:3]}\n"
                        f"    -> Fix: update _ROUTER_GROUPS or router's APIRouter(prefix=...)"
                    )
                else:
                    errors.append(
                        f"  [{_domain}] prefix mismatch: registry='{expected_prefix}' "
                        f"file='{actual_prefix}' -> NO ROUTES FOUND!"
                    )
            else:
                errors.append(
                    f"  [{_domain}] router has NO prefix, expected='{expected_prefix}' -> ROUTES NOT REGISTERED"
                )

    print(f"\n{'=' * 60}")
    print("  单体路由校验 (main.py)")
    print(f"{'=' * 60}")
    print(f"  总路由数: {len(all_routes)}")
    if errors:
        print(f"\n  [FAIL] 发现 {len(errors)} 个问题:")
        for e in errors:
            print(e)
        return False
    else:
        print("\n  [OK] 所有路由正确注册")
        return True


def check_microservice(service_name: str, port: int) -> bool:
    """检查指定微服务"""
    service_map = {
        "market": ("backend.microservices.market_service.main", "create_market_app"),
        "quant": ("backend.microservices.quant_service.main", "create_quant_app"),
        "system": ("backend.microservices.system_service.main", "create_system_app"),
    }
    if service_name not in service_map:
        print(f"  未知服务: {service_name}")
        return False

    module_path, factory_name = service_map[service_name]
    try:
        mod = __import__(module_path, fromlist=[factory_name])
        factory = getattr(mod, factory_name)
        app = factory()
    except Exception as e:
        print(f"\n{'=' * 60}")
        print(f"  [FAIL] {service_name} 服务启动失败: {e}")
        return False

    all_routes = _get_routes_from_app(app)

    # 关键路由检查
    key_routes = {
        "market": ["/api/v1/beefo-data/products", "/api/v1/mooket-data/prices", "/api/v1/market-data/products"],
        "quant": ["/api/v1/strategy/strategies", "/api/v1/backtest/backtests"],
        "system": ["/api/v1/profit/summary", "/api/v1/monitor/alerts"],
    }

    print(f"\n{'=' * 60}")
    print(f"  微服务路由校验 ({service_name}, port {port})")
    print(f"{'=' * 60}")
    print(f"  总路由数: {len(all_routes)}")

    errors = []
    for expected in key_routes.get(service_name, []):
        base = expected.rsplit("/", 1)[0]
        found = [p for m, p in all_routes if p.startswith(base)]
        if not found:
            errors.append(f"  [FAIL] 关键路由缺失: {expected} (匹配 {base})")
        else:
            print(f"  [OK] {expected} -> 找到 {found[:2]}")

    if errors:
        print(f"\n  [FAIL] 发现 {len(errors)} 个问题:")
        for e in errors:
            print(e)
        return False
    else:
        print("\n  [OK] 所有关键路由正确")
        return True


def main():
    target = sys.argv[1] if len(sys.argv) > 1 else "monolith"

    print(f"\n{'#' * 60}")
    print(f"  路由注册校验 - 目标: {target}")
    print(f"{'#' * 60}")

    results = {}

    if target == "monolith":
        results["monolith"] = check_monolith()
    elif target in ("market", "quant", "system"):
        results[target] = check_microservice(target, 0)
    elif target == "all":
        results["monolith"] = check_monolith()
        results["market"] = check_microservice("market", 8004)
        results["quant"] = check_microservice("quant", 8003)
        results["system"] = check_microservice("system", 8005)
    else:
        print(f"  未知目标: {target}")
        print("  用法: python scripts/validate_routes.py [monolith|market|quant|system|all]")
        sys.exit(1)

    print(f"\n{'=' * 60}")
    passed = sum(1 for v in results.values() if v)
    total = len(results)
    if passed == total:
        print(f"  🎉 全部通过 ({passed}/{total})")
        sys.exit(0)
    else:
        print(f"  [FAIL] 失败 ({passed}/{total})")
        sys.exit(1)


if __name__ == "__main__":
    main()
