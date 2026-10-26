"""下单守门 / 风控执行 / 下单幂等 测试（ADR-056）

三层验证：
1. ``TestOrderGuard``——纯领域逻辑（无 DB）：fail-closed 的每一条判定。
2. ``TestRiskRuleStore``——风控规则持久化与按 user 隔离（DB）。
3. ``TestPlaceOrder``——下单链路：幂等、拒单语义、失败即抛、订单留痕（DB + mock 交易所）。
"""

import uuid
from dataclasses import dataclass

import pytest

from backend.src.apps.trading.domain.errors import (
    ExchangeExecutionError,
    OrderRejectedError,
)
from backend.src.apps.trading.domain.order_guard import guard_order
from backend.src.apps.trading.infrastructure import risk_rule_store
from backend.src.shared.testing.schema import ensure_test_schema

# ── 1. 守门（纯领域）───────────────────────────────────────────────────────


class TestOrderGuard:
    """ADR-056 决策 1/3：fail-closed 下单前置判定。"""

    def test_missing_biz_req_no_rejected(self):
        d = guard_order(is_live=False, payload={}, amount=1.0)
        assert not d.allowed
        assert d.code == "missing_biz_req_no"

    def test_invalid_amount_rejected(self):
        d = guard_order(is_live=False, payload={"biz_req_no": "b1"}, amount=0)
        assert not d.allowed
        assert d.code == "invalid_amount"

    def test_live_requires_explicit_ack(self):
        """实盘必须显式确认（决策 1）。"""
        d = guard_order(is_live=True, payload={"biz_req_no": "b1"}, amount=1.0)
        assert not d.allowed
        assert d.code == "live_ack_required"

    def test_live_requires_limits_configured(self):
        """实盘限额必填：缺失即拒单（决策 3）。"""
        d = guard_order(
            is_live=True,
            payload={"biz_req_no": "b1", "live_ack": True},
            amount=1.0,
            account_limits={},
        )
        assert not d.allowed
        assert d.code == "limit_not_configured"

    def test_live_rejects_over_single_order_limit(self):
        d = guard_order(
            is_live=True,
            payload={"biz_req_no": "b1", "live_ack": True},
            amount=100.0,
            account_limits={"max_order_amount": 10.0, "max_daily_amount": 1000.0},
        )
        assert not d.allowed
        assert d.code == "exceeds_max_order_amount"

    def test_live_rejects_over_daily_limit(self):
        d = guard_order(
            is_live=True,
            payload={"biz_req_no": "b1", "live_ack": True},
            amount=10.0,
            account_limits={"max_order_amount": 100.0, "max_daily_amount": 50.0},
            today_order_amount=45.0,
        )
        assert not d.allowed
        assert d.code == "exceeds_max_daily_amount"

    def test_live_compliant_allowed(self):
        d = guard_order(
            is_live=True,
            payload={"biz_req_no": "b1", "live_ack": True},
            amount=10.0,
            account_limits={"max_order_amount": 100.0, "max_daily_amount": 1000.0},
            today_order_amount=20.0,
        )
        assert d.allowed

    def test_testnet_needs_no_ack_nor_limits(self):
        """测试网是假钱：不需要确认位与限额。"""
        d = guard_order(is_live=False, payload={"biz_req_no": "b1"}, amount=10.0)
        assert d.allowed

    def test_risk_block_rejects(self):
        d = guard_order(
            is_live=False,
            payload={"biz_req_no": "b1"},
            amount=1.0,
            risk_blocked=True,
            risk_reason="今日下单次数已达上限",
            risk_rule_id="risk_default_daily_trade_limit",
        )
        assert not d.allowed
        assert d.code == "risk_rule_blocked"


# ── 2. 风控规则存储（DB）───────────────────────────────────────────────────


class TestRiskRuleStore:
    """ADR-056 决策 2：规则落 DB + 按 user_id 隔离。"""

    @pytest.fixture(autouse=True)
    def _schema(self):
        ensure_test_schema()

    def test_seeds_defaults_for_new_user(self):
        uid = f"u-{uuid.uuid4().hex[:8]}"
        rules = risk_rule_store.list_rules(uid)
        assert len(rules) >= 4
        assert any(r["rule_type"] == "daily_trade_limit" for r in rules)

    def test_rules_are_user_isolated(self):
        """A 用户的规则不会出现在 B 用户名下（历史：进程内 dict 全局共享，跨用户可改）。"""
        uid_a = f"u-{uuid.uuid4().hex[:8]}"
        uid_b = f"u-{uuid.uuid4().hex[:8]}"
        risk_rule_store.list_rules(uid_a)
        assert risk_rule_store.list_rules(uid_b)
        # 默认规则按 (user_id, rule_type) 定位（默认规则 id 是每用户生成的 uuid）
        assert risk_rule_store.get_rule_by_type(uid_b, "max_drawdown") is not None
        # 交叉访问：A 的规则在 B 的命名空间里查不到
        created_a = risk_rule_store.create_rule(
            uid_a,
            {
                "name": "A 的私有规则",
                "rule_type": "max_order_amount",
                "threshold_value": 1.0,
                "severity": "block",
                "status": "active",
            },
        )
        assert risk_rule_store.get_rule(uid_a, created_a["id"]) is not None
        assert risk_rule_store.get_rule(uid_b, created_a["id"]) is None

    def test_max_order_amount_rule_blocks(self):
        """order_time 类规则在下单时真实拦截（历史：配了也不拦）。"""
        uid = f"u-{uuid.uuid4().hex[:8]}"
        risk_rule_store.list_rules(uid)
        risk_rule_store.create_rule(
            uid,
            {
                "name": "单笔上限",
                "rule_type": "max_order_amount",
                "threshold_value": 5.0,
                "severity": "block",
                "status": "active",
            },
        )
        blocked, reason, rule_id = risk_rule_store.check_order_time_rules(uid, amount=10.0, today_order_count=0)
        assert blocked
        assert "5.0" in reason
        assert rule_id

    def test_daily_trade_limit_blocks_at_threshold(self):
        uid = f"u-{uuid.uuid4().hex[:8]}"
        risk_rule_store.list_rules(uid)
        rule = risk_rule_store.get_rule_by_type(uid, "daily_trade_limit")
        assert rule is not None
        risk_rule_store.update_rule(uid, rule["id"], {"severity": "block", "threshold_value": 3})
        blocked, reason, _ = risk_rule_store.check_order_time_rules(uid, amount=1.0, today_order_count=3)
        assert blocked
        assert "3" in reason

    def test_enforcement_point_classification(self):
        """规则必须标明执行点，避免"配了就以为拦住了"。"""
        uid = f"u-{uuid.uuid4().hex[:8]}"
        rules = {r["rule_type"]: r for r in risk_rule_store.list_rules(uid)}
        assert rules["daily_trade_limit"]["enforcement_point"] == "order_time"
        assert rules["max_order_amount"]["enforcement_point"] == "order_time"
        assert rules["max_drawdown"]["enforcement_point"] == "monitoring"


# ── 3. 下单链路（DB + mock 交易所）─────────────────────────────────────────


@dataclass
class _FakeOrderResult:
    order_id: str = "EX-123"
    status: str = "filled"


class TestPlaceOrder:
    """ADR-056 决策 1/4/5：守门 → 幂等 → 留痕；失败即抛。"""

    @pytest.fixture(autouse=True)
    def _schema(self, monkeypatch):
        ensure_test_schema()
        # 账户密钥加密需要持久化 Fernet key
        from cryptography.fernet import Fernet

        monkeypatch.setenv("FERNET_KEY", Fernet.generate_key().decode())

    @staticmethod
    def _make_account(user_id: str, *, is_testnet: int = 1, config: dict | None = None) -> str:
        import json

        from backend.src.apps.trading.infrastructure.exchange_service import ExchangeService
        from backend.src.db.engine import get_sync_session
        from backend.src.db.models.exchange import ExchangeAccountORM

        account_id = uuid.uuid4().hex
        with get_sync_session() as db:
            db.add(
                ExchangeAccountORM(
                    id=account_id,
                    user_id=user_id,
                    exchange_id="binance",
                    label="t",
                    api_key_encrypted=ExchangeService.encrypt_value("k"),
                    secret_encrypted=ExchangeService.encrypt_value("s"),
                    passphrase_encrypted=None,
                    is_testnet=is_testnet,
                    config_json=json.dumps(config or {}),
                )
            )
            db.commit()
        return account_id

    @pytest.fixture
    def fake_exchange(self, monkeypatch):
        """拦截交易所客户端与下单函数，记录调用次数。"""
        calls: list[dict] = []

        class _FakeClient:
            pass

        def _fake_place_order_from_signal(client, **kwargs):
            calls.append(kwargs)
            return _FakeOrderResult()

        import backend.src.apps.trading.infrastructure.exchange_service as svc_mod
        import backend.src.apps.trading.infrastructure.live_trading.execution as exec_mod

        monkeypatch.setattr(svc_mod, "create_client", lambda *a, **k: _FakeClient())
        monkeypatch.setattr(exec_mod, "place_order_from_signal", _fake_place_order_from_signal)
        return calls

    @pytest.mark.anyio
    async def test_missing_biz_req_no_rejected(self, fake_exchange):
        from backend.src.apps.trading.infrastructure.exchange_service import ExchangeService

        uid = f"u-{uuid.uuid4().hex[:8]}"
        account_id = self._make_account(uid)
        with pytest.raises(OrderRejectedError) as exc:
            await ExchangeService().place_order(uid, {"account_id": account_id, "symbol": "BTCUSDT", "amount": 1})
        assert exc.value.code == "missing_biz_req_no"
        assert not fake_exchange

    @pytest.mark.anyio
    async def test_live_order_without_ack_rejected(self, fake_exchange):
        from backend.src.apps.trading.infrastructure.exchange_service import ExchangeService

        uid = f"u-{uuid.uuid4().hex[:8]}"
        account_id = self._make_account(uid, is_testnet=0, config={"max_order_amount": 10, "max_daily_amount": 100})
        with pytest.raises(OrderRejectedError) as exc:
            await ExchangeService().place_order(
                uid,
                {"account_id": account_id, "symbol": "BTCUSDT", "amount": 1, "biz_req_no": f"b-{uuid.uuid4().hex[:8]}"},
            )
        assert exc.value.code == "live_ack_required"
        assert not fake_exchange

    @pytest.mark.anyio
    async def test_live_order_without_limits_rejected(self, fake_exchange):
        from backend.src.apps.trading.infrastructure.exchange_service import ExchangeService

        uid = f"u-{uuid.uuid4().hex[:8]}"
        account_id = self._make_account(uid, is_testnet=0, config={})
        with pytest.raises(OrderRejectedError) as exc:
            await ExchangeService().place_order(
                uid,
                {
                    "account_id": account_id,
                    "symbol": "BTCUSDT",
                    "amount": 1,
                    "biz_req_no": f"b-{uuid.uuid4().hex[:8]}",
                    "live_ack": True,
                },
            )
        assert exc.value.code == "limit_not_configured"
        assert not fake_exchange

    @pytest.mark.anyio
    async def test_testnet_order_succeeds_and_is_recorded(self, fake_exchange):
        from backend.src.apps.trading.infrastructure.exchange_service import ExchangeService
        from backend.src.db.engine import get_sync_session
        from backend.src.db.models.exchange import ExchangeOrderORM

        uid = f"u-{uuid.uuid4().hex[:8]}"
        account_id = self._make_account(uid, is_testnet=1)
        biz_req_no = f"b-{uuid.uuid4().hex[:8]}"
        result = await ExchangeService().place_order(
            uid,
            {
                "account_id": account_id,
                "symbol": "BTCUSDT",
                "signal_type": "buy",
                "amount": 2.0,
                "biz_req_no": biz_req_no,
            },
        )
        assert result["code"] == 0
        assert len(fake_exchange) == 1
        with get_sync_session() as db:
            row = (
                db.query(ExchangeOrderORM)
                .filter(
                    ExchangeOrderORM.account_id == account_id,
                    ExchangeOrderORM.biz_req_no == biz_req_no,
                )
                .first()
            )
            assert row is not None
            assert row.status == "succeeded"
            assert row.user_id == uid

    @pytest.mark.anyio
    async def test_idempotent_replay_does_not_place_twice(self, fake_exchange):
        """同一 biz_req_no 重复提交 → 不重复下单（决策 4）。"""
        from backend.src.apps.trading.infrastructure.exchange_service import ExchangeService

        uid = f"u-{uuid.uuid4().hex[:8]}"
        account_id = self._make_account(uid, is_testnet=1)
        payload = {
            "account_id": account_id,
            "symbol": "BTCUSDT",
            "signal_type": "buy",
            "amount": 2.0,
            "biz_req_no": f"b-{uuid.uuid4().hex[:8]}",
        }
        first = await ExchangeService().place_order(uid, payload)
        second = await ExchangeService().place_order(uid, payload)
        assert first["code"] == 0
        assert second.get("idempotent_replay") is True
        assert len(fake_exchange) == 1, "重复提交不应再次调用交易所"

    @pytest.mark.anyio
    async def test_exchange_failure_raises(self, monkeypatch):
        """交易所失败必须抛（不再是 HTTP 200 + code:1，决策 5）。"""
        import backend.src.apps.trading.infrastructure.exchange_service as svc_mod
        import backend.src.apps.trading.infrastructure.live_trading.execution as exec_mod
        from backend.src.apps.trading.infrastructure.exchange_service import ExchangeService

        def _boom(client, **kwargs):
            raise RuntimeError("exchange down")

        monkeypatch.setattr(svc_mod, "create_client", lambda *a, **k: object())
        monkeypatch.setattr(exec_mod, "place_order_from_signal", _boom)

        uid = f"u-{uuid.uuid4().hex[:8]}"
        account_id = self._make_account(uid, is_testnet=1)
        with pytest.raises(ExchangeExecutionError):
            await ExchangeService().place_order(
                uid,
                {
                    "account_id": account_id,
                    "symbol": "BTCUSDT",
                    "signal_type": "buy",
                    "amount": 1.0,
                    "biz_req_no": f"b-{uuid.uuid4().hex[:8]}",
                },
            )
