"""数据库「唯一真相源」契约。

背景（2026-09-23，ADR-034）
--------------------------
``docker-compose.yml`` 里声明了 ``timescaledb`` 服务，但 **backend 服务的
environment 中没有 POSTGRES_* 也没有 DATABASE_URL**，所以应用侧
``settings.DATABASE_URL`` 恒为 ``sqlite+aiosqlite:///.../data/app/unified.db``。

也就是说：**启了 TimescaleDB 容器，不等于应用在用 TimescaleDB。**
这是最容易误判的一处「双真相源」——比两个库都写更隐蔽，因为它根本没写。

更糟的是命名分裂：
  * compose 用 ``PG_USER`` / ``PG_DBNAME``，默认 ``art`` / ``art_platform``
  * settings 用 ``POSTGRES_USER`` / ``POSTGRES_DB``，默认 ``art_user`` / ``art_quant``
两边即使都配了，用户名和库名也对不上 → 连不上。已在 compose 中统一（保留 PG_* 回退）。

本测试锁住三件事：
1. 未配置 POSTGRES_PASSWORD 时，真相源必须是 SQLite（显式锁住现状，
   避免有人「以为在连 Postgres」）
2. 配置了 POSTGRES_PASSWORD 时，URL 必须携带 POSTGRES_DB / POSTGRES_USER
   （防止命名再次漂移）
3. 异步与同步 URL 必须指向同一个库（只设 DATABASE_URL 而漏设
   SYNC_DATABASE_URL 会让 Alembic 迁移跑在 SQLite 上——静默灾难）
"""

from __future__ import annotations

import os

import pytest

from backend.src.shared.core.config import settings


def _clear_pg_env(monkeypatch):
    for k in ("DATABASE_URL", "SYNC_DATABASE_URL", "POSTGRES_PASSWORD"):
        monkeypatch.delenv(k, raising=False)


def test_sqlite_is_truth_source_without_postgres_password(monkeypatch):
    """未配 POSTGRES_PASSWORD → 真相源必须是 SQLite。"""
    _clear_pg_env(monkeypatch)
    url = settings.DATABASE_URL
    assert url.startswith("sqlite"), f"未配置 POSTGRES_PASSWORD 时 DATABASE_URL 应为 SQLite，实际为 {url}"
    assert "unified.db" in url


def test_sync_url_matches_async_url_when_no_env_override(monkeypatch):
    """异步/同步 URL 必须指向同一个库（Alembic 与运行时不能分家）。"""
    _clear_pg_env(monkeypatch)
    a = settings.DATABASE_URL
    s = settings.SYNC_DATABASE_URL
    assert a.split("://")[-1].lstrip("/") == s.split("://")[-1].lstrip("/") or (
        a.endswith("unified.db") and s.endswith("unified.db")
    ), f"异步 {a} 与同步 {s} 指向不同库"


def test_postgres_url_carries_configured_db_and_user(monkeypatch):
    """配了 POSTGRES_PASSWORD → URL 必须用 settings 的库名与用户名，不得漂移。"""
    _clear_pg_env(monkeypatch)
    monkeypatch.setenv("POSTGRES_PASSWORD", "secret")
    monkeypatch.setattr(settings, "POSTGRES_PASSWORD", "secret", raising=False)
    monkeypatch.setattr(settings, "POSTGRES_DB", "art_quant", raising=False)
    monkeypatch.setattr(settings, "POSTGRES_USER", "art_user", raising=False)

    url = settings.DATABASE_URL
    assert url.startswith("postgresql+asyncpg://"), f"应为 Postgres URL，实际 {url}"
    assert "art_quant" in url, f"URL 未使用 POSTGRES_DB：{url}"
    assert "art_user" in url, f"URL 未使用 POSTGRES_USER：{url}"


def test_env_database_url_requires_sync_counterpart(monkeypatch):
    """只设 DATABASE_URL 而漏设 SYNC_DATABASE_URL 是高危半配置状态。"""
    _clear_pg_env(monkeypatch)
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://u:p@h:5432/db")
    async_url = settings.DATABASE_URL
    sync_url = settings.SYNC_DATABASE_URL
    if async_url.startswith("postgresql"):
        # 若同步侧因未设 SYNC_DATABASE_URL + 空密码而回落 SQLite，即为分家
        assert sync_url.startswith("postgresql"), (
            f"DATABASE_URL 已指向 Postgres 但 SYNC_DATABASE_URL 仍为 {sync_url} —— Alembic 迁移会跑在另一个库上"
        )


@pytest.mark.skipif(os.name != "nt" and os.name != "posix", reason="always run")
def test_compose_does_not_pretend_to_wire_postgres():
    """compose 中 backend 服务不得在『未真正启用』时静默暗示已接线。

    当前状态：backend 未注入 POSTGRES_*，故本测试只做文档性断言
    （防止有人补了 compose 却没补文档/迁移验证）。
    """
    import re
    from pathlib import Path

    compose = Path(__file__).resolve().parents[2] / "docker-compose.yml"
    text = compose.read_text(encoding="utf-8")
    backend_block = re.search(r"^  backend:\n(?:.*\n)*?(?=^  \w)", text, re.M)
    assert backend_block, "未找到 backend 服务定义"
    body = backend_block.group(0)
    wired = "POSTGRES_PASSWORD" in body or "DATABASE_URL" in body
    assert "ADR-034" in text, "docker-compose.yml 应保留 ADR-034 的未接线说明"
    if wired:
        # 一旦接线，必须同步移除/更新 ADR-034 的「尚未接线」声明
        assert "尚未接线" not in text, "backend 已注入 Postgres 配置，但 compose 仍标注『尚未接线』——请更新 ADR-034"
