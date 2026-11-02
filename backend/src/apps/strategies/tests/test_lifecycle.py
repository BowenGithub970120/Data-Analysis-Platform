"""策略生命周期状态机测试（后端）。

背景（2026-11-02）
------------------
修复前，策略生命周期在前端/后端各有各的词汇（后端 9 态 / 前端 5 态 /
API payload 4 态），导致：

* ``import_library_strategies.py`` 写入 ``ready_for_backtest``（121 条存量脏数据），
  该状态**不在状态机内** → 落在任何迁移表的允许来源之外 → 策略被永久锁死；
* ``saveStrategy`` 写入的 ``ready`` 同样不在状态机内；
* 前端 ``targetMap`` 语义与后端相反且缺 ``draft`` 键 → 推进按钮静默无反应。

本文件锁定两件事：

1. **状态机本身**：迁移表、别名归一、非法状态拒绝；
2. **前后端状态表一致**：后端 ``_PROMOTE_TRANSITIONS`` 与前端
   ``src/strategies/lifecycle.ts`` 的 ``STRATEGY_STATUS_TRANSITIONS``
   必须逐项相同（前端表是后端表的反向视图）。
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from backend.src.apps.strategies.domain.entities import StrategyStatus
from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

# ── 状态机本体 ────────────────────────────────────────────────────────────


class TestStrategyStatus:
    def test_has_nine_states(self):
        assert len(list(StrategyStatus)) == 9

    def test_canonical_values(self):
        assert {s.value for s in StrategyStatus} == {
            "draft",
            "backtesting",
            "pass",
            "fail",
            "paper",
            "live_ready",
            "active",
            "paused",
            "archived",
        }

    @pytest.mark.parametrize(
        "raw,expected",
        [
            ("draft", StrategyStatus.DRAFT),
            ("backtesting", StrategyStatus.BACKTESTING),
            ("pass", StrategyStatus.PASS),
            ("archived", StrategyStatus.ARCHIVED),
            # 历史遗留词（DB 存量 + 前端自造）→ 归一到等价状态
            ("ready_for_backtest", StrategyStatus.DRAFT),
            ("ready", StrategyStatus.DRAFT),
            ("backtest_passed", StrategyStatus.PASS),
            ("backtest_failed", StrategyStatus.FAIL),
            ("testing", StrategyStatus.BACKTESTING),
        ],
    )
    def test_from_raw_normalizes(self, raw, expected):
        assert StrategyStatus.from_raw(raw) is expected

    @pytest.mark.parametrize("raw", [None, "", "   ", "garbage", "READY_FOR_BACKTEST"])
    def test_from_raw_falls_back_to_draft(self, raw):
        assert StrategyStatus.from_raw(raw) is StrategyStatus.DRAFT

    def test_ready_for_backtest_is_not_a_machine_state(self):
        """回归锁定：ready_for_backtest 绝不能是状态机的合法状态。

        它曾被导入脚本写进 121 条预置策略 —— 落在迁移表之外 → 永久锁死。
        """
        assert "ready_for_backtest" not in {s.value for s in StrategyStatus}


class TestPromoteTransitions:
    def test_transition_table_shape(self):
        """每条边：目标状态的允许来源必须存在，且来源自身是合法状态。"""
        transitions = StrategyService._PROMOTE_TRANSITIONS
        valid = {s.value for s in StrategyStatus}
        assert set(transitions) == valid, "迁移表的目标状态集合与状态机不一致"
        for target, sources in transitions.items():
            assert target in valid
            for src in sources:
                assert src in valid, f"{target} 的允许来源 {src} 不是合法状态"

    def test_draft_can_start_backtest(self):
        """回归锁定：修复前前端 targetMap 缺 draft 键 → 新建策略永远推不动。"""
        assert "draft" in StrategyService._PROMOTE_TRANSITIONS["backtesting"]

    def test_archived_is_terminal(self):
        """archived 不作为任何迁移的来源。"""
        for sources in StrategyService._PROMOTE_TRANSITIONS.values():
            assert "archived" not in sources

    def test_no_self_loops(self):
        for target, sources in StrategyService._PROMOTE_TRANSITIONS.items():
            assert target not in sources, f"{target} 不允许自环"


class TestFrontendBackendParity:
    """前端状态表必须与后端严格一致。

    前端表在 ``src/strategies/lifecycle.ts``，是后端表的**反向视图**
    （源状态 → 目标集合）。任一侧改动而另一侧未同步 = 推进功能静默断裂，
    因此这里做跨语言比对锁死。
    """

    FRONTEND_FILE = Path(__file__).resolve().parents[5] / "src" / "strategies" / "lifecycle.ts"

    @staticmethod
    def _parse_frontend_transitions() -> dict[str, list[str]]:
        text = TestFrontendBackendParity.FRONTEND_FILE.read_text(encoding="utf-8")
        block = re.search(r"STRATEGY_STATUS_TRANSITIONS[^=]*=\s*\{(.*?)\n\}", text, re.S)
        assert block, "前端 lifecycle.ts 里找不到 STRATEGY_STATUS_TRANSITIONS"
        out: dict[str, list[str]] = {}
        for line in block.group(1).splitlines():
            m = re.match(r"\s*(\w+):\s*\[([^\]]*)\]", line)
            if not m:
                continue
            key = m.group(1)
            targets = re.findall(r"'([^']+)'", m.group(2))
            out[key] = targets
        return out

    def test_frontend_table_matches_backend(self):
        frontend = self._parse_frontend_transitions()
        backend = StrategyService._PROMOTE_TRANSITIONS
        assert set(frontend) == set(backend), "前后端状态表的键集合不一致"

        for source, frontend_targets in frontend.items():
            # 后端表是「目标 → 允许来源」，取反向得到「源 → 目标」
            backend_targets = sorted(target for target, sources in backend.items() if source in sources)
            assert sorted(frontend_targets) == backend_targets, (
                f"状态 {source} 的可推进目标不一致：前端 {frontend_targets} vs 后端 {backend_targets}"
            )

    def test_frontend_state_list_matches_backend(self):
        text = self.FRONTEND_FILE.read_text(encoding="utf-8")
        block = re.search(r"STRATEGY_STATUSES\s*=\s*\[(.*?)\]", text, re.S)
        assert block, "前端 lifecycle.ts 里找不到 STRATEGY_STATUSES"
        frontend_states = re.findall(r"'([^']+)'", block.group(1))
        assert set(frontend_states) == {s.value for s in StrategyStatus}


class TestUpdateRequestValidation:
    """``/api/strategy/{id}`` 的 status 校验。

    修复前该字段无任何校验，前端写入的 ``ready`` 被直接落库 →
    策略落在迁移表之外 → ``/promote`` 永远 400。
    """

    def test_rejects_unknown_status(self):
        """真正未知的状态必须被拒绝（422），而不是静默降级。

        注意：``ready`` / ``ready_for_backtest`` 属于**历史真实写入过**的值，
        走归一分支（见下一个用例），不报错。
        """
        from pydantic import ValidationError

        from backend.src.shared.schemas.strategy import StrategyUpdateRequest

        with pytest.raises(ValidationError):
            StrategyUpdateRequest(status="totally_bogus_status")

    def test_normalizes_legacy_status(self):
        from backend.src.shared.schemas.strategy import StrategyUpdateRequest

        assert StrategyUpdateRequest(status="ready_for_backtest").status == "draft"
        assert StrategyUpdateRequest(status="ready").status == "draft"
        assert StrategyUpdateRequest(status="backtest_passed").status == "pass"
        assert StrategyUpdateRequest(status="backtest_failed").status == "fail"

    def test_accepts_canonical_status(self):
        from backend.src.shared.schemas.strategy import StrategyUpdateRequest

        for status in ("draft", "backtesting", "pass", "fail", "paper", "live_ready"):
            assert StrategyUpdateRequest(status=status).status == status

    def test_none_status_allowed(self):
        from backend.src.shared.schemas.strategy import StrategyUpdateRequest

        assert StrategyUpdateRequest(name="x").status is None


class TestLibraryImportStatus:
    """导入脚本不得再写入状态机外的状态。"""

    def test_import_script_uses_legal_status(self):
        script = Path(__file__).resolve().parents[5] / "backend" / "scripts" / "import_library_strategies.py"
        text = script.read_text(encoding="utf-8")
        m = re.search(r'SYSTEM_STATUS\s*=\s*"([^"]+)"', text)
        assert m, "导入脚本里找不到 SYSTEM_STATUS"
        status = m.group(1)
        assert status in {s.value for s in StrategyStatus}, f"导入脚本写入的状态 {status} 不在后端状态机内"
