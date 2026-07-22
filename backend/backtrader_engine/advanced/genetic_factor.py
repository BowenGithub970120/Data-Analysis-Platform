"""
Genetic Factor Mining
=====================
基于遗传算法的因子挖掘：
1. 因子用 AST 表达式表示（与现有 factor_engine 复用）
2. 个体 = 因子表达式
3. 适应度 = IC / ICIR / Sharpe
4. 进化 = 变异 + 交叉 + 选择

对标：qlib 的 AutoAlpha
MVP 范围：单标的 + 简单适应度 + 固定代数
"""

from __future__ import annotations

import logging
import random
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


@dataclass
class GeneIndividual:
    """遗传算法个体"""

    id: int
    expression: str
    fitness: float = 0.0
    generation: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class GeneticResult:
    """遗传算法结果"""

    best_individuals: list[GeneIndividual]
    history: list[dict[str, Any]] = field(default_factory=list)
    n_generations: int = 0
    n_total_evaluated: int = 0

    def summary(self) -> dict[str, Any]:
        return {
            "n_generations": self.n_generations,
            "n_total_evaluated": self.n_total_evaluated,
            "best_individuals": [
                {"expression": ind.expression, "fitness": ind.fitness, "generation": ind.generation}
                for ind in self.best_individuals
            ],
        }


# ── 因子表达式基础片段 ──────────────────────────────────────────────
PRIMITIVES = ["open", "high", "low", "close", "volume"]
OPERATORS = ["+", "-", "*", "/"]
WINDOWS = [5, 10, 20, 30, 60]


def random_expression(max_depth: int = 3, rng: random.Random | None = None) -> str:
    """
    随机生成一个因子表达式字符串
    MVP 范围：仅支持简单算术 + 滚动窗口
    """
    rng = rng or random.Random()

    def gen(depth: int) -> str:
        if depth == 0 or (depth < max_depth and rng.random() < 0.3):
            return rng.choice(PRIMITIVES)

        op = rng.choice(OPERATORS)
        window = rng.choice(WINDOWS)
        left = gen(depth - 1)
        right = gen(depth - 1)
        return f"({left} {op} ts_mean({right}, {window}))"

    return gen(max_depth)


def mutate(expression: str, rng: random.Random | None = None) -> str:
    """
    变异：替换一个窗口值或操作符
    """
    rng = rng or random.Random()
    if not expression:
        return random_expression()

    mutation_type = rng.choice(["window", "operator", "replace"])

    if mutation_type == "window" and "ts_mean" in expression:
        new_window = rng.choice(WINDOWS)
        import re

        expressions = re.findall(r"ts_mean\([^,]+, \d+\)", expression)
        if expressions:
            target = rng.choice(expressions)
            new_target = re.sub(r", \d+\)", f", {new_window})", target)
            return expression.replace(target, new_target, 1)

    if mutation_type == "operator":
        new_op = rng.choice(OPERATORS)
        op_idx = -1
        for i, ch in enumerate(expression):
            if ch in OPERATORS:
                op_idx = i
                break
        if op_idx >= 0:
            return expression[:op_idx] + new_op + expression[op_idx + 1 :]

    # fallback: 重新生成
    return random_expression(rng=rng)


def crossover(parent1: str, parent2: str, rng: random.Random | None = None) -> str:
    """
    交叉：交换两个父代的部分子树
    MVP 简化：随机选一个深度切片拼接
    """
    rng = rng or random.Random()
    if not parent1 or not parent2:
        return parent1 or parent2

    p1_parens = [i for i, ch in enumerate(parent1) if ch == "("]
    p2_parens = [i for i, ch in enumerate(parent2) if ch == "("]

    if not p1_parens or not p2_parens:
        return parent1

    cut = rng.choice(p1_parens)
    cut2 = rng.choice(p2_parens)
    return parent1[:cut] + parent2[cut2:]


def evaluate_expression_safely(expression: str, data: pd.DataFrame) -> pd.Series | None:
    """
    在数据上求值因子表达式
    返回 None 表示求值失败
    """
    if data is None or data.empty:
        return None

    if not all(col in data.columns for col in PRIMITIVES):
        return None

    local_dict = {col: data[col] for col in PRIMITIVES}
    local_dict["ts_mean"] = lambda s, w: s.rolling(window=w, min_periods=1).mean() if hasattr(s, "rolling") else s
    local_dict["ts_std"] = lambda s, w: (
        s.rolling(window=w, min_periods=1).std().fillna(0) if hasattr(s, "rolling") else s
    )

    try:
        result = eval(expression, {"__builtins__": {}}, local_dict)
        if not isinstance(result, pd.Series):
            return None
        return result.fillna(0)
    except Exception as e:
        logger.exception("Unexpected error in genetic_factor")

        return None


def compute_ic(factor: pd.Series, forward_returns: pd.Series) -> float:
    """
    计算 IC（Rank Information Coefficient）
    返回 -1~1 之间的值
    """
    if factor is None or forward_returns is None or len(factor) < 10:
        return 0.0
    df = pd.DataFrame({"f": factor, "r": forward_returns}).dropna()
    if len(df) < 10:
        return 0.0
    try:
        return float(df["f"].corr(df["r"]))
    except Exception as e:
        logger.exception("Unexpected error in genetic_factor")

        return 0.0


def run_genetic_factor_mining(
    data: pd.DataFrame,
    forward_returns: pd.Series,
    population_size: int = 30,
    n_generations: int = 10,
    mutation_rate: float = 0.3,
    crossover_rate: float = 0.5,
    elite_size: int = 3,
    seed: int = 42,
    fitness_fn: Callable[[pd.Series, pd.Series], float] | None = None,
) -> GeneticResult:
    """
    主入口：执行遗传因子挖掘

    Args:
        data: OHLCV 数据（必须包含 open/high/low/close/volume）
        forward_returns: 前瞻收益（与 data 同长度）
        population_size: 种群大小
        n_generations: 进化代数
        mutation_rate: 变异概率
        crossover_rate: 交叉概率
        elite_size: 精英保留数
        seed: 随机种子
        fitness_fn: 自定义适应度函数，接收 (factor, forward_returns) 返回 float

    Returns:
        GeneticResult
    """
    rng = random.Random(seed)
    np.random.seed(seed)

    if fitness_fn is None:
        fitness_fn = compute_ic

    # 初始化种群
    population: list[GeneIndividual] = []
    for i in range(population_size):
        expr = random_expression(rng=rng)
        factor = evaluate_expression_safely(expr, data)
        fitness = fitness_fn(factor, forward_returns) if factor is not None else 0.0
        population.append(GeneIndividual(id=i, expression=expr, fitness=fitness, generation=0))

    history: list[dict[str, Any]] = []
    n_total = population_size

    for gen in range(n_generations):
        # 适应度排序
        population.sort(key=lambda x: x.fitness, reverse=True)

        # 记录历史
        best = population[0]
        history.append(
            {
                "generation": gen,
                "best_fitness": best.fitness,
                "best_expression": best.expression,
                "avg_fitness": float(np.mean([p.fitness for p in population])),
            }
        )

        logger.info("Gen %d: best_fitness=%.4f, expr=%s", gen, best.fitness, best.expression[:50])

        # 精英保留
        new_population = population[:elite_size]

        # 生成后代
        while len(new_population) < population_size:
            # 选择父代（锦标赛）
            k = 3
            tournament = rng.sample(population, min(k, len(population)))
            parent1 = max(tournament, key=lambda x: x.fitness)
            tournament = rng.sample(population, min(k, len(population)))
            parent2 = max(tournament, key=lambda x: x.fitness)

            # 交叉
            if rng.random() < crossover_rate:
                child_expr = crossover(parent1.expression, parent2.expression, rng)
            else:
                child_expr = parent1.expression

            # 变异
            if rng.random() < mutation_rate:
                child_expr = mutate(child_expr, rng)

            # 评估
            factor = evaluate_expression_safely(child_expr, data)
            fitness = fitness_fn(factor, forward_returns) if factor is not None else 0.0
            n_total += 1
            new_population.append(
                GeneIndividual(id=n_total, expression=child_expr, fitness=fitness, generation=gen + 1)
            )

        population = new_population

    # 最终排序
    population.sort(key=lambda x: x.fitness, reverse=True)
    best = population[: max(elite_size, 5)]

    return GeneticResult(best_individuals=best, history=history, n_generations=n_generations, n_total_evaluated=n_total)
