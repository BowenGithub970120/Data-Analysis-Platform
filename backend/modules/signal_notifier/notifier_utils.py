"""
信号通知工具函数
从 notifier.py 提取，包含 webhook 方言检测、签名、响应校验等公共逻辑。
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import time
import urllib.parse
from datetime import datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo

logger = logging.getLogger(__name__)

_WEBHOOK_DIALECT_PATTERNS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "feishu",
        (
            "open.feishu.cn/open-apis/bot/v2/hook/",
            "open.larksuite.com/open-apis/bot/v2/hook/",
            "open.larkoffice.com/open-apis/bot/v2/hook/",
            "www.larksuite.com/open-apis/bot/v2/hook/",
        ),
    ),
    ("dingtalk", ("oapi.dingtalk.com/robot/send",)),
    ("wecom", ("qyapi.weixin.qq.com/cgi-bin/webhook/send",)),
    ("slack", ("hooks.slack.com/services/",)),
)


def _detect_webhook_dialect(url: str) -> str:
    u = (url or "").lower()
    for dialect, prefixes in _WEBHOOK_DIALECT_PATTERNS:
        if any(p in u for p in prefixes):
            return dialect
    return "generic"


def _shorten(s: str, limit: int = 4000) -> str:
    s = str(s or "")
    return s if len(s) <= limit else (s[:limit] + "\u2026")


def _fmt_float(value: Any, *, max_decimals: int = 10) -> str:
    try:
        v = float(value or 0.0)
    except Exception as e:
        logger.exception("Unexpected error in notifier_utils")

        logger.exception("Suppressed error in notifier")
        v = 0.0
    s = f"{v:.{int(max_decimals)}f}"
    s = s.rstrip("0").rstrip(".")
    return s or "0"


def _build_webhook_text(payload: dict[str, Any]) -> tuple[str, str]:
    p = payload or {}
    explicit_title = str(p.get("title") or "").strip()
    explicit_msg = str(p.get("message") or "").strip()
    if explicit_title or explicit_msg:
        return (explicit_title or "QuantDinger"), (explicit_msg or "")

    strategy = p.get("strategy") or {}
    instrument = p.get("instrument") or {}
    sig = p.get("signal") or {}
    order = p.get("order") or {}

    sname = str(strategy.get("name") or "").strip()
    sym = str(instrument.get("symbol") or "").strip()
    stype = str(sig.get("type") or sig.get("action") or "").strip()
    side = str(sig.get("side") or "").strip()

    title_bits: list[str] = []
    if sname:
        title_bits.append(sname)
    if sym:
        title_bits.append(sym)
    if stype:
        title_bits.append(stype.upper())
    title = " \u00b7 ".join(title_bits) if title_bits else "QuantDinger \u4fe1\u53f7"

    body_lines: list[str] = []
    if sname:
        body_lines.append(f"\u7b56\u7565: {sname}")
    if sym:
        body_lines.append(f"\u6807\u7684: {sym}")
    if stype:
        body_lines.append(f"\u4fe1\u53f7: {stype}")
    if side:
        body_lines.append(f"\u65b9\u5411: {side}")
    try:
        ref_price = float(order.get("ref_price") or 0)
        if ref_price > 0:
            body_lines.append(f"\u4ef7\u683c: {_fmt_float(ref_price)}")
    except Exception as e:
        logger.exception("Unexpected error in notifier_utils")

        pass
    try:
        stake = float(order.get("stake_amount") or 0)
        if stake > 0:
            body_lines.append(f"\u91d1\u989d: {_fmt_float(stake)}")
    except Exception as e:
        logger.exception("Unexpected error in notifier_utils")

        pass
    ts_iso = str(p.get("timestamp_iso") or "").strip()
    if ts_iso:
        body_lines.append(f"\u65f6\u95f4: {ts_iso}")

    if not body_lines:
        body_lines.append(_shorten(json.dumps(p, ensure_ascii=False), 800))

    return title, "\n".join(body_lines)


def _adapt_payload_for_dialect(dialect: str, payload: dict[str, Any]) -> dict[str, Any]:
    title, body = _build_webhook_text(payload)

    if dialect == "feishu":
        return {"msg_type": "text", "content": {"text": f"{title}\n{_shorten(body)}"}}
    if dialect == "dingtalk":
        return {
            "msgtype": "markdown",
            "markdown": {"title": _shorten(title, 64), "text": f"### {title}\n\n{_shorten(body)}"},
        }
    if dialect == "wecom":
        return {
            "msgtype": "markdown",
            "markdown": {"content": f"### {title}\n\n{_shorten(body, 4000)}"},
        }
    if dialect == "slack":
        return {"text": f"*{title}*\n{_shorten(body)}"}
    return payload


def _feishu_sign(secret: str, timestamp_str: str) -> str:
    key = f"{timestamp_str}\n{secret}".encode()
    digest = hmac.new(key, b"", hashlib.sha256).digest()
    return base64.b64encode(digest).decode("utf-8")


def _dingtalk_signed_url(url: str, secret: str) -> str:
    ts_ms = str(int(time.time() * 1000))
    string_to_sign = f"{ts_ms}\n{secret}"
    digest = hmac.new(secret.encode("utf-8"), string_to_sign.encode("utf-8"), hashlib.sha256).digest()
    sign = urllib.parse.quote_plus(base64.b64encode(digest).decode("utf-8"))
    sep = "&" if ("?" in url) else "?"
    return f"{url}{sep}timestamp={ts_ms}&sign={sign}"


def _check_vendor_response(dialect: str, status_code: int, text: str) -> tuple[bool, str]:
    if status_code < 200 or status_code >= 300:
        return False, f"http_{status_code}:{_shorten(text, 300)}"

    body = (text or "").strip()
    if dialect == "slack":
        return (body.lower() == "ok" or body.startswith("{")), (
            "" if (body.lower() == "ok" or body.startswith("{")) else f"slack_unexpected:{_shorten(body, 300)}"
        )

    if dialect in ("feishu", "dingtalk", "wecom"):
        if not body or not body.startswith("{"):
            return True, ""
        try:
            obj = json.loads(body)
        except Exception as e:
            logger.exception("Unexpected error in notifier_utils")

            return True, ""
        code = obj.get("code", obj.get("errcode", obj.get("StatusCode")))
        if code in (0, "0", None):
            return True, ""
        msg = obj.get("msg") or obj.get("errmsg") or ""
        return False, f"{dialect}_error:code={code}:{_shorten(msg, 200)}"

    return True, ""


def _as_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return [str(x).strip() for x in value if str(x).strip()]
    s = str(value).strip()
    if not s:
        return []
    if "," in s:
        return [x.strip() for x in s.split(",") if x.strip()]
    return [s]


def _safe_json(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if isinstance(value, str) and value.strip():
        try:
            obj = json.loads(value)
            return obj if isinstance(obj, dict) else {}
        except Exception as e:
            logger.exception("Unexpected error in notifier_utils")

            return {}
    return {}


def _signal_meta(signal_type: str) -> dict[str, str]:
    st = (signal_type or "").strip().lower()
    action = "signal"
    if st.startswith("open_"):
        action = "open"
    elif st.startswith("add_"):
        action = "add"
    elif st.startswith("close_"):
        action = "close"
    elif st.startswith("reduce_"):
        action = "reduce"

    side = "long" if "long" in st else ("short" if "short" in st else "")
    return {"action": action, "side": side, "type": st}


def _utc_ts_to_user_display(now: int, user_timezone: str) -> tuple[str, str, str]:
    iso = datetime.fromtimestamp(int(now), tz=timezone.utc).isoformat()
    utz = (user_timezone or "").strip()
    if not utz:
        return iso, iso, "Time (UTC)"
    try:
        dt = datetime.fromtimestamp(int(now), tz=timezone.utc).astimezone(ZoneInfo(utz))
        return iso, dt.strftime("%Y-%m-%d %H:%M:%S"), f"Time ({utz})"
    except Exception as e:
        logger.exception("Unexpected error in notifier_utils")

        return iso, iso, "Time (UTC)"
