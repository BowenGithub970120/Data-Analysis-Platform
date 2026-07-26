"""Iterative parameter-space optimizers for the experiment pipeline.

Two algorithms are exposed:

* ``DifferentialEvolutionOptimizer`` — classic ``rand/1/bin`` DE adapted for
  the discrete index-encoded parameter spaces we already use for grid/random
  search.
* ``TPEOptimizer`` — a lightweight Tree-structured Parzen Estimator.

Both optimizers share an ``ask`` / ``tell`` contract so the runner can drive
them in the same loop.
"""

from __future__ import annotations

import math
import random
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------


def normalize_space(parameter_space: dict[str, Any]) -> dict[str, list[Any]]:
    """Materialise every parameter spec to an explicit list of values."""
    out: dict[str, list[Any]] = {}
    for path, spec in (parameter_space or {}).items():
        values = _resolve_values(spec)
        if values:
            out[str(path)] = values
    return out


def _resolve_values(spec: Any) -> list[Any]:
    if isinstance(spec, list):
        return list(spec)
    if isinstance(spec, tuple):
        return list(spec)
    if isinstance(spec, dict):
        minimum = spec.get("min")
        maximum = spec.get("max")
        step = spec.get("step", 1)
        if minimum is None or maximum is None:
            return []
        if step == 0:
            return [minimum]
        values: list[Any] = []
        cursor = minimum
        while cursor <= maximum + 1e-12:
            values.append(round(cursor, 10) if isinstance(cursor, float) else cursor)
            cursor += step
        return values
    return [spec]


def _index_to_overrides(
    index_vec: list[int],
    keys: list[str],
    values_by_key: dict[str, list[Any]],
) -> dict[str, Any]:
    overrides: dict[str, Any] = {}
    for i, key in enumerate(keys):
        vlist = values_by_key[key]
        idx = max(0, min(len(vlist) - 1, int(round(index_vec[i]))))
        overrides[key] = vlist[idx]
    return overrides


def _overrides_to_index(
    overrides: dict[str, Any],
    keys: list[str],
    values_by_key: dict[str, list[Any]],
) -> list[int]:
    out: list[int] = []
    for key in keys:
        vlist = values_by_key[key]
        v = overrides.get(key)
        try:
            out.append(vlist.index(v))
        except ValueError:
            out.append(0)
    return out


# ---------------------------------------------------------------------------
# Differential Evolution
# ---------------------------------------------------------------------------


@dataclass
class _DEMember:
    index_vec: list[float]
    overrides: dict[str, Any]
    score: float = float("-inf")


class DifferentialEvolutionOptimizer:
    """Classic DE (``rand/1/bin``) over index-encoded discrete parameters."""

    def __init__(
        self,
        parameter_space: dict[str, Any],
        *,
        max_evals: int = 32,
        population_size: int | None = None,
        f: float = 0.6,
        cr: float = 0.7,
        seed: int = 0xC0DE,
    ) -> None:
        self.values_by_key = normalize_space(parameter_space)
        self.keys = list(self.values_by_key.keys())
        if not self.keys:
            raise ValueError("DE optimizer requires a non-empty parameterSpace")

        self.max_evals = max(8, int(max_evals))
        if population_size is None:
            population_size = max(4, min(12, self.max_evals // 3))
        self.population_size = int(population_size)
        self.f = float(f)
        self.cr = float(cr)
        self.rng = random.Random(seed)

        self.population: list[_DEMember] = []
        self.evaluations_used = 0
        self._initialised = False
        self._pending: list[tuple[int, _DEMember]] = []
        self._mode = "init"

    def ask(self, batch_size: int | None = None) -> list[dict[str, Any]]:
        if self.evaluations_used >= self.max_evals:
            return []

        batch_size = int(batch_size or self.population_size)
        budget_left = self.max_evals - self.evaluations_used
        batch_size = max(1, min(batch_size, budget_left))

        if not self._initialised:
            return self._seed_population(batch_size)
        return self._generate_trials(batch_size)

    def tell(self, results: Iterable[tuple[dict[str, Any], float]]) -> None:
        results = list(results)
        if len(results) != len(self._pending):
            n = min(len(results), len(self._pending))
            results = results[:n]
            pending = self._pending[:n]
        else:
            pending = self._pending

        for (target_idx, candidate), (_overrides, score) in zip(pending, results, strict=False):
            candidate.score = float(score or 0.0)
            self.evaluations_used += 1

            if self._mode == "init":
                if 0 <= target_idx < len(self.population):
                    self.population[target_idx] = candidate
                else:
                    self.population.append(candidate)
            else:
                if 0 <= target_idx < len(self.population):
                    incumbent = self.population[target_idx]
                    if candidate.score >= incumbent.score:
                        self.population[target_idx] = candidate

        self._pending = []

        if self._mode == "init" and len(self.population) >= self.population_size:
            self._initialised = True
            self._mode = "evolve"

    def best(self) -> dict[str, Any] | None:
        if not self.population:
            return None
        best = max(self.population, key=lambda m: m.score)
        return {"overrides": best.overrides, "score": best.score}

    def _seed_population(self, batch_size: int) -> list[dict[str, Any]]:
        needed = self.population_size - len(self.population) - len(self._pending)
        n = max(1, min(batch_size, needed))
        proposals: list[dict[str, Any]] = []
        for slot in range(n):
            index_vec: list[float] = []
            for key in self.keys:
                hi = len(self.values_by_key[key]) - 1
                index_vec.append(float(self.rng.randint(0, max(0, hi))))
            overrides = _index_to_overrides(
                [int(round(v)) for v in index_vec],
                self.keys,
                self.values_by_key,
            )
            member = _DEMember(index_vec=index_vec, overrides=overrides)
            target_idx = len(self.population) + len(self._pending) + slot
            self._pending.append((target_idx, member))
            proposals.append(overrides)
        return proposals

    def _generate_trials(self, batch_size: int) -> list[dict[str, Any]]:
        proposals: list[dict[str, Any]] = []
        for slot in range(batch_size):
            target = (self.evaluations_used + slot) % self.population_size
            trial_vec = self._mutate_and_crossover(target)
            overrides = _index_to_overrides(
                [int(round(v)) for v in trial_vec],
                self.keys,
                self.values_by_key,
            )
            member = _DEMember(index_vec=trial_vec, overrides=overrides)
            self._pending.append((target, member))
            proposals.append(overrides)
        return proposals

    def _mutate_and_crossover(self, target_idx: int) -> list[float]:
        pop = self.population
        n = len(pop)
        indices = [i for i in range(n) if i != target_idx]
        self.rng.shuffle(indices)
        a, b, c = indices[0], indices[1 % (n - 1) if n > 2 else 0], indices[2 % (n - 1) if n > 3 else 0]
        donor_a = pop[a].index_vec
        donor_b = pop[b].index_vec
        donor_c = pop[c].index_vec
        target = pop[target_idx].index_vec

        mutant = [donor_a[i] + self.f * (donor_b[i] - donor_c[i]) for i in range(len(self.keys))]

        trial = list(target)
        j_rand = self.rng.randint(0, len(self.keys) - 1)
        for i in range(len(self.keys)):
            if self.rng.random() < self.cr or i == j_rand:
                trial[i] = mutant[i]

        for i, key in enumerate(self.keys):
            hi = len(self.values_by_key[key]) - 1
            if trial[i] < 0:
                trial[i] = -trial[i]
            if trial[i] > hi:
                trial[i] = 2 * hi - trial[i]
            trial[i] = max(0.0, min(float(hi), trial[i]))
        return trial


# ---------------------------------------------------------------------------
# Tree-structured Parzen Estimator (lightweight)
# ---------------------------------------------------------------------------


class TPEOptimizer:
    """Lightweight TPE-like sampler."""

    def __init__(
        self,
        parameter_space: dict[str, Any],
        *,
        max_evals: int = 32,
        startup_trials: int = 8,
        gamma: float = 0.25,
        seed: int = 0xC0DE,
    ) -> None:
        self.values_by_key = normalize_space(parameter_space)
        self.keys = list(self.values_by_key.keys())
        if not self.keys:
            raise ValueError("TPE optimizer requires a non-empty parameterSpace")

        self.max_evals = max(8, int(max_evals))
        self.startup_trials = max(4, min(int(startup_trials), self.max_evals // 2 or 4))
        self.gamma = float(gamma)
        self.rng = random.Random(seed)

        self.history: list[tuple[list[int], dict[str, Any], float]] = []
        self._pending: list[tuple[list[int], dict[str, Any]]] = []
        self.evaluations_used = 0

    def ask(self, batch_size: int | None = None) -> list[dict[str, Any]]:
        if self.evaluations_used >= self.max_evals:
            return []
        n = int(batch_size or 4)
        budget_left = self.max_evals - self.evaluations_used
        n = max(1, min(n, budget_left))

        proposals: list[dict[str, Any]] = []
        for _ in range(n):
            if len(self.history) < self.startup_trials:
                idx_vec = self._random_index_vec()
            else:
                idx_vec = self._sample_via_tpe()
            overrides = _index_to_overrides(idx_vec, self.keys, self.values_by_key)
            self._pending.append((idx_vec, overrides))
            proposals.append(overrides)
        return proposals

    def tell(self, results: Iterable[tuple[dict[str, Any], float]]) -> None:
        results = list(results)
        n = min(len(results), len(self._pending))
        for i in range(n):
            idx_vec, _overrides = self._pending[i]
            _override, score = results[i]
            self.history.append((idx_vec, _override, float(score or 0.0)))
            self.evaluations_used += 1
        self._pending = self._pending[n:]

    def best(self) -> dict[str, Any] | None:
        if not self.history:
            return None
        idx_vec, overrides, score = max(self.history, key=lambda h: h[2])
        return {"overrides": overrides, "score": score}

    def _random_index_vec(self) -> list[int]:
        return [self.rng.randint(0, max(0, len(self.values_by_key[key]) - 1)) for key in self.keys]

    def _sample_via_tpe(self) -> list[int]:
        sorted_hist = sorted(self.history, key=lambda h: h[2], reverse=True)
        n_good = max(2, int(math.ceil(len(sorted_hist) * self.gamma)))
        good = sorted_hist[:n_good]
        bad = sorted_hist[n_good:]

        progress = min(1.0, self.evaluations_used / max(1, self.max_evals))
        sigma_frac = max(0.05, 0.25 * (1.0 - progress))

        best_idx: list[int] | None = None
        best_distance = -1.0
        for _ in range(4):
            seed_trial = self.rng.choice(good)
            seed_vec = seed_trial[0]
            candidate: list[int] = []
            for i, key in enumerate(self.keys):
                hi = len(self.values_by_key[key]) - 1
                sigma = max(1.0, sigma_frac * hi)
                jitter = self.rng.gauss(0.0, sigma)
                v = int(round(seed_vec[i] + jitter))
                v = max(0, min(hi, v))
                candidate.append(v)
            d = self._mean_distance(candidate, bad) if bad else 0.0
            if d > best_distance:
                best_distance = d
                best_idx = candidate
        return best_idx or self._random_index_vec()

    @staticmethod
    def _mean_distance(
        candidate: list[int],
        trials: list[tuple[list[int], dict[str, Any], float]],
    ) -> float:
        if not trials:
            return 0.0
        total = 0.0
        for trial in trials:
            vec = trial[0]
            total += math.sqrt(sum((candidate[i] - vec[i]) ** 2 for i in range(len(vec))))
        return total / len(trials)


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------


def make_optimizer(
    method: str,
    parameter_space: dict[str, Any],
    *,
    max_evals: int = 32,
    seed: int = 0xC0DE,
):
    """Construct an optimizer by method name."""
    method = str(method or "").lower()
    if method == "de":
        return DifferentialEvolutionOptimizer(
            parameter_space,
            max_evals=max_evals,
            seed=seed,
        )
    if method == "tpe":
        return TPEOptimizer(
            parameter_space,
            max_evals=max_evals,
            seed=seed,
        )
    return None
