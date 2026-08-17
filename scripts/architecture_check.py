#!/usr/bin/env python3
"""
架构规则自动化检查工具
根据 docs/ARCHITECTURE_RULES.md 检查代码是否遵循DDD架构规范

用法:
    python scripts/architecture_check.py [module_name]
    python scripts/architecture_check.py --all
"""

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

    args = parser.parse_args()

    if not BACKEND_SRC.exists():
        print(f"[FAIL] 错误: 找不到后端源码目录: {BACKEND_SRC}")
        sys.exit(1)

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
