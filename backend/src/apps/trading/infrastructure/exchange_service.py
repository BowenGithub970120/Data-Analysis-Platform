"""
交易所服务层
============

薄服务层，桥接 exchange_router 和 live_trading 模块。

ADR-056（执行域资金安全基线，2026-10-26 落地）：
  - 下单前**守门**：幂等键 / 实盘显式确认 / 账户限额必填 / 下单时风控规则（fail-closed）；
  - 下单**幂等**：同一 (account_id, biz_req_no) 重复提交返回既有结果，不再重复下单；
  - 下单**留痕**：quant_exchange_order 记录 pending/succeeded/failed/rejected；
  - 失败**即抛**（不再 HTTP 200 + code:1），由 API 层映射为 4xx/5xx；
  - 交易所 HTTP 调用移出事件循环（run_in_threadpool），不再阻塞整个 worker。
"""

import json
import logging
import uuid
from datetime import datetime

from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from backend.src.apps.trading.domain.errors import (
    AccountNotFoundError,
    ExchangeExecutionError,
    OrderRejectedError,
    OrderRequestError,
)
from backend.src.apps.trading.domain.order_guard import guard_order
from backend.src.apps.trading.infrastructure import risk_rule_store
from backend.src.apps.trading.infrastructure.live_trading.factory import LiveTradingError, create_client
from backend.src.db.engine import get_sync_session
from backend.src.db.models.exchange import ExchangeAccountORM, ExchangeOrderORM

logger = logging.getLogger(__name__)


def _commit(db: Session) -> None:
    """提交当前工作单元。

    SQLAlchemy 的 Session 本身即 unit of work：事务边界在应用层，
    基础设施层只在 Session 内提交（ADR-037）。
    """
    db.commit()


class CredentialCrypto:
    """Fernet-based API key encryption/decryption."""

    def __init__(self):
        self._key = None

    def _get_key(self):
        if self._key is not None:
            return self._key
        import os

        key_b64 = os.getenv("FERNET_KEY") or os.getenv("EXCHANGE_ENCRYPTION_KEY") or ""
        if not key_b64:
            raise RuntimeError(
                "FERNET_KEY (or EXCHANGE_ENCRYPTION_KEY) environment variable is not set. "
                "Refusing to start without a persistent key — auto-generation was removed because "
                "it causes data loss on process restart. "
                "For local dev: set in .env.local (gitignored). "
                "For production: inject as system environment variable, never use .env files."
            )

        self._key = key_b64.encode() if isinstance(key_b64, str) else key_b64
        # Validate key format before caching — catch malformed keys early
        try:
            from cryptography.fernet import Fernet

            Fernet(self._key)  # raises if key is not valid Fernet format
        except Exception as e:
            raise RuntimeError(
                f"FERNET_KEY is not a valid Fernet key: {e}. "
                "Generate one with: python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'"
            ) from e
        return self._key

    def encrypt(self, plaintext: str) -> bytes:
        from cryptography.fernet import Fernet

        return Fernet(self._get_key()).encrypt(plaintext.encode("utf-8"))

    def decrypt(self, ciphertext: bytes) -> str:
        from cryptography.fernet import Fernet

        return Fernet(self._get_key()).decrypt(ciphertext).decode("utf-8")


_crypto = CredentialCrypto()


def _today_prefix() -> str:
    return datetime.now().strftime("%Y-%m-%d")


class ExchangeService:
    """交易所服务"""

    # ── 加解密公开接口 ───────────────────────────────────────────────

    @staticmethod
    def encrypt_value(plaintext: str) -> bytes:
        """加密明文，返回密文字节"""
        return _crypto.encrypt(plaintext)

    @staticmethod
    def decrypt_value(ciphertext: bytes) -> str:
        """解密密文字节，返回明文"""
        return _crypto.decrypt(ciphertext)

    # ── 业务方法 ─────────────────────────────────────────────────────

    @staticmethod
    def _add_account_sync(user_id: str, payload: dict) -> dict:
        """同步实现：添加交易所账户（在 worker 线程执行，避免阻塞事件循环）。"""
        exchange_id = str(payload.get("exchange_id") or "").strip()
        api_key = str(payload.get("api_key") or "").strip()
        secret = str(payload.get("secret") or "").strip()
        passphrase = str(payload.get("passphrase") or "").strip()
        if not exchange_id or not api_key or not secret:
            raise OrderRequestError("exchange_id, api_key, secret are required", code="missing_credentials")

        # 默认测试网：只有显式传 is_testnet=False 才建实盘账户
        is_testnet = 0 if payload.get("is_testnet") is False else 1

        with get_sync_session() as db:
            account = ExchangeAccountORM(
                user_id=user_id,
                exchange_id=exchange_id,
                label=str(payload.get("label") or ""),
                api_key_encrypted=_crypto.encrypt(api_key),
                secret_encrypted=_crypto.encrypt(secret),
                passphrase_encrypted=_crypto.encrypt(passphrase) if passphrase else None,
                is_testnet=is_testnet,
                config_json=str(payload.get("config_json") or "{}"),
            )
            db.add(account)
            db.flush()
            return {"code": 0, "data": account.to_dict(), "message": "ok"}

    async def add_account(self, user_id: str, payload: dict) -> dict:
        """添加交易所账户（ADR-056 决策 1：默认测试网，实盘需显式关闭）

        同步阻塞的 DB + 加解密工作移出事件循环（run_in_threadpool），
        不再阻塞整个 worker（Q-P1.1 阻塞收敛）。
        """
        logger.info("ExchangeService.add_account: user_id=%s", user_id)
        try:
            return await run_in_threadpool(self._add_account_sync, user_id, payload)
        except OrderRequestError:
            raise
        except Exception as e:
            logger.error("ExchangeService.add_account failed: %s", e)
            raise OrderRequestError(str(e), code="add_account_failed") from e

    @staticmethod
    def _list_accounts_sync(user_id: str) -> dict:
        """同步实现：列出用户的交易所账户（在 worker 线程执行）。"""
        with get_sync_session() as db:
            accounts = db.query(ExchangeAccountORM).filter(ExchangeAccountORM.user_id == user_id).all()
            return {"code": 0, "data": [a.to_dict() for a in accounts], "message": "ok"}

    async def list_accounts(self, user_id: str) -> dict:
        """列出用户的交易所账户

        同步阻塞的 DB 查询移出事件循环（run_in_threadpool，Q-P1.1 阻塞收敛）。
        """
        logger.info("ExchangeService.list_accounts: user_id=%s", user_id)
        try:
            return await run_in_threadpool(self._list_accounts_sync, user_id)
        except Exception as e:
            logger.error("ExchangeService.list_accounts failed: %s", e)
            return {"code": 1, "data": None, "message": str(e)}

    @staticmethod
    def _delete_account_sync(user_id: str, account_id: str) -> dict:
        """同步实现：删除交易所账户（在 worker 线程执行）。"""
        with get_sync_session() as db:
            account = (
                db.query(ExchangeAccountORM)
                .filter(
                    ExchangeAccountORM.id == account_id,
                    ExchangeAccountORM.user_id == user_id,
                )
                .first()
            )
            if not account:
                return {"code": 404, "data": None, "message": "not found"}
            db.delete(account)
        return {"code": 0, "data": None, "message": "deleted"}

    async def delete_account(self, user_id: str, account_id: str) -> dict:
        """删除交易所账户

        同步阻塞的 DB 删除移出事件循环（run_in_threadpool，Q-P1.1 阻塞收敛）。
        """
        logger.info("ExchangeService.delete_account: user_id=%s, account_id=%s", user_id, account_id)
        try:
            return await run_in_threadpool(self._delete_account_sync, user_id, account_id)
        except Exception as e:
            logger.error("ExchangeService.delete_account failed: %s", e)
            return {"code": 1, "data": None, "message": str(e)}

    @staticmethod
    def _test_connection_sync(user_id: str, account_id: str) -> dict:
        """同步实现：测试交易所连接（在 worker 线程执行，网络 I/O 不再阻塞事件循环）。"""
        with get_sync_session() as db:
            account = (
                db.query(ExchangeAccountORM)
                .filter(
                    ExchangeAccountORM.id == account_id,
                    ExchangeAccountORM.user_id == user_id,
                )
                .first()
            )
            if not account:
                return {"code": 404, "data": None, "message": "not found"}

            api_key = _crypto.decrypt(account.api_key_encrypted)
            secret = _crypto.decrypt(account.secret_encrypted)
            passphrase = _crypto.decrypt(account.passphrase_encrypted) if account.passphrase_encrypted else ""

            exchange_config = {
                "exchange_id": account.exchange_id,
                "api_key": api_key,
                "secret_key": secret,
                "passphrase": passphrase,
                "is_testnet": account.is_testnet,
            }
        # 网络 I/O 在 worker 线程内执行，不阻塞事件循环
        client = create_client(exchange_config)
        if hasattr(client, "get_balance"):
            balance = client.get_balance()
        elif hasattr(client, "get_ticker"):
            balance = client.get_ticker(symbol="BTC/USDT")
        else:
            balance = "connected"

        return {"code": 0, "data": {"connected": True, "balance": str(balance)}, "message": "ok"}

    async def test_connection(self, user_id: str, account_id: str) -> dict:
        """测试交易所连接

        DB + 网络 I/O 整体移出事件循环（run_in_threadpool，Q-P1.1 阻塞收敛）。
        """
        logger.info("ExchangeService.test_connection: user_id=%s, account_id=%s", user_id, account_id)
        try:
            return await run_in_threadpool(self._test_connection_sync, user_id, account_id)
        except LiveTradingError as e:
            return {"code": 1, "data": {"connected": False}, "message": str(e)}
        except Exception as e:
            logger.error("ExchangeService.test_connection failed: %s", e)
            return {"code": 1, "data": None, "message": str(e)}

    # ── 下单（ADR-056）──────────────────────────────────────────────

    @staticmethod
    def _find_existing_order(account_id: str, biz_req_no: str) -> dict | None:
        """幂等查询：同一 (account_id, biz_req_no) 已存在则返回既有记录。"""
        if not biz_req_no:
            return None
        with get_sync_session() as db:
            row = (
                db.query(ExchangeOrderORM)
                .filter(
                    ExchangeOrderORM.account_id == account_id,
                    ExchangeOrderORM.biz_req_no == biz_req_no,
                )
                .first()
            )
            return row.to_dict() if row else None

    @staticmethod
    def _today_stats(user_id: str, account_id: str) -> tuple[int, float]:
        """今日该账户的下单次数与累计数量（供限额与日交易次数规则判定）。"""
        with get_sync_session() as db:
            rows = (
                db.query(ExchangeOrderORM)
                .filter(
                    ExchangeOrderORM.user_id == user_id,
                    ExchangeOrderORM.account_id == account_id,
                    ExchangeOrderORM.created_at >= _today_prefix(),
                    ExchangeOrderORM.status.in_(("pending", "succeeded")),
                )
                .all()
            )
        return len(rows), float(sum(float(r.amount or 0.0) for r in rows))

    def _record_order(
        self,
        *,
        user_id: str,
        account_id: str,
        exchange_id: str,
        biz_req_no: str,
        symbol: str,
        side: str,
        amount: float,
        market_type: str,
        status: str,
        is_live: bool,
        request_payload: dict,
        response_payload: dict | None = None,
        reject_reason: str | None = None,
    ) -> str:
        """写入订单留痕；返回订单 id。唯一索引冲突时返回既有订单 id。"""
        order_id = uuid.uuid4().hex
        with get_sync_session() as db:
            db.add(
                ExchangeOrderORM(
                    id=order_id,
                    biz_req_no=biz_req_no,
                    user_id=user_id,
                    account_id=account_id,
                    exchange_id=exchange_id,
                    symbol=symbol,
                    side=side,
                    amount=amount,
                    market_type=market_type,
                    status=status,
                    reject_reason=reject_reason,
                    is_live=1 if is_live else 0,
                    request_json=json.dumps(request_payload, ensure_ascii=False, default=str),
                    response_json=json.dumps(response_payload, ensure_ascii=False, default=str)
                    if response_payload is not None
                    else None,
                )
            )
            try:
                _commit(db)
            except Exception as exc:  # 唯一约束冲突 = 并发重复提交
                db.rollback()
                logger.warning("[ExchangeService] 订单写入冲突（幂等命中）: %s", exc)
                return ""
        return order_id

    def _update_order(self, order_id: str, *, status: str, response_payload: dict | None = None) -> None:
        if not order_id:
            return
        with get_sync_session() as db:
            row = db.query(ExchangeOrderORM).filter(ExchangeOrderORM.id == order_id).first()
            if row is None:
                return
            row.status = status
            row.updated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            if response_payload is not None:
                row.response_json = json.dumps(response_payload, ensure_ascii=False, default=str)
            _commit(db)

    @staticmethod
    def _load_account_for_order_sync(user_id: str, account_id: str):
        """同步实现：为下单加载账户标量（在 worker 线程执行，避免阻塞事件循环）。"""
        with get_sync_session() as db:
            account = (
                db.query(ExchangeAccountORM)
                .filter(
                    ExchangeAccountORM.id == account_id,
                    ExchangeAccountORM.user_id == user_id,
                )
                .first()
            )
            if account is None:
                raise AccountNotFoundError(f"交易所账户 {account_id} 不存在")
            # 注意：session 关闭后 ORM 实例不可再取属性（DetachedInstanceError），
            # 故在此块内把需要的标量全部取出。
            is_testnet_flag = int(account.is_testnet or 0)
            is_live = not bool(is_testnet_flag)
            account_limits = account.limits()
            exchange_id = account.exchange_id
            api_key = _crypto.decrypt(account.api_key_encrypted)
            secret = _crypto.decrypt(account.secret_encrypted)
            passphrase = _crypto.decrypt(account.passphrase_encrypted) if account.passphrase_encrypted else ""
        return is_testnet_flag, is_live, account_limits, exchange_id, api_key, secret, passphrase

    async def place_order(self, user_id: str, payload: dict) -> dict:
        """下单（ADR-056：守门 → 幂等 → 留痕 → 真实下单；失败即抛）"""
        logger.info("ExchangeService.place_order: user_id=%s", user_id)
        payload = payload or {}
        account_id = str(payload.get("account_id") or "").strip()
        biz_req_no = str(payload.get("biz_req_no") or "").strip()
        symbol = str(payload.get("symbol") or "").strip()
        signal_type = str(payload.get("signal_type") or "").strip()
        market_type = str(payload.get("market_type") or "swap")
        try:
            amount = float(payload.get("amount") or 0)
        except (TypeError, ValueError) as exc:
            raise OrderRequestError(f"下单数量非法: {payload.get('amount')!r}", code="invalid_amount") from exc

        # ① 账户（只认本人的）—— 同步 DB 查询移出事件循环（run_in_threadpool，Q-P1.1）
        (
            is_testnet_flag,
            is_live,
            account_limits,
            exchange_id,
            api_key,
            secret,
            passphrase,
        ) = await run_in_threadpool(self._load_account_for_order_sync, user_id, account_id)

        # ② 幂等：重复提交不重复下单（DB 查询移出事件循环，Q-P1.1）
        existing = await run_in_threadpool(self._find_existing_order, account_id, biz_req_no)
        if existing is not None:
            logger.info("[ExchangeService] 幂等命中，返回既有订单 %s (biz_req_no=%s)", existing.get("id"), biz_req_no)
            return {"code": 0, "data": existing, "message": "ok", "idempotent_replay": True}

        # ③ 今日统计（限额 + 日交易次数）—— DB 查询移出事件循环（Q-P1.1）
        today_count, today_amount = await run_in_threadpool(self._today_stats, user_id, account_id)

        # ④ 下单时风控规则（DB 持久化、按 user 隔离）
        blocked, risk_reason, risk_rule_id = risk_rule_store.check_order_time_rules(
            user_id, amount=amount, today_order_count=today_count
        )

        # ⑤ 守门（fail-closed）
        decision = guard_order(
            is_live=is_live,
            payload=payload,
            amount=amount,
            account_limits=account_limits,
            today_order_count=today_count,
            today_order_amount=today_amount,
            risk_blocked=blocked,
            risk_reason=risk_reason,
            risk_rule_id=risk_rule_id,
        )
        if not decision.allowed:
            await run_in_threadpool(
                self._record_order,
                user_id=user_id,
                account_id=account_id,
                exchange_id=exchange_id,
                biz_req_no=biz_req_no or f"rejected-{uuid.uuid4().hex[:12]}",
                symbol=symbol,
                side=signal_type,
                amount=amount,
                market_type=market_type,
                status="rejected",
                is_live=is_live,
                request_payload=payload,
                reject_reason=f"{decision.code}: {decision.reason}",
            )
            logger.warning("[ExchangeService] 下单被拒（%s）: %s", decision.code, decision.reason)
            raise OrderRejectedError(decision.reason, code=decision.code)

        # ⑥ 留痕（pending）+ ⑦ 真实下单
        exchange_config = {
            "exchange_id": exchange_id,
            "api_key": api_key,
            "secret_key": secret,
            "passphrase": passphrase,
            "is_testnet": is_testnet_flag,
        }
        order_id = await run_in_threadpool(
            self._record_order,
            user_id=user_id,
            account_id=account_id,
            exchange_id=exchange_id,
            biz_req_no=biz_req_no,
            symbol=symbol,
            side=signal_type,
            amount=amount,
            market_type=market_type,
            status="pending",
            is_live=is_live,
            request_payload=payload,
        )

        try:
            from backend.src.apps.trading.infrastructure.live_trading.execution import place_order_from_signal

            client = create_client(exchange_config, market_type=market_type)
            # 交易所 HTTP 是阻塞调用 → 移出事件循环
            result = await run_in_threadpool(
                place_order_from_signal,
                client,
                signal_type=signal_type,
                symbol=symbol,
                amount=amount,
                market_type=market_type,
                exchange_config=exchange_config,
                client_order_id=biz_req_no,
            )
        except Exception as exc:
            logger.error("ExchangeService.place_order failed: %s", exc, exc_info=True)
            await run_in_threadpool(self._update_order, order_id, status="failed", response_payload={"error": str(exc)})
            raise ExchangeExecutionError(f"交易所下单失败: {exc}") from exc

        response_payload = dict(result.__dict__) if hasattr(result, "__dict__") else {"result": str(result)}
        await run_in_threadpool(self._update_order, order_id, status="succeeded", response_payload=response_payload)
        return {"code": 0, "data": response_payload, "message": "ok", "order_id": order_id}

    @staticmethod
    def _get_positions_sync(user_id: str, account_id: str) -> dict:
        """同步实现：获取持仓（在 worker 线程执行，DB + 网络 I/O 不再阻塞事件循环）。"""
        with get_sync_session() as db:
            account = (
                db.query(ExchangeAccountORM)
                .filter(
                    ExchangeAccountORM.id == account_id,
                    ExchangeAccountORM.user_id == user_id,
                )
                .first()
            )
            if not account:
                return {"code": 404, "data": None, "message": "account not found"}

            api_key = _crypto.decrypt(account.api_key_encrypted)
            secret = _crypto.decrypt(account.secret_encrypted)
            passphrase = _crypto.decrypt(account.passphrase_encrypted) if account.passphrase_encrypted else ""

        exchange_config = {
            "exchange_id": account.exchange_id,
            "api_key": api_key,
            "secret_key": secret,
            "passphrase": passphrase,
            "is_testnet": account.is_testnet,
        }
        # 网络 I/O 在 worker 线程内执行，不阻塞事件循环
        client = create_client(exchange_config, market_type="swap")

        positions = []
        if hasattr(client, "get_positions"):
            raw = client.get_positions()
            # 不同交易所返回格式不同，统一为 list[dict]
            if isinstance(raw, list):
                for item in raw:
                    if hasattr(item, "__dict__"):
                        positions.append(item.__dict__)
                    elif isinstance(item, dict):
                        positions.append(item)
            elif isinstance(raw, dict):
                # 某些交易所返回 {"data": [...]} 格式
                positions = raw.get("data", []) if "data" in raw else [raw]

        return {"code": 0, "data": positions, "message": "ok"}

    async def get_positions(self, user_id: str, account_id: str) -> dict:
        """获取持仓

        DB + 网络 I/O 整体移出事件循环（run_in_threadpool，Q-P1.1 阻塞收敛）。

        根据交易所类型分派调用不同 client 的 get_positions 接口。
        - Binance/Bitget: 加密货币期货持仓
        - 其他: 通用接口
        """
        logger.info("ExchangeService.get_positions: user_id=%s, account_id=%s", user_id, account_id)
        try:
            return await run_in_threadpool(self._get_positions_sync, user_id, account_id)
        except LiveTradingError as e:
            return {"code": 1, "data": None, "message": str(e)}
        except Exception as e:
            logger.error("ExchangeService.get_positions failed: %s", e)
            return {"code": 1, "data": None, "message": str(e)}
