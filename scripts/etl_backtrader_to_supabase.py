#!/usr/bin/env python
"""
ETL：backtrader_web-master 策略模板 → Supabase quant_strategies
================================================================
将 backtrader_web-master/strategies/backtest/ 下的 119 个策略模板
批量读取并写入 Supabase 的 quant_strategies 表。

用法（在项目根目录执行）：
    python scripts/etl_backtrader_to_supabase.py

依赖：
    pip install supabase python-dotenv pyyaml

环境变量（.env 或 .env.local）：
    SUPABASE_URL          Supabase 项目 URL
    SUPABASE_SERVICE_KEY  服务角色 Key（绕过 RLS）
    ETL_USER_ID           写入 user_id（默认 "system"）

运行选项：
    --dry-run     只预览，不写入数据库
    --strategy 002_dual_ma  只导入指定目录
    --overwrite   遇到同名策略时覆盖（默认跳过）
"""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import sys
import textwrap
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# ── Windows GBK 终端兼容：强制 stdout/stderr 使用 UTF-8 ──────────────────────
if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf8"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
if sys.stderr.encoding and sys.stderr.encoding.lower() not in ("utf-8", "utf8"):
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

# ── 依赖检查 ────────────────────────────────────────────────────────────────────
try:
    import yaml
except ImportError:
    print("[FAIL]  缺少 PyYAML，请执行: pip install pyyaml")
    sys.exit(1)

try:
    from dotenv import load_dotenv
except ImportError:

    def load_dotenv(*args, **kwargs):
        pass


# ── 根目录 & 环境变量 ──────────────────────────────────────────────────────────
_SCRIPT_DIR = Path(__file__).resolve().parent
_ROOT = _SCRIPT_DIR.parent
_BT_WEB_DIR = _ROOT.parent / "backtrader_web-master" / "strategies" / "backtest"

load_dotenv(_ROOT / ".env.local", override=True)
load_dotenv(_ROOT / ".env", override=False)

SUPABASE_URL = os.environ.get("SUPABASE_URL", "")
SUPABASE_SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")
ETL_USER_ID = os.environ.get("ETL_USER_ID", "system")


# ── 策略分类映射（按目录前缀推断）────────────────────────────────────────────────
_CATEGORY_MAP: dict[str, str] = {
    "ma": "均线策略",
    "macd": "MACD策略",
    "boll": "布林带策略",
    "rsi": "RSI策略",
    "kdj": "KDJ策略",
    "atr": "ATR策略",
    "ema": "EMA策略",
    "stochastic": "随机指标",
    "supertrend": "超级趋势",
    "ichimoku": "一目均衡",
    "turtle": "海龟策略",
    "arbitrage": "套利策略",
    "pair": "配对交易",
    "momentum": "动量策略",
    "channel": "通道突破",
    "donchian": "唐奇安通道",
    "keltner": "肯特纳通道",
    "mean_reversion": "均值回归",
    "dual_thrust": "双推策略",
    "r_breaker": "R-Breaker",
    "cb": "可转债策略",
    "etf": "ETF策略",
    "index": "指数策略",
    "futures": "期货策略",
    "data_replay": "数据回放",
    "optimization": "参数优化",
}

_ASSET_TYPE_MAP: dict[str, str] = {
    "stock": "股票",
    "bond": "可转债",
    "future": "期货",
    "futures": "期货",
    "option": "期权",
    "etf": "ETF",
}


# ── 工具函数 ────────────────────────────────────────────────────────────────────


def _infer_category(dir_name: str, config: dict) -> str:
    """从目录名和配置推断策略分类。"""
    lower = dir_name.lower()
    for keyword, category in _CATEGORY_MAP.items():
        if keyword in lower:
            return category
    # 尝试从 data_type 推断
    data_type = config.get("data", {}).get("data_type", "")
    if data_type == "bond":
        return "可转债策略"
    return "其他策略"


def _infer_asset_type(config: dict) -> str:
    """从 config.yaml 的 data_type 推断资产类型（Supabase 枚举值）。"""
    raw = config.get("data", {}).get("data_type", "stock").lower()
    if raw in ("future", "futures", "ctp"):
        return "期货"
    if raw in ("option",):
        return "期权"
    if raw in ("bond", "cb"):
        return "可转债"
    return "股票"


def _extract_params_from_yaml(config: dict) -> list[dict]:
    """将 config.yaml 的 params 块转成 quant_strategies.params 格式。"""
    raw_params: dict = config.get("params", {}) or {}
    result = []
    for key, value in raw_params.items():
        if isinstance(value, bool):
            param_type = "boolean"
        elif isinstance(value, float):
            param_type = "number"
        elif isinstance(value, int):
            param_type = "integer"
        else:
            param_type = "text"
        result.append(
            {
                "key": key,
                "label": key.replace("_", " ").title(),
                "type": param_type,
                "defaultValue": value,
                "required": False,
                "description": "从 config.yaml 自动提取",
                "placeholder": str(value) if not isinstance(value, bool) else "",
            }
        )
    return result


def _extract_params_from_code(code: str) -> list[dict]:
    """
    从 Python 策略代码中提取 params = ( ... ) 定义的参数列表。
    支持 Backtrader 的 params = ( ('key', default_value), ... ) 格式。
    """
    match = re.search(r"params\s*=\s*\(([\s\S]*?)\n\s*\)", code)
    if not match:
        return []

    raw_block = match.group(1)
    entries = re.findall(
        r'\(\s*["\']([a-zA-Z_][\w]*)["\']'  # key
        r"\s*,\s*"
        r"([^,\n\)]+?)\s*\)",  # default value
        raw_block,
    )

    result = []
    for key, raw_value in entries:
        raw_value = raw_value.strip()
        try:
            parsed = json.loads(raw_value.replace("True", "true").replace("False", "false").replace("None", "null"))
        except (json.JSONDecodeError, ValueError):
            try:
                parsed = float(raw_value)
                if parsed == int(parsed):
                    parsed = int(parsed)
            except ValueError:
                parsed = raw_value.strip("\"'")

        if isinstance(parsed, bool):
            param_type = "boolean"
        elif isinstance(parsed, float):
            param_type = "number"
        elif isinstance(parsed, int):
            param_type = "integer"
        else:
            param_type = "text"

        result.append(
            {
                "key": key,
                "label": key.replace("_", " ").title(),
                "type": param_type,
                "defaultValue": parsed,
                "required": False,
                "description": "从策略代码自动提取",
                "placeholder": str(parsed) if not isinstance(parsed, bool) else "",
            }
        )
    return result


def _build_tags(dir_name: str, config: dict, category: str) -> list[str]:
    """构建标签列表。"""
    tags = {"Backtrader", category}
    data_type = config.get("data", {}).get("data_type", "")
    if data_type:
        tags.add(data_type.upper())

    lower = dir_name.lower()
    technical_keywords = [
        "ma",
        "ema",
        "macd",
        "boll",
        "rsi",
        "kdj",
        "atr",
        "supertrend",
        "ichimoku",
        "turtle",
        "momentum",
        "arbitrage",
    ]
    for kw in technical_keywords:
        if kw in lower:
            tags.add(kw.upper())
    return sorted(tags)[:10]  # 最多 10 个标签


def _read_strategy_dir(strategy_dir: Path) -> dict[str, Any] | None:
    """
    读取一个策略目录，返回结构化数据。
    返回 None 表示跳过该目录。
    """
    config_file = strategy_dir / "config.yaml"
    if not config_file.exists():
        return None

    try:
        config = yaml.safe_load(config_file.read_text(encoding="utf-8")) or {}
    except Exception as e:
        print(f"  [WARN] 无法解析 {config_file}: {e}")
        return None

    strategy_cfg = config.get("strategy", {})
    name = strategy_cfg.get("name") or ""
    description = strategy_cfg.get("description") or ""

    if not name:
        # 从目录名生成名称
        parts = strategy_dir.name.split("_", 1)
        name = parts[1].replace("_", " ").title() if len(parts) > 1 else strategy_dir.name

    # 读取策略代码（优先读 strategy_*.py，其次 run.py，其次任意 .py）
    code = ""
    py_files = list(strategy_dir.glob("strategy_*.py"))
    if not py_files:
        py_files = [strategy_dir / "run.py"] if (strategy_dir / "run.py").exists() else []
    if not py_files:
        py_files = [f for f in strategy_dir.glob("*.py") if f.name != "__init__.py"]

    if py_files:
        try:
            code = py_files[0].read_text(encoding="utf-8")
        except Exception:
            code = ""

    # 读取 README
    readme_file = strategy_dir / "README.md"
    readme = ""
    if readme_file.exists():
        try:
            readme = readme_file.read_text(encoding="utf-8")
        except Exception:
            readme = ""

    # 合并说明
    full_description = description
    if readme and not description:
        # 取 README 第一段非标题内容
        lines = [line for line in readme.splitlines() if line.strip() and not line.startswith("#")]
        full_description = lines[0][:200] if lines else name

    # 参数提取：YAML 优先，代码补充
    params = _extract_params_from_yaml(config)
    if not params and code:
        params = _extract_params_from_code(code)

    # 推断资产类型
    asset_type = _infer_asset_type(config)
    category = _infer_category(strategy_dir.name, config)

    backtest_cfg = config.get("backtest", {}) or {}

    return {
        "dir_name": strategy_dir.name,
        "name": name,
        "description": full_description or f"来自 backtrader_web 模板：{strategy_dir.name}",
        "code": code,
        "params": params,
        "asset_type": asset_type,
        "category": category,
        "tags": _build_tags(strategy_dir.name, config, category),
        "template_id": f"btw_{strategy_dir.name}",
        "initial_cash": backtest_cfg.get("initial_cash", 100000),
        "commission": backtest_cfg.get("commission", 0.001),
        "readme": readme,
    }


def _to_supabase_record(data: dict) -> dict:
    """将提取数据转换为 quant_strategies 表记录。"""
    now = datetime.now(timezone.utc).isoformat()
    return {
        "user_id": ETL_USER_ID,
        "name": data["name"],
        "description": data["description"],
        "code": data["code"],
        "params": data["params"],
        "asset_class": _map_asset_class(data["asset_type"]),
        "status": "draft",
        "tags": data["tags"],
        "template_id": data["template_id"],
        "latest_evaluation": None,
        "score": None,
        "created_at": now,
        "updated_at": now,
    }


def _map_asset_class(asset_type: str) -> str:
    """映射资产类型到 Supabase 枚举值。"""
    mapping = {
        "股票": "stock",
        "可转债": "stock",  # Supabase 枚举只有 stock/future/option
        "ETF": "stock",
        "期货": "future",
        "期权": "option",
    }
    return mapping.get(asset_type, "stock")


# ── 扫描策略目录 ────────────────────────────────────────────────────────────────


def scan_strategies(target_dir: str | None = None) -> list[dict]:
    """扫描 backtrader_web 策略目录，返回所有策略数据。"""
    if not _BT_WEB_DIR.exists():
        print(f"[ERR]   找不到 backtrader_web-master 目录: {_BT_WEB_DIR}")
        print("   请确保 backtrader_web-master 与项目目录同级")
        sys.exit(1)

    strategies = []
    dirs = sorted(_BT_WEB_DIR.iterdir())

    for d in dirs:
        if not d.is_dir():
            continue
        if target_dir and d.name != target_dir:
            continue

        data = _read_strategy_dir(d)
        if data is None:
            print(f"  [SKIP] 跳过 {d.name}（无 config.yaml）")
            continue
        strategies.append(data)

    return strategies


# ── Supabase 写入 ─────────────────────────────────────────────────────────────


def _get_supabase_client():
    """获取 Supabase 客户端（懒导入）。"""
    if not SUPABASE_URL or not SUPABASE_SERVICE_KEY:
        print("[ERR]  缺少环境变量 SUPABASE_URL 或 SUPABASE_SERVICE_KEY")
        print("   请在 .env.local 中配置：")
        print("   SUPABASE_URL=https://xxx.supabase.co")
        print("   SUPABASE_SERVICE_KEY=eyJ...")
        sys.exit(1)
    try:
        from supabase import create_client
    except ImportError:
        print("[ERR]  缺少 supabase-py，请执行: pip install supabase")
        sys.exit(1)
    return create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)


def _fetch_existing_template_ids(client) -> set[str]:
    """查询已有 template_id 集合，用于去重。"""
    resp = client.table("quant_strategies").select("template_id").eq("user_id", ETL_USER_ID).execute()
    return {row["template_id"] for row in (resp.data or []) if row.get("template_id")}


def write_to_supabase(strategies: list[dict], overwrite: bool = False) -> None:
    """将策略列表写入 Supabase。"""
    client = _get_supabase_client()
    existing = _fetch_existing_template_ids(client)

    print(f"\n[INFO]  已有 {len(existing)} 条模板记录（user_id={ETL_USER_ID}）")

    inserted = 0
    skipped = 0
    updated = 0
    errors = 0

    for data in strategies:
        record = _to_supabase_record(data)
        tid = record["template_id"]

        try:
            if tid in existing:
                if overwrite:
                    (
                        client.table("quant_strategies")
                        .update(record)
                        .eq("template_id", tid)
                        .eq("user_id", ETL_USER_ID)
                        .execute()
                    )
                    print(f"  [UPD]  更新: {data['name']!r:<40} [{tid}]")
                    updated += 1
                else:
                    print(f"  [SKIP] 已存在（跳过）: {data['name']!r:<40} [{tid}]")
                    skipped += 1
            else:
                (client.table("quant_strategies").insert(record).execute())
                print(f"  [INS]  插入: {data['name']!r:<40} [{tid}]")
                inserted += 1
        except Exception as e:
            print(f"  [ERR]  失败: {data['name']!r} -- {e}")
            errors += 1

    print(f"\n[DONE]  完成！插入 {inserted}  |  更新 {updated}  |  跳过 {skipped}  |  失败 {errors}")


# ── 预览模式 ──────────────────────────────────────────────────────────────────


def print_preview(strategies: list[dict]) -> None:
    """预览模式：打印提取结果，不写入数据库。"""
    print(f"\n{'=' * 72}")
    print(f"  DRY-RUN 预览：共 {len(strategies)} 个策略")
    print(f"{'=' * 72}")
    for i, s in enumerate(strategies, 1):
        print(f"\n[{i:>3}] {s['name']}")
        print(f"       目录: {s['dir_name']}")
        print(f"      分类: {s['category']}  |  资产: {s['asset_type']}")
        print(f"      参数数: {len(s['params'])}  |  代码行数: {len(s['code'].splitlines()) if s['code'] else 0}")
        print(f"      标签: {', '.join(s['tags'])}")
        print(f"      模板ID: {s['template_id']}")
        desc_short = textwrap.shorten(s["description"], width=60)
        print(f"      描述: {desc_short}")
    print(f"\n{'=' * 72}")


# ── 主入口 ─────────────────────────────────────────────────────────────────────


def main():
    parser = argparse.ArgumentParser(
        description="ETL: backtrader_web 策略模板 → Supabase quant_strategies",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent("""
        示例:
          python scripts/etl_backtrader_to_supabase.py --dry-run
          python scripts/etl_backtrader_to_supabase.py --strategy 002_dual_ma
          python scripts/etl_backtrader_to_supabase.py --overwrite
        """),
    )
    parser.add_argument("--dry-run", action="store_true", help="只预览，不写入数据库")
    parser.add_argument("--strategy", type=str, default=None, help="只处理指定策略目录名，例如 002_dual_ma")
    parser.add_argument("--overwrite", action="store_true", help="遇到已存在 template_id 时覆盖")
    args = parser.parse_args()

    print(f"[SCAN]  扫描目录: {_BT_WEB_DIR}")
    strategies = scan_strategies(args.strategy)
    print(f"[OK]    扫描完成：找到 {len(strategies)} 个策略模板")

    if args.dry_run:
        print_preview(strategies)
        return

    write_to_supabase(strategies, overwrite=args.overwrite)


if __name__ == "__main__":
    main()
