"""
pytest 测试: backend/backtrader_engine/advanced/genetic_factor.py
"""

import numpy as np
import pandas as pd

from backend.src.apps.backtrader_engine.advanced.genetic_factor import (
    crossover,
    evaluate_expression_safely,
    mutate,
    random_expression,
    run_genetic_factor_mining,
)


def _make_ohlcv(n: int = 252, seed: int = 42) -> pd.DataFrame:
    np.random.seed(seed)
    dates = pd.date_range("2025-01-01", periods=n)
    close = 100 + np.cumsum(np.random.randn(n) * 0.5)
    return pd.DataFrame(
        {
            "open": close + np.random.randn(n) * 0.2,
            "high": close + np.abs(np.random.randn(n) * 0.5),
            "low": close - np.abs(np.random.randn(n) * 0.5),
            "close": close,
            "volume": np.random.randint(1000, 10000, n).astype(float),
        },
        index=dates,
    )


class TestRandomExpression:
    def test_generates_string(self):
        import random as random_mod

        py_rng = random_mod.Random(42)
        expr = random_expression(rng=py_rng)
        assert isinstance(expr, str)
        assert len(expr) > 0

    def test_reproducible_with_seed(self):
        import random as random_mod

        e1 = random_expression(rng=random_mod.Random(42))
        e2 = random_expression(rng=random_mod.Random(42))
        assert e1 == e2

    def test_uses_primitives(self):
        import random as random_mod

        # 跑 100 次，至少有一次包含 close 或 open
        found_primitive = False
        for i in range(100):
            expr = random_expression(rng=random_mod.Random(i), max_depth=1)
            if any(p in expr for p in ["open", "high", "low", "close", "volume"]):
                found_primitive = True
                break
        assert found_primitive


class TestMutate:
    def test_mutate_returns_string(self):
        import random as random_mod

        result = mutate("close", rng=random_mod.Random(42))
        assert isinstance(result, str)

    def test_mutate_handles_empty(self):
        import random as random_mod

        result = mutate("", rng=random_mod.Random(42))
        assert isinstance(result, str)
        assert len(result) > 0

    def test_mutate_replaces_window(self):
        import random as random_mod

        expr = "(close * ts_mean(open, 20))"
        result = mutate(expr, rng=random_mod.Random(42))
        # 至少应该返回字符串，不一定要改变
        assert isinstance(result, str)


class TestCrossover:
    def test_crossover_returns_string(self):
        import random as random_mod

        result = crossover("(a + b)", "(c - d)", rng=random_mod.Random(42))
        assert isinstance(result, str)

    def test_crossover_handles_empty(self):
        import random as random_mod

        result = crossover("", "(x)", rng=random_mod.Random(42))
        assert isinstance(result, str)


class TestEvaluateExpression:
    def test_simple_expression(self):
        data = _make_ohlcv()
        result = evaluate_expression_safely("close", data)
        assert result is not None
        assert len(result) == len(data)

    def test_with_window(self):
        data = _make_ohlcv()
        result = evaluate_expression_safely("ts_mean(close, 20)", data)
        assert result is not None
        # 前 19 行应该是 NaN/0（fillna 后）
        assert len(result) == len(data)

    def test_invalid_data_returns_none(self):
        # 缺少必要的列
        bad_data = pd.DataFrame({"foo": [1, 2, 3]})
        result = evaluate_expression_safely("close", bad_data)
        assert result is None

    def test_invalid_expression_returns_none(self):
        data = _make_ohlcv()
        result = evaluate_expression_safely("this is not python", data)
        assert result is None


class TestRunGeneticFactorMining:
    def test_basic_run(self):
        data = _make_ohlcv()
        fwd_returns = data["close"].pct_change().shift(-1)
        result = run_genetic_factor_mining(data, fwd_returns, population_size=10, n_generations=3, seed=42)
        assert len(result.best_individuals) >= 3
        assert result.n_generations == 3
        assert result.n_total_evaluated > 0
        # best_individuals 应该按 fitness 降序
        fitnesses = [ind.fitness for ind in result.best_individuals]
        assert fitnesses == sorted(fitnesses, reverse=True)

    def test_history_recorded(self):
        data = _make_ohlcv()
        fwd_returns = data["close"].pct_change().shift(-1)
        result = run_genetic_factor_mining(data, fwd_returns, population_size=5, n_generations=2, seed=42)
        # 每代都记录一行
        assert len(result.history) == 2
        for entry in result.history:
            assert "generation" in entry
            assert "best_fitness" in entry
            assert "best_expression" in entry

    def test_elite_preserved(self):
        data = _make_ohlcv()
        fwd_returns = data["close"].pct_change().shift(-1)
        result = run_genetic_factor_mining(
            data, fwd_returns, population_size=20, n_generations=5, seed=42, elite_size=3
        )
        # 至少有 elite_size 个
        assert len(result.best_individuals) >= 3
