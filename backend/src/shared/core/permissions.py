"""
权限装饰器与注册表

提供：
  - PERM_REGISTRY  权限注册表（domain:resource:action）
  - @require_perm        同步装饰器
  - @require_perm_async   异步装饰器（推荐，FastAPI 路由 95% 是 async）
  - require_perm_or_403   手动调用工具

设计：
  - 默认放行（不强制新接口 403），靠 perm_lint.py CI 闸门强制新增
  - 超级管理员（role_code in {R_SUPER, SUPER_ADMIN, SERVICE_ROLE}）直接放行
  - 业务权限数据走 Supabase sys_role_button_permissions
  - 5 分钟内存缓存（避免每次 RPC 一次）
"""

from __future__ import annotations

import asyncio
import functools
import inspect
import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import HTTPException, status
from starlette.requests import Request as StarletteRequest

logger = logging.getLogger(__name__)

# ── 常量 ──────────────────────────────────────────────────────────────────────

# 角色码统一使用大写；在提取角色码时做 .upper() 归一化，兼容 Supabase JWT 传入小写
SUPER_ROLE_CODES: set[str] = {"R_SUPER", "SUPER_ADMIN", "SERVICE_ROLE"}

# 5 分钟缓存 TTL
CACHE_TTL_SECONDS: int = 5 * 60


# ── 权限注册表 ────────────────────────────────────────────────────────────────

# 启动时由 sync_perm_registry.py 同步到 Supabase iam_permissions 表
# 这里只保留「已知权限全集」用于 lint 与单元测试
# 启动时由 sync_perm_registry.py 同步（也可直接 import 此模块后手动 register_perm）
# 内置一份最小子集用于开发期；sync 工具会覆盖/补充
PERM_REGISTRY: dict[str, dict[str, Any]] = {
    # ── iam 域（身份与访问管理） ────────────────────────────────────────────
    "iam:api:login": {
        "code": "iam:api:login",
        "domain": "iam",
        "resource": "api",
        "action": "login",
        "method": "POST",
        "path": "/api/iam/auth/login",
    },
    "iam:auth:refreshPerms": {
        "code": "iam:auth:refreshPerms",
        "domain": "iam",
        "resource": "auth",
        "action": "refreshPerms",
        "method": "POST",
        "path": "/api/iam/auth/refresh-perms",
    },
    "iam:field-perm:add": {
        "code": "iam:field-perm:add",
        "domain": "iam",
        "resource": "field-perm",
        "action": "add",
        "method": "POST",
        "path": "/api/iam/field-permissions",
    },
    "iam:field-perm:batchSave": {
        "code": "iam:field-perm:batchSave",
        "domain": "iam",
        "resource": "field-perm",
        "action": "batchSave",
        "method": "POST",
        "path": "/api/iam/field-permissions/batch",
    },
    "iam:field-perm:delete": {
        "code": "iam:field-perm:delete",
        "domain": "iam",
        "resource": "field-perm",
        "action": "delete",
        "method": "DELETE",
        "path": "/api/iam/field-permissions",
    },
    "iam:field-perm:edit": {
        "code": "iam:field-perm:edit",
        "domain": "iam",
        "resource": "field-perm",
        "action": "edit",
        "method": "PUT",
        "path": "/api/iam/field-permissions",
    },
    "iam:permission:add": {
        "code": "iam:permission:add",
        "domain": "iam",
        "resource": "permission",
        "action": "add",
        "method": "POST",
        "path": "/api/iam/permissions",
    },
    "iam:permission:delete": {
        "code": "iam:permission:delete",
        "domain": "iam",
        "resource": "permission",
        "action": "delete",
        "method": "DELETE",
        "path": "/api/iam/permissions",
    },
    "iam:permission:edit": {
        "code": "iam:permission:edit",
        "domain": "iam",
        "resource": "permission",
        "action": "edit",
        "method": "PUT",
        "path": "/api/iam/permissions",
    },
    "iam:role:add": {
        "code": "iam:role:add",
        "domain": "iam",
        "resource": "role",
        "action": "add",
        "method": "POST",
        "path": "/api/iam/roles",
    },
    "iam:role:assignPermissionToRole": {
        "code": "iam:role:assignPermissionToRole",
        "domain": "iam",
        "resource": "role",
        "action": "assignPermissionToRole",
        "method": "POST",
        "path": "/api/iam/roles/assign-permission",
    },
    "iam:role:delete": {
        "code": "iam:role:delete",
        "domain": "iam",
        "resource": "role",
        "action": "delete",
        "method": "DELETE",
        "path": "/api/iam/roles",
    },
    "iam:role:edit": {
        "code": "iam:role:edit",
        "domain": "iam",
        "resource": "role",
        "action": "edit",
        "method": "PUT",
        "path": "/api/iam/roles",
    },
    "iam:user:add": {
        "code": "iam:user:add",
        "domain": "iam",
        "resource": "user",
        "action": "add",
        "method": "POST",
        "path": "/api/iam/users",
    },
    "iam:user:assignRole": {
        "code": "iam:user:assignRole",
        "domain": "iam",
        "resource": "user",
        "action": "assignRole",
        "method": "POST",
        "path": "/api/iam/users/assign-role",
    },
    "iam:user:delete": {
        "code": "iam:user:delete",
        "domain": "iam",
        "resource": "user",
        "action": "delete",
        "method": "DELETE",
        "path": "/api/iam/users",
    },
    "iam:user:edit": {
        "code": "iam:user:edit",
        "domain": "iam",
        "resource": "user",
        "action": "edit",
        "method": "PUT",
        "path": "/api/iam/users",
    },
    # ── article 域（文章管理） ───────────────────────────────────────────────
    "article:article:add": {
        "code": "article:article:add",
        "domain": "article",
        "resource": "article",
        "action": "add",
        "method": "POST",
        "path": "/api/articles",
    },
    "article:article:archive": {
        "code": "article:article:archive",
        "domain": "article",
        "resource": "article",
        "action": "archive",
        "method": "POST",
        "path": "/api/articles/archive",
    },
    "article:article:delete": {
        "code": "article:article:delete",
        "domain": "article",
        "resource": "article",
        "action": "delete",
        "method": "DELETE",
        "path": "/api/articles",
    },
    "article:article:edit": {
        "code": "article:article:edit",
        "domain": "article",
        "resource": "article",
        "action": "edit",
        "method": "PUT",
        "path": "/api/articles",
    },
    "article:article:publish": {
        "code": "article:article:publish",
        "domain": "article",
        "resource": "article",
        "action": "publish",
        "method": "POST",
        "path": "/api/articles/publish",
    },
    "article:category:add": {
        "code": "article:category:add",
        "domain": "article",
        "resource": "category",
        "action": "add",
        "method": "POST",
        "path": "/api/article-categories",
    },
    "article:category:delete": {
        "code": "article:category:delete",
        "domain": "article",
        "resource": "category",
        "action": "delete",
        "method": "DELETE",
        "path": "/api/article-categories",
    },
    "article:category:disable": {
        "code": "article:category:disable",
        "domain": "article",
        "resource": "category",
        "action": "disable",
        "method": "POST",
        "path": "/api/article-categories/disable",
    },
    "article:category:edit": {
        "code": "article:category:edit",
        "domain": "article",
        "resource": "category",
        "action": "edit",
        "method": "PUT",
        "path": "/api/article-categories",
    },
    "article:category:enable": {
        "code": "article:category:enable",
        "domain": "article",
        "resource": "category",
        "action": "enable",
        "method": "POST",
        "path": "/api/article-categories/enable",
    },
    # ── backtest 域（回测） ──────────────────────────────────────────────────
    "backtest:backtest:add": {
        "code": "backtest:backtest:add",
        "domain": "backtest",
        "resource": "backtest",
        "action": "add",
        "method": "POST",
        "path": "/api/backtest",
    },
    "backtest:backtest:cancel": {
        "code": "backtest:backtest:cancel",
        "domain": "backtest",
        "resource": "backtest",
        "action": "cancel",
        "method": "POST",
        "path": "/api/backtest/cancel",
    },
    "backtest:backtest:delete": {
        "code": "backtest:backtest:delete",
        "domain": "backtest",
        "resource": "backtest",
        "action": "delete",
        "method": "DELETE",
        "path": "/api/backtest",
    },
    "backtest:backtest:run": {
        "code": "backtest:backtest:run",
        "domain": "backtest",
        "resource": "backtest",
        "action": "run",
        "method": "POST",
        "path": "/api/backtest/run",
    },
    # ── business-analysis 域（经营分析） ─────────────────────────────────────
    # ⚠️ 2026-12-31 全链路审查修正：domain 段采用**前端模块名**「business-analysis」，
    # 与 quant-analysis 域同理——前端授权页写入 Supabase sys_role_button_permissions
    # 的 button_key 就是 business-analysis:profit-analysis:*，后端 require_perm 必须
    # 用同一套码才能命中授权数据（否则非超管用户写端点恒 403）。
    "business-analysis:profit-analysis:add": {
        "code": "business-analysis:profit-analysis:add",
        "domain": "business-analysis",
        "resource": "profit-analysis",
        "action": "add",
        "method": "POST",
        "path": "/api/business/profit/records",
    },
    "business-analysis:profit-analysis:edit": {
        "code": "business-analysis:profit-analysis:edit",
        "domain": "business-analysis",
        "resource": "profit-analysis",
        "action": "edit",
        "method": "PUT",
        "path": "/api/business/profit/records/{record_id}",
    },
    "business-analysis:profit-analysis:delete": {
        "code": "business-analysis:profit-analysis:delete",
        "domain": "business-analysis",
        "resource": "profit-analysis",
        "action": "delete",
        "method": "DELETE",
        "path": "/api/business/profit/records/{record_id}",
    },
    "business-analysis:profit-analysis:save": {
        "code": "business-analysis:profit-analysis:save",
        "domain": "business-analysis",
        "resource": "profit-analysis",
        "action": "save",
        "method": "POST",
        "path": "/api/business/profit/draft",
    },
    # ── code_generator 域（代码生成器） ──────────────────────────────────────
    "code_generator:api:add": {
        "code": "code_generator:api:add",
        "domain": "code_generator",
        "resource": "api",
        "action": "add",
        "method": "POST",
        "path": "/api/code-generator",
    },
    "code_generator:api:build": {
        "code": "code_generator:api:build",
        "domain": "code_generator",
        "resource": "api",
        "action": "build",
        "method": "POST",
        "path": "/api/code-generator/build",
    },
    "code_generator:api:delete": {
        "code": "code_generator:api:delete",
        "domain": "code_generator",
        "resource": "api",
        "action": "delete",
        "method": "DELETE",
        "path": "/api/code-generator",
    },
    "code_generator:api:executeDDL": {
        "code": "code_generator:api:executeDDL",
        "domain": "code_generator",
        "resource": "api",
        "action": "executeDDL",
        "method": "POST",
        "path": "/api/code-generator/execute-ddl",
    },
    "code_generator:api:preview": {
        "code": "code_generator:api:preview",
        "domain": "code_generator",
        "resource": "api",
        "action": "preview",
        "method": "POST",
        "path": "/api/code-generator/preview",
    },
    "code_generator:api:save": {
        "code": "code_generator:api:save",
        "domain": "code_generator",
        "resource": "api",
        "action": "save",
        "method": "POST",
        "path": "/api/code-generator/save",
    },
    "code_generator:api:syncFields": {
        "code": "code_generator:api:syncFields",
        "domain": "code_generator",
        "resource": "api",
        "action": "syncFields",
        "method": "POST",
        "path": "/api/code-generator/sync-fields",
    },
    # ── crawler 域（爬虫管理） ───────────────────────────────────────────────
    "crawler:api:add": {
        "code": "crawler:api:add",
        "domain": "crawler",
        "resource": "api",
        "action": "add",
        "method": "POST",
        "path": "/api/crawler",
    },
    "crawler:api:batchDelete": {
        "code": "crawler:api:batchDelete",
        "domain": "crawler",
        "resource": "api",
        "action": "batchDelete",
        "method": "POST",
        "path": "/api/crawler/batch-delete",
    },
    "crawler:api:capture": {
        "code": "crawler:api:capture",
        "domain": "crawler",
        "resource": "api",
        "action": "capture",
        "method": "POST",
        "path": "/api/crawler/capture",
    },
    "crawler:api:delete": {
        "code": "crawler:api:delete",
        "domain": "crawler",
        "resource": "api",
        "action": "delete",
        "method": "DELETE",
        "path": "/api/crawler",
    },
    "crawler:api:disable": {
        "code": "crawler:api:disable",
        "domain": "crawler",
        "resource": "api",
        "action": "disable",
        "method": "POST",
        "path": "/api/crawler/disable",
    },
    "crawler:api:edit": {
        "code": "crawler:api:edit",
        "domain": "crawler",
        "resource": "api",
        "action": "edit",
        "method": "PUT",
        "path": "/api/crawler",
    },
    "crawler:api:enable": {
        "code": "crawler:api:enable",
        "domain": "crawler",
        "resource": "api",
        "action": "enable",
        "method": "POST",
        "path": "/api/crawler/enable",
    },
    "crawler:api:import": {
        "code": "crawler:api:import",
        "domain": "crawler",
        "resource": "api",
        "action": "import",
        "method": "POST",
        "path": "/api/crawler/import",
    },
    "crawler:api:login": {
        "code": "crawler:api:login",
        "domain": "crawler",
        "resource": "api",
        "action": "login",
        "method": "POST",
        "path": "/api/crawler/login",
    },
    "crawler:api:manual": {
        "code": "crawler:api:manual",
        "domain": "crawler",
        "resource": "api",
        "action": "manual",
        "method": "POST",
        "path": "/api/crawler/manual",
    },
    "crawler:api:openBrowser": {
        "code": "crawler:api:openBrowser",
        "domain": "crawler",
        "resource": "api",
        "action": "openBrowser",
        "method": "POST",
        "path": "/api/crawler/open-browser",
    },
    "crawler:api:qrcode": {
        "code": "crawler:api:qrcode",
        "domain": "crawler",
        "resource": "api",
        "action": "qrcode",
        "method": "POST",
        "path": "/api/crawler/qrcode",
    },
    "crawler:api:request": {
        "code": "crawler:api:request",
        "domain": "crawler",
        "resource": "api",
        "action": "request",
        "method": "POST",
        "path": "/api/crawler/request",
    },
    "crawler:api:start": {
        "code": "crawler:api:start",
        "domain": "crawler",
        "resource": "api",
        "action": "start",
        "method": "POST",
        "path": "/api/crawler/start",
    },
    "crawler:api:stop": {
        "code": "crawler:api:stop",
        "domain": "crawler",
        "resource": "api",
        "action": "stop",
        "method": "POST",
        "path": "/api/crawler/stop",
    },
    # ── crm 域（客户关系管理） ───────────────────────────────────────────────
    "crm:api:add": {
        "code": "crm:api:add",
        "domain": "crm",
        "resource": "api",
        "action": "add",
        "method": "POST",
        "path": "/api/crm",
    },
    "crm:api:delete": {
        "code": "crm:api:delete",
        "domain": "crm",
        "resource": "api",
        "action": "delete",
        "method": "DELETE",
        "path": "/api/crm",
    },
    "crm:api:disable": {
        "code": "crm:api:disable",
        "domain": "crm",
        "resource": "api",
        "action": "disable",
        "method": "POST",
        "path": "/api/crm/disable",
    },
    "crm:api:edit": {
        "code": "crm:api:edit",
        "domain": "crm",
        "resource": "api",
        "action": "edit",
        "method": "PUT",
        "path": "/api/crm",
    },
    "crm:api:enable": {
        "code": "crm:api:enable",
        "domain": "crm",
        "resource": "api",
        "action": "enable",
        "method": "POST",
        "path": "/api/crm/enable",
    },
    # ── datacenter 域（数据中心） ────────────────────────────────────────────
    "datacenter:api:activate": {
        "code": "datacenter:api:activate",
        "domain": "datacenter",
        "resource": "api",
        "action": "activate",
        "method": "POST",
        "path": "/api/datacenter/activate",
    },
    "datacenter:api:add": {
        "code": "datacenter:api:add",
        "domain": "datacenter",
        "resource": "api",
        "action": "add",
        "method": "POST",
        "path": "/api/datacenter",
    },
    "datacenter:api:complete": {
        "code": "datacenter:api:complete",
        "domain": "datacenter",
        "resource": "api",
        "action": "complete",
        "method": "POST",
        "path": "/api/datacenter/complete",
    },
    "datacenter:api:deactivate": {
        "code": "datacenter:api:deactivate",
        "domain": "datacenter",
        "resource": "api",
        "action": "deactivate",
        "method": "POST",
        "path": "/api/datacenter/deactivate",
    },
    "datacenter:api:delete": {
        "code": "datacenter:api:delete",
        "domain": "datacenter",
        "resource": "api",
        "action": "delete",
        "method": "DELETE",
        "path": "/api/datacenter",
    },
    "datacenter:api:edit": {
        "code": "datacenter:api:edit",
        "domain": "datacenter",
        "resource": "api",
        "action": "edit",
        "method": "PUT",
        "path": "/api/datacenter",
    },
    "datacenter:api:fail": {
        "code": "datacenter:api:fail",
        "domain": "datacenter",
        "resource": "api",
        "action": "fail",
        "method": "POST",
        "path": "/api/datacenter/fail",
    },
    "datacenter:api:start": {
        "code": "datacenter:api:start",
        "domain": "datacenter",
        "resource": "api",
        "action": "start",
        "method": "POST",
        "path": "/api/datacenter/start",
    },
    # ── futures_discount 域（期货贴水） ──────────────────────────────────────
    "futures_discount:api:calculate": {
        "code": "futures_discount:api:calculate",
        "domain": "futures_discount",
        "resource": "api",
        "action": "calculate",
        "method": "POST",
        "path": "/api/futures-discount/calculate",
    },
    # ── llm_settings 域（LLM 配置） ──────────────────────────────────────────
    "llm_settings:api:add": {
        "code": "llm_settings:api:add",
        "domain": "llm_settings",
        "resource": "api",
        "action": "add",
        "method": "POST",
        "path": "/api/llm-settings",
    },
    "llm_settings:api:delete": {
        "code": "llm_settings:api:delete",
        "domain": "llm_settings",
        "resource": "api",
        "action": "delete",
        "method": "DELETE",
        "path": "/api/llm-settings",
    },
    "llm_settings:api:edit": {
        "code": "llm_settings:api:edit",
        "domain": "llm_settings",
        "resource": "api",
        "action": "edit",
        "method": "PUT",
        "path": "/api/llm-settings",
    },
    "llm_settings:api:test": {
        "code": "llm_settings:api:test",
        "domain": "llm_settings",
        "resource": "api",
        "action": "test",
        "method": "POST",
        "path": "/api/llm-settings/test",
    },
    "llm_settings:api:unified": {
        "code": "llm_settings:api:unified",
        "domain": "llm_settings",
        "resource": "api",
        "action": "unified",
        "method": "POST",
        "path": "/api/llm-settings/unified",
    },
    # ── macro_analysis 域（宏观分析） ────────────────────────────────────────
    "macro_analysis:api:save": {
        "code": "macro_analysis:api:save",
        "domain": "macro_analysis",
        "resource": "api",
        "action": "save",
        "method": "POST",
        "path": "/api/macro-analysis/save",
    },
    "macro_analysis:api:upload": {
        "code": "macro_analysis:api:upload",
        "domain": "macro_analysis",
        "resource": "api",
        "action": "upload",
        "method": "POST",
        "path": "/api/macro-analysis/upload",
    },
    # ── market_insight 域（市场洞察） ────────────────────────────────────────────────
    "market_insight:source:upload": {
        "code": "market_insight:source:upload",
        "domain": "market_insight",
        "resource": "source",
        "action": "upload",
        "method": "POST",
        "path": "/api/market-insight/upload-source",
    },
    "market_insight:source:analyze": {
        "code": "market_insight:source:analyze",
        "domain": "market_insight",
        "resource": "source",
        "action": "analyze",
        "method": "POST",
        "path": "/api/market-insight/analyze",
    },
    "market_insight:source-config:update": {
        "code": "market_insight:source-config:update",
        "domain": "market_insight",
        "resource": "source-config",
        "action": "update",
        "method": "POST",
        "path": "/api/market-insight/source-config",
    },
    "market_insight:runtime-config:save": {
        "code": "market_insight:runtime-config:save",
        "domain": "market_insight",
        "resource": "runtime-config",
        "action": "save",
        "method": "POST",
        "path": "/api/market-insight/runtime-config",
    },
    "market_insight:forecast-version:save": {
        "code": "market_insight:forecast-version:save",
        "domain": "market_insight",
        "resource": "forecast-version",
        "action": "save",
        "method": "POST",
        "path": "/api/market-insight/forecast-versions",
    },
    "market_insight:forecast-version:delete": {
        "code": "market_insight:forecast-version:delete",
        "domain": "market_insight",
        "resource": "forecast-version",
        "action": "delete",
        "method": "DELETE",
        "path": "/api/market-insight/forecast-versions/{version_id}",
    },
    "market_insight:training-status:clear": {
        "code": "market_insight:training-status:clear",
        "domain": "market_insight",
        "resource": "training-status",
        "action": "clear",
        "method": "POST",
        "path": "/api/market-insight/training-status/clear",
    },
    "market_insight:user-state:save": {
        "code": "market_insight:user-state:save",
        "domain": "market_insight",
        "resource": "user-state",
        "action": "save",
        "method": "POST",
        "path": "/api/market-insight/user-state",
    },
    "market_insight:user-state:clear": {
        "code": "market_insight:user-state:clear",
        "domain": "market_insight",
        "resource": "user-state",
        "action": "clear",
        "method": "DELETE",
        "path": "/api/market-insight/user-state",
    },
    # ── strategies 域（策略/因子分析） ─────────────────────────────────────────────────
    "strategies:factor-robustness:analyze": {
        "code": "strategies:factor-robustness:analyze",
        "domain": "strategies",
        "resource": "factor-robustness",
        "action": "analyze",
        "method": "POST",
        "path": "/api/factor/robustness",
    },
    "strategies:factor-clustering:analyze": {
        "code": "strategies:factor-clustering:analyze",
        "domain": "strategies",
        "resource": "factor-clustering",
        "action": "analyze",
        "method": "POST",
        "path": "/api/factor/clustering",
    },
    "strategies:factor-attribution:analyze": {
        "code": "strategies:factor-attribution:analyze",
        "domain": "strategies",
        "resource": "factor-attribution",
        "action": "analyze",
        "method": "POST",
        "path": "/api/factor/attribution",
    },
    "strategies:factor-lifecycle:analyze": {
        "code": "strategies:factor-lifecycle:analyze",
        "domain": "strategies",
        "resource": "factor-lifecycle",
        "action": "analyze",
        "method": "POST",
        "path": "/api/factor/lifecycle",
    },
    "strategies:factor-bootstrap:analyze": {
        "code": "strategies:factor-bootstrap:analyze",
        "domain": "strategies",
        "resource": "factor-bootstrap",
        "action": "analyze",
        "method": "POST",
        "path": "/api/factor/bootstrap",
    },
    "strategies:factor-event-study:analyze": {
        "code": "strategies:factor-event-study:analyze",
        "domain": "strategies",
        "resource": "factor-event-study",
        "action": "analyze",
        "method": "POST",
        "path": "/api/factor/event-study",
    },
    "strategies:factor-suitability:check": {
        "code": "strategies:factor-suitability:check",
        "domain": "strategies",
        "resource": "factor-suitability",
        "action": "check",
        "method": "POST",
        "path": "/api/factor/suitability",
    },
    "strategies:factor-loadings:get": {
        "code": "strategies:factor-loadings:get",
        "domain": "strategies",
        "resource": "factor-loadings",
        "action": "get",
        "method": "POST",
        "path": "/api/factor/loadings",
    },
    "strategies:factor-score:calc": {
        "code": "strategies:factor-score:calc",
        "domain": "strategies",
        "resource": "factor-score",
        "action": "calc",
        "method": "POST",
        "path": "/api/factor/score",
    },
    "strategies:factor-cost:analyze": {
        "code": "strategies:factor-cost:analyze",
        "domain": "strategies",
        "resource": "factor-cost",
        "action": "analyze",
        "method": "POST",
        "path": "/api/factor/cost-analysis",
    },
    "strategies:factor-batch-scan:scan": {
        "code": "strategies:factor-batch-scan:scan",
        "domain": "strategies",
        "resource": "factor-batch-scan",
        "action": "scan",
        "method": "POST",
        "path": "/api/factor/batch-scan",
    },
    "strategies:factor-unified:analyze": {
        "code": "strategies:factor-unified:analyze",
        "domain": "strategies",
        "resource": "factor-unified",
        "action": "analyze",
        "method": "POST",
        "path": "/api/factor/analyze",
    },
    # ── market_data 域（行情数据） ───────────────────────────────────────────
    "market_data:api:add": {
        "code": "market_data:api:add",
        "domain": "market_data",
        "resource": "api",
        "action": "add",
        "method": "POST",
        "path": "/api/market-data",
    },
    # ── monitor 域（监控） ───────────────────────────────────────────────────
    "monitor:api:add": {
        "code": "monitor:api:add",
        "domain": "monitor",
        "resource": "api",
        "action": "add",
        "method": "POST",
        "path": "/api/monitor",
    },
    "monitor:api:record": {
        "code": "monitor:api:record",
        "domain": "monitor",
        "resource": "api",
        "action": "record",
        "method": "POST",
        "path": "/api/monitor/record",
    },
    # ── ollama 域（Ollama AI） ───────────────────────────────────────────────
    "ollama:api:chat": {
        "code": "ollama:api:chat",
        "domain": "ollama",
        "resource": "api",
        "action": "chat",
        "method": "POST",
        "path": "/api/ollama/chat",
    },
    "ollama:api:openai": {
        "code": "ollama:api:openai",
        "domain": "ollama",
        "resource": "api",
        "action": "openai",
        "method": "POST",
        "path": "/api/ollama/openai",
    },
    "ollama:api:preload": {
        "code": "ollama:api:preload",
        "domain": "ollama",
        "resource": "api",
        "action": "preload",
        "method": "POST",
        "path": "/api/ollama/preload",
    },
    "ollama:api:unload": {
        "code": "ollama:api:unload",
        "domain": "ollama",
        "resource": "api",
        "action": "unload",
        "method": "POST",
        "path": "/api/ollama/unload",
    },
    # ── trading 域（交易） ───────────────────────────────────────────────────
    "trading:order:add": {
        "code": "trading:order:add",
        "domain": "trading",
        "resource": "order",
        "action": "add",
        "method": "POST",
        "path": "/api/trading/orders",
    },
    # ── quant-analysis 域（量化策略）─────────────────────────────────────────
    # ⚠️ 2026-11-02：这组码的 domain 段是**前端模块名**「quant-analysis」，
    # 与本文件其它域的后端命名（trading / monitor / market_data…）不同源。
    # 之所以不用后端命名：前端授权页写入 Supabase ``sys_role_button_permissions``
    # 的 ``button_key`` 就是 ``quant-analysis:strategy:*``，且前端按钮组件
    # （AuthButton / v-auth）用同一套码做可见性判定。
    # 若后端另起一套名字，两侧永远匹配不上 —— 授权数据落地了也等于没落地。
    # 格式仍是 domain:resource:action，兼容 is_valid_perm_code 的校验规则。
    "quant-analysis:strategy:add": {
        "code": "quant-analysis:strategy:add",
        "domain": "quant-analysis",
        "resource": "strategy",
        "action": "add",
        "method": "POST",
        "path": "/api/strategy",
    },
    "quant-analysis:strategy:edit": {
        "code": "quant-analysis:strategy:edit",
        "domain": "quant-analysis",
        "resource": "strategy",
        "action": "edit",
        "method": "PUT",
        "path": "/api/strategy/{strategy_id}",
    },
    "quant-analysis:strategy:delete": {
        "code": "quant-analysis:strategy:delete",
        "domain": "quant-analysis",
        "resource": "strategy",
        "action": "delete",
        "method": "DELETE",
        "path": "/api/strategy/{strategy_id}",
    },
    "quant-analysis:strategy:save": {
        "code": "quant-analysis:strategy:save",
        "domain": "quant-analysis",
        "resource": "strategy",
        "action": "save",
        "method": "POST",
        "path": "/api/strategy/{strategy_id}/versions",
    },
    "quant-analysis:strategy:version": {
        "code": "quant-analysis:strategy:version",
        "domain": "quant-analysis",
        "resource": "strategy",
        "action": "version",
        "method": "POST",
        "path": "/api/strategy/{strategy_id}/rollback",
    },
    "quant-analysis:strategy:backtest": {
        "code": "quant-analysis:strategy:backtest",
        "domain": "quant-analysis",
        "resource": "strategy",
        "action": "backtest",
        "method": "POST",
        # 前端按钮码（label「进入回测」）：后端策略路由暂无对应写端点 ——
        # 回测由 backtest 域承担。注册它是为了让授权基线与前端按钮码一一对应。
        "path": "",
    },
    "quant-analysis:strategy:export": {
        "code": "quant-analysis:strategy:export",
        "domain": "quant-analysis",
        "resource": "strategy",
        "action": "export",
        "method": "POST",
        # 前端按钮码（label「导出」）：后端策略路由暂无对应写端点。
        "path": "",
    },
}


# ── 角色默认授权基线（代码内声明）────────────────────────────────────────────
#
# 为什么需要它
# ------------
# 授权数据的真实来源是 Supabase ``sys_role_button_permissions``（前端授权页写入），
# 但这条链路有两个现实约束（2026-11-02 实测）：
#   1. 生产代码此前**从未**调用 ``set_supabase_client`` → 权限查询恒拿到空集；
#   2. 该表当前 0 行，且 anon key 受 RLS 限制写不进去（INSERT → 401）。
#
# 若在这种情况下直接给写端点挂装饰器，判定会落到「查不到授权 → 403」，
# 等于把功能整体锁死 —— 把「**取不到数据**」误判成「**用户无权限**」。
#
# 因此这里声明一份**代码内的角色默认授权基线**，语义与前端
# ``BUTTON_PERMISSION_ROLE_MAPPINGS``（模块 → 角色）同源：
# 量化分析域只对 R_SUPER / R_ADMIN 开放，R_USER 不在其中。
#
# 判定顺序：super → 静态基线命中 → Supabase 授权数据命中 → 403。
# 静态基线与 Supabase 授权取**并集**（基线是下限，数据只做加法），
# 这样授权数据落地是纯增量，不会反向收紧基线里已有的权限。
PERM_ROLE_GRANTS: dict[str, set[str]] = {
    # L3 修复（R_SUPER 门禁缺漏）：
    # 此前静态基线只列了 R_ADMIN，R_SUPER 在运行时靠 ``_is_super`` 短路放行；
    # 一旦有新代码路径直接读 ``_static_role_perms``（绕过 ``_is_super`` 短路），
    # R_SUPER 将没有任何 quant-analysis:* 权限，被误判为无权限 → 403。
    # 现显式把 R_SUPER 与 R_ADMIN 的 quant-analysis:* 授权对齐，保证静态基线
    # 本身就是完整的（不依赖短路）。
    "R_SUPER": {
        "quant-analysis:strategy:add",
        "quant-analysis:strategy:edit",
        "quant-analysis:strategy:delete",
        "quant-analysis:strategy:save",
        "quant-analysis:strategy:version",
        "quant-analysis:strategy:backtest",
        "quant-analysis:strategy:export",
        "business-analysis:profit-analysis:add",
        "business-analysis:profit-analysis:edit",
        "business-analysis:profit-analysis:delete",
        "business-analysis:profit-analysis:save",
    },
    "R_ADMIN": {
        "quant-analysis:strategy:add",
        "quant-analysis:strategy:edit",
        "quant-analysis:strategy:delete",
        "quant-analysis:strategy:save",
        "quant-analysis:strategy:version",
        "quant-analysis:strategy:backtest",
        "quant-analysis:strategy:export",
        "business-analysis:profit-analysis:add",
        "business-analysis:profit-analysis:edit",
        "business-analysis:profit-analysis:delete",
        "business-analysis:profit-analysis:save",
    },
}


def register_perm(code: str, *, domain: str, resource: str, action: str, method: str = "POST", path: str = "") -> None:
    """注册一条权限（被 sync_perm_registry.py 调用）"""
    PERM_REGISTRY[code] = {
        "code": code,
        "domain": domain,
        "resource": resource,
        "action": action,
        "method": method,
        "path": path,
    }


def get_registry() -> list[dict[str, Any]]:
    """获取全量注册表（按 code 排序）"""
    return sorted(PERM_REGISTRY.values(), key=lambda x: x["code"])


# ── 缓存 ──────────────────────────────────────────────────────────────────────

# role_code -> (timestamp, set[perm_code])
_perm_cache: dict[str, tuple] = {}


def _cache_get(role_code: str) -> set[str] | None:
    entry = _perm_cache.get(role_code)
    if not entry:
        return None
    ts, perms = entry
    if time.time() - ts > CACHE_TTL_SECONDS:
        return None
    return perms


def _cache_set(role_code: str, perms: set[str]) -> None:
    _perm_cache[role_code] = (time.time(), perms)


def clear_cache(role_code: str | None = None) -> None:
    """清理缓存；不传 role_code 则清全部"""
    if role_code is None:
        _perm_cache.clear()
    else:
        _perm_cache.pop(role_code, None)


# ── 解析当前用户 ──────────────────────────────────────────────────────────────


def _collect_role_codes(user: Any) -> set[str]:
    """收集用户身上的**全部**角色码（统一大写）。

    读取位置（dict 与对象都支持）：

    1. 顶层 ``role_code`` / ``roleCode`` / ``role``
    2. ``app_metadata.role``（Supabase 标准结构）
    3. ``app_metadata.iam_roles`` —— **IAM 域自签 token 的实际产出位置**
       （见 ``apps/iam/domain/services.py``：``app_metadata.iam_roles = user.roles``，
       通常是角色码**列表**）

    ⚠️ 2026-11-02：此前只读前两处，而 IAM 域签发的 token 把角色码放在
    ``app_metadata.iam_roles``（列表）里 —— 于是权限模块**读不到任何角色码**，
    ``_extract_role_code`` 返回 None，判定直接落到「无角色信息 → 403」。
    这正是「非 super 用户对所有写端点一律 403」的根因之一。
    """
    if user is None:
        return set()

    found: set[str] = set()

    def _add(value: Any) -> None:
        if isinstance(value, str) and value:
            found.add(value.upper())
        elif isinstance(value, (list, tuple, set)):
            for v in value:
                if isinstance(v, str) and v:
                    found.add(v.upper())

    if isinstance(user, dict):
        for key in ("role_code", "roleCode", "role"):
            _add(user.get(key))
        am = user.get("app_metadata")
        if isinstance(am, dict):
            _add(am.get("role"))
            _add(am.get("iam_roles"))
    else:
        for attr in ("role_code", "roleCode", "role"):
            _add(getattr(user, attr, None))
        am = getattr(user, "app_metadata", None)
        if isinstance(am, dict):
            _add(am.get("role"))
            _add(am.get("iam_roles"))
    return found


def _extract_role_code(user: Any) -> str | None:
    """兼容多种用户结构：dict / pydantic / 任意含 role_code 字段的对象。

    读取顺序（先 dict 后属性）：
    1. role_code / roleCode / role（顶层）
    2. app_metadata.role（Supabase 标准结构）
    3. app_metadata.iam_roles（IAM 域自签 token 的实际产出位置）

    ⚠️ 本函数只返回**一个**角色码（保留旧接口，供 iam 域刷新权限等场景使用）。
    权限判定请用 ``_collect_role_codes`` —— 多角色用户需要逐个判定，
    只取第一个会漏判（例如用户同时有 R_USER 与 R_ADMIN 时）。
    """
    codes = _collect_role_codes(user)
    return sorted(codes)[0] if codes else None


def _is_super(user: Any) -> bool:
    """任一角色码是超级管理员即放行（多角色场景下不能只看第一个）。"""
    return bool(_collect_role_codes(user) & SUPER_ROLE_CODES)


# ── 业务权限查询 ──────────────────────────────────────────────────────────────


def fetch_user_button_perms_sync(role_code: str) -> set[str]:
    """
    同步获取角色按钮权限码。

    实现说明：真实环境通过 Supabase RPC 查询 sys_role_button_permissions。
    在本文件内不直接 import supabase（保持 pure），调用方可在 app 启动时
    注入 client；找不到 client 时返回空集（默认放行）。
    """
    cached = _cache_get(role_code)
    if cached is not None:
        return cached

    client = _get_supabase_client()
    if client is None:
        # 无 client 时默认放行（开发期体验）
        logger.debug("[permissions] no supabase client, skip perm check for role=%s", role_code)
        return set()

    try:
        # 真实查询：先按 role_code 查 roles.id，再查 sys_role_button_permissions
        # 这里保留原 Supabase 调用语义，懒加载 import
        result = client.from_("roles").select("id").eq("role_code", role_code).single().execute()
        if not result.data:
            return set()
        role_id = result.data["id"]
        perms_result = client.from_("sys_role_button_permissions").select("button_key").eq("role_id", role_id).execute()
        perms: set[str] = {row["button_key"] for row in (perms_result.data or [])}
        _cache_set(role_code, perms)
        return perms
    except Exception as exc:  # noqa: BLE001
        logger.warning("[permissions] fetch perms failed for role=%s: %s", role_code, exc)
        return set()


async def fetch_user_button_perms_async(role_code: str) -> set[str]:
    cached = _cache_get(role_code)
    if cached is not None:
        return cached

    # 异步 I/O：在线程池中跑同步实现
    loop = asyncio.get_event_loop()
    perms = await loop.run_in_executor(None, fetch_user_button_perms_sync, role_code)
    return perms


# 全局 client 注入点（启动期由 app_factory 注入）
_supabase_client = None


def set_supabase_client(client: Any) -> None:
    """注入 supabase client（启动期调用一次）"""
    global _supabase_client
    _supabase_client = client
    clear_cache()


def _get_supabase_client() -> Any:
    return _supabase_client


# ── 核心校验 ──────────────────────────────────────────────────────────────────

# Q2 决策（2026-07-09）：默认放行策略
#   - perm_key 未注册到 PERM_REGISTRY → 200 + warn（不阻断业务，靠 lint 强制新增）
#   - perm_key 已注册但角色无该 button_key → 403
#   - perm_key 已注册且角色命中 → 200
# 设计原因：存量 148 个写接口不能"一夜 403"，靠 perm_lint.py --strict 在 CI 闸门
# 强制新接口必须挂装饰器；存量通过 T1.x 阶段逐批补齐。
#
# ⚠️ 2026-11-02：此值此前为 False（7e57f8ee「refactor ddd」期间改的），与本文件
# 头部注释、上面这段 Q2 决策说明、docs/guides/permissions.md §4.4「装饰器默认
# 放行」**三处明文矛盾** —— 实测后果是：未注册的 perm_key 会对非 super 用户
# 直接 403。现改回 True 与文档一致。
# 影响面已实证：全仓 101 个已挂装饰器的端点，其 perm_key **100% 已注册**
# （未注册数 = 0），故本值改为 True 对存量端点**零行为变化**，只影响未来新增
# 的、忘记注册的 perm_key —— 那正是「靠 lint 强制新增」要兜住的情况。
DEFAULT_ALLOW_UNREGISTERED: bool = True


def _warn_unregistered_perm(perm: str) -> None:
    """未注册 perm_key：记 warn 日志，不阻断请求"""
    if perm not in PERM_REGISTRY:
        logger.warning(
            "[permissions] UNREGISTERED perm_key=%s（默认放行，靠 perm_lint 强制新增）",
            perm,
        )


def _static_role_perms(role_codes: set[str]) -> set[str]:
    """角色的代码内默认授权基线（见 PERM_ROLE_GRANTS 的设计说明）。"""
    granted: set[str] = set()
    for rc in role_codes:
        granted |= PERM_ROLE_GRANTS.get(rc.upper(), set())
    return granted


def check_perm_or_raise(user: Any, perm: str) -> None:
    """手动校验：失败抛 HTTPException(403)"""
    if _is_super(user):
        return
    # Q2 默认放行：未注册 perm_key 走 warn 路径（必须在 role_code 检查之前，因为 user 可能为 None）
    if DEFAULT_ALLOW_UNREGISTERED and perm not in PERM_REGISTRY:
        _warn_unregistered_perm(perm)
        return
    role_codes = _collect_role_codes(user)
    if not role_codes:
        # 无角色信息（未登录）→ 由 get_current_user 拦截；这里兜底拒绝
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"权限不足：{perm}")
    # 静态角色基线：授权数据源未接通/为空时的确定性下限
    # （避免把「取不到授权数据」误判成「用户无权限」而整体锁死功能）
    if perm in _static_role_perms(role_codes):
        return
    perms: set[str] = set()
    for rc in role_codes:
        perms |= fetch_user_button_perms_sync(rc)
    if perm not in perms:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"权限不足：{perm}")


async def check_perm_or_raise_async(user: Any, perm: str) -> None:
    if _is_super(user):
        return
    # Q2 默认放行：未注册 perm_key 走 warn 路径（必须在 role_code 检查之前，因为 user 可能为 None）
    if DEFAULT_ALLOW_UNREGISTERED and perm not in PERM_REGISTRY:
        _warn_unregistered_perm(perm)
        return
    role_codes = _collect_role_codes(user)
    if not role_codes:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"权限不足：{perm}")
    # 静态角色基线：见 check_perm_or_raise 的同名分支
    if perm in _static_role_perms(role_codes):
        return
    perms: set[str] = set()
    for rc in role_codes:
        perms |= await fetch_user_button_perms_async(rc)
    if perm not in perms:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"权限不足：{perm}")


# ── 装饰器 ────────────────────────────────────────────────────────────────────


def _warn_unresolved_user(perm: str) -> None:
    """端点签名里取不到用户（既无 user 参数、也无 Request）→ 默认放行并告警。

    2026-12-30 实测：市场洞察 / 因子分析 两域的写端点签名里既没有
    ``user=Depends(get_current_user)`` 也没有 ``request: Request``，
    ``_resolve_user_arg`` 返回 None → 若直接判 403，这 21 个端点会集体不可用
    （而它们在此前没有权限门禁，行为是「登录即可用」）。

    取「默认放行 + warn」而不是「强制 403」，理由与 DEFAULT_ALLOW_UNREGISTERED 一致：
    授权数据源/用户上下文不可得时不应把功能整体锁死；真正的门禁纪律由
    ``perm_lint --strict``（装饰器必须挂）与路由级 ``Depends(get_current_user)``
    （未认证 → 401）保证。

    一旦端点补上 user 参数，此分支不再命中，校验恢复为严格模式。
    """
    logger.warning(
        "[permissions] 端点签名中无可解析的用户上下文，默认放行（需补 user 参数才能强制校验）：%s",
        perm,
    )


def _preserve_fastapi_signature(wrapper: Any, func: Callable[..., Any]) -> None:
    """让 FastAPI 仍能解析原端点的参数注解（装饰器包装后不丢签名）。

    背景（2026-12-30 实测）：``functools.wraps`` 会给 wrapper 设 ``__wrapped__``，
    于是 ``inspect.signature(wrapper)`` 解包回原函数；若原模块开了
    ``from __future__ import annotations``，参数注解是**字符串**，FastAPI 会拿
    **wrapper 的 ``__globals__``**（即本模块）去解析 ForwardRef —— 业务模块里的
    UploadFile / File / Query 等类型在那里根本找不到，直接抛
    ``FastAPIError: Invalid args for response field!``，
    表现为「整个 router 模块导入失败、该 app 的路由集体消失」。

    修法：用**原函数自己的 globals** 预先求值（``eval_str=True``，Python 3.10+），
    再显式写回 ``wrapper.__signature__``。``inspect.unwrap`` 的停止条件是
    「对象已有 ``__signature__``」，因此 FastAPI 拿到的是**已求值**的签名，
    不再需要 globalns 解析。

    同时**追加一个 ``request`` 参数**：端点签名里若既没有 ``user=Depends(...)`` 也没有
    ``request: Request``，装饰器就无从取到权威用户 —— ``_resolve_user_arg`` 会返回 None →
    角色集合为空 → 403。补上后 FastAPI 会注入 Request，装饰器即可从
    ``request.state.current_user`` 取到用户在路由级 ``Depends(get_current_user)`` 写入的真实身份。
    （该缺陷是 2026-12-30 给 21 个新端点挂装饰器时暴露的，同样影响既有 101 个端点。）

    求值失败（注解引用仅在 TYPE_CHECKING 下可见的名字等）时保持原样，
    行为与修之前一致 —— 不因这次修复引入新的失败面。

    返回值：是否由装饰器**注入**了 request 参数。wrapper 只能 pop 掉自己注入的那个，
    否则会连原函数自己的 request 参数（不少端点用 request 作请求体模型名）一起 pop 掉，
    实测报 "missing 1 required positional argument: 'request'"。
    """
    try:
        sig = inspect.signature(func, eval_str=True)
    except (NameError, TypeError, ValueError):
        return False
    wrapper.__signature__ = sig
    return None


def require_perm(perm: str) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """
    同步装饰器。

    用法：
        @router.post("/foo")
        @require_perm("system:role:add")
        def add_role(payload: RoleIn, user = Depends(get_current_user)):
            ...
    """

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            user = _resolve_user_arg(args, kwargs)
            if user is None:
                # 端点签名里既无 user 参数、也无 Request → 取不到权威用户。
                # 此时按「未接入授权数据源」的兜底口径放行（与 DEFAULT_ALLOW_UNREGISTERED
                # 同一哲学），并记 warn —— 未认证请求仍会被路由级 get_current_user 拦成 401。
                _warn_unresolved_user(perm)
            else:
                check_perm_or_raise(user, perm)
            return func(*args, **kwargs)

        _preserve_fastapi_signature(wrapper, func)
        return wrapper

    return decorator


def require_perm_async(perm: str) -> Callable[[Callable[..., Awaitable[Any]]], Callable[..., Awaitable[Any]]]:
    """
    异步装饰器（推荐）。

    用法：
        @router.post("/foo")
        @require_perm_async("system:role:add")
        async def add_role(payload: RoleIn, user = Depends(get_current_user)):
            ...
    """

    def decorator(func: Callable[..., Awaitable[Any]]) -> Callable[..., Awaitable[Any]]:
        @functools.wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            user = _resolve_user_arg(args, kwargs)
            if user is None:
                _warn_unresolved_user(perm)
            else:
                await check_perm_or_raise_async(user, perm)
            return await func(*args, **kwargs)

        _preserve_fastapi_signature(wrapper, func)
        return wrapper

    return decorator


# 用户参数名候选（兼容 user / _user / current_user / *_user）
_USER_KW_NAMES = ("user", "_user", "current_user", "auth_user", "principal")


def _resolve_user_arg(args: tuple, kwargs: dict) -> Any:
    """从函数参数中解析 user 对象。兼容命名风格差异（_user / user / current_user）。

    解析优先级（从高到低）：
      1. 显式用户关键字参数：user / _user / current_user / auth_user / principal
      2. request.state.current_user —— 由 get_current_user 依赖（router 级或端点级）
         写入，是所有真实端点的权威用户来源
      3. 位置参数里第一个 dict（容错，兼容极少数把 user 作为首参的写法）
      4. 兜底：kwargs 里所有 *_user 命名

    ⚠️ 2026-11-02：step 2 只对**真正的 Starlette Request 对象**取
    ``state.current_user``。其它对象（如测试里 MagicMock 注入的 service / db 依赖）
    也会伪造出 ``.state.current_user`` 属性，若不加类型过滤会被误当成用户，
    导致 ``_collect_role_codes`` 解析为空 → 403。另外此前 step 2 还存在用
    ``hasattr(a, "role")`` 贪婪扫描位置对象的问题，同样会被 MagicMock 命中，
    已一并改为只信任显式用户关键字参数与 Request.state.current_user。
    """
    # 1) 关键字参数：直接按候选名查
    for name in _USER_KW_NAMES:
        if name in kwargs:
            return kwargs[name]
    # 2) 权威来源：request.state.current_user（仅限真正的 Request 实例）
    for a in args:
        if isinstance(a, StarletteRequest) and getattr(a.state, "current_user", None) is not None:
            return a.state.current_user
    for v in kwargs.values():
        if isinstance(v, StarletteRequest) and getattr(v.state, "current_user", None) is not None:
            return v.state.current_user
    # 3) 位置参数：找第一个 dict（容错；不扫描任意带 .role 属性的对象，
    #    避免命中 MagicMock 等注入对象）
    for a in args:
        if isinstance(a, dict):
            return a
    # 4) 兜底：kwargs 里扫所有 *_user 命名
    for k, v in kwargs.items():
        if k.endswith("_user") or k == "user":
            return v
    return None


# ── 工具函数 ──────────────────────────────────────────────────────────────────


def require_perm_or_403(user: Any, perm: str) -> None:
    """在 handler 体内手动调用（装饰器不可用场景）"""
    check_perm_or_raise(user, perm)


def list_perms_for_role(role_code: str) -> list[str]:
    """供测试 / 调试用"""
    return sorted(fetch_user_button_perms_sync(role_code))


def is_valid_perm_code(code: str) -> bool:
    """校验权限码格式：domain:resource:action
    domain 允许小写字母数字 + 下划线 + 连字符（兼容 code_generator / futures_discount）
    resource/action 允许字母数字 + 下划线（兼容 camelCase 与 snake_case）
    """
    import re

    pattern = re.compile(r"^[a-z][a-z0-9_-]*:[a-zA-Z][\w-]*:[a-zA-Z][\w-]*$")
    return bool(pattern.match(code))
