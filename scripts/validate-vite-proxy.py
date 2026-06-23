#!/usr/bin/env python3
"""Vite Proxy 覆盖验证脚本

读取 router_registry 中注册的所有路由前缀，
校验每条前缀是否被 vite.config.ts 的 proxy 规则覆盖。

用法：
  python scripts/validate-vite-proxy.py

退出码：
  0 — 所有路由都被 proxy 覆盖
  1 — 有路由未被覆盖
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# ── 1. 从 router_registry + DDD controllers 提取所有路由前缀 ─────────────────


def extract_prefixes_from_controllers() -> list[str]:
    """扫描所有 DDD controller 文件，提取 APIRouter(prefix=...) 值"""
    prefixes = []
    apps_dir = ROOT / "backend" / "src" / "apps"
    if not apps_dir.exists():
        return prefixes
    for ctrl in apps_dir.rglob("controllers.py"):
        text = ctrl.read_text(encoding="utf-8")
        for m in re.finditer(r'prefix\s*=\s*["\'](/api/[^"\']+)["\']', text):
            prefixes.append(m.group(1))
    return prefixes


def extract_prefixes_from_legacy() -> list[str]:
    """扫描 legacy routers 目录，提取 APIRouter(prefix=...) 值"""
    prefixes = []
    routers_dir = ROOT / "backend" / "routers"
    if not routers_dir.exists():
        return prefixes
    for py in routers_dir.rglob("*.py"):
        text = py.read_text(encoding="utf-8")
        for m in re.finditer(r'prefix\s*=\s*["\'](/api/[^"\']+)["\']', text):
            prefixes.append(m.group(1))
    return prefixes


def extract_prefixes_from_overrides() -> list[str]:
    """从 router_registry.py 的 _ROUTER_OVERRIDES 中提取注入的 prefix"""
    prefixes = []
    registry = ROOT / "backend" / "core" / "router_registry.py"
    if not registry.exists():
        return prefixes
    text = registry.read_text(encoding="utf-8")
    for m in re.finditer(r'"prefix":\s*"(/api/[^"]+)"', text):
        prefixes.append(m.group(1))
    return prefixes


# ── 2. 解析 vite.config.ts proxy 规则 ──────────────────────────────────────


def extract_proxy_rules() -> list[str]:
    """提取 vite.config.ts 中 proxy 规则的路径前缀"""
    vite_cfg = ROOT / "vite.config.ts"
    if not vite_cfg.exists():
        return []
    text = vite_cfg.read_text(encoding="utf-8")
    # 匹配形如 '/api/python/v1/market-data': { 的模式
    rules = []
    for m in re.finditer(r"^\s*['\"](/api/[^'\"]+)['\"]\s*:\s*\{", text, re.MULTILINE):
        rules.append(m.group(1))
    return rules


# ── 3. 匹配逻辑 ─────────────────────────────────────────────────────────────


def is_covered(prefix: str, proxy_rules: list[str]) -> tuple[bool, str]:
    """判断一个后端路由前缀是否被 proxy 规则覆盖

    规则：
      - 精确匹配：prefix 完全等于某条 proxy rule
      - 前缀匹配：某条 proxy rule 是 prefix 的前缀
      - /api/v1 透传：所有 /api/v1/* 被覆盖
      - /api 兜底：所有 /api/* 被覆盖（rewrite 到 /api/v1/*）
    """
    for rule in proxy_rules:
        if prefix == rule or prefix.startswith(rule + "/"):
            return True, f"matched by rule '{rule}'"

    # 逻辑覆盖：/api/v1 透传规则覆盖所有 /api/v1/*
    if prefix.startswith("/api/v1/"):
        if "/api/v1" in proxy_rules:
            return True, "covered by /api/v1 transparent rule"

    # 逻辑覆盖：/api 兜底 rewrite 所有 /api/* → /api/v1/*
    if prefix.startswith("/api/") and "/api" in proxy_rules:
        return True, "covered by /api fallback rewrite"

    return False, "NO MATCHING PROXY RULE"


# ── 4. 主流程 ───────────────────────────────────────────────────────────────


def main():
    print("=" * 60)
    print("Vite Proxy 覆盖验证")
    print("=" * 60)

    # 收集所有后端路由前缀
    ddd_prefixes = sorted(set(extract_prefixes_from_controllers()))
    legacy_prefixes = sorted(set(extract_prefixes_from_legacy()))
    override_prefixes = sorted(set(extract_prefixes_from_overrides()))

    all_prefixes = sorted(set(ddd_prefixes + legacy_prefixes + override_prefixes))

    proxy_rules = extract_proxy_rules()

    print(f"\n📋 后端路由前缀：{len(all_prefixes)} 条")
    print(f"   DDD modules:     {len(ddd_prefixes)} 条")
    print(f"   Legacy routers:  {len(legacy_prefixes)} 条")
    print(f"   Registry overrides: {len(override_prefixes)} 条")
    print(f"\n🔌 Vite Proxy 规则：{len(proxy_rules)} 条")
    for r in proxy_rules:
        print(f"   {r}")

    print("\n🔍 逐条校验：")
    uncovered = []
    for prefix in all_prefixes:
        covered, reason = is_covered(prefix, proxy_rules)
        status = "[OK]" if covered else "[FAIL]"
        print(f"   {status} {prefix} — {reason}")
        if not covered:
            uncovered.append(prefix)

    print(f"\n{'=' * 60}")
    if uncovered:
        print(f"[FAIL] {len(uncovered)} 条路由未被 Vite Proxy 覆盖：")
        for p in uncovered:
            print(f"   - {p}")
        print("\n请在 vite.config.ts 中添加对应的 proxy 规则。")
        sys.exit(1)
    else:
        print("[OK] 所有后端路由前缀均已被 Vite Proxy 覆盖！")
        print("新增 /api/v1/* 路由无需修改 vite.config.ts。")
        sys.exit(0)


if __name__ == "__main__":
    main()
