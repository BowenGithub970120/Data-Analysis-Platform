import logging

logger = logging.getLogger(__name__)

#!/usr/bin/env python3
"""
pre-commit 测试映射脚本
staged .py 文件 → 对应测试文件 → 只跑那些测试

用法: python scripts/precommit_test_mapper.py
 pre-commit hook 中配置: entry: python scripts/precommit_test_mapper.py
"""

import pathlib
import subprocess
import sys

# 始终从 backend/ 运行
BACKEND_DIR = pathlib.Path(__file__).resolve().parent.parent
TESTS_DIR = BACKEND_DIR / "tests"


def get_staged_py_files():
    """获取当前 staged 的 .py 文件列表（相对于 backend/）"""
    result = subprocess.run(
        ["git", "diff", "--cached", "--name-only", "--diff-filter=ACM"],
        capture_output=True,
        text=True,
        cwd=BACKEND_DIR,
    )
    files = [line.strip() for line in result.stdout.splitlines() if line.strip().endswith(".py")]
    return files


def map_to_test_files(src_file: str) -> list[str]:
    """给定源文件路径，返回对应的测试文件路径列表（相对于 backend/）"""
    p = pathlib.Path(src_file)
    parts = p.parts
    name = p.stem
    tests = set()

    # 1. DDD apps: src/apps/X/... → tests/apps/X/ 或 tests/test_X_*.py
    if "apps" in parts:
        idx = parts.index("apps")
        module = parts[idx + 1]

        # 优先：tests/apps/X/ 目录
        app_test_dir = TESTS_DIR / "apps" / module
        if app_test_dir.exists():
            for f in app_test_dir.glob("test_*.py"):
                tests.add(str(f.relative_to(BACKEND_DIR)))

        # 兜底：tests/test_{module}_*.py（如 backtest, monitor 等）
        for f in TESTS_DIR.glob(f"test_{module}_*.py"):
            tests.add(str(f.relative_to(BACKEND_DIR)))
        for f in TESTS_DIR.glob(f"test_{module}*.py"):
            tests.add(str(f.relative_to(BACKEND_DIR)))

    # 2. insight_models: services/market_insight/insight_models/X.py
    if "insight_models" in parts:
        f = TESTS_DIR / "test_market_insight_models.py"
        if f.exists():
            tests.add(str(f.relative_to(BACKEND_DIR)))

    # 3. market_insight services（非 insigt_models）
    if "market_insight" in parts and "insight_models" not in parts:
        for pattern in ["test_market_insight*.py", "test_services_insight*.py"]:
            for f in TESTS_DIR.glob(pattern):
                tests.add(str(f.relative_to(BACKEND_DIR)))

    # 4. crawlers
    if "crawlers" in parts or name.startswith("crawler"):
        for pattern in ["test_crawlers*.py", "test_crawler*.py"]:
            for f in TESTS_DIR.glob(pattern):
                tests.add(str(f.relative_to(BACKEND_DIR)))

    # 5. core 模块（影响面广，跑相关测试）
    if parts[0] == "core" or parts[0] == "db":
        for fname in ["test_infrastructure.py", "test_async_db.py"]:
            f = TESTS_DIR / fname
            if f.exists():
                tests.add(str(f.relative_to(BACKEND_DIR)))

    # 6. 脚本文件（scripts/）→ 无对应测试，跳过
    if parts[0] == "scripts":
        return []

    return list(tests)


def main():
    staged = get_staged_py_files()
    if not staged:
        logger.info("[pre-commit-test] 没有 staged .py 文件，跳过测试")
        sys.exit(0)

    logger.info(f"[pre-commit-test] Staged {len(staged)} 个 .py 文件:")
    for f in staged:
        logger.info(f"  - {f}")

    # 映射
    test_files = set()
    for src in staged:
        # 如果 staged 文件本身就是测试文件，直接加入
        if src.startswith("tests/"):
            p = pathlib.Path(src)
            if p.exists():
                test_files.add(str(p.resolve().relative_to(BACKEND_DIR)))
            continue
        mapped = map_to_test_files(src)
        if mapped:
            test_files.update(mapped)
        else:
            logger.info(f"  [WARN] 无法映射测试文件: {src}")

    if not test_files:
        logger.info("[pre-commit-test] 没有找到对应测试文件，跳过")
        sys.exit(0)

    # core 文件变更时，警告并跑全量测试（影响面广）
    has_core_change = any(f.startswith("core/") or f.startswith("db/") for f in staged)
    if has_core_change:
        logger.info("[pre-commit-test] 检测到 core/ 变更，跑全量测试（影响面广）")
        test_files = [str(TESTS_DIR / "test_infrastructure.py"), str(TESTS_DIR / "test_async_db.py")]

    logger.info(f"\n[pre-commit-test] 将运行 {len(test_files)} 个测试文件:")
    for tf in sorted(test_files):
        logger.info(f"  - {tf}")

    # 运行 pytest
    cmd = [
        sys.executable,
        "-m",
        "pytest",
        *sorted(test_files),
        "-v",
        "--tb=short",
        "-q",
    ]
    logger.info(f"\n[pre-commit-test] 运行: {' '.join(cmd)}\n")
    result = subprocess.run(cmd, cwd=BACKEND_DIR)
    sys.exit(result.returncode)


if __name__ == "__main__":
    main()
