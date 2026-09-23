#!/usr/bin/env python3
"""
架构规则自动化检查工具
根据 docs/ARCHITECTURE_RULES.md 检查代码是否遵循DDD架构规范

用法:
    python scripts/architecture_check.py [module_name]
    python scripts/architecture_check.py --all
"""

import ast
import os
import sys
from pathlib import Path

# 项目根目录
PROJECT_ROOT = Path(__file__).parent.parent
BACKEND_SRC = PROJECT_ROOT / "backend" / "src" / "apps"

# DDD分层规范
REQUIRED_LAYERS = ["domain", "application", "infrastructure", "api"]

# 标准模式各层必需的文件
# 注：domain 不强制 value_objects.py —— 值对象常合并写在 entities.py（小模块常见）；
# repositories.py 允许 interfaces.py 别名（见 _LAYER_FILE_ALIASES）。
LAYER_REQUIRED_FILES_STANDARD = {
    "domain": ["entities.py", "repositories.py"],
    "application": ["commands.py", "queries.py", "command_handlers.py", "query_handlers.py"],
    "infrastructure": ["repositories.py"],
    "api": ["controllers.py", "schemas.py"],
}

# service-only 模式各层必需的文件（无 CQRS）
LAYER_REQUIRED_FILES_SERVICE_ONLY = {
    "domain": ["entities.py"],
    "application": ["services.py"],
    "infrastructure": ["repositories.py"],
    "api": ["controllers.py"],
}

# engine 模式各层必需的文件（引擎/插件架构，不要求标准层内文件）
LAYER_REQUIRED_FILES_ENGINE = {}

# bff 模式各层必需的文件（聚合只读层，仅要求聚合查询 + 控制器）
LAYER_REQUIRED_FILES_BFF = {
    "application": ["query_handlers.py"],
    "api": ["controllers.py"],
}

# api-only 模式各层必需的文件（API 直连领域/基础设施，无 application 层）
LAYER_REQUIRED_FILES_API_ONLY = {
    "domain": ["entities.py"],
    "infrastructure": ["repositories.py"],
    "api": ["controllers.py"],
}

# 架构模式 → 所需文件映射
PATTERN_TO_REQUIRED_FILES = {
    "standard": LAYER_REQUIRED_FILES_STANDARD,
    "service-only": LAYER_REQUIRED_FILES_SERVICE_ONLY,
    "engine": LAYER_REQUIRED_FILES_ENGINE,
    "bff": LAYER_REQUIRED_FILES_BFF,
    "api-only": LAYER_REQUIRED_FILES_API_ONLY,
}

# 层文件别名（命名差异：如接口定义文件等价于仓库接口）
_LAYER_FILE_ALIASES: dict[str, list[str]] = {
    "repositories.py": ["interfaces.py"],
}

# CQRS模式检查（仅 standard 模式）
CQRS_PATTERNS = {"command_handlers.py": ["CommandHandler", "handle_"], "query_handlers.py": ["QueryHandler", "handle_"]}


# ── 跨模块依赖门禁（ADR-016）──────────────────────────────────────────────
# 允许的 app→app 依赖（经审计确认的既有组合/防腐层关系）。任何不在本集合的
# 跨 app import 视为违反模块边界，CI 判 FAIL（防技术债再生）。
# 依据：scripts/scan 基线 + ADR-016 豁免清单。backend.services（聚合层）与
# backend.src.shared（共享内核）始终允许。测试文件豁免。
ALLOWED_CROSS_APP_DEPS: set[tuple[str, str]] = {
    ("market_data", "market_insight"),  # 防腐层 facade（market_insight_service.py）
    ("market_data", "crawler"),  # beef_service 读取爬虫领域服务
    ("market_data", "trading"),  # easyxt paper_trading 适配层
    ("backtest", "market_data"),  # backtest 读取行情数据/适配层（与 market_data→backtest 构成已知循环，待解耦）
    ("strategies", "backtest"),  # 因子分析复用 alphalens 引擎
    ("strategies", "market_data"),  # 因子取数复用 easyxt data_api
    ("workflow", "backtest"),  # 工作流编排回测节点
    ("workflow", "market_data"),  # 工作流编排因子取数
    ("workflow", "strategies"),  # 工作流编排因子引擎
    # 2026-09-12 legacy 路由迁入 apps 后暴露的既有依赖（此前 routers/ 不在扫描范围）
    ("system", "market_data"),  # system/easyxt API 消费 market_data easyxt core
    ("system", "backtest"),  # system/easyxt analysis 复用 alphalens 引擎
    ("system", "monitor"),  # system 通知消费 monitor 告警服务
    ("gateway", "trading"),  # gateway 编排 trading gateway_service
    ("monitoring", "monitor"),  # alert_router 消费 monitor.alert_service
    ("performance", "backtest"),  # 绩效/保本/报告消费 backtest 服务
    # 2026-09-22 扁平包迁入 apps 后暴露的既有依赖
    ("strategies", "system"),  # strategy_service 消费 system/infrastructure/quant_bridge 迁移策略模板
    # 2026-09-23 顶层 vendored 引擎/爬虫包迁为独立 engine app 后暴露的既有依赖
    ("market_data", "beef_crawler"),  # beef 子域消费必孚爬虫组件（spider/translator/db_modules）
    ("market_data", "business_crawler"),  # beef translate 消费业务爬虫 config
    ("crawler", "beef_crawler"),  # wechat_price_crawler 消费必孚组件
    # crawler ↔ business_crawler 循环已解耦（2026-09-23）：crawler 的 controllers/process
    # 改为经 backend/services/business_crawler_facade 聚合门面消费 business_crawler，
    # 静态依赖方向单向化，仅保留 business_crawler → crawler（见下）。
    ("strategies", "backtrader_engine"),  # factor 引擎复用 backtrader 策略模板
    ("backtest", "backtrader_engine"),  # 回测领域消费 backtrader 引擎
    # 引擎/爬虫 app 对消费 app 的反向依赖（迁移后暴露的既有事实依赖）
    ("backtrader_engine", "market_data"),  # EasyXTDataFeed 读取 market_data 行情/因子 API
    ("business_crawler", "crawler"),  # 业务爬虫复用 crawler 基础设施
}
ALWAYS_ALLOWED_PREFIXES = ("backend.services", "backend.src.shared")


# ── 顶层非领域包（保留组件）───────────────────────────────────────────────
# backend 根下的纯顶层包（backend/backtrader_engine、backend/beef_crawler 等）是
# 项目既有的独立 vendored 组件，位于 apps 之外，不被跨模块门禁扫描，也不归属任何
# app。它们由多个 app 自由消费（app → 顶层组件，不成 app→app 边）。
# 决策：保持原位（顶层中立定位），不作为任何 app 的 infrastructure 成员——避免
# 因物理搬运产生人为的 app 归属歧义与跨模块耦合（ADR-016 精神）。
# 若未来要补 DDD 化，应作为独立 engine/vendor 子领域治理，而非塞入某 app。
class CrossModuleChecker:
    """跨模块依赖门禁：禁止未经批准的 app→app 直接 import。"""

    def __init__(self):
        self.issues: list[str] = []
        self.warnings: list[str] = []
        self._observed_allowed: set[tuple[str, str]] = set()
        self.apps = sorted(d.name for d in BACKEND_SRC.iterdir() if d.is_dir() and not d.name.startswith("_"))

    def run(self) -> tuple[list[str], list[str]]:
        print(f"\n{'=' * 60}")
        print("[跨模块] 检查 app→app 依赖边界 (ADR-016)")
        print(f"{'=' * 60}")
        for dirpath, _, files in os.walk(BACKEND_SRC):
            if os.sep + "tests" + os.sep in dirpath or dirpath.endswith("tests"):
                continue  # 测试文件豁免跨模块门禁
            for f in files:
                if not f.endswith(".py"):
                    continue
                fp = os.path.join(dirpath, f)
                from_app = self._app_of(fp)
                if from_app is None:
                    continue
                try:
                    with open(fp, encoding="utf-8") as fh:
                        tree = ast.parse(fh.read())
                except Exception:
                    continue
                for node in ast.walk(tree):
                    for target in self._import_targets(node):
                        self._evaluate(from_app, fp, target)
        # 检测 app 级循环依赖（已知技术债以 WARN 暴露，ADR-016 禁止），每对只报一次
        seen_pairs: set[tuple[str, str]] = set()
        for a, b in self._observed_allowed:
            if (b, a) in self._observed_allowed and (b, a) not in seen_pairs:
                self.warnings.append(f"[WARN]  循环依赖: {a} ↔ {b} (ADR-016 禁止，待解耦)")
                seen_pairs.add((a, b))
        self.warnings = list(dict.fromkeys(self.warnings))  # 去重相同告警
        if not self.issues and not self.warnings:
            print("\n[OK] 跨模块依赖边界通过!")
        return self.issues, self.warnings

    @staticmethod
    def _app_of(path: str) -> str | None:
        rel = os.path.relpath(path, BACKEND_SRC)
        parts = rel.split(os.sep)
        return parts[0] if parts and parts[0] != "__init__.py" else None

    @staticmethod
    def _import_targets(node) -> list[str]:
        if isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            return [mod] if mod else []
        if isinstance(node, ast.Import):
            return [alias.name for alias in node.names]
        return []

    def _evaluate(self, from_app: str, fp: str, target: str) -> None:
        if target.startswith(ALWAYS_ALLOWED_PREFIXES):
            return
        if not target.startswith("backend.src.apps."):
            return
        parts = target.split(".")
        if len(parts) < 4:
            return  # backend.src.apps 包级常量（如 ROUTER_PREFIX）豁免
        to_app = parts[3]
        if to_app == from_app:
            return  # 同 app 内部依赖，由模块内检查负责
        if to_app not in self.apps:
            return  # 非 app 目标（如 ROUTER_PREFIX 常量）豁免
        rel = os.path.relpath(fp, BACKEND_SRC)
        if (from_app, to_app) in ALLOWED_CROSS_APP_DEPS:
            self._observed_allowed.add((from_app, to_app))
            # 已批准依赖：检查是否跨越 DDD 层（infra→domain / domain→infra），
            # 属技术债，先以 WARN 暴露，待清理后提升为 FAIL。
            layer_smell = self._layer_smell(fp, target)
            if layer_smell:
                self.warnings.append(f"[WARN]  跨层依赖(已知依赖内): {rel} → {target} ({layer_smell})")
            return
        self.issues.append(
            f"[FAIL] 未批准的跨模块依赖: {rel} → {target} "
            f"(需将 ({from_app},{to_app}) 加入 ALLOWED_CROSS_APP_DEPS 或改走 backend.services 聚合层)"
        )

    @staticmethod
    def _layer_smell(fp: str, target: str) -> str | None:
        fp_lower = fp.replace("\\", "/").lower()
        tgt_slash = target.replace(".", "/").lower()  # 模块点号→斜杠，统一判定
        if "/infrastructure/" in fp_lower and "/domain/" in tgt_slash:
            return "infra→domain"
        if "/domain/" in fp_lower and "/infrastructure/" in tgt_slash:
            return "domain→infra"
        return None


class ArchitectureChecker:
    """架构规则检查器"""

    def __init__(self, module_path: Path):
        self.module_path = module_path
        self.module_name = module_path.name
        self.issues: list[str] = []
        self.warnings: list[str] = []
        # 读取模块声明的架构模式，默认 "standard"
        self.pattern = self._read_pattern()

    def _read_pattern(self) -> str:
        """从模块 __init__.py 读取 __architecture_pattern__ 声明"""
        init_file = self.module_path / "__init__.py"
        if not init_file.exists():
            return "standard"
        try:
            with open(init_file, encoding="utf-8") as f:
                content = f.read()
            # 简单字符串匹配：__architecture_pattern__ = "service-only"
            import re

            m = re.search(r'^__architecture_pattern__\s*=\s*["\']([^"\']+)["\']', content, re.MULTILINE)
            if m:
                return m.group(1)
        except Exception:
            pass
        return "standard"

    def check(self) -> tuple[list[str], list[str]]:
        """执行所有检查"""
        print(f"\n{'=' * 60}")
        print(f"检查模块: {self.module_name}  (模式: {self.pattern})")
        print(f"{'=' * 60}")

        # 1. 检查DDD分层目录
        self._check_ddd_layers()

        # 2. 检查各层必需文件
        self._check_layer_files()

        # 3. 检查CQRS模式
        self._check_cqrs_pattern()

        # 4. 检查依赖方向（上层依赖下层）
        self._check_dependency_direction()

        # 5. 检查测试覆盖率
        self._check_test_coverage()

        return self.issues, self.warnings

    def _check_ddd_layers(self):
        """检查DDD分层目录是否存在（按模块声明的模式决定检查哪些层）"""
        print("\n[1/5] 检查DDD分层目录...")

        # engine 模式：引擎/插件架构，不要求标准四层目录
        if self.pattern == "engine":
            print("  (engine 模式，跳过四层目录检查)")
            return
        # bff 模式：聚合只读层，仅要求 application/ 和 api/
        if self.pattern == "bff":
            layers = ["application", "api"]
        # api-only 模式：API 直连领域/基础设施，仅要求 domain/infrastructure/api（跳过 application）
        elif self.pattern == "api-only":
            layers = ["domain", "infrastructure", "api"]
        else:
            layers = REQUIRED_LAYERS

        for layer in layers:
            layer_path = self.module_path / layer
            if not layer_path.exists():
                self.issues.append(f"[FAIL] 缺少层级目录: {layer}/")
            elif not any(layer_path.iterdir()):
                self.warnings.append(f"[WARN]  层级目录为空: {layer}/")
            else:
                print(f"  [OK] {layer}/")

    def _check_layer_files(self):
        """检查各层必需的文件（按模块声明的模式选择文件清单）"""
        print("\n[2/5] 检查各层必需文件...")

        required_files_map = PATTERN_TO_REQUIRED_FILES.get(self.pattern, LAYER_REQUIRED_FILES_STANDARD)

        for layer, required_files in required_files_map.items():
            layer_path = self.module_path / layer

            if not layer_path.exists():
                continue

            for req_file in required_files:
                file_path = layer_path / req_file
                if file_path.exists():
                    print(f"  [OK] {layer}/{req_file}")
                    continue
                # 检查别名（命名差异，如 interfaces.py 等价于 repositories.py）
                aliases = _LAYER_FILE_ALIASES.get(req_file, [])
                matched_alias = next((a for a in aliases if (layer_path / a).exists()), None)
                if matched_alias:
                    print(f"  [OK] {layer}/{req_file} (别名 {matched_alias})")
                    continue
                self.warnings.append(f"[WARN]  {layer}/{req_file} 不存在")

    def _check_cqrs_pattern(self):
        """检查CQRS模式实现（standard 模式检查，service-only/engine/bff/api-only 跳过）"""
        if self.pattern in ("service-only", "engine", "bff", "api-only"):
            print(f"\n[3/5] 检查CQRS模式... ({self.pattern} 模式，跳过)")
            return

        print("\n[3/5] 检查CQRS模式...")

        app_path = self.module_path / "application"
        if not app_path.exists():
            return

        for filename, patterns in CQRS_PATTERNS.items():
            file_path = app_path / filename

            if not file_path.exists():
                self.warnings.append(f"[WARN]  {filename} 不存在，CQRS模式未实现")
                continue

            # 检查文件内容是否包含必需的模式
            try:
                with open(file_path, encoding="utf-8") as f:
                    content = f.read()

                for pattern in patterns:
                    if pattern not in content:
                        self.issues.append(f"[FAIL] {filename} 缺少CQRS模式: 未找到 '{pattern}'")
                    else:
                        print(f"  [OK] {filename} 包含 {pattern}")

            except Exception as e:
                self.issues.append(f"[FAIL] 读取 {filename} 失败: {e}")

    def _check_dependency_direction(self):
        """检查依赖方向（上层可以依赖下层，下层不能依赖上层）"""
        print("\n[4/5] 检查依赖方向...")

        # 层级顺序：api -> application -> domain <- infrastructure
        layer_order = ["api", "application", "domain", "infrastructure"]

        for i, layer in enumerate(layer_order):
            layer_path = self.module_path / layer

            if not layer_path.exists():
                continue

            # 检查该层是否错误依赖了上层
            self._check_layer_imports(layer_path, layer, layer_order[:i])

    def _check_layer_imports(self, layer_path: Path, current_layer: str, upper_layers: list[str]):
        """检查某层的导入是否违反了依赖规则"""

        for py_file in layer_path.rglob("*.py"):
            try:
                with open(py_file, encoding="utf-8") as f:
                    content = f.read()

                # 检查是否导入了上层模块
                for upper_layer in upper_layers:
                    # 简单的导入检查（可以根据需要增强）
                    import_pattern = f"from .{upper_layer}" if current_layer != "infrastructure" else None

                    if import_pattern and import_pattern in content:
                        self.issues.append(f"[FAIL] 依赖方向错误: {py_file.name} 导入了上层模块 {upper_layer}")

            except Exception:
                pass

    def _check_test_coverage(self):
        """检查测试覆盖率"""
        print("\n[5/5] 检查测试文件...")

        # 查找策略（按优先级顺序，任一命中即视为有测试）：
        # 1. {PROJECT_ROOT}/tests/ 根目录下的 test_{module}*.py（如 test_backtest_layers.py）
        # 2. {PROJECT_ROOT}/tests/{module}/ 子目录下的 test_*.py（如 tests/inventory/test_entities.py）
        # 3. {PROJECT_ROOT}/backend/tests/ 根目录下的 test_{module}*.py
        # 4. {PROJECT_ROOT}/backend/tests/apps/{module}/ 子目录下的 test_*.py
        test_file_patterns = [
            f"test_{self.module_name}*.py",
            f"test_{self.module_name.replace('_', '')}*.py",
        ]

        # 要搜索的测试根目录列表
        tests_roots = [
            PROJECT_ROOT / "tests",
            PROJECT_ROOT / "backend" / "tests",
        ]
        found_tests = False

        for tests_root in tests_roots:
            if not tests_root.exists():
                continue

            # 根目录 glob（只搜一级，不含子目录）
            for pattern in test_file_patterns:
                for test_file in tests_root.glob(pattern):
                    if test_file.is_file():
                        print(f"  [OK] 找到测试文件: {test_file.name}")
                        found_tests = True

            # {tests_root}/{module}/ 子目录
            module_test_dir = tests_root / self.module_name
            if module_test_dir.exists():
                for test_file in sorted(module_test_dir.glob("test_*.py")):
                    if test_file.is_file():
                        print(f"  [OK] 找到测试文件: {module_test_dir.name}/{test_file.name}")
                        found_tests = True

            # {tests_root}/apps/{module}/ 子目录（backend/tests/apps/ 风格）
            apps_test_dir = tests_root / "apps" / self.module_name
            if apps_test_dir.exists():
                for test_file in sorted(apps_test_dir.glob("test_*.py")):
                    if test_file.is_file():
                        print(f"  [OK] 找到测试文件: apps/{self.module_name}/{test_file.name}")
                        found_tests = True

        # 模块内 tests/ 目录（backend/src/apps/{module}/tests/）
        module_tests_dir = BACKEND_SRC / self.module_name / "tests"
        if module_tests_dir.exists():
            for test_file in sorted(module_tests_dir.rglob("test_*.py")):
                if test_file.is_file():
                    rel = test_file.relative_to(module_tests_dir)
                    print(f"  [OK] 找到测试文件: {self.module_name}/tests/{rel}")
                    found_tests = True

        if not found_tests:
            self.warnings.append(f"[WARN]  未找到 {self.module_name} 模块的测试文件")


def main():
    """主函数"""
    import argparse

    parser = argparse.ArgumentParser(description="DDD架构规则检查工具")
    parser.add_argument("module", nargs="?", help="要检查的模块名称")
    parser.add_argument("--all", action="store_true", help="检查所有模块")
    parser.add_argument("--cross-module", action="store_true", help="仅检查跨模块依赖边界 (ADR-016)")

    args = parser.parse_args()

    if not BACKEND_SRC.exists():
        print(f"[FAIL] 错误: 找不到后端源码目录: {BACKEND_SRC}")
        sys.exit(1)

    # 跨模块依赖门禁（独立模式：--cross-module 且无 --all / 无 module）
    if args.cross_module and not args.all and not args.module:
        cm = CrossModuleChecker()
        cm_issues, cm_warnings = cm.run()
        print(f"\n{'=' * 60}")
        print("检查完成: 跨模块")
        print(f"  [FAIL] 错误: {len(cm_issues)}")
        print(f"  [WARN]  警告: {len(cm_warnings)}")
        print(f"{'=' * 60}")
        if cm_issues:
            for i in cm_issues:
                print(f"  {i}")
        for w in cm_warnings:
            print(f"  {w}")
        sys.exit(1 if cm_issues else 0)

    # 确定要检查的模块
    if args.all:
        modules = [d for d in BACKEND_SRC.iterdir() if d.is_dir() and not d.name.startswith("_")]
    elif args.module:
        module_path = BACKEND_SRC / args.module
        if not module_path.exists():
            print(f"[FAIL] 错误: 找不到模块: {args.module}")
            sys.exit(1)
        modules = [module_path]
    else:
        print("用法:")
        print("  python scripts/architecture_check.py [module_name]")
        print("  python scripts/architecture_check.py --all")
        sys.exit(1)

    # 检查每个模块
    total_issues = 0
    total_warnings = 0

    for module_path in modules:
        checker = ArchitectureChecker(module_path)
        issues, warnings = checker.check()

        total_issues += len(issues)
        total_warnings += len(warnings)

        # 打印问题
        if issues:
            print(f"\n[FAIL] 发现 {len(issues)} 个错误:")
            for issue in issues:
                print(f"  {issue}")

        if warnings:
            print(f"\n[WARN]  发现 {len(warnings)} 个警告:")
            for warning in warnings:
                print(f"  {warning}")

        if not issues and not warnings:
            print("\n[OK] 架构检查通过!")

    # 跨模块依赖门禁（--all 时一并执行）
    if args.all:
        cm = CrossModuleChecker()
        cm_issues, cm_warnings = cm.run()
        total_issues += len(cm_issues)
        total_warnings += len(cm_warnings)
        for i in cm_issues:
            print(f"\n  {i}")
        for w in cm_warnings:
            print(f"\n  {w}")

    # 总结
    print(f"\n{'=' * 60}")
    print(f"检查完成: {len(modules)} 个模块")
    print(f"  [FAIL] 错误: {total_issues}")
    print(f"  [WARN]  警告: {total_warnings}")
    print(f"{'=' * 60}")

    # 返回退出码
    sys.exit(1 if total_issues > 0 else 0)


if __name__ == "__main__":
    main()
