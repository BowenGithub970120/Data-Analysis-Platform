"""
交易所服务层
============

薄服务层，桥接 exchange_router 和 live_trading 模块。
"""

import logging

from backend.src.apps.trading.infrastructure.live_trading.factory import LiveTradingError, create_client
from backend.src.db.engine import get_sync_session
from backend.src.db.models.exchange import ExchangeAccountORM

logger = logging.getLogger(__name__)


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

    async def add_account(self, user_id: str, payload: dict) -> dict:
        """添加交易所账户"""
        logger.info("ExchangeService.add_account: user_id=%s", user_id)
        try:
            exchange_id = str(payload.get("exchange_id") or "").strip()
            api_key = str(payload.get("api_key") or "").strip()
            secret = str(payload.get("secret") or "").strip()
            passphrase = str(payload.get("passphrase") or "").strip()
            if not exchange_id or not api_key or not secret:
                return {"code": 1, "data": None, "message": "exchange_id, api_key, secret are required"}

            with get_sync_session() as db:
                account = ExchangeAccountORM(
                    user_id=user_id,
                    exchange_id=exchange_id,
                    label=str(payload.get("label") or ""),
                    api_key_encrypted=_crypto.encrypt(api_key),
                    secret_encrypted=_crypto.encrypt(secret),
                    passphrase_encrypted=_crypto.encrypt(passphrase) if passphrase else None,
                    is_testnet=1 if payload.get("is_testnet") else 0,
                    config_json=str(payload.get("config_json") or "{}"),
                )
                db.add(account)
                db.flush()
                return {"code": 0, "data": account.to_dict(), "message": "ok"}
        except Exception as e:
            logger.error("ExchangeService.add_account failed: %s", e)
            return {"code": 1, "data": None, "message": str(e)}

    async def list_accounts(self, user_id: str) -> dict:
        """列出用户的交易所账户"""
        logger.info("ExchangeService.list_accounts: user_id=%s", user_id)
        try:
            with get_sync_session() as db:
                accounts = db.query(ExchangeAccountORM).filter(ExchangeAccountORM.user_id == user_id).all()
                return {"code": 0, "data": [a.to_dict() for a in accounts], "message": "ok"}
        except Exception as e:
            logger.error("ExchangeService.list_accounts failed: %s", e)
            return {"code": 1, "data": None, "message": str(e)}

    async def delete_account(self, user_id: str, account_id: str) -> dict:
        """删除交易所账户"""
        logger.info("ExchangeService.delete_account: user_id=%s, account_id=%s", user_id, account_id)
        try:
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
        except Exception as e:
            logger.error("ExchangeService.delete_account failed: %s", e)
            return {"code": 1, "data": None, "message": str(e)}

    async def test_connection(self, user_id: str, account_id: str) -> dict:
        """测试交易所连接"""
        logger.info("ExchangeService.test_connection: user_id=%s, account_id=%s", user_id, account_id)
        try:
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
            client = create_client(exchange_config)
            # Try a simple API call
            if hasattr(client, "get_balance"):
                balance = client.get_balance()
            elif hasattr(client, "get_ticker"):
                balance = client.get_ticker(symbol="BTC/USDT")
            else:
                balance = "connected"

            return {"code": 0, "data": {"connected": True, "balance": str(balance)}, "message": "ok"}
        except LiveTradingError as e:
            return {"code": 1, "data": {"connected": False}, "message": str(e)}
        except Exception as e:
            logger.error("ExchangeService.test_connection failed: %s", e)
            return {"code": 1, "data": None, "message": str(e)}

    async def place_order(self, user_id: str, payload: dict) -> dict:
        """下单"""
        logger.info("ExchangeService.place_order: user_id=%s", user_id)
        try:
            from backend.src.apps.trading.infrastructure.live_trading.execution import place_order_from_signal

            account_id = str(payload.get("account_id") or "")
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
            client = create_client(exchange_config, market_type=payload.get("market_type", "swap"))
            result = place_order_from_signal(
                client,
                signal_type=str(payload.get("signal_type") or ""),
                symbol=str(payload.get("symbol") or ""),
                amount=float(payload.get("amount") or 0),
                market_type=payload.get("market_type", "swap"),
                exchange_config=exchange_config,
            )
            return {"code": 0, "data": result.__dict__, "message": "ok"}
        except Exception as e:
            logger.error("ExchangeService.place_order failed: %s", e)
            return {"code": 1, "data": None, "message": str(e)}

    async def get_positions(self, user_id: str, account_id: str) -> dict:
        """获取持仓

        根据交易所类型分派调用不同 client 的 get_positions 接口。
        - Binance/Bitget: 加密货币期货持仓
        - 其他: 通用接口
        """
        logger.info("ExchangeService.get_positions: user_id=%s, account_id=%s", user_id, account_id)
        try:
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
        except LiveTradingError as e:
            return {"code": 1, "data": None, "message": str(e)}
        except Exception as e:
            logger.error("ExchangeService.get_positions failed: %s", e)
            return {"code": 1, "data": None, "message": str(e)}
