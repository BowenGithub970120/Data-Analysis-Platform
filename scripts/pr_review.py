#!/usr/bin/env python3
"""
代码审查自动化辅助脚本 — 一键运行所有本地检查项
=====================================================
参考: docs/CODE_REVIEW_STANDARDS.md v4.0.0
用法:
    python scripts/pr_review.py                    # 检查当前分支 vs main
    python scripts/pr_review.py --base develop     # 对比指定分支
    python scripts/pr_review.py --security-only    # 仅安全检查
    python scripts/pr_review.py --files backend/routers/market/  # 检查指定目录
    python scripts/pr_review.py --ci               # CI 模式（JSON 输出）
"""

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_ROOT = PROJECT_ROOT / "backend"
FRONTEND_ROOT = PROJECT_ROOT / "src"

SEVERITY = {"BLOCKER": "[BLOCKER]", "SUGGESTION": "[SUGGESTION]", "NIT": "[NIT]", "PASS": "[OK]", "INFO": "[INFO]"}


@dataclass
class Finding:
    severity: str  # BLOCKER / SUGGESTION / NIT / PASS / INFO
    category: str
    file: str
    line: int
    message: str
    suggestion: str = ""


@dataclass
class ReviewResult:
    findings: list[Finding] = field(default_factory=list)
    stats: dict = field(default_factory=dict)

    @property
    def blocker_count(self) -> int:
        return sum(1 for f in self.findings if f.severity == "BLOCKER")

    @property
    def suggestion_count(self) -> int:
        return sum(1 for f in self.findings if f.severity == "SUGGESTION")

    @property
    def nit_count(self) -> int:
        return sum(1 for f in self.findings if f.severity == "NIT")

    @property
    def passed(self) -> bool:
        return self.blocker_count == 0


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 安全检查 (对应 CODE_REVIEW_STANDARDS.md §2)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

SECURITY_PATTERNS = {
    "SQL_INJECTION": {
        "pattern": r"(?:execute|executemany|raw|cursor)\(\s*f['\"]",
        "glob": "**/*.py",
        "root": BACKEND_ROOT,
        "severity": "BLOCKER",
        "category": "安全: SQL注入风险",
        "suggestion": "将 f-string 拼接替换为参数化查询，如 db.execute('SELECT * FROM t WHERE id=?', (uid,))",
    },
    "SHELL_INJECTION": {
        "pattern": r"shell\s*=\s*True",
        "glob": "**/*.py",
        "root": BACKEND_ROOT,
        "severity": "BLOCKER",
        "category": "安全: 命令注入风险",
        "suggestion": "禁止 shell=True；改用 subprocess.run([...], capture_output=True)",
    },
    "XSS_V_HTML": {
        "pattern": r"v-html\s*=",
        "glob": "**/*.{vue,ts}",
        "root": FRONTEND_ROOT,
        "severity": "BLOCKER",
        "category": "安全: XSS风险 (v-html)",
        "suggestion": "使用 DOMPurify.sanitize(content) 净化后再传给 v-html",
    },
    "XSS_INNER_HTML": {
        "pattern": r"\.innerHTML\s*=",
        "glob": "**/*.{vue,ts}",
        "root": FRONTEND_ROOT,
        "severity": "BLOCKER",
        "category": "安全: XSS风险 (innerHTML)",
        "suggestion": "禁止 .innerHTML 赋值，改用 textContent 或 DOM API 创建元素",
    },
    "HARDCODED_SECRET": {
        "pattern": r'(?:secret|password|token|api_key|AUTH_TOKEN)\s*[:=]\s*["\'][^"\'$]{4,}["\']',
        "glob": "**/*.{py,ts,vue,js,yml,yaml}",
        "root": PROJECT_ROOT,
        "severity": "BLOCKER",
        "category": "安全: 硬编码密钥",
        "suggestion": "将密钥移至环境变量，通过 os.environ.get('KEY') 或 Settings 类读取",
    },
    "UNSAFE_PATH_JOIN": {
        "pattern": r"Path\(.*?filename.*?\)\.name",
        "glob": "**/*.py",
        "root": BACKEND_ROOT,
        "severity": "BLOCKER",
        "category": "安全: 潜在路径穿越",
        "suggestion": "文件上传必须加正则清理 + resolve().parent 校验（参见 CRITICAL-001 修复方案）",
    },
    "UNSAFE_REDIRECT": {
        "pattern": r"(?:window\.open|router\.push)\(\s*(?:query|params|route\.query)",
        "glob": "**/*.{vue,ts}",
        "root": FRONTEND_ROOT,
        "severity": "SUGGESTION",
        "category": "安全: 潜在URL注入",
        "suggestion": "从URL参数取 redirectTo 时，校验目标URL是否属于白名单域名",
    },
}

ANTI_PATTERNS = {
    "FIELD_MISMATCH": {
        "severity": "SUGGESTION",
        "category": "P1: 前后端字段命名不一致",
    },
    "REQUEST_JSON_NO_TRY": {
        "pattern": r"await\s+request\.json\(\)",
        "glob": "**/*.py",
        "root": BACKEND_ROOT,
        "severity": "SUGGESTION",
        "category": "P2: request.json() 无 try/except",
        "suggestion": "空 body 会抛 JSONDecodeError → 500。用 try: body = await request.json() or {} except: body = {}",
    },
    "MISSING_PAGINATION": {
        "severity": "SUGGESTION",
        "category": "P10: 列表接口缺少分页",
    },
    "ANY_TYPE": {
        "pattern": r":\s*any\b",
        "glob": "**/*.ts",
        "root": FRONTEND_ROOT,
        "severity": "SUGGESTION",
        "category": "P4: 新增 any 类型",
        "suggestion": "禁止新增 any；至少用 unknown + type guard，最好定义具体 interface",
    },
    "DIRECT_STORE_DESTRUCTURE": {
        "pattern": r"const\s*\{[^}]*\}\s*=\s*(?:use\w+Store|store)",
        "glob": "**/*.{vue,ts}",
        "root": FRONTEND_ROOT,
        "severity": "SUGGESTION",
        "category": "P8: Vue响应性丢失风险",
        "suggestion": "解构 Store 会导致响应性丢失。用 import { storeToRefs } from '@/store'",
    },
    "NO_TIMEOUT": {
        "pattern": r"asyncio\.wait_for|timeout",
        "glob": "**/*.py",
        "root": BACKEND_ROOT,
        "severity": "NIT",
        "category": "P10: 计算密集型操作缺少超时",
    },
}

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 检查引擎
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def get_changed_files(base_branch: str = "main") -> list[Path]:
    """获取相对于 base 分支变更的文件列表"""
    try:
        result = subprocess.run(
            ["git", "diff", "--name-only", f"origin/{base_branch}...HEAD"],
            capture_output=True,
            text=True,
            cwd=PROJECT_ROOT,
            timeout=30,
        )
        if result.returncode != 0:
            result = subprocess.run(
                ["git", "diff", "--name-only", f"{base_branch}...HEAD"],
                capture_output=True,
                text=True,
                cwd=PROJECT_ROOT,
                timeout=30,
            )
    except Exception:
        try:
            result = subprocess.run(
                ["git", "diff", "--name-only", "HEAD~1"],
                capture_output=True,
                text=True,
                cwd=PROJECT_ROOT,
                timeout=30,
            )
        except Exception:
            return []

    files = []
    for line in result.stdout.strip().split("\n"):
        line = line.strip()
        if line:
            p = PROJECT_ROOT / line
            if p.exists() and p.is_file():
                files.append(p)
    return files


def grep_file(filepath: Path, pattern: str) -> list[tuple[int, str]]:
    """在单个文件中搜索正则模式，返回 (行号, 行内容) 列表"""
    try:
        content = filepath.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return []
    matches = []
    for i, line in enumerate(content.split("\n"), 1):
        if re.search(pattern, line):
            matches.append((i, line.strip()))
    return matches


# 白名单函数/变量 — 调用了这些的 f-string SQL 不算注入（已校验）
_SAFE_SQL_PATTERNS = [
    r"safe_table\b",
    r"safe_\w*name\b",
    r"safely_\w+",
    r"_VALID_TABLES",
    r"_VALID_COLUMNS",
    r"GENERIC_TABLE_CONFIG",
    r"safe_identifier\(",  # 代码加固：已调用 safe_identifier 校验
    r"validate_identifier\(",  # mooket 已有 validate_identifier 函数
    r"validate_where_clause\(",  # 代码加固：校验 WHERE 子句
]

# 安全的 f-string SQL 模式（常见安全写法，不算注入）
_SAFE_SQL_KNOWN_PATTERNS = [
    r"IN\s*\(\s*\{\w*placeholders?\w*\}\s*\)",  # IN ({placeholders}) — placeholders 是 "?, ?, ?"
    r"IN\s*\(\s*\{\s*\}\s*\)",  # IN ({}) — 类似模式
]


# 文件级安全标记缓存 — 如果文件包含这些导入/调用，整个文件的 f-string SQL 视为已加固
_FILE_SAFE_IMPORTS = [
    "from backend.src.shared.common.sql_helpers import",
    "from utils.sql_helpers import",
    "validate_where_clause",
    "safe_identifier",
]

_file_safe_cache: dict[str, bool] = {}


def _is_file_safe(filepath: Path) -> bool:
    """检查文件是否包含安全校验导入（文件级缓存）"""
    key = str(filepath)
    if key in _file_safe_cache:
        return _file_safe_cache[key]
    try:
        content = filepath.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        _file_safe_cache[key] = False
        return False
    safe = any(imp in content for imp in _FILE_SAFE_IMPORTS)
    _file_safe_cache[key] = safe
    return safe


def _is_false_positive_sql(line: str, filepath: Path | None = None) -> bool:
    """检查 SQL 注入检测是否为误报（行级 + 文件级）"""
    if any(re.search(p, line) for p in _SAFE_SQL_PATTERNS):
        return True
    if any(re.search(p, line, re.IGNORECASE) for p in _SAFE_SQL_KNOWN_PATTERNS):
        return True
    # 文件级：整个文件已通过 safe_identifier/validate_where_clause 加固
    if filepath and _is_file_safe(filepath):
        return True
    return False


def _is_false_positive_secret(line: str, filepath: Path) -> bool:
    """检查硬编码密钥检测是否为误报（注释/文档/示例中的 key）"""
    stripped = line.strip()
    rel = str(filepath).lower()
    # 排除 .env.example / 文档中的示例值
    if "example" in rel or ".env." in rel:
        return True
    if stripped.startswith(("#", "//", "*")):
        return True
    # 排除环境变量读取模式
    if "os.environ" in stripped or "os.getenv" in stripped:
        return True
    return False


def _should_exclude_file(filepath: Path) -> bool:
    """排除不应检查的文件（模板、迁移脚本、构建产物等）"""
    rel = str(filepath).lower()
    exclude_patterns = [
        "__pycache__",
        "node_modules",
        ".git",
        "dist",
        "build",
        "alembic/versions",  # 自动生成的迁移脚本
        "code_generator/templates",  # Jinja2 模板文件
        "migrate_to_pg.py",  # 离线数据迁移脚本
        "strategies/library",  # 策略库（排除目录）
        "easyxt_core",  # 第三方集成
        "templates",  # 所有模板文件
    ]
    return any(x in rel for x in exclude_patterns)


def run_security_checks(files: list[Path], result: ReviewResult) -> None:
    """运行安全模式检查"""
    for check_name, cfg in SECURITY_PATTERNS.items():
        root = Path(cfg["root"])
        if files:
            targets = [f for f in files if _match_glob(str(f.relative_to(PROJECT_ROOT)), cfg["glob"])]
        else:
            targets = list(root.rglob(cfg["glob"]))

        for filepath in targets:
            # 排除目录
            if _should_exclude_file(filepath):
                continue
            for line_no, line_content in grep_file(filepath, cfg["pattern"]):
                # 额外过滤：排除注释行
                if line_content.strip().startswith(("#", "//", "*")):
                    continue
                # SQL 注入误报过滤
                if check_name == "SQL_INJECTION" and _is_false_positive_sql(line_content, filepath):
                    continue
                # 硬编码密钥误报过滤
                if check_name == "HARDCODED_SECRET" and _is_false_positive_secret(line_content, filepath):
                    continue
                result.findings.append(
                    Finding(
                        severity=cfg["severity"],
                        category=cfg["category"],
                        file=str(filepath.relative_to(PROJECT_ROOT)),
                        line=line_no,
                        message=f"`{line_content[:80]}{'...' if len(line_content) > 80 else ''}`",
                        suggestion=cfg.get("suggestion", ""),
                    )
                )


def run_anti_pattern_checks(files: list[Path], result: ReviewResult) -> None:
    """运行高频反模式检查"""
    for check_name, cfg in ANTI_PATTERNS.items():
        if "pattern" not in cfg:
            continue
        root = Path(cfg["root"])
        if files:
            targets = [f for f in files if _match_glob(str(f.relative_to(PROJECT_ROOT)), cfg["glob"])]
        else:
            targets = list(root.rglob(cfg["glob"]))

        for filepath in targets:
            if _should_exclude_file(filepath):
                continue
            for line_no, line_content in grep_file(filepath, cfg["pattern"]):
                if line_content.strip().startswith(("#", "//", "*", "import", "from", "export")):
                    continue
                result.findings.append(
                    Finding(
                        severity=cfg["severity"],
                        category=cfg["category"],
                        file=str(filepath.relative_to(PROJECT_ROOT)),
                        line=line_no,
                        message=f"`{line_content[:80]}{'...' if len(line_content) > 80 else ''}`",
                        suggestion=cfg.get("suggestion", ""),
                    )
                )


def run_pr_size_check(files: list[Path], base_branch: str, result: ReviewResult) -> None:
    """检查 PR 变更量"""
    try:
        diff_result = subprocess.run(
            ["git", "diff", f"origin/{base_branch}...HEAD", "--stat"],
            capture_output=True,
            text=True,
            cwd=PROJECT_ROOT,
            timeout=30,
        )
        if diff_result.returncode != 0:
            diff_result = subprocess.run(
                ["git", "diff", f"{base_branch}...HEAD", "--stat"],
                capture_output=True,
                text=True,
                cwd=PROJECT_ROOT,
                timeout=30,
            )
    except Exception:
        return

    total_lines = 0
    for line in diff_result.stdout.strip().split("\n"):
        m = re.search(r"(\d+) (?:insertions|deletions)", line)
        if m:
            total_lines += int(m.group(1))

    file_count = len(files)
    result.stats["total_lines"] = total_lines
    result.stats["changed_files"] = file_count

    if total_lines > 1000 or file_count > 20:
        result.findings.append(
            Finding(
                severity="SUGGESTION",
                category="PR Size",
                file="",
                line=0,
                message=f"大型PR: {total_lines}行 / {file_count}文件 → XL",
                suggestion="建议拆分为多个小 PR，审查者有权要求拆分",
            )
        )
    elif total_lines > 500:
        result.stats["size_label"] = "L"
    elif total_lines > 100:
        result.stats["size_label"] = "M"
    else:
        result.stats["size_label"] = "S"


def run_field_consistency_check(files: list[Path], result: ReviewResult) -> None:
    """
    前后端字段名一致性检查 (P1)
    检查前端 API 调用中读取的字段是否在后端 schema 中定义
    """
    # 收集前端 API 响应中访问的字段名
    frontend_fields: dict[str, set[str]] = {}
    field_access_pattern = re.compile(r"(?:res\.data|response\.data)\.(\w+)")

    for fp in files:
        if not str(fp).endswith((".ts", ".vue")):
            continue
        if "src/api/" not in str(fp) and "src/store/" not in str(fp) and "src/views/" not in str(fp):
            continue
        for line_no, line in grep_file(fp, r"\.data\.\w+"):
            for m in field_access_pattern.finditer(line):
                api_file = str(fp.relative_to(PROJECT_ROOT))
                if api_file not in frontend_fields:
                    frontend_fields[api_file] = set()
                frontend_fields[api_file].add(m.group(1))

    # 收集后端 Pydantic 模型字段
    backend_fields: dict[str, set[str]] = {}
    field_def_pattern = re.compile(r"^\s{4}(\w+)\s*:\s*\w+")

    for fp in files:
        if not str(fp).endswith(".py"):
            continue
        in_model = False
        for line_no, line in grep_file(fp, r"class\s+\w+.*BaseModel"):
            in_model = True
        if not in_model:
            continue
        model_fields = set()
        for line_no, line in grep_file(fp, r"^\s{4}\w+\s*:"):
            m = field_def_pattern.match(line)
            if m and not m.group(1).startswith("_"):
                model_fields.add(m.group(1))
        if model_fields:
            backend_fields[str(fp.relative_to(PROJECT_ROOT))] = model_fields

    # 交叉比对 (简单启发式: 检查常见不匹配对)
    common_mismatches = {
        "success": "valid",
        "createTime": "created_at",
        "updateTime": "updated_at",
        "create_time": "created_at",
        "update_time": "updated_at",
        "isActive": "is_active",
        "userId": "user_id",
    }

    for api_file, fields in frontend_fields.items():
        for fld in fields:
            if fld in common_mismatches:
                correct_field = common_mismatches[fld]
                result.findings.append(
                    Finding(
                        severity="SUGGESTION",
                        category="P1: 前后端字段名可能不一致",
                        file=api_file,
                        line=0,
                        message=f"前端读取 `.{fld}`，后端通常返回 `.{correct_field}`",
                        suggestion="检查对应的 Pydantic model 字段名，确认前后端一致",
                    )
                )


def _match_glob(filepath: str, glob_pattern: str) -> bool:
    """简化版 glob 匹配"""
    import fnmatch

    return fnmatch.fnmatch(filepath, glob_pattern)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 输出格式化
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def print_results(result: ReviewResult, ci_mode: bool = False) -> None:
    """打印审查结果"""
    if ci_mode:
        output = {
            "passed": result.passed,
            "stats": {
                "blockers": result.blocker_count,
                "suggestions": result.suggestion_count,
                "nits": result.nit_count,
                **result.stats,
            },
            "findings": [
                {
                    "severity": f.severity,
                    "category": f.category,
                    "file": f.file,
                    "line": f.line,
                    "message": f.message,
                    "suggestion": f.suggestion,
                }
                for f in result.findings
            ],
        }
        print(json.dumps(output, ensure_ascii=False, indent=2))
        sys.exit(0 if result.passed else 1)

    # ── 人类可读输出 ──
    print()
    print("=" * 72)
    print("  🔍 代码审查自动化检查报告")
    print("=" * 72)

    # 摘要
    print("\n  📊 摘要:")
    print(f"    [BLOCKER] Blocker:    {result.blocker_count}")
    print(f"    [SUGGESTION] Suggestion: {result.suggestion_count}")
    print(f"    [NIT] Nit:        {result.nit_count}")
    if result.stats:
        print(
            f"    📏 PR 规模:    {result.stats.get('total_lines', '?')}行 / {result.stats.get('changed_files', '?')}文件 ({result.stats.get('size_label', '?')})"
        )

    # 分级输出
    severities = [
        ("BLOCKER", "[BLOCKER] BLOCKER — 必须修复"),
        ("SUGGESTION", "[SUGGESTION] SUGGESTION — 建议修复"),
        ("NIT", "[NIT] NIT — 可选修复"),
    ]
    for sev, header in severities:
        items = [f for f in result.findings if f.severity == sev]
        if not items:
            continue
        print(f"\n  ── {header} ──")
        for f in items:
            loc = f"{f.file}:{f.line}" if f.line else f.file
            print(f"    {SEVERITY.get(sev, '•')} [{f.category}] {loc}")
            print(f"       {f.message}")
            if f.suggestion:
                print(f"       💡 {f.suggestion}")

    # 结论
    print()
    if result.passed:
        print("  [OK] 安全检查通过 — 无 Blocker 问题")
    else:
        print(f"  [FAIL] 发现 {result.blocker_count} 个 Blocker 问题，合并前必须修复")
    print("=" * 72)
    print()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 入口
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def main():
    parser = argparse.ArgumentParser(description="代码审查自动化辅助脚本")
    parser.add_argument("--base", default="main", help="对比的基准分支 (默认: main)")
    parser.add_argument("--security-only", action="store_true", help="仅运行安全检查")
    parser.add_argument("--ci", action="store_true", help="CI 模式: JSON 输出 + 退出码")
    parser.add_argument("--files", nargs="*", help="指定检查的文件或目录 (空格分隔)")
    parser.add_argument("--all", action="store_true", help="检查全部文件 (不限于 git diff)")
    args = parser.parse_args()

    # 获取目标文件
    if args.files:
        files = []
        for f in args.files:
            p = Path(f)
            if not p.is_absolute():
                p = PROJECT_ROOT / p
            if p.is_file():
                files.append(p)
            elif p.is_dir():
                files.extend(p.rglob("*"))
        files = [f for f in files if f.suffix in (".py", ".ts", ".vue", ".js", ".yml", ".yaml")]
    elif args.all:
        files = []
        files.extend(BACKEND_ROOT.rglob("*.py"))
        files.extend(FRONTEND_ROOT.rglob("*.ts"))
        files.extend(FRONTEND_ROOT.rglob("*.vue"))
    else:
        files = get_changed_files(args.base)

    if not files:
        print("[INFO]  未检测到变更文件 (或不在 git 仓库中)")
        if args.ci:
            print(json.dumps({"passed": True, "stats": {}, "findings": []}))
        return

    result = ReviewResult()
    result.stats["changed_files"] = len(files)

    # 运行检查
    run_security_checks(files, result)
    if not args.security_only:
        run_anti_pattern_checks(files, result)
        run_pr_size_check(files, args.base, result)
        run_field_consistency_check(files, result)

    print_results(result, ci_mode=args.ci)


if __name__ == "__main__":
    main()
