"""cattle_global 数据源注册表一致性契约。

背景（2026-09-23）
------------------
「新增一个数据源要改 N 处手工清单」是本域最易复发的结构性风险。
存量清单目前有四处，且**历史上确实漂移过**：

1. ``settings.DB_PATHS``              （shared/core/config.py，源名 → 源 DB 路径）
2. ``_SOURCE_META``                   （repositories/_base_repositories.py，查询层元数据）
3. ``_ALLOWED_SOURCES``               （同上，由 _SOURCE_META 派生，白名单校验）
4. ``COLLECTOR_REGISTRY`` / ``ALL_SOURCES``（infrastructure/collectors，采集器类）

设计取舍
--------
**不做**合并重构：四处语义不同（路径 / 查询元数据 / 采集器实现），强行合一
会引入跨层依赖（domain 反向依赖 infrastructure），收益撑不住不可逆风险。
**改为契约锁定**：任何一处漏改，本测试立即失败，把「静默漂移」变成「红灯」。

2026-09-23 实测：四处均为 40 项且完全一致（此前 test_uk_source_regression 报
的 "japan 丢失" 实为**该测试自身断言错误**——真实源名是 ``japan_estat``，
注册表从未漂移）。本测试用于防止**未来**漂移。
"""

from __future__ import annotations

import pytest

from backend.src.apps.crawler.cattle_global.infrastructure.collectors import (
    ALL_SOURCES,
    COLLECTOR_REGISTRY,
)
from backend.src.apps.crawler.cattle_global.infrastructure.repositories import (
    _base_repositories as repos,
)
from backend.src.shared.core.config import settings
from backend.src.shared.core.paths import DATA_DIR


@pytest.fixture(scope="module")
def registry_sets():
    return {
        "DB_PATHS": set(settings.DB_PATHS.keys()),
        "_SOURCE_META": set(repos._SOURCE_META.keys()),
        "COLLECTOR_REGISTRY": set(COLLECTOR_REGISTRY.keys()),
        "ALL_SOURCES": set(ALL_SOURCES),
    }


def test_registries_are_non_empty(registry_sets):
    """防止清单被整体清空 / 导入失败后退化为空集。"""
    for name, keys in registry_sets.items():
        assert keys, f"{name} 为空——注册表未正确加载"


def test_all_registries_share_identical_keys(registry_sets):
    """四处清单的键集合必须完全一致（唯一不变式）。"""
    reference = registry_sets["_SOURCE_META"]
    for name, keys in registry_sets.items():
        if name == "_SOURCE_META":
            continue
        missing = reference - keys  # 有元数据但别处没有
        extra = keys - reference  # 别处有但元数据没有
        assert not missing, (
            f"{name} 缺少 {sorted(missing)}：这些源在 _SOURCE_META 中登记，但 {name} 未同步 —— 新增数据源时漏改了"
        )
        assert not extra, (
            f"{name} 多出 {sorted(extra)}：这些源只在 {name} 中，_SOURCE_META 未登记 —— 新增数据源时漏改了"
        )


def test_allowed_sources_derived_from_source_meta():
    """``SqlDataQueryRepository._ALLOWED_SOURCES`` 必须是 _SOURCE_META 的派生产物。

    注意：它是**类属性**（不是模块级），定义在 class 体内。
    """
    allowed = set(repos.SqlDataQueryRepository._ALLOWED_SOURCES)
    assert allowed == set(repos._SOURCE_META.keys())


def test_collector_registry_values_are_classes():
    """采集器注册表的值是类（不是实例/字符串），保证可被实例化。"""
    for name, cls in COLLECTOR_REGISTRY.items():
        assert isinstance(cls, type), f"COLLECTOR_REGISTRY['{name}'] 不是类: {type(cls)}"


def test_db_paths_stay_inside_data_dir():
    """源 DB 必须落在 data/ 下的既定数据目录，不得散落源码树。

    合法落点（既有约定，勿随意新增）：
      * ``data/cattle_global/`` —— 39 个源
      * ``data/app/``           —— 1 个（global_psd.db，见 MEMORY 记录）

    2026-09-23 修复背景：cattle_feature_bridge 曾因 __file__ 深度漂移把
    _DB_ROOT 指向 backend/src/apps/data/cattle_global（空目录），
    导致该 bridge 静默失效——数据在仓库根，代码却去源码树里找。
    """
    allowed_dirs = {
        (DATA_DIR / "cattle_global").resolve(),
        (DATA_DIR / "app").resolve(),
    }
    for name, path in settings.DB_PATHS.items():
        resolved = path.resolve()
        assert resolved.parent in allowed_dirs, f"DB_PATHS['{name}'] = {resolved} 落在 data/ 之外"
        assert "backend" not in resolved.parts, f"DB_PATHS['{name}'] 指向 backend/ 源码树：{resolved}"
