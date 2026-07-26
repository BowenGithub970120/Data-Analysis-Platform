#!/usr/bin/env python3
"""
文件批量重命名工具
==================
支持正则替换、序号添加、日期前缀、大小写转换。
提供 rename / preview / undo 三级命令，带操作历史和撤销功能。

依赖: pip install click rich pyyaml

用法:
  python rename_tool.py preview ./docs --date-prefix --filter "*.txt"
  python rename_tool.py rename ./docs --regex "\\s+" --replace "_" -y
  python rename_tool.py rename ./photos --seq --seq-start 1 --seq-pad 4
  python rename_tool.py rename ./data --upper
  python rename_tool.py undo ./docs
"""

from __future__ import annotations

import fnmatch
import json
import logging
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import click
import yaml
from rich.console import Console
from rich.panel import Panel
from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    TextColumn,
    TimeElapsedColumn,
)
from rich.table import Table

# ============================================================
# 日志 & Rich 控制台
# ============================================================

LOG_FORMAT = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"
LOG_DATE_FMT = "%Y-%m-%d %H:%M:%S"
logger = logging.getLogger("rename_tool")
console = Console()


def setup_logging(
    log_file: Path | None = None, console_level: int = logging.WARNING, file_level: int = logging.DEBUG
) -> None:
    """配置双通道日志：控制台 stderr（WARNING+）+ 文件（DEBUG+）。"""
    logger.setLevel(logging.DEBUG)
    logger.handlers.clear()

    ch = logging.StreamHandler(sys.stderr)
    ch.setLevel(console_level)
    ch.setFormatter(logging.Formatter(LOG_FORMAT, LOG_DATE_FMT))
    logger.addHandler(ch)

    if log_file:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(str(log_file), encoding="utf-8")
        fh.setLevel(file_level)
        fh.setFormatter(logging.Formatter(LOG_FORMAT, LOG_DATE_FMT))
        logger.addHandler(fh)
        logger.debug("日志文件: %s", log_file)


# ============================================================
# 工具函数
# ============================================================


def natural_sort_key(name: str) -> tuple[Any, ...]:
    """自然排序键：数字部分按整数比较，实现 file2 < file10。"""
    return tuple(int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", name))


def safe_filename(path: Path) -> bool:
    """过滤隐藏文件和自身历史文件。"""
    return not (path.name.startswith(".") or path.name == ".rename_history.json")


# ============================================================
# 配置管理
# ============================================================


class ConfigManager:
    """YAML 配置管理。查找顺序: --config 指定 > ./rename_config.yaml > ~/.rename_tool.yaml > 内置默认。"""

    _DEFAULTS: dict[str, Any] = {
        "history_file": ".rename_history.json",
        "log_file": "rename_tool.log",
        "log_level": "INFO",
        "separator": "_",
        "defaults": {"date_format": "%Y%m%d", "seq_start": 1, "seq_pad": 3, "recursive": False},
    }

    def __init__(self, config_path: Path | None = None) -> None:
        self._data = dict(self._DEFAULTS)
        self._loaded_from: Path | None = None
        if config_path:
            if config_path.exists():
                self._load(config_path)
            else:
                logger.warning("配置文件不存在: %s，使用默认", config_path)
        else:
            for c in [Path.cwd() / "rename_config.yaml", Path.home() / ".rename_tool.yaml"]:
                if c.exists():
                    self._load(c)
                    break

    def _load(self, path: Path) -> None:
        try:
            raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            self._data.update(raw.get("rename_tool", {}))
            self._loaded_from = path
            logger.info("已加载配置: %s", path)
        except (yaml.YAMLError, OSError) as e:
            logger.warning("配置加载失败 (%s): %s", path, e)

    @property
    def loaded_from(self) -> Path | None:
        return self._loaded_from

    @property
    def history_file(self) -> str:
        return str(self._data.get("history_file", self._DEFAULTS["history_file"]))

    @property
    def log_file(self) -> str:
        return str(self._data.get("log_file", self._DEFAULTS["log_file"]))

    @property
    def log_level(self) -> str:
        return str(self._data.get("log_level", self._DEFAULTS["log_level"]))

    @property
    def separator(self) -> str:
        return str(self._data.get("separator", self._DEFAULTS["separator"]))

    @property
    def defaults(self) -> dict[str, Any]:
        return dict(self._data.get("defaults", self._DEFAULTS["defaults"]))

    @classmethod
    def create_default_config(cls, path: Path) -> None:
        content = yaml.dump(
            {"rename_tool": cls._DEFAULTS}, default_flow_style=False, allow_unicode=True, sort_keys=False
        )
        path.write_text(f"# 文件批量重命名工具配置文件\n\n{content}", encoding="utf-8")


# ============================================================
# 操作历史管理
# ============================================================


class HistoryManager:
    """JSON 操作历史，支持记录和撤销。文件结构: {"version":1, "operations":[...]}"""

    def __init__(self, history_path: Path) -> None:
        self._path = history_path
        self._data: dict[str, Any] = {"version": 1, "operations": []}
        self._load()

    def _load(self) -> None:
        if not self._path.exists():
            return
        try:
            self._data = json.loads(self._path.read_text(encoding="utf-8"))
            logger.debug("已加载历史: %s (%d条)", self._path, len(self._data.get("operations", [])))
        except (json.JSONDecodeError, OSError) as e:
            logger.warning("历史文件损坏 (%s): %s，重新初始化", self._path, e)
            self._data = {"version": 1, "operations": []}

    def _save(self) -> None:
        try:
            self._path.write_text(json.dumps(self._data, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError as e:
            logger.error("保存历史失败: %s", e)

    def record(self, directory: Path, changes: list[tuple[Path, Path]]) -> None:
        if not changes:
            return
        entry = {
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "directory": str(directory.resolve()),
            "file_count": len(changes),
            "changes": [
                {"from": str(o.relative_to(directory)), "to": str(n.relative_to(directory))} for o, n in changes
            ],
        }
        self._data.setdefault("operations", []).append(entry)
        self._save()
        logger.info("已记录 %d 个文件的重命名操作", len(changes))

    def get_last_operation(self, directory: Path) -> dict[str, Any] | None:
        target = str(directory.resolve())
        for op in reversed(self._data.get("operations", [])):
            if op.get("directory") == target:
                return op
        return None

    def remove_last_operation(self, directory: Path) -> dict[str, Any] | None:
        target = str(directory.resolve())
        ops: list[dict] = self._data.get("operations", [])
        for i in range(len(ops) - 1, -1, -1):
            if ops[i].get("directory") == target:
                removed = ops.pop(i)
                self._save()
                return removed
        return None

    def get_operation_count(self, directory: Path) -> int:
        target = str(directory.resolve())
        return sum(1 for op in self._data.get("operations", []) if op.get("directory") == target)


# ============================================================
# 重命名引擎
# ============================================================


class RenameEngine:
    """核心引擎：收集文件 → 应用转换 → 生成计划。转换顺序：正则 → 大小写 → 日期前缀 → 序号前缀。"""

    def __init__(
        self,
        directory: Path,
        *,
        regex: str | None = None,
        replace: str | None = None,
        seq: bool = False,
        seq_start: int = 1,
        seq_pad: int = 3,
        date_prefix: bool = False,
        date_format: str = "%Y%m%d",
        upper: bool = False,
        lower: bool = False,
        title: bool = False,
        file_filter: str | None = None,
        exclude_ext: bool = False,
        recursive: bool = False,
        separator: str = "_",
    ) -> None:
        self.directory = directory.resolve()
        self.regex = regex
        self.replace = replace or ""
        self.seq = seq
        self.seq_start = seq_start
        self.seq_pad = seq_pad
        self.date_prefix = date_prefix
        self.date_format = date_format
        self.upper = upper
        self.lower = lower
        self.title = title
        self.file_filter = file_filter
        self.exclude_ext = exclude_ext
        self.recursive = recursive
        self.separator = separator

        self._compiled_regex: re.Pattern | None = None
        if regex:
            try:
                self._compiled_regex = re.compile(regex)
            except re.error as e:
                raise click.BadParameter(f"正则表达式无效: {e}", param_hint="--regex") from e
        self._date_str = datetime.now().strftime(date_format)

    # --- 文件收集 ---

    def collect_files(self) -> list[Path]:
        """收集目标目录下的文件，经安全过滤和 glob 筛选后自然排序返回。"""
        d = self.directory
        if not d.exists():
            raise click.ClickException(f"目录不存在: {d}")
        if not d.is_dir():
            raise click.ClickException(f"路径不是目录: {d}")

        files = [p for p in (d.rglob("*") if self.recursive else d.iterdir()) if p.is_file()]
        files = [f for f in files if safe_filename(f)]
        if self.file_filter:
            files = [f for f in files if fnmatch.fnmatch(f.name, self.file_filter)]
        files.sort(key=lambda p: natural_sort_key(p.name))

        if not files:
            msg = f"（筛选: {self.file_filter}）" if self.file_filter else ""
            raise click.ClickException(f"目录中无匹配文件{msg}: {d}")
        logger.info("收集到 %d 个文件%s", len(files), "（递归）" if self.recursive else "")
        return files

    # --- 转换规则 ---

    def _apply_regex(self, name: str) -> str:
        if not self._compiled_regex:
            return name
        return self._compiled_regex.sub(self.replace, name)

    def _apply_case(self, name: str) -> str:
        if self.upper:
            return name.upper()
        if self.lower:
            return name.lower()
        if self.title:
            # 智能 Title Case：连字符/下划线/空格后的字母也大写
            result = []
            cap_next = True
            for ch in name:
                if ch in "-_ .":
                    cap_next = True
                    result.append(ch)
                elif cap_next and ch.isalpha():
                    result.append(ch.upper())
                    cap_next = False
                else:
                    result.append(ch.lower() if cap_next else ch)
                    cap_next = False
            return "".join(result)
        return name

    def _transform_filename(self, path: Path, index: int) -> str:
        """对单个文件名应用全部转换规则，返回新文件名（不含路径）。"""
        if self.exclude_ext:
            stem = path.stem
            ext = path.suffix
            name = self._apply_regex(stem)
            name = self._apply_case(name)
            if self.date_prefix:
                name = f"{self._date_str}{self.separator}{name}"
            if self.seq:
                name = f"{index + self.seq_start:0{self.seq_pad}d}{self.separator}{name}"
            return name + ext
        else:
            name = path.name
            name = self._apply_regex(name)
            name = self._apply_case(name)
            if self.date_prefix:
                name = f"{self._date_str}{self.separator}{name}"
            if self.seq:
                name = f"{index + self.seq_start:0{self.seq_pad}d}{self.separator}{name}"
            return name

    # --- 生成计划 ---

    def generate_plan(self) -> list[tuple[Path, Path]]:
        """生成重命名计划：(旧路径, 新路径) 列表，含冲突检测。"""
        files = self.collect_files()
        plan: list[tuple[Path, Path]] = []
        seen_names: dict[Path, dict[str, int]] = {}  # parent_dir -> {name: counter}

        for i, old_path in enumerate(files):
            new_name = self._transform_filename(old_path, i)

            # 非法文件名字符检测
            illegal = set('<>:"/\\|?*\x00')
            if illegal & set(new_name):
                raise click.ClickException(f"新文件名含非法字符: {new_name!r} （源自 {old_path.name!r}）")

            new_path = old_path.with_name(new_name)

            # 同目录下重名冲突处理：自动追加序数后缀
            parent = new_path.parent
            if parent not in seen_names:
                seen_names[parent] = {}
            name_map = seen_names[parent]
            if new_name in name_map:
                name_map[new_name] += 1
                # 拆分 stem + ext，插入冲突序数
                s, e = new_path.stem, new_path.suffix
                new_name = f"{s}_{name_map[new_name]}{e}"
                new_path = new_path.with_name(new_name)
            else:
                name_map[new_name] = 0

            if old_path == new_path:
                continue  # 名称未变化，跳过
            plan.append((old_path, new_path))

        logger.info("生成 %d 条重命名计划（%d 个文件无变化）", len(plan), len(files) - len(plan))
        return plan


# ============================================================
# 共享 CLI 选项
# ============================================================


# 重命名/预览共享的参数装饰器
def shared_rename_options(f: Any) -> Any:
    """为 rename 和 preview 命令添加共享选项。"""
    decorators = [
        click.argument("directory", type=click.Path(exists=True, file_okay=False, path_type=Path)),
        click.option("--regex", default=None, help="正则表达式匹配模式"),
        click.option("--replace", default="", help="正则替换字符串（支持 \\1 反向引用）"),
        click.option("--seq", is_flag=True, help="添加序号前缀"),
        click.option("--seq-start", type=int, default=1, help="序号起始值（默认: 1）"),
        click.option("--seq-pad", type=int, default=3, help="序号零填充宽度（默认: 3）"),
        click.option("--date-prefix", is_flag=True, help="添加日期前缀"),
        click.option("--date-format", default="%Y%m%d", help="日期格式（strftime，默认: %%Y%%m%%d）"),
        click.option("--upper", is_flag=True, help="文件名转大写"),
        click.option("--lower", is_flag=True, help="文件名转小写"),
        click.option("--title", "title_case", is_flag=True, help="文件名转 Title Case"),
        click.option("--filter", "file_filter", default=None, help="文件名 glob 筛选（如 '*.txt'）"),
        click.option("--exclude-ext", is_flag=True, help="排除扩展名，只转换文件名主干"),
        click.option("-r", "--recursive", is_flag=True, help="递归处理子目录"),
        click.option("--separator", default="_", help="序号/日期与文件名之间的分隔符（默认: _）"),
        click.option("--config", "config_path", type=click.Path(path_type=Path), default=None, help="指定配置文件路径"),
    ]
    for dec in reversed(decorators):
        f = dec(f)
    return f


# ============================================================
# CLI 命令组
# ============================================================


@click.group(invoke_without_command=True)
@click.option("--config", "config_path", type=click.Path(path_type=Path), default=None, help="指定配置文件路径")
@click.option("--init-config", is_flag=True, help="生成默认配置文件模板后退出")
@click.pass_context
def cli(ctx: click.Context, config_path: Path | None, init_config: bool) -> None:
    """文件批量重命名工具 —— 支持正则替换、序号、日期前缀、大小写转换。"""
    if init_config:
        out = config_path or Path.cwd() / "rename_config.yaml"
        if out.exists():
            console.print(f"[yellow]配置文件已存在: {out}[/yellow]")
            sys.exit(1)
        ConfigManager.create_default_config(out)
        console.print(f"[green][OK] 已生成默认配置: {out}[/green]")
        sys.exit(0)

    ctx.ensure_object(dict)
    cfg = ConfigManager(config_path)
    ctx.obj["config"] = cfg

    # 初始化日志
    log_level_map = {"DEBUG": logging.DEBUG, "INFO": logging.INFO, "WARNING": logging.WARNING, "ERROR": logging.ERROR}
    f_level = log_level_map.get(cfg.log_level.upper(), logging.INFO)
    log_file = Path(cfg.log_file) if cfg.log_file else None
    setup_logging(log_file=log_file, console_level=logging.WARNING, file_level=f_level)

    if cfg.loaded_from:
        logger.info("配置来源: %s", cfg.loaded_from)

    # 无子命令时显示帮助
    if ctx.invoked_subcommand is None:
        click.echo(ctx.get_help())


@cli.command("rename")
@shared_rename_options
@click.option("-y", "--yes", "auto_yes", is_flag=True, help="跳过确认提示，直接执行")
@click.pass_context
def rename_cmd(
    ctx: click.Context,
    directory: Path,
    regex: str | None,
    replace: str,
    seq: bool,
    seq_start: int,
    seq_pad: int,
    date_prefix: bool,
    date_format: str,
    upper: bool,
    lower: bool,
    title_case: bool,
    file_filter: str | None,
    exclude_ext: bool,
    recursive: bool,
    separator: str,
    config_path: Path | None,
    auto_yes: bool,
) -> None:
    """执行批量重命名。"""
    _do_rename_or_preview(
        ctx=ctx,
        directory=directory,
        regex=regex,
        replace=replace,
        seq=seq,
        seq_start=seq_start,
        seq_pad=seq_pad,
        date_prefix=date_prefix,
        date_format=date_format,
        upper=upper,
        lower=lower,
        title_case=title_case,
        file_filter=file_filter,
        exclude_ext=exclude_ext,
        recursive=recursive,
        separator=separator,
        config_path=config_path,
        auto_yes=auto_yes,
        dry_run=False,
    )


@cli.command("preview")
@shared_rename_options
@click.pass_context
def preview_cmd(
    ctx: click.Context,
    directory: Path,
    regex: str | None,
    replace: str,
    seq: bool,
    seq_start: int,
    seq_pad: int,
    date_prefix: bool,
    date_format: str,
    upper: bool,
    lower: bool,
    title_case: bool,
    file_filter: str | None,
    exclude_ext: bool,
    recursive: bool,
    separator: str,
    config_path: Path | None,
) -> None:
    """预览重命名结果（不实际修改文件）。"""
    _do_rename_or_preview(
        ctx=ctx,
        directory=directory,
        regex=regex,
        replace=replace,
        seq=seq,
        seq_start=seq_start,
        seq_pad=seq_pad,
        date_prefix=date_prefix,
        date_format=date_format,
        upper=upper,
        lower=lower,
        title_case=title_case,
        file_filter=file_filter,
        exclude_ext=exclude_ext,
        recursive=recursive,
        separator=separator,
        config_path=config_path,
        auto_yes=True,
        dry_run=True,
    )


@cli.command("undo")
@click.argument("directory", type=click.Path(exists=True, file_okay=False, path_type=Path), required=False)
@click.option("--config", "config_path", type=click.Path(path_type=Path), default=None, help="指定配置文件路径")
@click.option("-y", "--yes", "auto_yes", is_flag=True, help="跳过确认提示")
@click.pass_context
def undo_cmd(ctx: click.Context, directory: Path | None, config_path: Path | None, auto_yes: bool) -> None:
    """撤销指定目录下最近一次重命名操作。"""
    cfg = ctx.obj.get("config") if "config" in (ctx.obj or {}) else ConfigManager(config_path)
    target = (directory or Path.cwd()).resolve()

    history_path = target / cfg.history_file
    if not history_path.exists():
        console.print("[yellow]没有可撤销的操作历史[/yellow]")
        return

    hm = HistoryManager(history_path)
    op = hm.get_last_operation(target)
    if not op:
        console.print(f"[yellow]目录 {target} 没有可撤销的操作[/yellow]")
        return

    # 显示操作信息
    console.print(
        Panel.fit(
            f"[bold]撤销操作[/bold]\n目录: {target}\n时间: {op['timestamp']}\n文件数: {op['file_count']}",
            title="操作详情",
            border_style="cyan",
        )
    )

    # 预览变更表
    table = Table(title="将恢复的文件名", show_header=True, header_style="bold magenta")
    table.add_column("#", style="dim", width=4)
    table.add_column("当前文件名 (→)", style="yellow")
    table.add_column("原始文件名", style="green")
    for i, ch in enumerate(op["changes"], 1):
        table.add_row(str(i), ch["to"], ch["from"])
    console.print(table)

    # 检测文件状态
    missing = []
    would_overwrite = []
    for ch in op["changes"]:
        cur = target / ch["to"]
        orig = target / ch["from"]
        if not cur.exists():
            missing.append(ch["to"])
        if orig.exists():
            would_overwrite.append(ch["from"])

    if missing:
        console.print("[red][!] 以下文件已不存在，无法撤销:[/red]")
        for m in missing:
            console.print(f"  - {m}")
        if not click.confirm("部分文件缺失，是否继续撤销其余文件？", default=False):
            return

    if would_overwrite:
        console.print("[red][!] 以下原始文件名已存在，撤销会覆盖它们:[/red]")
        for w in would_overwrite:
            console.print(f"  - {w}")
        if not click.confirm("是否覆盖这些文件？", default=False):
            return

    # 用户确认
    if not auto_yes:
        if not click.confirm("\n确认撤销以上重命名操作？", default=False):
            console.print("[dim]已取消[/dim]")
            return

    # 执行撤销
    success = 0
    failed = 0
    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        MofNCompleteColumn(),
        TimeElapsedColumn(),
        console=console,
    ) as progress:
        task = progress.add_task("[bold]正在撤销...", total=len(op["changes"]))
        for ch in op["changes"]:
            cur = target / ch["to"]
            orig = target / ch["from"]
            desc = f"{ch['to']} → {ch['from']}"
            try:
                if cur.exists():
                    cur.rename(orig)
                    success += 1
                    logger.info("撤销: %s → %s", ch["to"], ch["from"])
                else:
                    logger.warning("撤销跳过（文件不存在）: %s", ch["to"])
                    failed += 1
            except OSError as e:
                logger.error("撤销失败 (%s): %s", desc, e)
                failed += 1
            progress.update(task, advance=1, description=f"撤销: {desc[:50]}")

    hm.remove_last_operation(target)
    console.print(f"[green][OK] 撤销完成: 成功 {success}, 失败 {failed}[/green]")


# ============================================================
# 核心逻辑
# ============================================================


def _do_rename_or_preview(
    ctx: click.Context,
    directory: Path,
    *,
    regex: str | None,
    replace: str,
    seq: bool,
    seq_start: int,
    seq_pad: int,
    date_prefix: bool,
    date_format: str,
    upper: bool,
    lower: bool,
    title_case: bool,
    file_filter: str | None,
    exclude_ext: bool,
    recursive: bool,
    separator: str,
    config_path: Path | None,
    auto_yes: bool,
    dry_run: bool,
) -> None:
    """共享的 rename/preview 核心逻辑。"""
    directory = directory.resolve()  # 转为绝对路径，确保后续操作一致
    cfg = ctx.obj.get("config") if ctx.obj and "config" in ctx.obj else ConfigManager(config_path)

    # 校验：至少指定一种操作
    if not any([regex, seq, date_prefix, upper, lower, title_case]):
        raise click.UsageError("请至少指定一种重命名操作（--regex/--seq/--date-prefix/--upper/--lower/--title）")

    # 校验：大小写只能选一个
    case_ops = [upper, lower, title_case]
    if sum(case_ops) > 1:
        raise click.UsageError("--upper、--lower、--title 只能同时指定一个")

    # 构建引擎
    engine = RenameEngine(
        directory=directory,
        regex=regex,
        replace=replace,
        seq=seq,
        seq_start=seq_start,
        seq_pad=seq_pad,
        date_prefix=date_prefix,
        date_format=date_format,
        upper=upper,
        lower=lower,
        title=title_case,
        file_filter=file_filter,
        exclude_ext=exclude_ext,
        recursive=recursive,
        separator=separator or cfg.separator,
    )

    try:
        plan = engine.generate_plan()
    except click.ClickException:
        raise
    except Exception as e:
        logger.exception("生成重命名计划时出错")
        raise click.ClickException(f"生成计划失败: {e}") from e

    if not plan:
        console.print("[yellow]没有文件需要重命名（所有文件名均未变化或目录为空）[/yellow]")
        return

    # --- 显示预览表格 ---
    label = "预览" if dry_run else "重命名计划"
    table = Table(title=f"{label}（共 {len(plan)} 个文件）", show_header=True, header_style="bold cyan")
    table.add_column("#", style="dim", width=4)
    table.add_column("原文件名", style="yellow", max_width=50)
    table.add_column("→", style="dim", width=2)
    table.add_column("新文件名", style="green", max_width=50)
    for i, (old, new) in enumerate(plan, 1):
        table.add_row(str(i), old.name, "→", new.name)
    console.print(table)

    # 预览模式到此结束
    if dry_run:
        console.print("\n[dim]预览模式 —— 未修改任何文件。使用 rename 命令执行实际操作。[/dim]")
        return

    # --- 用户确认 ---
    if not auto_yes:
        console.print(f"\n[bold yellow][!] 即将重命名 {len(plan)} 个文件[/bold yellow]")
        if not click.confirm("确认执行？", default=False):
            console.print("[dim]已取消[/dim]")
            return

    # --- 执行重命名 ---
    success = 0
    failed = 0
    errors: list[tuple[str, str]] = []

    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        MofNCompleteColumn(),
        TimeElapsedColumn(),
        console=console,
    ) as progress:
        task = progress.add_task("[bold]正在重命名...", total=len(plan))
        for old_path, new_path in plan:
            desc = f"{old_path.name} → {new_path.name}"
            try:
                # 确保目标父目录存在（递归模式下子目录可能被移动）
                new_path.parent.mkdir(parents=True, exist_ok=True)
                old_path.rename(new_path)
                success += 1
                logger.info("重命名: %s → %s", old_path, new_path)
            except OSError as e:
                failed += 1
                err_msg = f"{e}"
                errors.append((old_path.name, err_msg))
                logger.error("重命名失败 (%s): %s", desc, e)
            progress.update(task, advance=1, description=f"重命名: {desc[:50]}")

    # --- 记录历史（仅记录成功的变更，撤销时会检测文件存在性） ---
    if success > 0:
        history_path = directory / cfg.history_file
        hm = HistoryManager(history_path)
        failed_names = {e[0] for e in errors}
        success_pairs = [(o, n) for o, n in plan if o.name not in failed_names]
        if success_pairs:
            hm.record(directory, success_pairs)

    # --- 结果汇总 ---
    console.print()
    if success > 0:
        console.print(f"[green][OK] 重命名完成: 成功 {success}[/green]", end="")
    if failed > 0:
        console.print(f"  [red]失败 {failed}[/red]", end="")
    console.print()
    if errors:
        console.print("\n[red]失败详情:[/red]")
        for fname, err in errors:
            console.print(f"  - {fname}: {err}")


# ============================================================
# 入口
# ============================================================


def main() -> None:
    """CLI 入口，顶层异常捕获。"""
    try:
        cli(standalone_mode=False)
    except click.ClickException as e:
        console.print(f"[red]错误: {e}[/red]")
        sys.exit(1)
    except KeyboardInterrupt:
        console.print("\n[yellow]操作已取消[/yellow]")
        sys.exit(130)
    except Exception as e:
        logger.exception("未预期的错误")
        console.print(f"[red]未预期的错误: {e}[/red]")
        console.print("[dim]详细日志已写入文件[/dim]")
        sys.exit(1)


if __name__ == "__main__":
    main()
