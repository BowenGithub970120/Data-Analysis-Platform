"""
Strategy signal notification service.

Adapted from QuantDinger — DB operations use SQLAlchemy + unified.db,
user_id is str UUID, qd_users table queries removed.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import html
import json
import logging
import os
import smtplib
import time
import urllib.parse
from datetime import datetime, timezone
from email.message import EmailMessage
from typing import Any
from zoneinfo import ZoneInfo

import requests

logger = logging.getLogger(__name__)


# ============================================================
# Webhook dialect detection & payload adaptation
# ============================================================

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
    return s if len(s) <= limit else (s[:limit] + "…")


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
    title = " · ".join(title_bits) if title_bits else "QuantDinger 信号"

    body_lines: list[str] = []
    if sname:
        body_lines.append(f"策略: {sname}")
    if sym:
        body_lines.append(f"标的: {sym}")
    if stype:
        body_lines.append(f"信号: {stype}")
    if side:
        body_lines.append(f"方向: {side}")
    try:
        ref_price = float(order.get("ref_price") or 0)
        if ref_price > 0:
            body_lines.append(f"价格: {_fmt_float(ref_price)}")
    except Exception as _exc:
        logger.exception("Suppressed error in notifier")
        pass
    try:
        stake = float(order.get("stake_amount") or 0)
        if stake > 0:
            body_lines.append(f"金额: {_fmt_float(stake)}")
    except Exception as _exc:
        logger.exception("Suppressed error in notifier")
        pass
    ts_iso = str(p.get("timestamp_iso") or "").strip()
    if ts_iso:
        body_lines.append(f"时间: {ts_iso}")

    if not body_lines:
        body_lines.append(_shorten(json.dumps(p, ensure_ascii=False), 800))

    return title, "\n".join(body_lines)


def _adapt_payload_for_dialect(dialect: str, payload: dict[str, Any]) -> dict[str, Any]:
    title, body = _build_webhook_text(payload)

    if dialect == "feishu":
        return {
            "msg_type": "text",
            "content": {"text": f"{title}\n{_shorten(body)}"},
        }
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
        except Exception as _exc:
            logger.exception("Suppressed error in notifier")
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
        except Exception as _exc:
            logger.exception("Suppressed error in notifier")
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
    except Exception as _exc:
        logger.exception("Suppressed error in notifier")
        return iso, iso, "Time (UTC)"


def _fmt_float(value: Any, *, max_decimals: int = 10) -> str:
    try:
        v = float(value or 0.0)
    except Exception as _exc:
        logger.exception("Suppressed error in notifier")
        v = 0.0
    s = f"{v:.{int(max_decimals)}f}"
    s = s.rstrip("0").rstrip(".")
    return s or "0"


class SignalNotifier:
    """Notify signal events across channels."""

    def __init__(self) -> None:
        try:
            self.timeout_sec = float(os.getenv("SIGNAL_NOTIFY_TIMEOUT_SEC") or "6")
        except Exception as _exc:
            logger.exception("Suppressed error in notifier")
            self.timeout_sec = 6.0

        self.smtp_host = (os.getenv("SMTP_HOST") or "").strip()
        try:
            self.smtp_port = int(os.getenv("SMTP_PORT") or "587")
        except Exception as _exc:
            logger.exception("Suppressed error in notifier")
            self.smtp_port = 587
        self.smtp_user = (os.getenv("SMTP_USER") or "").strip()
        self.smtp_password = (os.getenv("SMTP_PASSWORD") or "").strip()
        self.smtp_from = (os.getenv("SMTP_FROM") or self.smtp_user or "").strip()
        self.smtp_use_tls = (os.getenv("SMTP_USE_TLS") or "true").strip().lower() == "true"
        self.smtp_use_ssl = (os.getenv("SMTP_USE_SSL") or "").strip().lower() == "true"

        self.twilio_sid = (os.getenv("TWILIO_ACCOUNT_SID") or "").strip()
        self.twilio_token = (os.getenv("TWILIO_AUTH_TOKEN") or "").strip()
        self.twilio_from = (os.getenv("TWILIO_FROM_NUMBER") or "").strip()

    def notify_signal(
        self,
        *,
        strategy_id: str,
        strategy_name: str,
        symbol: str,
        signal_type: str,
        price: float = 0.0,
        stake_amount: float = 0.0,
        direction: str = "long",
        notification_config: dict[str, Any] | None = None,
        extra: dict[str, Any] | None = None,
        user_id: str = "",
        user_timezone: str = "",
    ) -> dict[str, dict[str, Any]]:
        cfg = _safe_json(notification_config or {})
        channels = _as_list(cfg.get("channels"))
        if not channels:
            channels = ["browser"]

        targets = _safe_json(cfg.get("targets") or {})
        extra = extra if isinstance(extra, dict) else {}

        payload = self._build_payload(
            strategy_id=strategy_id,
            strategy_name=strategy_name,
            symbol=symbol,
            signal_type=signal_type,
            price=price,
            stake_amount=stake_amount,
            direction=direction,
            extra=extra,
            user_timezone=user_timezone,
        )
        rendered = self._render_messages(payload)
        title = rendered.get("title") or ""
        message_plain = rendered.get("plain") or ""

        results: dict[str, dict[str, Any]] = {}
        for ch in channels:
            c = (ch or "").strip().lower()
            if not c:
                continue
            try:
                if c == "browser":
                    ok, err = self._notify_browser(
                        strategy_id=strategy_id,
                        symbol=symbol,
                        signal_type=signal_type,
                        channels=channels,
                        title=title,
                        message=message_plain,
                        payload=payload,
                        user_id=user_id,
                    )
                elif c == "webhook":
                    url = (targets.get("webhook") or "").strip()
                    ok, err = self._notify_webhook(
                        url=url,
                        payload=payload,
                        headers_override=(targets.get("webhook_headers") or targets.get("webhookHeaders") or None),
                        token_override=(targets.get("webhook_token") or targets.get("webhookToken") or None),
                        signing_secret_override=(
                            targets.get("webhook_signing_secret") or targets.get("webhookSigningSecret") or None
                        ),
                    )
                elif c == "discord":
                    url = (targets.get("discord") or "").strip()
                    ok, err = self._notify_discord(url=url, payload=payload, fallback_text=message_plain)
                elif c == "telegram":
                    chat_id = (targets.get("telegram") or "").strip()
                    token_override = ""
                    try:
                        token_override = str(
                            targets.get("telegram_bot_token")
                            or targets.get("telegram_token")
                            or cfg.get("telegram_bot_token")
                            or cfg.get("telegram_token")
                            or ""
                        ).strip()
                    except Exception as _exc:
                        logger.exception("Suppressed error in notifier")
                        token_override = ""
                    ok, err = self._notify_telegram(
                        chat_id=chat_id,
                        text=rendered.get("telegram_html") or message_plain,
                        token_override=token_override,
                        parse_mode="HTML",
                    )
                elif c == "email":
                    to_email = (targets.get("email") or "").strip()
                    ok, err = self._notify_email(
                        to_email=to_email,
                        subject=title,
                        body_text=message_plain,
                        body_html=rendered.get("email_html") or "",
                    )
                elif c == "phone":
                    to_phone = (targets.get("phone") or "").strip()
                    ok, err = self._notify_phone(to_phone=to_phone, body=message_plain)
                else:
                    ok, err = False, f"unsupported_channel:{c}"
            except Exception as e:
                ok, err = False, str(e)

            results[c] = {"ok": bool(ok), "error": (err or "")}
            if not ok and c in ("webhook", "discord"):
                logger.info(
                    f"notify failed: channel={c} strategy_id={strategy_id} symbol={symbol} signal={signal_type} err={err}"
                )

        return results

    def _build_payload(
        self,
        *,
        strategy_id: str,
        strategy_name: str,
        symbol: str,
        signal_type: str,
        price: float,
        stake_amount: float,
        direction: str,
        extra: dict[str, Any],
        user_timezone: str = "",
    ) -> dict[str, Any]:
        now = int(time.time())
        iso, disp, tlab = _utc_ts_to_user_display(now, user_timezone)
        meta = _signal_meta(signal_type)

        pending_id = None
        try:
            pending_id = int((extra or {}).get("pending_order_id") or 0) or None
        except Exception as _exc:
            logger.exception("Suppressed error in notifier")
            pending_id = None

        return {
            "event": "qd.signal",
            "version": 1,
            "timestamp": now,
            "timestamp_iso": iso,
            "timestamp_display": disp,
            "time_label": tlab,
            "strategy": {
                "id": str(strategy_id),
                "name": str(strategy_name or ""),
            },
            "instrument": {
                "symbol": str(symbol or ""),
            },
            "signal": {
                "type": meta.get("type") or str(signal_type or ""),
                "action": meta.get("action") or "signal",
                "side": meta.get("side") or "",
                "direction": str(direction or ""),
            },
            "order": {
                "ref_price": float(price or 0.0),
                "stake_amount": float(stake_amount or 0.0),
            },
            "trace": {
                "pending_order_id": pending_id,
                "mode": str((extra or {}).get("mode") or ""),
            },
            "extra": extra or {},
        }

    def _render_messages(self, payload: dict[str, Any]) -> dict[str, str]:
        strategy = (payload or {}).get("strategy") or {}
        instrument = (payload or {}).get("instrument") or {}
        sig = (payload or {}).get("signal") or {}
        order = (payload or {}).get("order") or {}
        trace = (payload or {}).get("trace") or {}

        symbol = str(instrument.get("symbol") or "")
        stype = str(sig.get("type") or "")
        action = str(sig.get("action") or "").upper()
        side = str(sig.get("side") or "").upper()
        title = f"QD Signal | {symbol} | {action} {side}".strip()

        price_s = _fmt_float(order.get("ref_price") or 0.0, max_decimals=10)
        stake_s = _fmt_float(order.get("stake_amount") or 0.0, max_decimals=12)
        pending_id = int(trace.get("pending_order_id") or 0) if trace.get("pending_order_id") else 0
        mode = str(trace.get("mode") or "")
        ts_iso = str(payload.get("timestamp_iso") or "")
        ts_disp = str(payload.get("timestamp_display") or "") or ts_iso
        ts_lbl = str(payload.get("time_label") or "Time")

        plain_lines = [
            "QuantDinger Signal",
            f"Strategy: {strategy.get('name') or ''} (#{strategy.get('id') or ''})",
            f"Symbol: {symbol}",
            f"Signal: {stype}",
            f"Price: {price_s}",
            f"Stake: {stake_s}",
        ]
        if pending_id:
            plain_lines.append(f"PendingOrder: {pending_id}")
        if mode:
            plain_lines.append(f"Mode: {mode}")
        if ts_disp:
            plain_lines.append(f"{ts_lbl}: {ts_disp}")

        t_strategy = f"{strategy.get('name') or ''} (#{strategy.get('id') or ''})"
        telegram_lines = [
            "<b>QuantDinger Signal</b>",
            "",
            f"<b>Strategy</b>: <code>{html.escape(str(t_strategy))}</code>",
            f"<b>Symbol</b>: <code>{html.escape(symbol)}</code>",
            f"<b>Signal</b>: <code>{html.escape(stype)}</code>",
            f"<b>Price</b>: <code>{html.escape(price_s)}</code>",
            f"<b>Stake</b>: <code>{html.escape(stake_s)}</code>",
        ]
        if pending_id:
            telegram_lines.append(f"<b>PendingOrder</b>: <code>{pending_id}</code>")
        if mode:
            telegram_lines.append(f"<b>Mode</b>: <code>{html.escape(mode)}</code>")
        if ts_disp:
            telegram_lines.append(f"<b>{html.escape(ts_lbl)}</b>: <code>{html.escape(ts_disp)}</code>")
        telegram_html = "\n".join([x for x in telegram_lines if x is not None])

        email_html = self._build_email_html(
            title_text="QuantDinger Signal",
            strategy_text=t_strategy,
            symbol=symbol,
            signal_type=stype,
            price_text=price_s,
            stake_text=stake_s,
            pending_id=pending_id or None,
            mode_text=mode or "",
            timestamp_display=ts_disp or "",
            time_row_label=ts_lbl or "Time",
        )

        return {
            "title": title,
            "plain": "\n".join(plain_lines),
            "telegram_html": telegram_html,
            "email_html": email_html,
        }

    def _build_email_html(
        self,
        *,
        title_text: str,
        strategy_text: str,
        symbol: str,
        signal_type: str,
        price_text: str,
        stake_text: str,
        pending_id: int | None,
        mode_text: str,
        timestamp_display: str,
        time_row_label: str,
    ) -> str:
        def esc(s: Any) -> str:
            return html.escape(str(s or ""))

        rows: list[tuple[str, str]] = [
            ("Strategy", strategy_text),
            ("Symbol", symbol),
            ("Signal", signal_type),
            ("Price", price_text),
            ("Stake", stake_text),
        ]
        if pending_id:
            rows.append(("PendingOrder", str(int(pending_id))))
        if mode_text:
            rows.append(("Mode", mode_text))
        if timestamp_display:
            rows.append((time_row_label or "Time", timestamp_display))

        tr_html = "\n".join(
            [
                (
                    "<tr>"
                    "<td style='padding:10px 12px;border-top:1px solid #eaecef;color:#57606a;width:160px;'>"
                    f"{esc(k)}"
                    "</td>"
                    "<td style='padding:10px 12px;border-top:1px solid #eaecef;color:#24292f;"
                    "font-family:ui-monospace,SFMono-Regular,Menlo,Monaco,Consolas,monospace;'>"
                    f"{esc(v)}"
                    "</td>"
                    "</tr>"
                )
                for (k, v) in rows
            ]
        )

        return f"""\
<!doctype html>
<html>
  <body style="margin:0;padding:0;background:#f6f8fa;">
    <div style="max-width:640px;margin:0 auto;padding:24px;">
      <div style="background:#111827;color:#ffffff;padding:16px 18px;border-radius:12px 12px 0 0;">
        <div style="font-size:16px;letter-spacing:0.2px;font-weight:600;">{esc(title_text)}</div>
        <div style="margin-top:6px;font-size:12px;color:#d1d5db;">{esc(timestamp_display) if timestamp_display else ""}</div>
      </div>
      <div style="background:#ffffff;border:1px solid #eaecef;border-top:0;border-radius:0 0 12px 12px;overflow:hidden;">
        <table cellpadding="0" cellspacing="0" style="width:100%;border-collapse:collapse;">
          {tr_html}
        </table>
        <div style="padding:14px 16px;color:#6e7781;font-size:12px;border-top:1px solid #eaecef;">
          Generated by QuantDinger
        </div>
      </div>
    </div>
  </body>
</html>
"""

    def _notify_browser(
        self,
        *,
        strategy_id: str | None = None,
        symbol: str,
        signal_type: str,
        channels: list[str],
        title: str,
        message: str,
        payload: dict[str, Any],
        user_id: str = "",
    ) -> tuple[bool, str]:
        """Persist browser notification via SQLAlchemy + unified.db quant_signal_log."""
        try:
            from backend.db.engine import get_sync_session
            from backend.db.models.notification import SignalLogORM

            with get_sync_session() as db:
                log = SignalLogORM(
                    user_id=str(user_id or ""),
                    strategy_id=str(strategy_id or ""),
                    strategy_name=str(title or ""),
                    signal_type=str(signal_type or ""),
                    symbol=str(symbol or ""),
                    direction="",
                    exchange_id="",
                    order_result_json="",
                    notified_channels_json=json.dumps(channels or [], ensure_ascii=False),
                )
                db.add(log)
            return True, ""
        except Exception as e:
            logger.warning(f"browser notify persist failed: {e}")
            return False, str(e)

    def _notify_webhook(
        self,
        *,
        url: str,
        payload: dict[str, Any],
        headers_override: Any = None,
        token_override: Any = None,
        signing_secret_override: Any = None,
    ) -> tuple[bool, str]:
        if not url:
            return False, "missing_webhook_url"
        if not (str(url).startswith("http://") or str(url).startswith("https://")):
            return False, "invalid_webhook_url"

        dialect = _detect_webhook_dialect(url)
        adapted_payload = _adapt_payload_for_dialect(dialect, payload)

        headers: dict[str, str] = {
            "Content-Type": "application/json",
            "User-Agent": "QuantDinger/1.0 (+https://www.quantdinger.com)",
        }

        wh = headers_override
        if isinstance(wh, str) and wh.strip():
            try:
                obj = json.loads(wh)
                wh = obj if isinstance(obj, dict) else None
            except Exception as _exc:
                logger.exception("Suppressed error in notifier")
                wh = None
        if isinstance(wh, dict):
            if dialect != "generic":
                logger.info("webhook.headers_override.ignored_by_vendor dialect=%s keys=%s", dialect, list(wh.keys()))
            for k, v in wh.items():
                kk = str(k or "").strip()
                if not kk:
                    continue
                headers[kk] = str(v if v is not None else "")

        tok = str(token_override or "").strip()
        if tok and dialect == "generic" and "Authorization" not in headers:
            headers["Authorization"] = f"Bearer {tok}"

        signing_secret = (
            str(signing_secret_override or "").strip() or (os.getenv("SIGNAL_WEBHOOK_SIGNING_SECRET") or "").strip()
        )

        post_url = url
        post_body_bytes: bytes | None = None
        if signing_secret and dialect == "feishu":
            try:
                ts = str(int(time.time()))
                sign = _feishu_sign(signing_secret, ts)
                signed = dict(adapted_payload or {})
                signed["timestamp"] = ts
                signed["sign"] = sign
                adapted_payload = signed
            except Exception as e:
                return False, f"feishu_sign_failed:{e}"
        elif signing_secret and dialect == "dingtalk":
            try:
                post_url = _dingtalk_signed_url(url, signing_secret)
            except Exception as e:
                return False, f"dingtalk_sign_failed:{e}"
        elif signing_secret and dialect == "generic":
            try:
                ts = str(int(time.time()))
                body = json.dumps(adapted_payload or {}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
                sig_base = (ts + ".").encode("utf-8") + body
                sig = hmac.new(signing_secret.encode("utf-8"), sig_base, hashlib.sha256).hexdigest()
                headers["X-QD-Timestamp"] = ts
                headers["X-QD-Signature"] = sig
                post_body_bytes = body
            except Exception as e:
                return False, f"webhook_signing_failed:{e}"

        def _post_once(timeout: float) -> requests.Response:
            if post_body_bytes is not None:
                return requests.post(post_url, data=post_body_bytes, headers=headers, timeout=timeout)
            return requests.post(post_url, json=adapted_payload, headers=headers, timeout=timeout)

        try:
            resp = _post_once(self.timeout_sec)
            ok, err = _check_vendor_response(dialect, resp.status_code, resp.text)
            if ok:
                return True, ""

            should_retry = resp.status_code in (429, 500, 502, 503, 504)
            if should_retry:
                try:
                    time.sleep(1.0)
                except Exception as _exc:
                    logger.exception("Suppressed error in notifier")
                    pass
                resp2 = _post_once(self.timeout_sec)
                ok2, err2 = _check_vendor_response(dialect, resp2.status_code, resp2.text)
                if ok2:
                    return True, ""
                return False, err2

            return False, err
        except requests.exceptions.Timeout:
            logger.warning("webhook.timeout dialect=%s", dialect)
            return False, "timeout"
        except requests.exceptions.ConnectionError as e:
            logger.warning("webhook.connection_error dialect=%s err=%s", dialect, str(e)[:200])
            return False, f"connection_error:{_shorten(str(e), 200)}"
        except Exception as e:
            logger.exception("webhook.error dialect=%s", dialect)
            return False, str(e)

    def _notify_discord(self, *, url: str, payload: dict[str, Any], fallback_text: str) -> tuple[bool, str]:
        if not url:
            return False, "missing_discord_webhook_url"
        if not (str(url).startswith("http://") or str(url).startswith("https://")):
            return False, "invalid_discord_webhook_url"

        strategy = (payload or {}).get("strategy") or {}
        instrument = (payload or {}).get("instrument") or {}
        sig = (payload or {}).get("signal") or {}
        order = (payload or {}).get("order") or {}
        trace = (payload or {}).get("trace") or {}

        action = str(sig.get("action") or "").lower()
        color = 0x3498DB
        if action in ("open", "add"):
            color = 0x2ECC71
        if action in ("close", "reduce"):
            color = 0xE74C3C

        embed: dict[str, Any] = {
            "title": "QuantDinger Signal",
            "color": int(color),
            "fields": [
                {
                    "name": "Strategy",
                    "value": f"{strategy.get('name') or ''} (#{strategy.get('id') or ''})",
                    "inline": True,
                },
                {"name": "Symbol", "value": str(instrument.get("symbol") or ""), "inline": True},
                {"name": "Signal", "value": str(sig.get("type") or ""), "inline": False},
                {"name": "Price", "value": str(float(order.get("ref_price") or 0.0)), "inline": True},
                {"name": "Stake", "value": str(float(order.get("stake_amount") or 0.0)), "inline": True},
            ],
        }
        if payload.get("timestamp_iso"):
            embed["timestamp"] = str(payload.get("timestamp_iso") or "")
        if trace.get("pending_order_id"):
            embed["footer"] = {"text": f"pending_order_id={int(trace.get('pending_order_id'))}"}
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "QuantDinger/1.0 (+https://www.quantdinger.com)",
        }

        def _post(payload_json: dict[str, Any]) -> requests.Response:
            return requests.post(url, json=payload_json, headers=headers, timeout=self.timeout_sec)

        try:
            resp = _post({"content": "", "embeds": [embed]})
            if 200 <= resp.status_code < 300:
                return True, ""

            if resp.status_code == 429:
                try:
                    data = resp.json() if resp is not None else {}
                    retry_after = float((data or {}).get("retry_after") or 1.0)
                    time.sleep(min(max(retry_after, 0.5), 3.0))
                except Exception as _exc:
                    logger.exception("Suppressed error in notifier")
                    try:
                        time.sleep(1.0)
                    except Exception as _exc:
                        logger.exception("Suppressed error in notifier")
                        pass
                resp_retry = _post({"content": "", "embeds": [embed]})
                if 200 <= resp_retry.status_code < 300:
                    return True, ""
                resp = resp_retry

            try:
                resp2 = _post({"content": str(fallback_text or "")[:1900]})
                if 200 <= resp2.status_code < 300:
                    return True, ""
            except Exception as _exc:
                logger.exception("Suppressed error in notifier")
                pass
            return False, f"http_{resp.status_code}:{(resp.text or '')[:300]}"
        except Exception as e:
            logger.exception("discord.error")
            return False, str(e)

    def _notify_telegram(
        self,
        *,
        chat_id: str,
        text: str,
        token_override: str = "",
        parse_mode: str = "",
    ) -> tuple[bool, str]:
        token = (token_override or "").strip()
        if not token:
            return False, "missing_telegram_bot_token"
        if not chat_id:
            return False, "missing_telegram_chat_id"
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        try:
            data: dict[str, Any] = {
                "chat_id": chat_id,
                "text": str(text or "")[:3900],
                "disable_web_page_preview": True,
            }
            if (parse_mode or "").strip():
                data["parse_mode"] = str(parse_mode).strip()
            resp = requests.post(url, data=data, timeout=self.timeout_sec)
            if 200 <= resp.status_code < 300:
                return True, ""
            return False, f"http_{resp.status_code}:{(resp.text or '')[:300]}"
        except Exception as e:
            logger.exception("telegram.error")
            return False, str(e)

    def _notify_email(self, *, to_email: str, subject: str, body_text: str, body_html: str = "") -> tuple[bool, str]:
        if not to_email:
            return False, "missing_email_target"
        if not self.smtp_host:
            return False, "missing_SMTP_HOST"
        if not self.smtp_from:
            return False, "missing_SMTP_FROM"

        msg = EmailMessage()
        msg["From"] = self.smtp_from
        msg["To"] = to_email
        msg["Subject"] = str(subject or "Signal")
        msg.set_content(str(body_text or ""))
        if (body_html or "").strip():
            msg.add_alternative(str(body_html or ""), subtype="html")

        try:
            use_ssl = bool(self.smtp_use_ssl) or int(self.smtp_port or 0) == 465
            smtp_timeout = max(self.timeout_sec, 20)
            if use_ssl:
                with smtplib.SMTP_SSL(self.smtp_host, self.smtp_port, timeout=smtp_timeout) as server:
                    server.ehlo()
                    if self.smtp_user and self.smtp_password:
                        server.login(self.smtp_user, self.smtp_password)
                    server.send_message(msg)
            else:
                with smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=smtp_timeout) as server:
                    server.ehlo()
                    if self.smtp_use_tls:
                        server.starttls()
                        server.ehlo()
                    if self.smtp_user and self.smtp_password:
                        server.login(self.smtp_user, self.smtp_password)
                    server.send_message(msg)
            return True, ""
        except Exception as e:
            logger.exception("email.error")
            return False, str(e)

    def _notify_phone(self, *, to_phone: str, body: str) -> tuple[bool, str]:
        if not to_phone:
            return False, "missing_phone_target"
        if not (self.twilio_sid and self.twilio_token and self.twilio_from):
            return False, "missing_TWILIO_config"
        url = f"https://api.twilio.com/2010-04-01/Accounts/{self.twilio_sid}/Messages.json"
        data = {"To": to_phone, "From": self.twilio_from, "Body": str(body or "")[:1500]}
        try:
            resp = requests.post(url, data=data, auth=(self.twilio_sid, self.twilio_token), timeout=self.timeout_sec)
            if 200 <= resp.status_code < 300:
                return True, ""
            return False, f"http_{resp.status_code}:{(resp.text or '')[:300]}"
        except Exception as e:
            logger.exception("phone.error")
            return False, str(e)

    def send_profile_test_notifications(
        self,
        *,
        user_id: str,
        channels: list[str],
        targets: dict[str, Any],
        language: str = "en-US",
    ) -> dict[str, dict[str, Any]]:
        lang = (language or "en-US").strip().lower()
        zh = lang.startswith("zh")
        title = "QuantDinger 通知测试" if zh else "QuantDinger notification test"
        plain = (
            "这是一条来自 QuantDinger 个人中心「通知设置」的测试消息。若您收到本条消息，说明该渠道配置正确。"
            if zh
            else "This is a test message from QuantDinger profile notification settings. "
            "If you received this, the channel is configured correctly."
        )
        html_body = f"<p>{html.escape(plain)}</p>"
        telegram_html = f"<b>{html.escape(title)}</b>\n\n{html.escape(plain)}"

        now = int(time.time())
        iso = datetime.now(timezone.utc).isoformat()
        test_payload: dict[str, Any] = {
            "event": "qd.profile_test",
            "version": 1,
            "timestamp": now,
            "timestamp_iso": iso,
            "strategy": {"id": "0", "name": "Profile Test"},
            "instrument": {"symbol": "TEST"},
            "signal": {"type": "profile_test", "action": "test", "side": ""},
            "order": {"ref_price": 0.0, "stake_amount": 0.0},
            "trace": {},
            "extra": {"kind": "profile_test"},
        }

        results: dict[str, dict[str, Any]] = {}
        ch_list = _as_list(channels)
        if not ch_list:
            ch_list = ["browser"]

        for ch in ch_list:
            c = (ch or "").strip().lower()
            if not c:
                continue
            ok, err = False, ""
            try:
                if c == "browser":
                    ok, err = self._notify_browser(
                        strategy_id=None,
                        symbol="TEST",
                        signal_type="profile_test",
                        channels=ch_list,
                        title=title,
                        message=html_body,
                        payload=test_payload,
                        user_id=str(user_id),
                    )
                elif c == "telegram":
                    chat_id = str((targets or {}).get("telegram") or "").strip()
                    token_override = str(
                        (targets or {}).get("telegram_bot_token") or (targets or {}).get("telegram_token") or ""
                    ).strip()
                    ok, err = self._notify_telegram(
                        chat_id=chat_id,
                        text=telegram_html,
                        token_override=token_override,
                        parse_mode="HTML",
                    )
                elif c == "email":
                    to_email = str((targets or {}).get("email") or "").strip()
                    ok, err = self._notify_email(
                        to_email=to_email,
                        subject=title,
                        body_text=plain,
                        body_html=html_body,
                    )
                elif c == "phone":
                    to_phone = str((targets or {}).get("phone") or "").strip()
                    ok, err = self._notify_phone(to_phone=to_phone, body=f"{title}\n\n{plain}")
                elif c == "discord":
                    url = str((targets or {}).get("discord") or "").strip()
                    ok, err = self._notify_discord(url=url, payload=test_payload, fallback_text=f"{title}\n\n{plain}")
                elif c == "webhook":
                    url = str((targets or {}).get("webhook") or "").strip()
                    tok = str((targets or {}).get("webhook_token") or "").strip()
                    sec = str(
                        (targets or {}).get("webhook_signing_secret")
                        or (targets or {}).get("webhookSigningSecret")
                        or ""
                    ).strip()
                    wh_payload = {
                        "event": "qd.profile_test",
                        "title": title,
                        "message": plain,
                        "timestamp": now,
                        "timestamp_iso": iso,
                    }
                    ok, err = self._notify_webhook(
                        url=url,
                        payload=wh_payload,
                        token_override=tok or None,
                        signing_secret_override=sec or None,
                    )
                else:
                    ok, err = False, f"unsupported_channel:{c}"
            except Exception as e:
                ok, err = False, str(e)
            results[c] = {"ok": bool(ok), "error": (err or "")}

        return results
