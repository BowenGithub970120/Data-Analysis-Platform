#!/usr/bin/env python3
"""
架构分层依赖门禁 —— import 扫描器
=====================================

基于 AST 的静态 import 扫描，按规则配置检查 DDD 分层依赖违规。

用法:
    python backend/scripts/check_architecture.py              # 全量检查
    python backend/scripts/check_architecture.py --summary    # 只显示汇总
    python backend/scripts/check_architecture.py --rule DOM-001  # 只检查某条规则
    python backend/scripts/check_architecture.py --json       # 输出 JSON 结果

规则配置: backend/.arch_rules.json
退出码: 0 = 无严重违规; 1 = 存在 critical 级违规
"""

from __future__ import annotations

import argparse
import ast
import fnmatch
import json
import os
import re
import sys
from pathlib import Path

# ── 路径常量 ──────────────────────────────────────────────────────────────────
SCRIPT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = SCRIPT_DIR.parent
REPO_ROOT = BACKEND_DIR.parent
RULES_FILE = BACKEND_DIR / ".arch_rules.json"
SCAN_ROOT = BACKEND_DIR / "src" / "apps"

SEVERITY_ORDER = {"critical": 0, "major": 1, "minor": 2}
SEVERITY_LABEL = {
    "critical": "严重",
    "major": "重要",
    "minor": "一般",
}

# ── 工具函数 ──────────────────────────────────────────────────────────────────


def load_rules() -> dict:
    if not RULES_FILE.exists():
        print(f"[错误] 找不到规则配置文件: {RULES_FILE}", file=sys.stderr)
        sys.exit(2)
    with open(RULES_FILE, encoding="utf-8") as f:
        return json.load(f)


def iter_py_files(root: Path, skip_dirs: list[str]) -> list[Path]:
    """递归收集所有 .py 文件"""
    result = []
    skip = set(skip_dirs)
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in skip and not d.startswith(".")]
        for f in fn:
            if f.endswith(".py"):
                result.append(Path(dp) / f)
    return result


def rel_path(p: Path) -> str:
    """返回相对 backend/src/apps 的路径"""
    try:
        return p.relative_to(SCAN_ROOT).as_posix()
    except ValueError:
        return p.relative_to(REPO_ROOT).as_posix()


def _expand_braces(pattern: str) -> list[str]:
    """展开 {a,b,c} 为多个模式。支持单层展开。"""
    m = re.search(r"\{([^}]+)\}", pattern)
    if not m:
        return [pattern]
    alternatives = m.group(1).split(",")
    prefix = pattern[: m.start()]
    suffix = pattern[m.end() :]
    return [prefix + alt + suffix for alt in alternatives]


def _match_single_pattern(rel: str, pattern: str) -> bool:
    """匹配单个 glob 模式（支持 ** 多级通配）"""
    if "**" in pattern:
        parts = pattern.split("**")
        if len(parts) == 2:
            prefix, suffix = parts
            if fnmatch.fnmatch(rel, prefix + "*" + suffix):
                return True
            # 检查多级目录：前缀段 + ** + 后缀段
            prefix_parts = [p for p in prefix.strip("/").split("/") if p]
            suffix_parts = [p for p in suffix.strip("/").split("/") if p]
            rel_parts = rel.split("/")
            if len(rel_parts) >= len(prefix_parts) + len(suffix_parts):
                if all(fnmatch.fnmatch(rel_parts[i], prefix_parts[i]) for i in range(len(prefix_parts))):
                    if all(
                        fnmatch.fnmatch(rel_parts[-len(suffix_parts) + i], suffix_parts[i])
                        for i in range(len(suffix_parts))
                    ):
                        return True
        return False
    return fnmatch.fnmatch(rel, pattern)


def match_source_pattern(rel: str, pattern: str) -> bool:
    """用 glob 风格匹配文件路径，支持 ** 和 {a,b} 展开。"""
    return any(_match_single_pattern(rel, expanded) for expanded in _expand_braces(pattern))


def extract_imports(file_path: Path) -> list[tuple[int, str]]:
    """从 Python 文件中提取所有 import，返回 (行号, 模块路径) 列表"""
    try:
        with open(file_path, encoding="utf-8", errors="ignore") as f:
            tree = ast.parse(f.read(), filename=str(file_path))
    except (SyntaxError, UnicodeDecodeError):
        return []

    imports: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if mod:
                imports.append((node.lineno, mod))
        elif isinstance(node, ast.Import):
            for alias in node.names:
                imports.append((node.lineno, alias.name))
    return imports


def extract_source_lines(file_path: Path) -> list[tuple[int, str]]:
    """读取文件所有行，用于模式匹配（非 import 的场景如 os.getenv）"""
    try:
        with open(file_path, encoding="utf-8", errors="ignore") as f:
            lines = f.readlines()
        return [(i + 1, line.rstrip("\n")) for i, line in enumerate(lines)]
    except (OSError, UnicodeDecodeError):
        return []


def get_app_name(rel: str) -> str | None:
    """从相对路径中提取 app 名称"""
    parts = rel.split("/")
    if parts:
        return parts[0]
    return None


def get_layer(rel: str) -> str | None:
    """从相对路径中提取层级目录名"""
    parts = rel.split("/")
    for p in parts[1:]:  # 跳过 app 名
        if p in ("domain", "application", "infrastructure", "api", "interfaces"):
            return p
    return None


# ── 规则检查器 ────────────────────────────────────────────────────────────────


class Violation:
    def __init__(self, rule_id: str, rule_name: str, severity: str, file: str, line: int, detail: str):
        self.rule_id = rule_id
        self.rule_name = rule_name
        self.severity = severity
        self.file = file
        self.line = line
        self.detail = detail

    def to_dict(self) -> dict:
        return {
            "rule_id": self.rule_id,
            "rule_name": self.rule_name,
            "severity": self.severity,
            "file": self.file,
            "line": self.line,
            "detail": self.detail,
        }


class ArchitectureRuleChecker:
    def __init__(self, rules_config: dict):
        self.rules = rules_config.get("rules", [])
        self.skip_dirs = rules_config.get("skip_dirs", ["__pycache__", "tests"])
        self.violations: list[Violation] = []

    def run(self, rule_filter: str | None = None) -> list[Violation]:
        files = iter_py_files(SCAN_ROOT, self.skip_dirs)
        rules = self.rules
        if rule_filter:
            rules = [r for r in rules if r["id"] == rule_filter]
            if not rules:
                print(f"[警告] 未找到规则: {rule_filter}", file=sys.stderr)

        for rule in rules:
            self._check_rule(rule, files)

        # 按严重程度排序
        self.violations.sort(key=lambda v: (SEVERITY_ORDER.get(v.severity, 9), v.file, v.line))
        return self.violations

    def _check_rule(self, rule: dict, files: list[Path]) -> None:
        rule_id = rule["id"]
        source_pattern = rule.get("source_pattern", "")

        # 过滤匹配 source_pattern 的文件
        target_files = []
        for f in files:
            rel = rel_path(f)
            if match_source_pattern(rel, source_pattern):
                target_files.append((f, rel))

        # CROSS-001: 跨模块 infrastructure 直连
        if rule_id == "CROSS-001":
            self._check_cross_infra(rule, target_files)
            return

        # DOM-001 / API-001 / REV-001: import 模式检查
        if "forbidden_imports" in rule or "forbidden_import_patterns" in rule or "forbidden_module_keywords" in rule:
            self._check_import_patterns(rule, target_files)

        # CFG-001: 源码模式检查（os.getenv 等）
        if "forbidden_patterns" in rule:
            self._check_source_patterns(rule, target_files)

    def _check_import_patterns(self, rule: dict, target_files: list[tuple[Path, str]]) -> None:
        rule_id = rule["id"]
        rule_name = rule["name"]
        severity = rule.get("severity", "major")
        forbidden_imports = set(rule.get("forbidden_imports", []))
        forbidden_patterns = [re.compile(p) for p in rule.get("forbidden_import_patterns", [])]
        forbidden_keywords = rule.get("forbidden_module_keywords", [])
        allowlist = rule.get("allowlist", [])

        for f, rel in target_files:
            imports = extract_imports(f)
            for lineno, mod in imports:
                # 检查 allowlist（精确前缀匹配）
                skipped = False
                for allow in allowlist:
                    # 支持通配符 *
                    if "*" in allow:
                        if fnmatch.fnmatch(mod, allow):
                            skipped = True
                            break
                    elif mod.startswith(allow):
                        skipped = True
                        break
                if skipped:
                    continue

                # 检查精确匹配
                if mod in forbidden_imports:
                    self.violations.append(Violation(rule_id, rule_name, severity, rel, lineno, f"禁止导入: {mod}"))
                    continue

                # 检查正则模式
                matched_pattern = None
                for pat in forbidden_patterns:
                    if pat.search(mod):
                        matched_pattern = pat.pattern
                        break
                if matched_pattern:
                    self.violations.append(
                        Violation(
                            rule_id, rule_name, severity, rel, lineno, f"禁止导入: {mod} (匹配模式: {matched_pattern})"
                        )
                    )
                    continue

                # 检查模块关键字（用于 api 层不能 import infrastructure 等粗粒度检查）
                if forbidden_keywords:
                    mod_lower = mod.lower()
                    for kw in forbidden_keywords:
                        # 只在 backend.src.apps.* 内部的 import 才检查
                        if mod.startswith("backend.src.apps.") and kw in mod_lower:
                            # 排除 allowlist 中已豁免的
                            self.violations.append(
                                Violation(
                                    rule_id, rule_name, severity, rel, lineno, f"禁止直接引用 infrastructure 层: {mod}"
                                )
                            )
                            break

    def _check_cross_infra(self, rule: dict, target_files: list[tuple[Path, str]]) -> None:
        rule_id = rule["id"]
        rule_name = rule["name"]
        severity = rule.get("severity", "major")

        for f, rel in target_files:
            from_app = get_app_name(rel)
            if not from_app:
                continue
            imports = extract_imports(f)
            for lineno, mod in imports:
                if not mod.startswith("backend.src.apps."):
                    continue
                parts = mod.split(".")
                if len(parts) < 5:
                    continue
                to_app = parts[3]
                to_layer = parts[4] if len(parts) > 4 else ""
                if to_app == from_app:
                    continue
                if to_layer == "infrastructure":
                    self.violations.append(
                        Violation(
                            rule_id,
                            rule_name,
                            severity,
                            rel,
                            lineno,
                            f"跨模块 infrastructure 直连: {from_app} → {to_app}.infrastructure ({mod})",
                        )
                    )

    def _check_source_patterns(self, rule: dict, target_files: list[tuple[Path, str]]) -> None:
        rule_id = rule["id"]
        rule_name = rule["name"]
        severity = rule.get("severity", "major")
        patterns = [re.compile(p) for p in rule.get("forbidden_patterns", [])]

        for f, rel in target_files:
            # settings / config 定义文件本身豁免
            if f.stem in ("settings", "config", "environment"):
                continue
            if "settings.py" in f.name or "config.py" in f.name:
                continue

            lines = extract_source_lines(f)
            for lineno, line in lines:
                stripped = line.strip()
                # 跳过注释行
                if stripped.startswith("#"):
                    continue
                for pat in patterns:
                    if pat.search(line):
                        self.violations.append(
                            Violation(
                                rule_id, rule_name, severity, rel, lineno, f"命中模式: {pat.pattern} → {stripped[:80]}"
                            )
                        )
                        break


# ── 输出格式化 ────────────────────────────────────────────────────────────────


def print_report(violations: list[Violation], summary_only: bool = False) -> None:
    # 按规则分组统计
    by_rule: dict[str, list[Violation]] = {}
    by_severity: dict[str, int] = {"critical": 0, "major": 0, "minor": 0}

    for v in violations:
        by_rule.setdefault(v.rule_id + " " + v.rule_name, []).append(v)
        by_severity[v.severity] = by_severity.get(v.severity, 0) + 1

    print()
    print("=" * 70)
    print("  架构分层依赖门禁报告")
    print("=" * 70)
    print(f"  扫描目录: {SCAN_ROOT.relative_to(REPO_ROOT).as_posix()}")
    print(f"  规则文件: {RULES_FILE.relative_to(REPO_ROOT).as_posix()}")
    print(f"  违规总数: {len(violations)}")
    print(f"    严重 (critical): {by_severity['critical']}")
    print(f"    重要 (major):    {by_severity['major']}")
    print(f"    一般 (minor):    {by_severity['minor']}")
    print("=" * 70)

    if summary_only:
        return

    if not violations:
        print()
        print("  ✅ 未发现架构违规！")
        print()
        return

    # 按严重程度分组输出
    for sev in ("critical", "major", "minor"):
        sev_violations = [v for v in violations if v.severity == sev]
        if not sev_violations:
            continue

        print()
        print(f"  [{SEVERITY_LABEL[sev].upper()}] {sev.upper()} 级违规 ({len(sev_violations)} 处)")
        print("  " + "-" * 68)

        # 按规则分组
        sev_by_rule: dict[str, list[Violation]] = {}
        for v in sev_violations:
            key = f"{v.rule_id}  {v.rule_name}"
            sev_by_rule.setdefault(key, []).append(v)

        for rule_key, vs in sev_by_rule.items():
            print(f"  ▶ {rule_key}  ({len(vs)} 处)")
            # 最多显示 15 个文件，超出省略
            for v in vs[:15]:
                print(f"      {v.file}:{v.line}")
                print(f"        ↳ {v.detail}")
            if len(vs) > 15:
                print(f"      ... 还有 {len(vs) - 15} 处省略")
            print()


def output_json(violations: list[Violation]) -> None:
    result = {
        "total": len(violations),
        "by_severity": {
            "critical": sum(1 for v in violations if v.severity == "critical"),
            "major": sum(1 for v in violations if v.severity == "major"),
            "minor": sum(1 for v in violations if v.severity == "minor"),
        },
        "violations": [v.to_dict() for v in violations],
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))


# ── 主函数 ────────────────────────────────────────────────────────────────────


BASELINE_FILE = Path(__file__).parent / "architecture_rules_baseline.json"


def _fingerprint(v: Violation) -> str:
    """违规指纹：规则 + 文件 + 描述（**不含行号**，行号会随无关改动漂移）。"""
    return f"{getattr(v, 'rule', '')}|{v.file}|{getattr(v, 'message', '')}"


def load_baseline() -> set[str]:
    if not BASELINE_FILE.is_file():
        return set()
    try:
        data = json.loads(BASELINE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return set()
    return {str(x) for x in data.get("entries", [])}


def write_baseline(violations: list[Violation], note: str) -> None:
    entries = sorted({_fingerprint(v) for v in violations})
    BASELINE_FILE.write_text(
        json.dumps(
            {
                "note": note,
                "count": len(entries),
                "entries": entries,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="架构分层依赖门禁 —— import 扫描器",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--summary", action="store_true", help="只显示汇总，不列具体违规")
    parser.add_argument("--rule", metavar="ID", help="只检查指定规则 ID")
    parser.add_argument("--json", action="store_true", help="以 JSON 格式输出结果")
    parser.add_argument(
        "--strict", action="store_true", help="任何级别的违规都返回非 0 退出码（默认只有 critical 级阻断）"
    )
    parser.add_argument(
        "--gate",
        action="store_true",
        help="门禁模式：基线内的存量违规只报告不阻断，**新增违规**才返回非 0（接入 pre-commit 用）",
    )
    parser.add_argument(
        "--write-baseline",
        action="store_true",
        help="把当前违规冻结为基线（一次性动作；基线只应随修复而收缩，不可新增）",
    )
    args = parser.parse_args()

    if not SCAN_ROOT.exists():
        print(f"[错误] 扫描目录不存在: {SCAN_ROOT}", file=sys.stderr)
        return 2

    config = load_rules()
    checker = ArchitectureRuleChecker(config)
    violations = checker.run(rule_filter=args.rule)

    if args.write_baseline:
        write_baseline(
            violations,
            "存量豁免：2026-12-30 接入 pre-commit 时的存量违规。基线内的条目只报告不阻断；"
            "新增违规必须阻断。基线应随逐批修复而收缩，不可新增。",
        )
        print(f"[baseline] 已冻结 {len(violations)} 条存量违规 → {BASELINE_FILE}")
        return 0

    if args.gate:
        baseline = load_baseline()
        fresh = [v for v in violations if _fingerprint(v) not in baseline]
        if args.json:
            output_json(violations)
        else:
            print_report(violations, summary_only=args.summary)
        if fresh:
            print(f"\n❌ 分层门禁：新增 {len(fresh)} 条违规（基线 {len(baseline)} 条存量豁免）")
            for v in fresh[:20]:
                print(f"  - [{getattr(v, 'severity', '')}] {v.file}:{v.line} {getattr(v, 'rule', '')}")
                print(f"    {getattr(v, 'message', '')}")
            return 1
        print(f"\n✅ 分层门禁：无新增违规（基线 {len(baseline)} 条存量豁免）")
        return 0

    if args.json:
        output_json(violations)
    else:
        print_report(violations, summary_only=args.summary)

    # 退出码
    if args.strict:
        return 1 if violations else 0
    else:
        critical_count = sum(1 for v in violations if v.severity == "critical")
        return 1 if critical_count > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
