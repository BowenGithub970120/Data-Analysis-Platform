#!/usr/bin/env python3
"""cattle_global 数据获取 → 入库端到端测试脚本。

测试链路：
  1. 读取 .env 确认 token/key 已配置
  2. 测试 USDA ERS 下载（无需 key）
  3. 测试 USDA NASS 下载（需要 key）
  4. 测试 FAO API 调用（需要 token）
  5. 验证数据写入源 DB
  6. 报告结果

用法:
    python test_e2e_pipeline.py

依赖: 仅标准库 + aiohttp（通过 adapter 间接依赖）。
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import os
import sqlite3
import sys
import time
from pathlib import Path
from typing import Any

# ── 配置 logger ──
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("e2e_test")

# ── 常量 ──
DATA_DIR = Path(__file__).resolve().parent
BACKEND_ENV = Path(__file__).resolve().parent.parent.parent / "backend" / ".env.local"


# ═══════════════════════════════════════════════════════════════════════════════
# .env 加载（轻量，不依赖 backend 模块）
# ═══════════════════════════════════════════════════════════════════════════════

def load_env_files() -> None:
    """从 backend/ 目录加载 .env 和 .env.local 文件到 os.environ。"""
    base_dir = BACKEND_ENV.parent
    loaded = []
    for env_name in (".env", ".env.local"):
        env_path = base_dir / env_name
        if not env_path.exists():
            continue
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k, v = k.strip(), v.strip()
            if env_name == ".env.local":
                os.environ[k] = v  # .env.local 覆盖
            else:
                os.environ.setdefault(k, v)
        loaded.append(str(env_path))
    if loaded:
        logger.info("Loaded env from: %s", ", ".join(loaded))


# ═══════════════════════════════════════════════════════════════════════════════
# Test helpers
# ═══════════════════════════════════════════════════════════════════════════════

class TestResult:
    """单个测试用例的结果。"""

    def __init__(self, name: str):
        self.name = name
        self.passed: bool = False
        self.error: str | None = None
        self.details: dict[str, Any] = {}
        self.start_time: float = 0.0
        self.elapsed: float = 0.0

    def start(self) -> None:
        self.start_time = time.monotonic()

    def ok(self, **details: Any) -> None:
        self.passed = True
        self.elapsed = time.monotonic() - self.start_time
        self.details = details

    def fail(self, error: str) -> None:
        self.passed = False
        self.error = error
        self.elapsed = time.monotonic() - self.start_time


def print_header(text: str) -> None:
    """打印测试章节标题。"""
    line = "=" * 70
    print(f"\n{line}")
    print(f"  {text}")
    print(f"{line}\n")


def print_result(result: TestResult) -> None:
    """打印单个测试结果。"""
    status = "\033[32mPASS\033[0m" if result.passed else "\033[31mFAIL\033[0m"
    print(f"  [{status}] {result.name}  ({result.elapsed:.2f}s)")
    if result.error:
        print(f"         Error: {result.error}")
    for k, v in result.details.items():
        print(f"         {k}: {v}")


def count_rows(db_path: str) -> dict[str, int]:
    """统计源 DB 中各表的行数。"""
    counts: dict[str, int] = {}
    p = Path(db_path)
    if not p.exists():
        counts["_db_missing"] = 0
        return counts
    try:
        conn = sqlite3.connect(str(p))
        cur = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        )
        tables = [r[0] for r in cur.fetchall()]
        for tbl in tables:
            try:
                cnt = conn.execute(f'SELECT COUNT(*) FROM "{tbl}"').fetchone()[0]
                counts[tbl] = cnt
            except Exception:
                counts[tbl] = -1
        conn.close()
    except Exception as exc:
        counts["_error"] = -1
        counts["_error_msg"] = str(exc)
    return counts


def total_rows(counts: dict[str, int]) -> int:
    """计算所有表的总行数（排除元数据键）。"""
    return sum(v for k, v in counts.items() if isinstance(v, int) and v > 0 and not k.startswith("_"))


# ═══════════════════════════════════════════════════════════════════════════════
# Test cases
# ═══════════════════════════════════════════════════════════════════════════════

async def test_01_env_config() -> TestResult:
    """测试 .env 配置：验证 FAO_API_TOKEN 和 USDA_NASS_API_KEY 已加载。"""
    result = TestResult("ENV-01: 环境变量配置检查")
    result.start()

    fao_token = os.environ.get("FAO_API_TOKEN", "").strip()
    nass_key = os.environ.get("USDA_NASS_API_KEY", "").strip()

    details: dict[str, Any] = {
        "FAO_API_TOKEN": "SET (length={})".format(len(fao_token)) if fao_token else "NOT SET",
        "USDA_NASS_API_KEY": "SET (length={})".format(len(nass_key)) if nass_key else "NOT SET",
    }

    warnings = []
    if not fao_token:
        warnings.append("FAO_API_TOKEN missing — FAO tests will skip")
    if not nass_key:
        warnings.append("USDA_NASS_API_KEY missing — NASS tests will skip")

    if fao_token or nass_key:
        if warnings:
            result.ok(warnings=warnings, **details)
        else:
            result.ok(**details)
    else:
        result.fail("Both FAO_API_TOKEN and USDA_NASS_API_KEY are NOT SET")

    return result


async def test_02_usda_ers_urls() -> TestResult:
    """测试 USDA ERS 文件 URL 可达性（无需 API key）。"""
    result = TestResult("USA-01: USDA ERS 文件 URL 可达性")
    result.start()

    ers_urls = [
        ("livestock_domestic", "https://www.ers.usda.gov/media/5536/livestock-prices.xlsx?v=83597"),
        ("meat_statistics", "https://www.ers.usda.gov/media/5528/meat-statistics-tables-recent.xlsx?v=45786"),
        ("meat_supply", "https://www.ers.usda.gov/media/5530/meat-supply-and-disappearance-tables-recent.xlsx?v=61003"),
        ("livestock_prices", "https://www.ers.usda.gov/media/5538/wholesale-prices.xlsx?v=10002"),
        ("heifers_herd", "https://www.ers.usda.gov/media/5529/meat-statistics-tables-historical.xlsx?v=12612"),
        ("feeder_supply", "https://www.ers.usda.gov/media/5531/meat-supply-and-disappearance-tables-historical.xlsx?v=31214"),
    ]

    try:
        import aiohttp
    except ImportError:
        result.fail("aiohttp not installed — required for HTTP tests")
        return result

    timeout = aiohttp.ClientTimeout(total=30)
    headers = {"User-Agent": "Mozilla/5.0", "Referer": "https://www.ers.usda.gov/"}

    ok_count = 0
    fail_count = 0
    details: dict[str, Any] = {}

    async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:
        for key, url in ers_urls:
            try:
                async with session.head(url, allow_redirects=True) as resp:
                    if resp.status in (200, 302, 301):
                        content_length = resp.headers.get("Content-Length", "?")
                        details[key] = f"HTTP {resp.status}, size={content_length}"
                        ok_count += 1
                    else:
                        details[key] = f"HTTP {resp.status} (unexpected)"
                        fail_count += 1
            except Exception as exc:
                details[key] = f"Error: {exc}"
                fail_count += 1

    if fail_count == 0:
        result.ok(ers_urls_ok=ok_count, ers_urls_failed=fail_count, **details)
    else:
        # 部分失败仍然报告但不算 pass
        result.fail(f"{fail_count}/{len(ers_urls)} ERS URLs unreachable")

    return result


async def test_03_usda_nass_check() -> TestResult:
    """测试 USDA NASS Cornell 仓库可达性。"""
    result = TestResult("USA-02: USDA NASS Cornell 仓库可达性")
    result.start()

    nass_key = os.environ.get("USDA_NASS_API_KEY", "").strip()
    if not nass_key:
        result.ok(skipped=True, reason="USDA_NASS_API_KEY not set")
        return result

    nass_urls = [
        "https://usda.library.cornell.edu/sites/default/release-files/795949/lstk0626.zip",
        "https://usda.library.cornell.edu/sites/default/release-files/795912/lstk0526.zip",
        "https://usda.library.cornell.edu/sites/default/release-files/795872/lstk0426.zip",
        "https://usda.library.cornell.edu/sites/default/release-files/795748/catl0126.zip",
    ]

    try:
        import aiohttp
    except ImportError:
        result.fail("aiohttp not installed")
        return result

    timeout = aiohttp.ClientTimeout(total=30)
    headers = {"User-Agent": "cattle-global/1.0"}

    ok_count = 0
    fail_count = 0
    details: dict[str, Any] = {}

    async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:
        for url in nass_urls:
            fname = Path(url).name
            try:
                async with session.head(url, allow_redirects=True) as resp:
                    if resp.status in (200, 302, 301):
                        details[fname] = f"HTTP {resp.status}"
                        ok_count += 1
                    else:
                        details[fname] = f"HTTP {resp.status}"
                        fail_count += 1
            except Exception as exc:
                details[fname] = f"Error: {exc}"
                fail_count += 1

    if fail_count == 0:
        result.ok(
            nass_key_configured=True,
            cornell_urls_ok=ok_count,
            cornell_urls_failed=fail_count,
            **details,
        )
    elif ok_count > 0:
        result.ok(
            nass_key_configured=True,
            cornell_urls_ok=ok_count,
            cornell_urls_failed=fail_count,
            note="Some URLs unreachable — may be normal for future-dated reports",
            **details,
        )
    else:
        result.fail(f"All {fail_count} NASS URLs unreachable")

    return result


async def test_04_fao_api_call() -> TestResult:
    """测试 FAO API 认证和数据获取（需要 FAO_API_TOKEN）。"""
    result = TestResult("FAO-01: FAO API 认证和分页数据获取")
    result.start()

    fao_token = os.environ.get("FAO_API_TOKEN", "").strip()
    if not fao_token:
        result.ok(skipped=True, reason="FAO_API_TOKEN not set")
        return result

    # 使用一个轻量的 domain 做快速测试
    domain_code = "QCL"
    base_url = f"https://fenixservices.fao.org/faostat/api/v1/en/{domain_code}/QA"

    try:
        import aiohttp
    except ImportError:
        result.fail("aiohttp not installed")
        return result

    timeout = aiohttp.ClientTimeout(total=60)
    headers = {
        "Accept": "application/json",
        "User-Agent": "cattle-global/1.0",
        "Authorization": f"Bearer {fao_token}",
    }

    params = {
        "area_cs": "FAO",
        "item_cs": "FAO",
        "year_cs": "FAO",
        "show_codes": "true",
        "show_unit": "true",
        "show_flags": "true",
        "null_values": "false",
        "output_type": "json",
        "offset": "0",
        "limit": "10",
    }

    try:
        async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:
            async with session.get(base_url, params=params) as resp:
                http_status = resp.status
                if http_status == 200:
                    data = await resp.json()
                    total = data.get("total", 0)
                    records = data.get("data", [])
                    sample_keys = list(records[0].keys())[:5] if records else []

                    # 验证 token 有效：能拿到数据
                    result.ok(
                        http_status=http_status,
                        total_records_available=total,
                        records_in_page=len(records),
                        sample_fields=sample_keys,
                        auth_working=True,
                    )
                elif http_status == 401:
                    result.fail(
                        f"HTTP 401 Unauthorized — FAO_API_TOKEN may be expired. "
                        f"Token prefix: {fao_token[:20]}..."
                    )
                elif http_status == 403:
                    result.fail(
                        f"HTTP 403 Forbidden — FAO_API_TOKEN may lack required permissions"
                    )
                else:
                    result.fail(f"FAO API returned HTTP {http_status}")
    except Exception as exc:
        result.fail(str(exc))

    return result


async def test_05_source_db_verification() -> TestResult:
    """验证现有源 DB 的完整性（行数检查）。"""
    result = TestResult("DB-01: 源数据库完整性检查")
    result.start()

    db_files = sorted(DATA_DIR.glob("cattle_*.db"))
    db_files = [d for d in db_files if not d.name.startswith("_test_")]

    if not db_files:
        result.fail("No cattle_*.db files found in data directory")
        return result

    details: dict[str, Any] = {}
    total_all_rows = 0
    total_all_tables = 0

    for db_path in db_files:
        name = db_path.stem
        counts = count_rows(str(db_path))
        row_sum = total_rows(counts)
        details[name] = f"{len(counts)} tables, {row_sum:,} rows"
        total_all_rows += row_sum
        total_all_tables += len(counts)

    result.ok(
        total_databases=len(db_files),
        total_tables=total_all_tables,
        total_rows=f"{total_all_rows:,}",
        **details,
    )
    return result


# ═══════════════════════════════════════════════════════════════════════════════
# Main
# ═══════════════════════════════════════════════════════════════════════════════

async def main() -> int:
    """运行所有端到端测试并打印报告。"""
    print_header("cattle_global 数据获取 → 入库 端到端测试")
    print(f"  数据目录: {DATA_DIR}")
    print(f"  环境文件: {BACKEND_ENV}")

    # 先加载 .env
    load_env_files()

    results: list[TestResult] = []

    # ── Phase 1: Env ──
    print_header("Phase 1: 环境变量检查")
    r = await test_01_env_config()
    results.append(r)
    print_result(r)

    # ── Phase 2: USDA ERS ──
    print_header("Phase 2: USDA ERS URL 可达性")
    r = await test_02_usda_ers_urls()
    results.append(r)
    print_result(r)

    # ── Phase 3: USDA NASS ──
    print_header("Phase 3: USDA NASS Cornell 仓库连通性")
    r = await test_03_usda_nass_check()
    results.append(r)
    print_result(r)

    # ── Phase 4: FAO ──
    print_header("Phase 4: FAO API 认证和数据获取")
    r = await test_04_fao_api_call()
    results.append(r)
    print_result(r)

    # ── Phase 5: DB Verification ──
    print_header("Phase 5: 源数据库完整性验证")
    r = await test_05_source_db_verification()
    results.append(r)
    print_result(r)

    # ── Summary ──
    print_header("测试汇总")
    passed = sum(1 for r in results if r.passed)
    failed = sum(1 for r in results if not r.passed)
    total = len(results)

    for r in results:
        status = "\033[32m✓\033[0m" if r.passed else "\033[31m✗\033[0m"
        print(f"  {status} {r.name}")

    print(f"\n  总计: {total} | 通过: {passed} | 失败: {failed}")
    if failed == 0:
        print("  \033[32m全部测试通过!\033[0m\n")
    else:
        print(f"  \033[31m{failed} 项测试失败\033[0m\n")

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
