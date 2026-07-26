#!/usr/bin/env python3
"""
print → logging 批量替换脚本
============================
用法:
  python scripts/replace_print_with_logging.py --dry-run              # 预览
  python scripts/replace_print_with_logging.py                        # 执行替换
  python scripts/replace_print_with_logging.py --file backend/xxx.py  # 单文件

策略:
  1. 为每个文件自动添加 `import logging; logger = logging.getLogger(__name__)`（若缺失）
  2. 将 print(f"...") / print("...") 替换为 logger.info(...)
  3. 将 print(f"错误...") / print(f"失败...") 替换为 logger.warning(...)
  4. 保留注释中的 print（不替换）
  5. 跳过 tests/、library/、alembic/、__pycache__/
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

# 匹配 print 调用的正则（排除注释行和已注释的 print）
PRINT_RE = re.compile(r'^(\s*)(print\()(.+)$', re.MULTILINE)

# 需要添加 logger 的文件中检测是否已有 logger
LOGGER_IMPORT_RE = re.compile(r'^import logging|^from logging')
LOGGER_DEF_RE = re.compile(r'^\s*logger\s*=\s*logging\.getLogger')

# 错误/警告关键词 → 使用 warning 级别
WARNING_KEYWORDS = ['错误', '失败', '异常', '警告', 'error', 'fail', 'warn', 'Error', 'FAIL']


def _has_logger(content: str) -> bool:
    return bool(LOGGER_IMPORT_RE.search(content)) and bool(LOGGER_DEF_RE.search(content))


def _choose_level(line: str) -> str:
    """根据 print 内容判断日志级别。"""
    for kw in WARNING_KEYWORDS:
        if kw in line:
            return 'warning'
    return 'info'


def _replace_print_with_logger(line: str, indent: str) -> str:
    """将 print(...) 替换为 logger.xxx(...)。"""
    level = _choose_level(line)
    # 处理 print(f"...") / print("...") 格式
    result = re.sub(r'^print\(', f'logger.{level}(', line.strip())
    return f"{indent}{result}"


def process_file(filepath: Path, dry_run: bool = False) -> tuple[int, int]:
    """
    处理单个文件。
    返回 (替换的 print 数量, 跳过的 print 数量)。
    """
    try:
        content = filepath.read_text(encoding='utf-8')
    except Exception:
        return (0, 0)

    original_lines = content.split('\n')
    has_logger = _has_logger(content)

    replaced = 0
    skipped = 0
    new_lines = []

    for line in original_lines:
        stripped = line.strip()
        # 跳过注释行中的 print
        if stripped.startswith('#'):
            new_lines.append(line)
            continue

        m = PRINT_RE.match(line)
        if not m:
            new_lines.append(line)
            continue

        indent = m.group(1)
        print_call = m.group(2) + m.group(3)

        # 跳过已经改好的 logger.xxx()
        if 'logger.' in print_call[:10]:
            new_lines.append(line)
            skipped += 1
            continue

        # 替换
        new_line = _replace_print_with_logger(line, indent)
        new_lines.append(new_line)
        replaced += 1

    if replaced == 0:
        return (0, 0)

    # 若文件没有 logger，在文件开头插入 import 语句
    if not has_logger:
        # 找到第一个非注释、非空行之后的位置插入 logger 定义
        # 在 import 区域之后插入
        final_lines = []
        inserted = False
        for i, line in enumerate(new_lines):
            final_lines.append(line)
            # 在最后一个 import 语句之后插入 logger 定义
            if not inserted and line.strip() and not line.strip().startswith('#'):
                if line.strip().startswith('import ') or line.strip().startswith('from '):
                    continue
                # 找到 import 区域结束，在这之前插入
                insert_idx = i
                # 向前找最后一个 import
                for j in range(i - 1, -1, -1):
                    if new_lines[j].strip().startswith('import ') or new_lines[j].strip().startswith('from '):
                        insert_idx = j
                        break
                else:
                    insert_idx = 0

                # 插入 logging import 和 logger 定义
                if 'import logging' not in '\n'.join(final_lines[:insert_idx + 1]):
                    if insert_idx == 0:
                        final_lines.insert(0, '')
                        final_lines.insert(0, 'logger = logging.getLogger(__name__)')
                        final_lines.insert(0, 'import logging')
                    else:
                        final_lines.insert(insert_idx + 1, '')
                        final_lines.insert(insert_idx + 1, 'logger = logging.getLogger(__name__)')
                        final_lines.insert(insert_idx + 1, 'import logging')
                elif 'logger = logging.getLogger' not in '\n'.join(final_lines[:insert_idx + 1]):
                    final_lines.insert(insert_idx + 1, '')
                    final_lines.insert(insert_idx + 1, 'logger = logging.getLogger(__name__)')

                inserted = True
        new_lines = final_lines

    new_content = '\n'.join(new_lines)
    if not dry_run and new_content != content:
        filepath.write_text(new_content, encoding='utf-8')
        print(f"  ✅ {filepath}: {replaced} print → logger ({'warning' if any(kw in str(replaced) for kw in [''] ) else 'info'})")

    return (replaced, skipped)


def main():
    parser = argparse.ArgumentParser(description='print → logging 批量替换')
    parser.add_argument('--dry-run', action='store_true', help='预览模式，不实际修改文件')
    parser.add_argument('--file', type=str, help='仅处理指定文件')
    parser.add_argument('--dir', type=str, default='backend', help='目标目录')
    args = parser.parse_args()

    root = Path(args.dir)
    if args.file:
        files = [Path(args.file)]
    else:
        files = sorted(root.rglob('*.py'))
        # 排除目录
        excludes = {'tests', 'library', 'alembic', '__pycache__', '.venv', 'node_modules'}
        files = [
            f for f in files
            if not any(ex in f.parts for ex in excludes)
        ]

    total_replaced = 0
    total_skipped = 0
    total_files = 0

    mode = '🔍 预览模式' if args.dry_run else '🔧 执行模式'
    print(f"\n{mode} — 扫描 {len(files)} 个文件...\n")

    for filepath in files:
        replaced, skipped = process_file(filepath, dry_run=args.dry_run)
        if replaced > 0:
            total_files += 1
            total_replaced += replaced
            total_skipped += skipped

    print(f"\n{'='*50}")
    print(f"📊 总计: {total_files} 个文件, {total_replaced} 处替换, {total_skipped} 处跳过")
    if args.dry_run:
        print("⚠️  预览模式，文件未修改。去掉 --dry-run 执行实际替换。")
    else:
        print("✅ 替换完成！请检查修改后运行 ruff/测试验证。")


if __name__ == '__main__':
    main()
