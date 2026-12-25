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
import time
from collections.abc import Callable
from datetime import datetime
from typing import Any

import httpx

from backend.src.apps.backtest.infrastructure.experiment._runner_utils import (
    build_best_output,
    build_generator_hints,
    compute_oos_window,
    extract_indicator_params,
    parse_dates,
    parse_llm_params,
    random_fallback_params,
    slim_result,
)
from backend.src.apps.backtest.infrastructure.experiment.evolution import StrategyEvolutionService
from backend.src.apps.backtest.infrastructure.experiment.optimizers import make_optimizer
from backend.src.apps.backtest.infrastructure.experiment.regime import MarketRegimeService
from backend.src.apps.backtest.infrastructure.experiment.scoring import StrategyScoringService
from backend.src.shared.core.config import settings

logger = logging.getLogger(__name__)

DEFAULT_MAX_ROUNDS = 3
DEFAULT_CANDIDATES_PER_ROUND = 5
EARLY_STOP_SCORE = 82.0
# L2 修复：累计总收益率阈值 —— 单轮即跌破 -20% 即判定策略不可行，提前终止。
# 此前早停仅看 overall_score，过度亏损的策略会因偶然的高分指标继续消耗 LLM/backtest 预算。
EARLY_STOP_TOTAL_RETURN_THRESHOLD = -0.20


def _extract_total_return(backtest_result: dict[str, Any] | None) -> float | None:
    """从 backtest_result 提取 totalReturn（兼容大小写与小数比例形式）。

    - 归一化到小数比例（-0.35 表示 -35%）。
    - backtest_result 缺失 / totalReturn 不可解析时返回 None（不参与早停）。
    """
    if not isinstance(backtest_result, dict):
        return None
    raw = (
        backtest_result.get("totalReturn")
        or backtest_result.get("total_return")
        or backtest_result.get("totalPnl")
        or backtest_result.get("pnl")
    )
    if raw is None:
        return None
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    # 同时兼容「-35（按百分比）」与「-0.35（按比例）」两种历史口径。
    if abs(value) > 1.0:
        value = value / 100.0
    return value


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
        from backend.src.apps.backtest.infrastructure.experiment.backtrader_adapter import BacktraderAdapter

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
                current_params = random_fallback_params(parameter_space)

            # 2b. Apply overrides and run backtest
            candidate_snapshot = self._apply_overrides_to_snapshot(snapshot, current_params)
            backtest_result = await self._run_backtest_with_params(
                user_id=user_id,
                snapshot=candidate_snapshot,
                start_date=start_date,
                end_date=end_date,
            )

            # 2b'. 检查 backtest 状态：failed 候选不进入下一轮淘汰/优化
            candidate_failed = bool(backtest_result and backtest_result.get("status") == "failed")
            if candidate_failed:
                logger.warning(
                    "AI pipeline round %d backtest failed: %s — candidate skipped from next round",
                    round_num,
                    backtest_result.get("error"),
                )

            # 2c. Score the result
            score = scorer.score_result(backtest_result, regime=regime)
            overall = float((score or {}).get("overallScore") or 0.0)

            # Track best（failed 候选不参与 best 跟踪，避免污染下一轮优化）
            if overall > best_overall and not candidate_failed:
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
            # L2：除了分数达阈，单轮总收益率跌破 EARLY_STOP_TOTAL_RETURN_THRESHOLD
            # 也直接终止（避免在明显亏损的策略上继续消耗 LLM / backtest 预算）。
            total_return = _extract_total_return(backtest_result)
            if self._should_early_stop(
                overall=overall,
                early_stop_score=early_stop_score,
                optimization_target=optimization_target,
                total_return=total_return,
            ):
                if overall >= early_stop_score:
                    logger.info(
                        "AI pipeline early stop at round %d: score=%.2f >= threshold=%.2f",
                        round_num,
                        overall,
                        early_stop_score,
                    )
                else:
                    logger.warning(
                        "AI pipeline early stop at round %d: total_return=%.4f <= threshold=%.2f",
                        round_num,
                        total_return,
                        EARLY_STOP_TOTAL_RETURN_THRESHOLD,
                    )
                break

        elapsed = round(time.time() - t0, 1)

        indicator_code = snapshot.get("code") or ""
        indicator_params = extract_indicator_params(indicator_code)

        return {
            "regime": regime,
            "generatorHints": build_generator_hints(regime) if regime else {},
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
                    "result": slim_result(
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
        return parse_llm_params(content, parameter_space)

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
        result_str = json.dumps(slim_result(backtest_result), indent=2, ensure_ascii=False)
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
        return parse_llm_params(content, parameter_space)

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
            return {"error": str(exc), "status": "failed"}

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

    @staticmethod
    def _should_early_stop(
        *,
        overall: float,
        early_stop_score: float,
        optimization_target: str,
        total_return: float | None,
    ) -> bool:
        """联合早停判定：分数达阈 OR 总收益率跌破硬阈值。

        保留原 ``_is_satisfactory`` 行为的兼容（分数路径不变），新增
        「total_return <= EARLY_STOP_TOTAL_RETURN_THRESHOLD」分支作为兜底——
        防止明显亏损的策略被偶然高分指标拖住继续消耗 LLM/backtest 预算。
        """
        if overall >= early_stop_score:
            return True
        if total_return is not None and total_return <= EARLY_STOP_TOTAL_RETURN_THRESHOLD:
            return True
        return False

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
                    "result": slim_result(result),
                }
            )

        ranked = self.scoring_service.rank_results(ranked)
        best = ranked[0] if ranked else None

        return {
            "regime": regime,
            "generatorHints": build_generator_hints(regime),
            "experiment": {
                "candidateCount": len(ranked),
                "rankedCount": len(ranked),
            },
            "rankedStrategies": ranked,
            "bestStrategyOutput": build_best_output(best),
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
        oos_window = compute_oos_window(start_date, end_date) if oos_enabled_input else None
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
                        "result": slim_result(result),
                    }
                )

        ranked = scorer.rank_results(ranked)
        if oos_start is not None and oos_end is not None:
            self._evaluate_oos(ranked, oos_start=oos_start, oos_end=oos_end, regime=regime, scorer=scorer)
        best = ranked[0] if ranked else None
        elapsed = round(time.time() - t0, 1)
        global_best_score = float((best or {}).get("score", {}).get("overallScore", 0) or 0)

        indicator_code = snapshot.get("code") or ""
        indicator_params = extract_indicator_params(indicator_code)

        oos_meta = self._build_oos_meta(
            oos_start=oos_start,
            oos_end=oos_end,
            train_start=train_start,
            train_end=train_end,
        )

        return {
            "regime": regime,
            "generatorHints": build_generator_hints(regime) if regime else {},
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
            "bestStrategyOutput": build_best_output(best),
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
        start_date, end_date = parse_dates(base)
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
                        "result": slim_result(result),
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
                    "result": slim_result(base_result),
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
                        "result": slim_result(result),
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
        start_date, end_date = parse_dates(base)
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
            candidate["oosResult"] = slim_result(oos_result)
            candidate["oosDegradation"] = degradation
            candidate["oosOverfit"] = bool(degradation is not None and degradation > 0.4)
        return ranked

    # ------------------------------------------------------------------
    # 轻量拆分（2026-12-25）：把 ``run_structured_tune`` 中 OOS 元数据组装段
    # 提取为独立方法，避免主函数过长。保持在本文件内，不拆分模块。
    # ------------------------------------------------------------------

    @staticmethod
    def _build_oos_meta(
        *,
        oos_start: datetime | None,
        oos_end: datetime | None,
        train_start: datetime,
        train_end: datetime,
    ) -> dict[str, Any] | None:
        """构造 OOS 验证元数据（供前端展示训练/样本外划分）。

        当 OOS 未启用（oos_start / oos_end 为 None）时返回 None。
        """
        if oos_start is None or oos_end is None:
            return None
        return {
            "enabled": True,
            "trainStart": train_start.strftime("%Y-%m-%d"),
            "trainEnd": train_end.strftime("%Y-%m-%d"),
            "oosStart": oos_start.strftime("%Y-%m-%d"),
            "oosEnd": oos_end.strftime("%Y-%m-%d"),
            "trainRatio": 0.7,
        }
