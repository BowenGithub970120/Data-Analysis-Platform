"""系统级敏感数据脱敏工具。

提供统一的日志脱敏函数，防止 PII（个人身份信息）泄露到日志文件。

使用方式:
    from backend.core.masking import mask_phone, mask_email, mask_name, mask_api_key, hash_email

    logger.info("用户登录: %s", mask_email(user.email))
    logger.info("发送短信到: %s", mask_phone(phone))
"""

from __future__ import annotations

import hashlib
import re

# ── 手机号脱敏 ──────────────────────────────────────────────────


def mask_phone(phone: str) -> str:
    """脱敏手机号: 138****5678

    规则:
    - 中国大陆手机号 (11 位): 保留前 3 后 4
    - 短号/座机号: 保留前 1/3 后 2
    - 空值: 返回空字符串
    """
    if not phone:
        return ""
    phone = str(phone).strip()
    if len(phone) == 11 and phone.isdigit():
        # 标准 11 位手机号: 138****5678
        return phone[:3] + "****" + phone[-4:]
    if len(phone) >= 7:
        # 座机号或带区号的号码
        return phone[:3] + "****" + phone[-2:]
    if len(phone) > 4:
        return phone[0] + "****"
    return "****"


# ── 邮箱脱敏 ────────────────────────────────────────────────────


def mask_email(email: str) -> str:
    """脱敏邮箱: t***@example.com

    规则:
    - 保留第一个字符和域名部分
    - 空值: 返回空字符串
    """
    if not email:
        return ""
    email = str(email).strip()
    if "@" not in email:
        # 非邮箱格式: 保留首字符，其余用 * 替代
        return email[0] + "***" if len(email) > 1 else email

    local, domain = email.split("@", 1)
    if len(local) <= 2:
        masked_local = local[0] + "*" * (len(local) - 1) if len(local) > 1 else local
    else:
        masked_local = local[0] + "***" + local[-1]
    return f"{masked_local}@{domain}"


# ── 姓名脱敏 ────────────────────────────────────────────────────


def mask_name(name: str) -> str:
    """脱敏姓名: 张* / 张*明

    规则:
    - 单字: 保留（可能是姓）
    - 两字: 张*
    - 三字及以上: 张*明
    - 英文名: J*** D***
    - 空值: 返回空字符串
    """
    if not name:
        return ""
    name = str(name).strip()

    # 英文名处理
    if re.match(r"^[A-Za-z\s]+$", name):
        parts = name.split()
        masked_parts = [
            (p[0] + "***") if len(p) > 1 else p for p in parts
        ]
        return " ".join(masked_parts)

    # 中文名处理
    if len(name) == 1:
        return name
    if len(name) == 2:
        return name[0] + "*"
    # 3 字及以上: 保留首尾
    return name[0] + "*" * (len(name) - 2) + name[-1]


# ── 通用脱敏 ────────────────────────────────────────────────────


def mask_generic(value: str, keep_start: int = 2, keep_end: int = 2) -> str:
    """通用脱敏: 保留前后 N 个字符，中间用 **** 替代。

    Args:
        value: 原始字符串
        keep_start: 保留前 N 个字符
        keep_end: 保留后 N 个字符
    """
    if not value:
        return ""
    value = str(value).strip()
    if len(value) <= keep_start + keep_end:
        return value[0] + "****" if len(value) > 1 else value
    return value[:keep_start] + "****" + value[-keep_end:]


# ── API Key 脱敏 ────────────────────────────────────────────────


def mask_api_key(key: str) -> str:
    """脱敏 API Key: sk-****abcd

    规则:
    - 保留前缀（如 sk-、sk-ant-）和后 4 个字符
    - 空值: 返回空字符串
    """
    if not key:
        return ""
    key = str(key).strip()
    if len(key) <= 8:
        return "****"
    return key[:4] + "****" + key[-4:]


# ── 邮箱哈希（用于审计日志）─────────────────────────────────────

_EMAIL_HASH_SALT = "audit-log-email-salt-v1"


def hash_email(email: str) -> str:
    """对邮箱做 SHA-256 哈希（固定 salt），用于 login_logs 等审计表存储。

    与 repositories/logs_repository.py 中的 _hash_email 保持完全一致。
    """
    if not email:
        return ""
    return hashlib.sha256(
        (email.strip().lower() + _EMAIL_HASH_SALT).encode()
    ).hexdigest()
