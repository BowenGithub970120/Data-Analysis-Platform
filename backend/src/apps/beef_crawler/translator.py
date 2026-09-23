"""
翻译工具模块 — 将英文文本翻译为中文

支持引擎（按优先级）：
  1. 百度翻译 API（配置 BAIDU_APP_ID + BAIDU_SECRET 后启用）
  2. 腾讯翻译 API（配置 TENCENT_SECRET_ID + TENCENT_SECRET_KEY 后启用）
  3. 降级：保留原文，标题加 [EN] 前缀

配置方式（任选一种）：
  a) 直接修改 backend/config.py 中的 BAIDU_TRANSLATE_APP_ID / BAIDU_TRANSLATE_SECRET
  b) 设置环境变量 BAIDU_APP_ID / BAIDU_SECRET（推荐生产环境使用）
  c) 免费注册百度翻译 API：https://fanyi-api.baidu.com/
"""

import hashlib
import logging
import random
import threading
import time

from backend.src.shared.core.ssrf import guard_url

logger = logging.getLogger(__name__)

# 进程内翻译缓存（TTL = 进程生命周期）
_cache: dict[str, str] = {}
_cache_lock = threading.Lock()

# 翻译限速（毫秒/次，百度标准版QPS=1）
_last_translate_time = 0.0
_rate_lock = threading.Lock()


def _rate_limit(min_interval_ms: float = 1100):
    """简单令牌桶限速"""
    global _last_translate_time
    with _rate_lock:
        now = time.time() * 1000
        elapsed = now - _last_translate_time
        if elapsed < min_interval_ms:
            time.sleep((min_interval_ms - elapsed) / 1000)
        _last_translate_time = time.time() * 1000


def translate_to_zh(text: str) -> str:
    """
    将英文文本翻译为中文。

    - 文本已含中文（>20%）则直接返回
    - 命中缓存则直接返回
    - 按配置优先级尝试翻译引擎
    - 全部失败时返回 "[EN] {原文}"
    """
    if not text or not text.strip():
        return text
    text = text.strip()

    # 已含中文，无需翻译
    from backend.src.apps.beef_crawler.db_modules import is_chinese

    if is_chinese(text):
        return text

    # 命中缓存
    with _cache_lock:
        if text in _cache:
            return _cache[text]

    result = _try_translate(text)
    if result:
        with _cache_lock:
            _cache[text] = result
        return result

    # 降级
    fallback = f"[EN] {text}"
    with _cache_lock:
        _cache[text] = fallback
    return fallback


def _try_translate(text: str) -> str | None:
    """按优先级尝试各翻译引擎"""
    try:
        from backend.src.apps.beef_crawler.config import (
            BAIDU_TRANSLATE_APP_ID,
            BAIDU_TRANSLATE_SECRET,
            TENCENT_TRANSLATE_REGION,
            TENCENT_TRANSLATE_SECRET_ID,
            TENCENT_TRANSLATE_SECRET_KEY,
        )
    except ImportError:
        return None

    # 百度翻译
    if BAIDU_TRANSLATE_APP_ID and BAIDU_TRANSLATE_SECRET:
        result = _baidu_translate(text, BAIDU_TRANSLATE_APP_ID, BAIDU_TRANSLATE_SECRET)
        if result:
            return result

    # 腾讯翻译
    if TENCENT_TRANSLATE_SECRET_ID and TENCENT_TRANSLATE_SECRET_KEY:
        result = _tencent_translate(
            text, TENCENT_TRANSLATE_SECRET_ID, TENCENT_TRANSLATE_SECRET_KEY, TENCENT_TRANSLATE_REGION
        )
        if result:
            return result

    return None


# ──────────── 百度翻译 API ────────────


def _baidu_translate(text: str, app_id: str, secret_key: str) -> str | None:
    """
    百度翻译 API（通用版）
    文档：https://fanyi-api.baidu.com/doc/21
    免费版：每月 5 万字符，QPS=1
    from=auto 自动检测语言（支持英/葡/西/法等）

    改进：
    - 添加重试机制（3 次）
    - 缩短超时时间（5s）
    - 详细的错误日志
    """
    import requests

    _rate_limit(1100)  # 百度标准版 QPS=1
    salt = str(random.randint(10000, 99999))
    sign_raw = app_id + text + salt + secret_key
    sign = hashlib.md5(sign_raw.encode("utf-8")).hexdigest()
    url = "https://fanyi-api.baidu.com/api/trans/vip/translate"
    params = {
        "q": text[:2000],  # 百度单次最多 6000 字节，保守取 2000 字符
        "from": "auto",
        "to": "zh",
        "appid": app_id,
        "salt": salt,
        "sign": sign,
    }

    # 重试机制：最多 3 次
    for attempt in range(1, 4):
        try:
            r = requests.get(guard_url(url), params=params, timeout=5)  # 缩短超时到 5s
            data = r.json()
            if "trans_result" in data and data["trans_result"]:
                result = data["trans_result"][0]["dst"]
                logger.debug(f"百度翻译成功（第{attempt}次）")
                return result
            elif "error_code" in data:
                # API 返回错误码
                error_code = data.get("error_code")
                error_msg = data.get("error_msg", "")
                logger.warning(f"百度翻译 API 错误（第{attempt}次）: {error_code} - {error_msg}")
                # 某些错误（如流量限制）可重试
                if error_code in (999, 52000) and attempt < 3:
                    time.sleep(2**attempt)  # 指数退避：2s, 4s
                    continue
                return None
            else:
                logger.debug(f"百度翻译响应异常（第{attempt}次）: {data}")
                return None
        except requests.Timeout:
            logger.warning(f"百度翻译超时（第{attempt}次）")
            if attempt < 3:
                time.sleep(2**attempt)  # 指数退避重试
                continue
            return None
        except requests.ConnectionError as e:
            logger.warning(f"百度翻译连接错误（第{attempt}次）: {e}")
            if attempt < 3:
                time.sleep(2**attempt)
                continue
            return None
        except Exception as e:
            logger.warning(f"百度翻译异常（第{attempt}次）: {e}")
            return None

    logger.warning("百度翻译：重试 3 次后仍未成功")
    return None


# ──────────── 腾讯翻译 API ────────────


def _tencent_translate(text: str, secret_id: str, secret_key: str, region: str = "ap-guangzhou") -> str | None:
    """
    腾讯翻译君 API
    文档：https://cloud.tencent.com/document/product/551/15619
    免费版：每月 500 万字符

    改进：
    - 添加重试机制（2 次）
    - 缩短超时时间（5s）
    - 更好的错误处理
    """
    import hmac
    from datetime import datetime, timezone

    import requests

    _rate_limit(200)  # 腾讯翻译 QPS 较宽松

    for attempt in range(1, 3):  # 最多 2 次重试
        try:
            service = "tmt"
            host = "tmt.tencentcloudapi.com"
            endpoint = f"https://{host}"
            action = "TextTranslate"
            version = "2018-03-21"
            timestamp = int(time.time())
            date = datetime.fromtimestamp(timestamp, tz=timezone.utc).strftime("%Y-%m-%d")

            payload = {
                "SourceText": text[:2000],
                "Source": "auto",
                "Target": "zh",
                "ProjectId": 0,
            }
            import json

            payload_str = json.dumps(payload, separators=(",", ":"))

            # 签名
            canonical_headers = f"content-type:application/json\nhost:{host}\n"
            signed_headers = "content-type;host"
            payload_hash = hashlib.sha256(payload_str.encode()).hexdigest()
            canonical_request = f"POST\n/\n\n{canonical_headers}\n{signed_headers}\n{payload_hash}"
            credential_scope = f"{date}/{service}/tc3_request"
            string_to_sign = (
                f"TC3-HMAC-SHA256\n{timestamp}\n{credential_scope}\n"
                + hashlib.sha256(canonical_request.encode()).hexdigest()
            )

            def tc3_sign(key, msg):
                return hmac.new(key, msg.encode(), hashlib.sha256).digest()

            secret_date = tc3_sign(("TC3" + secret_key).encode(), date)
            secret_service = tc3_sign(secret_date, service)
            secret_signing = tc3_sign(secret_service, "tc3_request")
            signature = hmac.new(secret_signing, string_to_sign.encode(), hashlib.sha256).hexdigest()

            authorization = (
                f"TC3-HMAC-SHA256 Credential={secret_id}/{credential_scope}, "
                f"SignedHeaders={signed_headers}, Signature={signature}"
            )

            headers = {
                "Authorization": authorization,
                "Content-Type": "application/json",
                "Host": host,
                "X-TC-Action": action,
                "X-TC-Version": version,
                "X-TC-Timestamp": str(timestamp),
                "X-TC-Region": region,
            }

            r = requests.post(guard_url(endpoint), headers=headers, data=payload_str, timeout=5)  # 缩短到 5s
            data = r.json()
            if "Response" in data:
                response = data["Response"]
                if "TargetText" in response:
                    logger.debug(f"腾讯翻译成功（第{attempt}次）")
                    return response["TargetText"]
                elif "Error" in response:
                    error = response.get("Error", {})
                    logger.warning(f"腾讯翻译 API 错误（第{attempt}次）: {error.get('Code')} - {error.get('Message')}")
            else:
                logger.debug(f"腾讯翻译响应异常（第{attempt}次）: {data}")

        except requests.Timeout:
            logger.warning(f"腾讯翻译超时（第{attempt}次）")
            if attempt < 2:
                time.sleep(2)
                continue
        except requests.ConnectionError as e:
            logger.warning(f"腾讯翻译连接错误（第{attempt}次）: {e}")
            if attempt < 2:
                time.sleep(2)
                continue
        except Exception as e:
            logger.warning(f"腾讯翻译异常（第{attempt}次）: {e}")

    logger.warning("腾讯翻译：重试后仍未成功")
    return None


# ──────────── 便捷函数 ────────────


def is_configured() -> bool:
    """检查是否已配置翻译 API"""
    try:
        from backend.src.apps.beef_crawler.config import BAIDU_TRANSLATE_APP_ID, TENCENT_TRANSLATE_SECRET_ID

        return bool(BAIDU_TRANSLATE_APP_ID or TENCENT_TRANSLATE_SECRET_ID)
    except ImportError:
        return False


def get_engine_status() -> dict:
    """返回各翻译引擎的配置状态"""
    try:
        from backend.src.apps.beef_crawler.config import (
            BAIDU_TRANSLATE_APP_ID,
            TENCENT_TRANSLATE_SECRET_ID,
        )

        return {
            "baidu": bool(BAIDU_TRANSLATE_APP_ID),
            "tencent": bool(TENCENT_TRANSLATE_SECRET_ID),
            "configured": bool(BAIDU_TRANSLATE_APP_ID or TENCENT_TRANSLATE_SECRET_ID),
        }
    except ImportError:
        return {"baidu": False, "tencent": False, "configured": False}
