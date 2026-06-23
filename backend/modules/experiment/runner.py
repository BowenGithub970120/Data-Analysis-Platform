"""
Experiment runner service.

Adapted from QuantDinger — import paths changed, user_id is str UUID,
BacktestRunner Protocol injection replaces QD's BacktestService.
run_ai_pipeline() now fully implemented with LLM-driven multi-round optimization.
"""

from __future__ import annotations

import contextlib
import copy
import json
import logging
import random
import time
from collections.abc import Callable
from datetime import datetime
from typing import Any

import httpx

from backend.core.config import settings
from backend.modules.experiment.evolution import StrategyEvolutionService
from backend.modules.experiment.optimizers import make_optimizer
from backend.modules.experiment.regime import MarketRegimeService
from backend.modules.experiment.scoring import StrategyScoringService

logger = logging.getLogger(__name__)

DEFAULT_MAX_ROUNDS = 3
DEFAULT_CANDIDATES_PER_ROUND = 5
EARLY_STOP_SCORE = 82.0


class ExperimentRunnerService:
    """Orchestrate market regime detection, batch backtests, scoring and evolution."""

    def __init__(
        self,
        *,
        backtest_runner: Any = None,
        regime_service: MarketRegimeService | None = None,
        scoring_service: StrategyScoringService | None = None,
        evolution_service: StrategyEvolutionService | None = None,
        kline_fetcher: Callable | None = None,
    ):
        # backtest_runner must satisfy BacktestRunner Protocol (run_strategy_snapshot)
        self.backtest_runner = backtest_runner
        self.regime_service = regime_service or MarketRegimeService()
        self.scoring_service = scoring_service or StrategyScoringService()
        self.evolution_service = evolution_service or StrategyEvolutionService()
        self._kline_fetcher = kline_fetcher
        self.evolution_service = evolution_service or StrategyEvolutionService()

    def _get_backtest_runner(self):
        if self.backtest_runner is not None:
            return self.backtest_runner
        from backend.modules.experiment.backtrader_adapter import BacktraderAdapter

        self.backtest_runner = BacktraderAdapter()
        return self.backtest_runner

    def _scorer_for_payload(self, payload: dict[str, Any]) -> StrategyScoringService:
        scoring_cfg = (payload or {}).get("scoring") or {}
        custom = scoring_cfg.get("customWeights")
        if isinstance(custom, dict) and custom:
            return StrategyScoringService(custom_weights=custom)
        return self.scoring_service

    # ------------------------------------------------------------------
    # AI pipeline — LLM-driven multi-round strategy optimization
    # ------------------------------------------------------------------

    async def run_ai_pipeline(
        self,
        *,
        user_id: str,
        payload: dict[str, Any],
        on_progress: Callable[[dict[str, Any]], None] | None = None,
    ) -> dict[str, Any]:
        """Multi-round LLM-driven optimization pipeline.

        Flow:
        1. Parse strategy description, optimization target, and parameter space.
        2. For each round:
           a. LLM suggests initial params (round 1) or optimizes params (round > 1).
           b. Run backtest with the suggested params.
           c. Score the backtest result.
           d. Report progress via callback.
           e. Check early-stop condition.
        3. Return the best params, score, and all round details.

        Falls back to random parameter search if LLM calls fail.
        """
        strategy_desc: str = str(payload.get("strategy_description") or "")
        optimization_target: str = str(payload.get("optimization_target") or "sharpe_ratio")
        max_rounds: int = int(payload.get("max_rounds") or settings.AI_PIPELINE_MAX_ROUNDS)
        early_stop_score: float = float(payload.get("early_stop_score") or settings.AI_PIPELINE_EARLY_STOP_SCORE)
        parameter_space: dict[str, Any] = payload.get("parameter_space") or {}

        base: dict[str, Any] = payload.get("base") or payload
        snapshot, start_date, end_date = self._build_snapshot(base=base, user_id=user_id)
        regime = self.detect_regime(base)
        scorer = self._scorer_for_payload(payload)

        best_params: dict[str, Any] = {}
        best_score: dict[str, Any] = {}
        best_overall: float = 0.0
        best_result: dict[str, Any] = {}
        best_snapshot: dict[str, Any] = copy.deepcopy(snapshot)
        current_params: dict[str, Any] = {}
        round_details: list[dict[str, Any]] = []
        llm_failed: bool = False

        t0 = time.time()

        for round_num in range(1, max_rounds + 1):
            round_t0 = time.time()

            # 2a. Generate / optimize parameters
            try:
                if round_num == 1:
                    current_params = await self._llm_suggest_initial_params(
                        strategy_desc=strategy_desc,
                        parameter_space=parameter_space,
                        payload=payload,
                        snapshot=snapshot,
                    )
                else:
                    current_params = await self._llm_optimize_params(
                        strategy_desc=strategy_desc,
                        current_params=current_params,
                        backtest_result=best_result,
                        score=best_score,
                        parameter_space=parameter_space,
                        optimization_target=optimization_target,
                        payload=payload,
                    )
            except Exception as exc:
                logger.warning("LLM call failed at round %d: %s — falling back to random", round_num, exc)
                llm_failed = True
                current_params = self._random_fallback_params(parameter_space)

            # 2b. Apply overrides and run backtest
            candidate_snapshot = self._apply_overrides_to_snapshot(snapshot, current_params)
            backtest_result = await self._run_backtest_with_params(
                user_id=user_id,
                snapshot=candidate_snapshot,
                start_date=start_date,
                end_date=end_date,
            )

            # 2c. Score the result
            score = scorer.score_result(backtest_result, regime=regime)
            overall = float((score or {}).get("overallScore") or 0.0)

            # Track best
            if overall > best_overall:
                best_overall = overall
                best_score = score
                best_params = copy.deepcopy(current_params)
                best_result = backtest_result
                best_snapshot = copy.deepcopy(candidate_snapshot)

            round_elapsed = round(time.time() - round_t0, 2)
            round_detail = {
                "round": round_num,
                "params": current_params,
                "score": score,
                "overallScore": overall,
                "elapsed": round_elapsed,
                "source": "random_fallback"
                if llm_failed and round_num == 1
                else "llm_suggest"
                if round_num == 1
                else "llm_optimize",
                "error": None,
            }
            round_details.append(round_detail)

            # 2d. Progress callback
            if on_progress:
                with contextlib.suppress(Exception):
                    on_progress(
                        {
                            "round": round_num,
                            "maxRounds": max_rounds,
                            "params": current_params,
                            "score": score,
                            "overallScore": overall,
                            "bestOverallScore": best_overall,
                            "elapsed": round_elapsed,
                        }
                    )

            # 2e. Early stop check
            if self._is_satisfactory(overall, early_stop_score, optimization_target):
                logger.info(
                    "AI pipeline early stop at round %d: score=%.2f >= threshold=%.2f",
                    round_num,
                    overall,
                    early_stop_score,
                )
                break

        elapsed = round(time.time() - t0, 1)

        indicator_code = snapshot.get("code") or ""
        indicator_params = self._extract_indicator_params(indicator_code)

        return {
            "regime": regime,
            "generatorHints": self._build_generator_hints(regime) if regime else {},
            "indicatorParams": indicator_params,
            "rounds": round_details,
            "rankedStrategies": [
                {
                    "name": f"ai_round_{rd['round']}",
                    "reasoning": "",
                    "source": rd["source"],
                    "overrides": rd["params"],
                    "snapshot": best_snapshot if rd["round"] == max(rd["round"] for rd in round_details) else {},
                    "score": rd["score"],
                    "result": self._slim_result(
                        best_result if rd["round"] == max(rd2["round"] for rd2 in round_details) else {}
                    ),
                }
                for rd in round_details
            ],
            "bestStrategyOutput": {
                "name": "ai_best",
                "score": best_score,
                "source": "ai_pipeline",
                "overrides": best_params,
                "snapshot": best_snapshot,
                "summary": {
                    "totalReturn": (best_result or {}).get("totalReturn"),
                    "maxDrawdown": (best_result or {}).get("maxDrawdown"),
                    "sharpeRatio": (best_result or {}).get("sharpeRatio"),
                    "totalTrades": (best_result or {}).get("totalTrades"),
                },
            },
            "experiment": {
                "totalRounds": len(round_details),
                "totalCandidates": len(round_details),
                "globalBestScore": best_overall,
                "mode": "ai",
                "maxRounds": max_rounds,
                "earlyStopScore": early_stop_score,
                "optimizationTarget": optimization_target,
                "elapsed": elapsed,
            },
            "scoringWeights": scorer.resolve_weights(regime),
        }

    # ------------------------------------------------------------------
    # AI pipeline — private helpers
    # ------------------------------------------------------------------

    async def _call_llm(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> str:
        """Call an OpenAI-compatible LLM API using httpx.

        Returns the assistant message content string.
        Raises on HTTP or API-level errors.
        """
        base_url = settings.AI_PIPELINE_LLM_BASE_URL.rstrip("/")
        api_key = settings.AI_PIPELINE_LLM_API_KEY
        model = settings.AI_PIPELINE_LLM_MODEL

        if not api_key:
            raise ValueError("AI_PIPELINE_LLM_API_KEY is not configured")

        url = f"{base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        body = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(url, headers=headers, json=body)
            response.raise_for_status()
            data = response.json()

        choices = data.get("choices") or []
        if not choices:
            raise ValueError("LLM API returned no choices")
        content = (choices[0].get("message") or {}).get("content") or ""
        if not content:
            raise ValueError("LLM API returned empty content")
        return content

    async def _llm_suggest_initial_params(
        self,
        *,
        strategy_desc: str,
        parameter_space: dict[str, Any],
        payload: dict[str, Any],
        snapshot: dict[str, Any],
    ) -> dict[str, Any]:
        """Ask LLM to suggest initial parameter values for the strategy.

        Returns a dict of parameter overrides (key: dotted path, value: suggested value).
        """
        system_prompt = (
            "You are an expert quantitative strategy parameter advisor. "
            "Given a strategy description and its parameter space, suggest optimal initial "
            "parameter values. You MUST respond with a valid JSON object where keys are "
            "parameter names (matching the parameter space keys) and values are the suggested "
            "numeric values. Do NOT include any explanation outside the JSON. "
            "Only output the JSON object."
        )

        param_space_str = json.dumps(parameter_space, indent=2, ensure_ascii=False) if parameter_space else "{}"
        snapshot_summary = {
            "market": snapshot.get("market"),
            "symbol": snapshot.get("symbol"),
            "timeframe": snapshot.get("timeframe"),
            "strategy_config": snapshot.get("strategy_config"),
            "indicator_params": snapshot.get("indicator_params"),
        }
        snapshot_str = json.dumps(snapshot_summary, indent=2, ensure_ascii=False, default=str)

        user_prompt = (
            f"Strategy Description:\n{strategy_desc}\n\n"
            f"Parameter Space:\n{param_space_str}\n\n"
            f"Strategy Context:\n{snapshot_str}\n\n"
            "Please suggest optimal initial parameter values as a JSON object. "
            "Keys must match the parameter space. Values must be within the allowed ranges."
        )

        content = await self._call_llm(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=0.7,
        )
        return self._parse_llm_params(content, parameter_space)

    async def _llm_optimize_params(
        self,
        *,
        strategy_desc: str,
        current_params: dict[str, Any],
        backtest_result: dict[str, Any],
        score: dict[str, Any],
        parameter_space: dict[str, Any],
        optimization_target: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        """Ask LLM to optimize parameters based on previous backtest results.

        Returns a dict of updated parameter overrides.
        """
        system_prompt = (
            "You are an expert quantitative strategy optimizer. "
            "Given the current parameters, backtest results, and scores, analyze the performance "
            "and suggest improved parameter values. Focus on the optimization target metric. "
            "You MUST respond with a valid JSON object where keys are parameter names "
            "(matching the parameter space keys) and values are the suggested numeric values. "
            "Do NOT include any explanation outside the JSON. Only output the JSON object."
        )

        param_space_str = json.dumps(parameter_space, indent=2, ensure_ascii=False) if parameter_space else "{}"
        current_params_str = json.dumps(current_params, indent=2, ensure_ascii=False)
        result_str = json.dumps(self._slim_result(backtest_result), indent=2, ensure_ascii=False)
        score_str = json.dumps(score, indent=2, ensure_ascii=False)

        user_prompt = (
            f"Strategy Description:\n{strategy_desc}\n\n"
            f"Optimization Target: {optimization_target}\n\n"
            f"Parameter Space:\n{param_space_str}\n\n"
            f"Current Parameters:\n{current_params_str}\n\n"
            f"Backtest Result:\n{result_str}\n\n"
            f"Score:\n{score_str}\n\n"
            "Based on the backtest results and scores, suggest improved parameter values. "
            "Adjust parameters to improve the optimization target while maintaining risk controls. "
            "Respond with a JSON object of parameter names to new values."
        )

        content = await self._call_llm(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=0.5,
        )
        return self._parse_llm_params(content, parameter_space)

    @staticmethod
    def _parse_llm_params(content: str, parameter_space: dict[str, Any]) -> dict[str, Any]:
        """Parse LLM response content into a parameter dict.

        Attempts JSON extraction. Falls back to empty dict on parse failure.
        Validates that parsed keys exist in the parameter space (if space is non-empty).
        """
        # Strip markdown code fences if present
        text = content.strip()
        if text.startswith("```"):
            lines = text.split("\n")
            # Remove first line (```json or ```) and last line (```)
            lines = [line for line in lines if not line.strip().startswith("```")]
            text = "\n".join(lines).strip()

        try:
            parsed: dict[str, Any] = json.loads(text)
        except json.JSONDecodeError:
            # Try to find JSON object in the text
            start = text.find("{")
            end = text.rfind("}") + 1
            if start >= 0 and end > start:
                try:
                    parsed = json.loads(text[start:end])
                except json.JSONDecodeError:
                    logger.warning("Failed to parse LLM params from response: %s", text[:200])
                    return {}
            else:
                logger.warning("No JSON object found in LLM response: %s", text[:200])
                return {}

        if not isinstance(parsed, dict):
            logger.warning("LLM params is not a dict: %s", type(parsed))
            return {}

        # Validate keys against parameter space (if provided)
        if parameter_space:
            valid_keys = set(parameter_space.keys())
            # Also accept dotted-path keys that start with valid parameter space keys
            filtered: dict[str, Any] = {}
            for key, value in parsed.items():
                root_key = key.split(".")[0]
                if root_key in valid_keys or not valid_keys:
                    filtered[key] = value
            return filtered

        return parsed

    @staticmethod
    def _random_fallback_params(parameter_space: dict[str, Any]) -> dict[str, Any]:
        """Generate random parameter values when LLM is unavailable.

        For each parameter in the space, picks a random value from the allowed range/list.
        Supports space formats: {"param": [v1, v2, ...]} and {"param": {"min": X, "max": Y}}.
        """
        if not parameter_space:
            return {}

        result: dict[str, Any] = {}
        for key, spec in parameter_space.items():
            if isinstance(spec, list) and spec:
                result[key] = random.choice(spec)
            elif isinstance(spec, dict):
                min_val = spec.get("min")
                max_val = spec.get("max")
                step = spec.get("step")
                if min_val is not None and max_val is not None:
                    if isinstance(min_val, int) and isinstance(max_val, int):
                        result[key] = random.randint(min_val, max_val)
                    else:
                        value = random.uniform(float(min_val), float(max_val))
                        if step is not None:
                            step_f = float(step)
                            value = round(value / step_f) * step_f
                        result[key] = round(value, 6)
                elif isinstance(spec, list) and spec:
                    result[key] = random.choice(spec)
            # If spec is a single value, use it directly
            elif spec is not None and not isinstance(spec, (list, dict)):
                result[key] = spec
        return result

    async def _run_backtest_with_params(
        self,
        *,
        user_id: str,
        snapshot: dict[str, Any],
        start_date: datetime,
        end_date: datetime,
    ) -> dict[str, Any]:
        """Execute a backtest with the given snapshot and date range.

        Returns the raw backtest result dict. Runs in a thread to avoid
        blocking the event loop since backtest_runner is synchronous.
        """
        import asyncio

        runner = self._get_backtest_runner()
        loop = asyncio.get_event_loop()
        try:
            result = await loop.run_in_executor(
                None,
                runner.run_strategy_snapshot,
                snapshot,
                start_date,
                end_date,
            )
            return result if isinstance(result, dict) else {}
        except Exception as exc:
            logger.error("Backtest execution failed in AI pipeline: %s", exc)
            return {}

    @staticmethod
    def _is_satisfactory(
        overall_score: float,
        early_stop_score: float,
        optimization_target: str,
    ) -> bool:
        """Check if the current score meets the early-stop threshold.

        The threshold is configurable; default is 82.0 (matching EARLY_STOP_SCORE).
        """
        return overall_score >= early_stop_score

    # ------------------------------------------------------------------
    # Non-AI pipelines
    # ------------------------------------------------------------------

    def run_pipeline(
        self,
        *,
        user_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        base = payload.get("base") or payload
        snapshot, start_date, end_date = self._build_snapshot(base=base, user_id=user_id)

        regime = self.detect_regime(base)
        candidates = self._build_candidates(
            base_snapshot=snapshot,
            variants=payload.get("variants") or [],
            parameter_space=payload.get("parameterSpace") or {},
            evolution=payload.get("evolution") or {},
        )

        runner = self._get_backtest_runner()
        ranked: list[dict[str, Any]] = []
        for candidate in candidates:
            result = runner.run_strategy_snapshot(
                candidate["snapshot"],
                start_date=start_date,
                end_date=end_date,
            )
            score = self.scoring_service.score_result(result, regime=regime)
            ranked.append(
                {
                    "name": candidate["name"],
                    "source": candidate["source"],
                    "overrides": candidate.get("overrides") or {},
                    "snapshot": candidate["snapshot"],
                    "score": score,
                    "result": self._slim_result(result),
                }
            )

        ranked = self.scoring_service.rank_results(ranked)
        best = ranked[0] if ranked else None

        return {
            "regime": regime,
            "generatorHints": self._build_generator_hints(regime),
            "experiment": {
                "candidateCount": len(ranked),
                "rankedCount": len(ranked),
            },
            "rankedStrategies": ranked,
            "bestStrategyOutput": self._build_best_output(best),
        }

    def run_structured_tune(
        self,
        *,
        user_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        """Grid or random search over parameterSpace."""
        base = payload.get("base") or payload
        parameter_space = payload.get("parameterSpace") or {}
        if not isinstance(parameter_space, dict) or not parameter_space:
            raise ValueError("parameterSpace is required and must be a non-empty object")

        evolution = payload.get("evolution") or {}
        max_variants = int(evolution.get("maxVariants") or 48)
        method = str(evolution.get("method") or "grid").lower()
        if method not in ("grid", "random", "de", "tpe"):
            method = "grid"
        include_baseline = payload.get("includeBaseline", True)
        scorer = self._scorer_for_payload(payload)

        t0 = time.time()
        snapshot, start_date, end_date = self._build_snapshot(base=base, user_id=user_id)
        regime = self.detect_regime(base)

        oos_enabled_input = payload.get("oosValidation", True)
        oos_window = self._compute_oos_window(start_date, end_date) if oos_enabled_input else None
        if oos_window is not None:
            train_start = oos_window["train_start"]
            train_end = oos_window["train_end"]
            oos_start = oos_window["oos_start"]
            oos_end = oos_window["oos_end"]
        else:
            train_start, train_end = start_date, end_date
            oos_start = oos_end = None

        runner = self._get_backtest_runner()

        if method in ("de", "tpe"):
            ranked = self._run_iterative_optimizer(
                method=method,
                base_snapshot=snapshot,
                parameter_space=parameter_space,
                regime=regime,
                train_start=train_start,
                train_end=train_end,
                max_evals=max_variants,
                include_baseline=include_baseline,
                scorer=scorer,
            )
        else:
            candidates = self._build_candidates(
                base_snapshot=snapshot,
                variants=payload.get("variants") or [],
                parameter_space=parameter_space,
                evolution={
                    "method": method,
                    "maxVariants": max_variants,
                    "parameterSpace": parameter_space,
                },
            )
            if not include_baseline:
                candidates = [c for c in candidates if c.get("source") != "baseline"]

            ranked = []
            for candidate in candidates:
                try:
                    result = runner.run_strategy_snapshot(
                        candidate["snapshot"],
                        start_date=train_start,
                        end_date=train_end,
                    )
                except Exception as exc:
                    logger.error("structured_tune backtest failed for %s: %s", candidate.get("name"), exc)
                    result = {}
                score = scorer.score_result(result, regime=regime)
                ranked.append(
                    {
                        "name": candidate["name"],
                        "reasoning": "",
                        "source": candidate["source"],
                        "overrides": candidate.get("overrides") or {},
                        "snapshot": candidate["snapshot"],
                        "score": score,
                        "result": self._slim_result(result),
                    }
                )

        ranked = scorer.rank_results(ranked)
        if oos_start is not None and oos_end is not None:
            self._evaluate_oos(ranked, oos_start=oos_start, oos_end=oos_end, regime=regime, scorer=scorer)
        best = ranked[0] if ranked else None
        elapsed = round(time.time() - t0, 1)
        global_best_score = float((best or {}).get("score", {}).get("overallScore", 0) or 0)

        indicator_code = snapshot.get("code") or ""
        indicator_params = self._extract_indicator_params(indicator_code)

        oos_meta = None
        if oos_start is not None and oos_end is not None:
            oos_meta = {
                "enabled": True,
                "trainStart": train_start.strftime("%Y-%m-%d"),
                "trainEnd": train_end.strftime("%Y-%m-%d"),
                "oosStart": oos_start.strftime("%Y-%m-%d"),
                "oosEnd": oos_end.strftime("%Y-%m-%d"),
                "trainRatio": 0.7,
            }

        return {
            "regime": regime,
            "generatorHints": self._build_generator_hints(regime) if regime else {},
            "indicatorParams": indicator_params,
            "rounds": [
                {
                    "round": 1,
                    "bestScore": global_best_score,
                    "globalBestScore": global_best_score,
                    "candidateCount": len(ranked),
                    "elapsed": elapsed,
                    "error": None,
                }
            ],
            "rankedStrategies": ranked[:50],
            "bestStrategyOutput": self._build_best_output(best),
            "oosValidation": oos_meta,
            "scoringWeights": scorer.resolve_weights(regime),
            "experiment": {
                "totalRounds": 1,
                "totalCandidates": len(ranked),
                "globalBestScore": global_best_score,
                "mode": "structured",
                "method": method,
                "maxVariants": max_variants,
            },
        }

    def detect_regime(self, base: dict[str, Any]) -> dict[str, Any]:
        market = str(base.get("market") or "Crypto")
        symbol = str(base.get("symbol") or "")
        timeframe = str(base.get("timeframe") or "1D")
        start_date, end_date = self._parse_dates(base)
        # Fetch kline data through market data adapter
        df = self._fetch_kline_data(market, symbol, timeframe, start_date, end_date)
        return self.regime_service.detect(df, symbol=symbol, market=market, timeframe=timeframe)

    def _fetch_kline_data(self, market: str, symbol: str, timeframe: str, start_date: datetime, end_date: datetime):
        """Fetch kline/OHLCV data for regime detection.

        Uses the injected kline_fetcher callback if provided (dependency injection).
        Falls back to an internal minimal implementation that returns an empty DataFrame.
        The Module layer must NOT import from the Service layer.
        """
        if self._kline_fetcher is not None:
            try:
                return self._kline_fetcher(
                    symbol=symbol,
                    market=market,
                    timeframe=timeframe,
                    start_date=start_date,
                    end_date=end_date,
                )
            except Exception as exc:
                logger.warning("kline_fetcher callback failed: %s — returning empty DataFrame", exc)
                import pandas as pd

                return pd.DataFrame()

        import pandas as pd

        return pd.DataFrame()

    def _run_iterative_optimizer(
        self,
        *,
        method: str,
        base_snapshot: dict[str, Any],
        parameter_space: dict[str, Any],
        regime: dict[str, Any],
        train_start: datetime,
        train_end: datetime,
        max_evals: int,
        include_baseline: bool = True,
        scorer: StrategyScoringService | None = None,
    ) -> list[dict[str, Any]]:
        active_scorer = scorer or self.scoring_service
        runner = self._get_backtest_runner()
        try:
            optimizer = make_optimizer(
                method,
                parameter_space,
                max_evals=max(8, int(max_evals)),
            )
        except ValueError as exc:
            logger.warning("Failed to build %s optimizer: %s — falling back to grid", method, exc)
            optimizer = None

        if optimizer is None:
            candidates = self._build_candidates(
                base_snapshot=base_snapshot,
                variants=[],
                parameter_space=parameter_space,
                evolution={
                    "method": "grid",
                    "maxVariants": max(8, int(max_evals)),
                    "parameterSpace": parameter_space,
                },
            )
            ranked: list[dict[str, Any]] = []
            for candidate in candidates:
                try:
                    result = runner.run_strategy_snapshot(
                        candidate["snapshot"],
                        start_date=train_start,
                        end_date=train_end,
                    )
                except Exception as exc:
                    logger.error("fallback backtest failed: %s", exc)
                    result = {}
                score = active_scorer.score_result(result, regime=regime)
                ranked.append(
                    {
                        "name": candidate["name"],
                        "reasoning": "",
                        "source": candidate["source"],
                        "overrides": candidate.get("overrides") or {},
                        "snapshot": candidate["snapshot"],
                        "score": score,
                        "result": self._slim_result(result),
                    }
                )
            return ranked

        ranked: list[dict[str, Any]] = []

        if include_baseline:
            try:
                base_result = runner.run_strategy_snapshot(
                    copy.deepcopy(base_snapshot),
                    start_date=train_start,
                    end_date=train_end,
                )
            except Exception as exc:
                logger.error("baseline backtest failed: %s", exc)
                base_result = {}
            base_score = active_scorer.score_result(base_result, regime=regime)
            ranked.append(
                {
                    "name": "baseline",
                    "reasoning": "",
                    "source": "baseline",
                    "overrides": {},
                    "snapshot": copy.deepcopy(base_snapshot),
                    "score": base_score,
                    "result": self._slim_result(base_result),
                }
            )

        gen_idx = 0
        while True:
            batch = optimizer.ask()
            if not batch:
                break
            gen_idx += 1
            tell_buffer: list[tuple[dict[str, Any], float]] = []
            for cand_idx, overrides in enumerate(batch, start=1):
                snap = self._apply_overrides_to_snapshot(base_snapshot, overrides)
                try:
                    result = runner.run_strategy_snapshot(
                        snap,
                        start_date=train_start,
                        end_date=train_end,
                    )
                except Exception as exc:
                    logger.error("%s backtest failed for gen=%d cand=%d: %s", method, gen_idx, cand_idx, exc)
                    result = {}
                score = active_scorer.score_result(result, regime=regime)
                overall = float((score or {}).get("overallScore") or 0.0)
                tell_buffer.append((overrides, overall))
                ranked.append(
                    {
                        "name": f"{method}_g{gen_idx}_c{cand_idx}",
                        "reasoning": "",
                        "source": f"evolution_{method}",
                        "overrides": overrides,
                        "snapshot": snap,
                        "score": score,
                        "result": self._slim_result(result),
                    }
                )
            optimizer.tell(tell_buffer)

        return ranked

    @staticmethod
    def _apply_overrides_to_snapshot(
        base_snapshot: dict[str, Any],
        overrides: dict[str, Any],
    ) -> dict[str, Any]:
        evo = StrategyEvolutionService()
        snap = copy.deepcopy(base_snapshot)
        for key, value in (overrides or {}).items():
            parts = evo._normalize_key(key).split(".")
            evo._set_nested(snap, parts, value)
        return snap

    def _build_candidates(
        self,
        *,
        base_snapshot: dict[str, Any],
        variants: list[dict[str, Any]],
        parameter_space: dict[str, Any],
        evolution: dict[str, Any],
    ) -> list[dict[str, Any]]:
        candidates = [
            {
                "name": "baseline",
                "snapshot": copy.deepcopy(base_snapshot),
                "overrides": {},
                "source": "baseline",
            }
        ]

        for idx, variant in enumerate(variants, start=1):
            snapshot = copy.deepcopy(base_snapshot)
            overrides = variant.get("overrides") or variant
            for key, value in overrides.items():
                self.evolution_service._set_nested(
                    snapshot,
                    self.evolution_service._normalize_key(key).split("."),
                    value,
                )
            candidates.append(
                {
                    "name": str(variant.get("name") or f"candidate_{idx}"),
                    "snapshot": snapshot,
                    "overrides": overrides,
                    "source": "manual_variant",
                }
            )

        evo_conf = evolution or {}
        max_variants = int(evo_conf.get("maxVariants") or 0)
        effective_space = parameter_space or evo_conf.get("parameterSpace") or {}
        if effective_space:
            generated = self.evolution_service.build_variants(
                base_snapshot=base_snapshot,
                parameter_space=effective_space,
                max_variants=max_variants or 12,
                method=str(evo_conf.get("method") or "grid"),
            )
            candidates.extend(generated)

        unique: list[dict[str, Any]] = []
        seen = set()
        for candidate in candidates:
            key = str(candidate.get("snapshot"))
            if key in seen:
                continue
            seen.add(key)
            unique.append(candidate)
        return unique

    def _build_snapshot(self, *, base: dict[str, Any], user_id: str) -> tuple[dict[str, Any], datetime, datetime]:
        start_date, end_date = self._parse_dates(base)
        snapshot = copy.deepcopy(base.get("snapshot") or {})
        if not snapshot:
            snapshot = {
                "code": base.get("indicatorCode") or base.get("code") or "",
                "market": base.get("market") or "Crypto",
                "symbol": base.get("symbol") or "",
                "timeframe": base.get("timeframe") or "1D",
                "initial_capital": float(base.get("initialCapital") or 10000),
                "commission": float(base.get("commission") or 0),
                "slippage": float(base.get("slippage") or 0),
                "leverage": int(base.get("leverage") or 1),
                "trade_direction": str(base.get("tradeDirection") or "long"),
                "strategy_config": base.get("strategyConfig") or {},
                "indicator_params": base.get("indicatorParams") or {},
                "indicator_id": base.get("indicatorId"),
                "user_id": user_id,
                "enable_mtf": bool(base.get("enableMtf", True)),
                "run_type": str(base.get("runType") or "indicator"),
            }
        snapshot["user_id"] = user_id
        return snapshot, start_date, end_date

    @staticmethod
    def _parse_dates(base: dict[str, Any]) -> tuple[datetime, datetime]:
        start_date = datetime.strptime(str(base.get("startDate")), "%Y-%m-%d")
        end_date = datetime.strptime(str(base.get("endDate")), "%Y-%m-%d").replace(hour=23, minute=59, second=59)
        return start_date, end_date

    @staticmethod
    def _compute_oos_window(
        start_date: datetime,
        end_date: datetime,
        train_ratio: float = 0.7,
        min_total_days: int = 30,
        min_oos_days: int = 7,
    ) -> dict[str, datetime] | None:
        from datetime import timedelta as _td

        if not start_date or not end_date or end_date <= start_date:
            return None
        total_seconds = (end_date - start_date).total_seconds()
        total_days = total_seconds / 86400.0
        if total_days < min_total_days:
            return None
        train_seconds = total_seconds * float(train_ratio)
        train_end = start_date + _td(seconds=train_seconds)
        oos_start = train_end
        oos_days = (end_date - oos_start).total_seconds() / 86400.0
        if oos_days < min_oos_days:
            return None
        return {
            "train_start": start_date,
            "train_end": train_end,
            "oos_start": oos_start,
            "oos_end": end_date,
        }

    def _evaluate_oos(
        self,
        ranked: list[dict[str, Any]],
        *,
        oos_start: datetime,
        oos_end: datetime,
        regime: dict[str, Any],
        top_k: int = 5,
        scorer: StrategyScoringService | None = None,
    ) -> list[dict[str, Any]]:
        if not ranked or oos_end <= oos_start:
            return ranked
        active_scorer = scorer or self.scoring_service
        runner = self._get_backtest_runner()
        for candidate in ranked[:top_k]:
            try:
                oos_result = runner.run_strategy_snapshot(
                    candidate.get("snapshot") or {},
                    start_date=oos_start,
                    end_date=oos_end,
                )
            except Exception as exc:
                logger.warning("OOS backtest failed for %s: %s", candidate.get("name"), exc)
                oos_result = {}
            oos_score = active_scorer.score_result(oos_result, regime=regime)
            is_overall = float((candidate.get("score") or {}).get("overallScore") or 0)
            oos_overall = float((oos_score or {}).get("overallScore") or 0)
            degradation = None
            if is_overall > 0:
                degradation = round((is_overall - oos_overall) / is_overall, 4)
            candidate["oosScore"] = oos_score
            candidate["oosResult"] = self._slim_result(oos_result)
            candidate["oosDegradation"] = degradation
            candidate["oosOverfit"] = bool(degradation is not None and degradation > 0.4)
        return ranked

    @staticmethod
    def _build_generator_hints(regime: dict[str, Any]) -> dict[str, Any]:
        families = regime.get("strategyFamilies") or []
        return {
            "preferredFamilies": families[:3],
            "regime": regime.get("regime"),
            "promptHint": (
                f"Focus on {', '.join(families[:2]) or 'robust'} setups under "
                f"{regime.get('label') or 'current'} conditions with risk controls."
            ),
        }

    @staticmethod
    def _build_best_output(best: dict[str, Any] | None) -> dict[str, Any] | None:
        if not best:
            return None
        result = best.get("result") or {}
        oos_result = best.get("oosResult") or {}
        oos_summary = None
        if oos_result:
            oos_summary = {
                "totalReturn": oos_result.get("totalReturn"),
                "maxDrawdown": oos_result.get("maxDrawdown"),
                "sharpeRatio": oos_result.get("sharpeRatio"),
                "totalTrades": oos_result.get("totalTrades"),
            }
        return {
            "name": best.get("name"),
            "score": best.get("score"),
            "source": best.get("source"),
            "overrides": best.get("overrides"),
            "snapshot": best.get("snapshot"),
            "summary": {
                "totalReturn": result.get("totalReturn"),
                "maxDrawdown": result.get("maxDrawdown"),
                "sharpeRatio": result.get("sharpeRatio"),
                "totalTrades": result.get("totalTrades"),
            },
            "oosSummary": oos_summary,
            "oosScore": best.get("oosScore"),
            "oosDegradation": best.get("oosDegradation"),
            "oosOverfit": bool(best.get("oosOverfit")),
        }

    @staticmethod
    def _slim_result(result: dict[str, Any]) -> dict[str, Any]:
        if not result:
            return {}
        return {
            "totalReturn": result.get("totalReturn"),
            "annualReturn": result.get("annualReturn"),
            "maxDrawdown": result.get("maxDrawdown"),
            "sharpeRatio": result.get("sharpeRatio"),
            "profitFactor": result.get("profitFactor"),
            "winRate": result.get("winRate"),
            "totalTrades": result.get("totalTrades"),
        }

    @staticmethod
    def _emit(callback: Callable | None, event: str, data: dict[str, Any]) -> None:
        if callback:
            with contextlib.suppress(Exception):
                callback({"event": event, **data})

    @staticmethod
    def _extract_indicator_params(code: str) -> list:
        """Extract indicator parameter definitions from strategy code.

        Minimal implementation — returns empty list.
        Full implementation deferred to when LLM pipeline is added.
        """
        return []
