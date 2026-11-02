"""把 backtrader_engine/strategies/ 下的 10 个内置策略也注入 quant_strategies 表。

运行：python backend/scripts/import_builtin_strategies.py
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

# ── 10 个内置策略的硬编码元数据（绕过 import 链） ──────────────────
_BUILTIN = [
    {
        "strategy_id": "builtin_ma_cross",
        "class_file": "ma_cross_strategy.py",
        "name": "双均线策略",
        "description": "快速均线上穿慢速均线买入，下穿卖出；支持止损止盈",
        "category": "趋势",
        "class_name": "MACrossStrategy",
        "params": {
            "fast_period": {"label": "快线周期", "type": "int", "default": 5, "min": 2, "max": 50},
            "slow_period": {"label": "慢线周期", "type": "int", "default": 20, "min": 5, "max": 200},
            "stop_loss": {"label": "止损比例", "type": "float", "default": 0.08, "min": 0, "max": 0.5},
            "take_profit": {"label": "止盈比例", "type": "float", "default": 0.15, "min": 0, "max": 1.0},
        },
    },
    {
        "strategy_id": "builtin_bollinger_band",
        "class_file": "bollinger_band_strategy.py",
        "name": "布林带策略",
        "description": "价格触及下轨买入，价格触及上轨卖出",
        "category": "均值回归",
        "class_name": "BollingerBandStrategy",
        "params": {
            "period": {"label": "周期", "type": "int", "default": 20, "min": 5, "max": 100},
            "devfactor": {"label": "标准差倍数", "type": "float", "default": 2.0, "min": 1.0, "max": 5.0},
        },
    },
    {
        "strategy_id": "builtin_rsi",
        "class_file": "rsi_strategy.py",
        "name": "RSI 策略",
        "description": "RSI低于超卖阈值买入，高于超买阈值卖出",
        "category": "均值回归",
        "class_name": "RSIStrategy",
        "params": {
            "period": {"label": "周期", "type": "int", "default": 14, "min": 5, "max": 50},
            "oversold": {"label": "超卖阈值", "type": "int", "default": 30, "min": 10, "max": 40},
            "overbought": {"label": "超买阈值", "type": "int", "default": 70, "min": 60, "max": 90},
        },
    },
    {
        "strategy_id": "builtin_momentum",
        "class_file": "momentum_strategy.py",
        "name": "动量策略",
        "description": "动量指标上穿零线买入，下穿零线卖出",
        "category": "趋势",
        "class_name": "MomentumStrategy",
        "params": {
            "period": {"label": "周期", "type": "int", "default": 10, "min": 3, "max": 50},
            "threshold": {"label": "阈值", "type": "float", "default": 0, "min": -10, "max": 10},
        },
    },
    {
        "strategy_id": "builtin_sma_hold",
        "class_file": "sma_hold_strategy.py",
        "name": "均线持有策略",
        "description": "价格站上均线买入，持有固定K线后卖出",
        "category": "趋势",
        "class_name": "SMAHoldStrategy",
        "params": {
            "period_value": {"label": "均线周期", "type": "int", "default": 15, "min": 5, "max": 120},
            "hold_bars": {"label": "持有K线数", "type": "int", "default": 5, "min": 1, "max": 60},
        },
    },
    {
        "strategy_id": "builtin_donchian_atr",
        "class_file": "donchian_atr_strategy.py",
        "name": "唐奇安 ATR 策略",
        "description": "通道突破入场，结合 ATR 风险控制与加仓",
        "category": "突破",
        "class_name": "DonchianATRStrategy",
        "params": {
            "entry_period": {"label": "入场周期", "type": "int", "default": 20, "min": 5, "max": 120},
            "exit_period": {"label": "出场周期", "type": "int", "default": 10, "min": 2, "max": 60},
            "atr_period": {"label": "ATR周期", "type": "int", "default": 14, "min": 5, "max": 60},
            "risk_pct": {"label": "风险比例", "type": "float", "default": 0.01, "min": 0.001, "max": 0.1},
            "max_pyramids": {"label": "最大加仓次数", "type": "int", "default": 4, "min": 1, "max": 10},
        },
    },
    {
        "strategy_id": "builtin_atr_breakout",
        "class_file": "atr_breakout_strategy.py",
        "name": "ATR 突破策略",
        "description": "均线为中轴，价格突破 ATR 通道入场",
        "category": "突破",
        "class_name": "ATRBreakoutStrategy",
        "params": {
            "period_ma": {"label": "均线周期", "type": "int", "default": 14, "min": 5, "max": 120},
            "atr_period": {"label": "ATR周期", "type": "int", "default": 14, "min": 5, "max": 60},
            "atr_mult": {"label": "ATR倍数", "type": "float", "default": 0.3, "min": 0.1, "max": 5.0},
        },
    },
    {
        "strategy_id": "builtin_rumi",
        "class_file": "rumi_strategy.py",
        "name": "RUMI 趋势策略",
        "description": "基于 RUMI 零轴突破与 ATR 风险控制",
        "category": "趋势",
        "class_name": "RUMIStrategy",
        "params": {
            "fast_period": {"label": "快线周期", "type": "int", "default": 5, "min": 2, "max": 30},
            "slow_period": {"label": "慢线周期", "type": "int", "default": 60, "min": 10, "max": 200},
            "rumi_window": {"label": "RUMI平滑", "type": "int", "default": 20, "min": 5, "max": 80},
            "atr_period": {"label": "ATR周期", "type": "int", "default": 20, "min": 5, "max": 80},
            "trailing_percent": {"label": "止损百分比", "type": "float", "default": 0.01, "min": 0.001, "max": 0.2},
            "risk_pct": {"label": "风险比例", "type": "float", "default": 0.005, "min": 0.001, "max": 0.1},
            "capital": {"label": "策略资金", "type": "float", "default": 100000, "min": 1000, "max": 100000000},
        },
    },
    {
        "strategy_id": "builtin_rbreaker",
        "class_file": "rbreaker_strategy.py",
        "name": "R-Breaker 策略",
        "description": "结合观察价、反转价与突破价的日内/多周期策略",
        "category": "突破",
        "class_name": "RBreakerStrategy",
        "params": {
            "observe_percent": {"label": "观察系数", "type": "float", "default": 0.35, "min": 0.05, "max": 1.0},
            "reverse_percent": {"label": "反转系数", "type": "float", "default": 0.07, "min": 0.01, "max": 0.5},
            "break_percent": {"label": "突破系数", "type": "float", "default": 0.25, "min": 0.05, "max": 1.0},
            "atr_period": {"label": "ATR周期", "type": "int", "default": 14, "min": 5, "max": 60},
            "atr_mult_stoploss": {"label": "止损ATR倍数", "type": "float", "default": 1.5, "min": 0.5, "max": 5.0},
            "atr_mult_takeprofit": {"label": "止盈ATR倍数", "type": "float", "default": 3.0, "min": 0.5, "max": 10.0},
        },
    },
    {
        "strategy_id": "builtin_grid",
        "class_file": "grid_strategy.py",
        "name": "网格交易策略",
        "description": "低买高卖网格震荡市场，自动低买高卖赚取波动收益",
        "category": "套利",
        "class_name": "GridStrategy",
        "params": {
            "grid_size": {"label": "网格间距(%)", "type": "float", "default": 0.02, "min": 0.001, "max": 0.1},
            "grid_count": {"label": "网格层数", "type": "int", "default": 10, "min": 2, "max": 50},
            "upper_price": {"label": "价格上限", "type": "float", "default": 0.0, "min": 0, "max": 9999},
            "lower_price": {"label": "价格下限", "type": "float", "default": 0.0, "min": 0, "max": 9999},
            "base_volume": {"label": "基础交易量", "type": "int", "default": 100, "min": 1, "max": 100000},
            "max_position": {"label": "最大持仓", "type": "int", "default": 10000, "min": 100, "max": 1000000},
        },
    },
]


def main() -> int:
    import sqlite3
    from datetime import datetime, timezone

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    db_path = Path(__file__).resolve().parent.parent.parent / "data" / "app" / "unified.db"
    if not db_path.exists():
        print(f"❌ 数据库不存在: {db_path}")
        return 1

    # builtin 策略源文件已迁出仓库（2026-11-02）：执行代码单一真源为 quant_strategies，
    # 原始 .py 位于桌面备份 builtin-disk-backup-20261102。重导时从此处读取；
    # 可用环境变量 BUILTIN_SRC_DIR 覆盖源目录。
    strategies_dir = Path(os.environ.get("BUILTIN_SRC_DIR", r"C:/Users/Scarcity/Desktop/builtin-disk-backup-20261102"))

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row

    injected = []
    skipped = []

    for entry in _BUILTIN:
        src_path = strategies_dir / entry["class_file"]
        if not src_path.exists():
            skipped.append(f"{entry['strategy_id']} 源码不存在: {src_path}")
            continue

        code = src_path.read_text(encoding="utf-8")
        params_json = json.dumps(entry["params"], ensure_ascii=False)

        row = conn.execute(
            "SELECT id, code, params FROM quant_strategies WHERE id=?",
            (entry["strategy_id"],),
        ).fetchone()

        if row:
            if row["code"] == code and row["params"] == params_json:
                skipped.append(f"{entry['strategy_id']} 已存在且内容一致")
                continue
            conn.execute(
                "UPDATE quant_strategies SET code=?, params=?, name=?, description=?, updated_at=? WHERE id=?",
                (
                    code,
                    params_json,
                    entry["name"],
                    entry["description"],
                    now,
                    entry["strategy_id"],
                ),
            )
            injected.append(f"{entry['strategy_id']} (更新)")
        else:
            conn.execute(
                """INSERT INTO quant_strategies
                   (id, user_id, name, description, code, params, category, asset_scope,
                    owner_scope, origin, requires_special_data, data_profile, status, tags,
                    created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 'ohlcv', 'active', ?, ?, ?)""",
                (
                    entry["strategy_id"],
                    "system",
                    entry["name"],
                    entry["description"],
                    code,
                    params_json,
                    entry["category"],
                    "stock",
                    "system",
                    "builtin",
                    json.dumps(["builtin", entry["category"]], ensure_ascii=False),
                    now,
                    now,
                ),
            )
            injected.append(entry["strategy_id"])

    conn.commit()

    # 验证
    total = conn.execute("SELECT COUNT(*) FROM quant_strategies").fetchone()[0]
    by_origin = conn.execute("SELECT origin, COUNT(*) FROM quant_strategies GROUP BY origin").fetchall()

    print(f"✅ 注入/更新 {len(injected)} 个内置策略:")
    for s in injected:
        print(f"  + {s}")
    if skipped:
        print(f"\n⏭️  跳过 {len(skipped)} 个:")
        for s in skipped:
            print(f"  - {s}")
    print(f"\n📊 DB 现状: total={total}")
    for r in by_origin:
        print(f"  origin={r[0]}: {r[1]}")

    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
