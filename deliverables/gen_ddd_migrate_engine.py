"""DDD 迁移脚本：把顶层 vendored 引擎/爬虫包迁入 backend/src/apps/ 独立 engine app。

用法（作用于当前仓库，dry_run=True 仅报告不落盘）：
    python deliverables/gen_ddd_migrate_engine.py --apply
    python deliverables/gen_ddd_migrate_engine.py          # dry-run 默认

每包的命名空间替换约定（各包既有导入风格不同，独立配置）：
  - backtrader_engine : 全部以 `backend.backtrader_engine.` 完全限定 + 少量裸根 `backtrader_engine.` importlib 字符串
  - beef_crawler      : 全部以裸根 `beef_crawler.` / `import beef_crawler` 引用（顶层命名空间）
  - crawlers          : 全部以 `backend.crawlers.` 完全限定引用；目标 app 名 business_crawler

只重写 .py 源码里对旧命名空间的引用（import / importlib 字符串），不触碰其它文本。
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
BACKEND = REPO / "backend"


# 每包：旧物理名、旧命名空间前缀（用于模块路径识别）、目标 app 名、是否使用裸根引用
_PACKAGES = {
    # 完全限定式（backend.xxx）—— 替换 backend.xxx -> backend.src.apps.<app>；另处理少内裸根 importlib
    "backtrader_engine": {
        "app": "backtrader_engine",
        "prefixed": ["backend.backtrader_engine"],  # 字面前缀替换
        "bare": ["backtrader_engine"],  # 裸根（仅在后面跟 . 时替换为完整 app 前缀）
    },
    "beef_crawler": {
        "app": "beef_crawler",
        # beef_crawler 主要用裸根 `from beef_crawler.xxx` / `import beef_crawler`
        "prefixed": ["backend.beef_crawler"],
        "bare": ["beef_crawler"],
    },
    "crawlers": {
        "app": "business_crawler",  # crawlers 目标 app 名改名 business_crawler
        "prefixed": ["backend.crawlers"],
        "bare": [],  # crawlers 无裸根引用
    },
}

# 扫描根：整个仓库（除 .git/备份外），确保外部引用一并改写
_SCAN_ROOTS = [REPO]


def _py_files(roots) -> list[Path]:
    out: list[Path] = []
    for root in roots:
        for p in root.rglob("*.py"):
            if ".git" in p.parts or "__pycache__" in p.parts:
                continue
            # 跳过自身
            if p == Path(__file__):
                continue
            out.append(p)
    return out


def _bare_pattern(old):
    r"""裸根模块路径：`(?<![\w.])old\.` —— 前面不能是单词或点，防止二次前缀与误伤变量。"""
    return re.compile(r"(?<![\w.])\b" + re.escape(old) + r"(?=\.)")


def _apply_replacements(text: str, cfg: dict) -> tuple[str, int]:
    count = 0
    app = cfg["app"]
    new_full = f"backend.src.apps.{app}"
    # 1) 完全限定式：backend.old -> backend.src.apps.<app>
    for old_pre in cfg["prefixed"]:
        pat = re.compile(r"\b" + re.escape(old_pre) + r"\b")
        text, n = pat.subn(f"{new_full}", text)
        count += n
    # 2) 裸根式：old.xxx -> backend.src.apps.<app>.xxx（仅当后接 .）
    for bare in cfg["bare"]:
        pat = _bare_pattern(bare)
        text, n = pat.subn(f"{new_full}", text)
        count += n
    return text, count


def run(dry_run: bool) -> None:
    print(f"{'DRY-RUN' if dry_run else 'APPLY'}：扫描 {REPO}")
    files = _py_files(_SCAN_ROOTS)
    print(f"共 {len(files)} 个 .py 文件纳入扫描")
    total = 0
    touched = 0
    for p in files:
        try:
            text = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        orig = text
        for name, cfg in _PACKAGES.items():
            text, n = _apply_replacements(text, cfg)
            total += n
        if text != orig:
            touched += 1
            if not dry_run:
                p.write_text(text, encoding="utf-8")
    print(f"替换处数总计(含去重前): {total}，改动文件数: {touched}")
    if dry_run:
        print("\n（dry-run，未写入任何文件）")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="落盘（默认仅 dry-run）")
    args = ap.parse_args()
    run(dry_run=not args.apply)
