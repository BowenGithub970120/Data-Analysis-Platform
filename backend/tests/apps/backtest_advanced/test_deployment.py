"""
pytest 测试: backend/backtrader_engine/advanced/deployment.py
"""

import pytest

from backend.src.apps.backtrader_engine.advanced.deployment import (
    ALLOWED_TRANSITIONS,
    PROMOTION_CRITERIA,
    DeploymentManager,
    DeploymentStage,
    get_deployment_manager,
)


@pytest.fixture
def manager() -> DeploymentManager:
    return DeploymentManager()


@pytest.fixture
def sample_metrics() -> dict:
    return {"sharpe": 1.5, "total_return": 0.20, "max_drawdown": -0.10}


class TestDeploymentManager:
    def test_create(self, manager: DeploymentManager, sample_metrics):
        rec = manager.create("strat_001", sample_metrics)
        assert rec.strategy_id == "strat_001"
        assert rec.stage == DeploymentStage.DRAFT
        assert len(rec.audit_log) == 1
        assert rec.audit_log[0]["action"] == "create"

    def test_create_duplicate_raises(self, manager: DeploymentManager, sample_metrics):
        manager.create("strat_002", sample_metrics)
        with pytest.raises(ValueError, match="已存在"):
            manager.create("strat_002", sample_metrics)

    def test_get_nonexistent(self, manager: DeploymentManager):
        assert manager.get("not_exists") is None

    def test_list_all(self, manager: DeploymentManager, sample_metrics):
        manager.create("a", sample_metrics)
        manager.create("b", sample_metrics)
        assert len(manager.list_all()) == 2


class TestPromote:
    def test_promote_draft_to_paper(self, manager: DeploymentManager, sample_metrics):
        manager.create("p_001", sample_metrics)
        rec = manager.promote(
            "p_001", DeploymentStage.PAPER, {"sharpe": 1.0, "total_return": 0.10, "max_drawdown": -0.15}
        )
        assert rec.stage == DeploymentStage.PAPER
        assert len(rec.audit_log) == 2
        assert rec.audit_log[1]["action"] == "promote"

    def test_promote_paper_to_live(self, manager: DeploymentManager, sample_metrics):
        manager.create("p_002", sample_metrics)
        manager.promote("p_002", DeploymentStage.PAPER, {"sharpe": 1.0, "total_return": 0.10, "max_drawdown": -0.15})
        rec = manager.promote(
            "p_002", DeploymentStage.LIVE, {"sharpe": 1.2, "total_return": 0.08, "max_drawdown": -0.18}
        )
        assert rec.stage == DeploymentStage.LIVE

    def test_promote_invalid_transition_raises(self, manager: DeploymentManager, sample_metrics):
        manager.create("p_003", sample_metrics)
        # DRAFT → LIVE 不允许
        with pytest.raises(ValueError, match="不允许"):
            manager.promote("p_003", DeploymentStage.LIVE, sample_metrics)

    def test_promote_fails_sharpe_threshold(self, manager: DeploymentManager, sample_metrics):
        manager.create("p_004", sample_metrics)
        # 晋级 PAPER 需要 sharpe >= 0.5，这里给 0.3 应该失败
        with pytest.raises(ValueError, match="夏普率"):
            manager.promote(
                "p_004", DeploymentStage.PAPER, {"sharpe": 0.3, "total_return": 0.10, "max_drawdown": -0.10}
            )

    def test_promote_fails_drawdown_threshold(self, manager: DeploymentManager, sample_metrics):
        manager.create("p_005", sample_metrics)
        # max_drawdown 超过 -0.3 应该失败
        with pytest.raises(ValueError, match="最大回撤"):
            manager.promote("p_005", DeploymentStage.PAPER, {"sharpe": 1.0, "total_return": 0.10, "max_drawdown": -0.5})

    def test_promote_nonexistent_raises(self, manager: DeploymentManager):
        with pytest.raises(ValueError, match="不存在"):
            manager.promote("not_exists", DeploymentStage.PAPER, {})


class TestRollback:
    def test_rollback_paper_to_draft(self, manager: DeploymentManager, sample_metrics):
        manager.create("r_001", sample_metrics)
        manager.promote("r_001", DeploymentStage.PAPER, {"sharpe": 1.0, "total_return": 0.10, "max_drawdown": -0.15})
        rec = manager.rollback("r_001", reason="underperforming")
        assert rec.stage == DeploymentStage.DRAFT

    def test_rollback_draft_raises(self, manager: DeploymentManager, sample_metrics):
        manager.create("r_002", sample_metrics)
        with pytest.raises(ValueError, match="无法回滚"):
            manager.rollback("r_002")

    def test_rollback_records_reason(self, manager: DeploymentManager, sample_metrics):
        manager.create("r_003", sample_metrics)
        manager.promote("r_003", DeploymentStage.PAPER, {"sharpe": 1.0, "total_return": 0.10, "max_drawdown": -0.15})
        rec = manager.rollback("r_003", reason="test reason")
        last_log = rec.audit_log[-1]
        assert last_log["action"] == "rollback"
        assert last_log["reason"] == "test reason"


class TestGlobalManager:
    def test_singleton(self):
        m1 = get_deployment_manager()
        m2 = get_deployment_manager()
        assert m1 is m2

    def test_singleton_state_persists(self):
        m = get_deployment_manager()
        m.create("singleton_test_001", {"sharpe": 1.5, "total_return": 0.2, "max_drawdown": -0.1})
        rec = get_deployment_manager().get("singleton_test_001")
        assert rec is not None


class TestAllowedTransitions:
    def test_draft_can_promote_to_paper(self):
        assert DeploymentStage.PAPER in ALLOWED_TRANSITIONS[DeploymentStage.DRAFT]

    def test_draft_cannot_go_directly_to_live(self):
        assert DeploymentStage.LIVE not in ALLOWED_TRANSITIONS[DeploymentStage.DRAFT]

    def test_live_can_rollback_to_paper(self):
        assert DeploymentStage.PAPER in ALLOWED_TRANSITIONS[DeploymentStage.LIVE]

    def test_retired_cannot_transition(self):
        assert len(ALLOWED_TRANSITIONS[DeploymentStage.RETIRED]) == 0


class TestPromotionCriteria:
    def test_paper_criteria_keys(self):
        for key in ["min_sharpe", "min_total_return", "max_drawdown"]:
            assert key in PROMOTION_CRITERIA[DeploymentStage.PAPER]

    def test_live_criteria_stricter_than_paper(self):
        # 晋级到 LIVE 的 sharpe 门槛应该 >= PAPER
        assert (
            PROMOTION_CRITERIA[DeploymentStage.LIVE]["min_sharpe"]
            >= PROMOTION_CRITERIA[DeploymentStage.PAPER]["min_sharpe"]
        )
