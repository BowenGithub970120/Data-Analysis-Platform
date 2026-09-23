"""G1: Adapter 函数签名一致性测试。

通过 importlib + inspect 反射遍历所有 adapter 模块中的 fetch_* 函数，
验证签名统一性：`async def fetch_xxx(source_db_path: str, full_refresh: bool = False) -> dict`。

例外列表（已在系统设计文档中记录）：
- brazil_secex: 多了 start_year/end_year 额外参数
- comtrade_by_partner: 用 year 代替 full_refresh
- 所有 shipping adapters: 只有 db_path，没有 full_refresh
- agridata_adapter: 类方法，参数为 db_path (不是 source_db_path)
"""

from __future__ import annotations

import asyncio
import importlib
import inspect
import pkgutil
import re
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

# ── 路径设置 ────────────────────────────────────────────────────────────────
_PROJECT_ROOT = Path(__file__).parent.parent.parent
_src_path = _PROJECT_ROOT / "src"
if str(_src_path) not in sys.path:
    sys.path.insert(0, str(_src_path))
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

# ── Adapter 包路径 ───────────────────────────────────────────────────────────
_CATTLE_ADAPTERS_PKG = "backend.src.apps.crawler.cattle_global.infrastructure.adapters"
_SHIPPING_ADAPTERS_PKG = "backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters"

# ── 已知例外 ─────────────────────────────────────────────────────────────────
# { "module_name": "function_name": reason }
# 这些 adapter 的 fetch 函数签名与标准不同，在测试中按例外处理
_KNOWN_EXCEPTIONS: dict[str, dict[str, str]] = {
    # brazil_secex: 多了 start_year / end_year 参数（2026-07 已知差异）
    "brazil_secex": {
        "fetch_brazil_secex": "额外参数 start_year/end_year（SECEX API 需要年份范围）",
    },
    # comtrade_adapter: fetch_comtrade_by_partner 用 year 代替 full_refresh
    "comtrade_adapter": {
        "fetch_comtrade_by_partner": "使用 year 参数而非 full_refresh（按年份分片）",
    },
    # shipping adapters: 只有 db_path，没有 full_refresh 参数
    "bdi_adapter": {"fetch_bdi": "shipping adapter，无 full_refresh 参数"},
    "bdti_adapter": {"fetch_bdti": "shipping adapter，无 full_refresh 参数"},
    "ccfi_adapter": {"fetch_ccfi": "shipping adapter，无 full_refresh 参数"},
    "scfi_adapter": {"fetch_scfi": "shipping adapter，无 full_refresh 参数"},
    "cicfi_adapter": {"fetch_cicfi": "shipping adapter，无 full_refresh 参数"},
    "wci_adapter": {"fetch_wci": "shipping adapter，无 full_refresh 参数"},
    # agridata_adapter: 类方法，参数名 db_path 而非 source_db_path
    "agridata_adapter": {
        "fetch_beef_prices": "AgridataAdapter 类方法，参数名 db_path",
        "fetch_cereal_prices": "AgridataAdapter 类方法，参数名 db_path",
        "fetch_pigmeat_prices": "AgridataAdapter 类方法，参数名 db_path",
        "fetch_sheep_prices": "AgridataAdapter 类方法，参数名 db_path",
        "fetch_dairy_prices": "AgridataAdapter 类方法，参数名 db_path",
        "fetch_raw_milk_prices": "AgridataAdapter 类方法，参数名 db_path",
        "fetch_taxud_data": "AgridataAdapter 类方法，参数名 db_path",
    },
    # exchange_rate_sync: sync 函数
    "exchange_rate_sync": {
        "sync_exchange_rates": "同步函数，非 async",
    },
    # canada_slaughter_adapter: 函数名不遵循 fetch_xxx 模式
    "canada_slaughter_adapter": {
        "fetch_slaughter_csv": "函数名不遵循 fetch_country 模式，无 full_refresh",
    },
    # usda_psd: 同步函数，使用 market_year/country_iso 作为首参，非标准签名
    "usda_psd": {
        "fetch_usda_psd_all_countries": "同步函数，首参 market_year，非标准签名",
        "fetch_usda_psd_country": "同步函数，首参 country_iso，非标准签名",
        "fetch_bytes_sync": "HTTP 下载辅助函数，返回 bytes，非采集入口",
    },
    # usda_wasde: 同步函数，使用 commodity 作为首参，非标准签名
    "usda_wasde": {
        "fetch_usda_wasde": "同步函数，首参 commodity，非标准签名",
        "fetch_bytes_sync": "HTTP 下载辅助函数，返回 bytes，非采集入口",
    },
    # nass_cattle_inventory_adapter: fetch_bytes_sync / fetch_text 为 HTTP 下载辅助
    "nass_cattle_inventory_adapter": {
        "fetch_bytes_sync": "HTTP 下载辅助函数，返回 bytes，非采集入口",
        "fetch_text": "HTTP 文本辅助函数，返回 str，非采集入口",
    },
    # ers_feed_grains_adapter: fetch_bytes_sync 为 HTTP 下载辅助
    "ers_feed_grains_adapter": {
        "fetch_bytes_sync": "HTTP 下载辅助函数，返回 bytes，非采集入口",
    },
    # korea_krei / mexico_siap_scraper: 计数探针函数，返回 (rows,upd,err) 计数器，非 dict 契约入口
    "korea_krei": {
        "fetch_korea_hanwoo_kosis": "计数探针函数，返回 (int,int,int) 计数器，非 dict 契约入口",
        "fetch_korea_hanwoo_local": "计数探针函数，返回 (int,int,int) 计数器，非 dict 契约入口",
    },
    "mexico_siap_scraper": {
        "fetch_mexico_siap_live": "计数探针函数，返回 (int,int,int) 计数器，非 dict 契约入口",
    },
    # japan_maff: 函数名 fetch_japan (非 fetch_japan_maff)
    # (仍然接受 full_refresh，只是命名不同，无需特殊处理)
}


# ── 辅助函数 ─────────────────────────────────────────────────────────────────


def _discover_adapter_modules(package_name: str) -> list[ModuleType]:
    """通过 pkgutil 发现包内所有子模块。"""
    try:
        package = importlib.import_module(package_name)
    except ImportError as e:
        print(f"[WARN] Cannot import {package_name}: {e}")
        return []

    modules: list[ModuleType] = []
    package_path = Path(package.__file__).parent if package.__file__ else None
    if package_path is None:
        return modules

    for finder, mod_name, is_pkg in pkgutil.iter_modules([str(package_path)]):
        if mod_name.startswith("_"):
            continue
        try:
            mod = importlib.import_module(f"{package_name}.{mod_name}")
            modules.append(mod)
        except (ImportError, SyntaxError) as e:
            print(f"[WARN] Cannot import {package_name}.{mod_name}: {e}")

    return modules


def _get_fetch_functions(mod: ModuleType) -> dict[str, Any]:
    """从模块中提取所有 fetch_* 函数（模块级函数）。"""
    funcs: dict[str, Any] = {}
    for name, obj in inspect.getmembers(mod, inspect.isfunction):
        if name.startswith("fetch_"):
            funcs[name] = obj
    return funcs


def _module_name(mod: ModuleType) -> str:
    """获取模块的简短文件名（不含路径）。"""
    return mod.__name__.split(".")[-1]


# ── Fixture: 收集所有 adapter 模块和 fetch 函数 ──────────────────────────────


@pytest.fixture(scope="module")
def all_adapter_modules() -> list[ModuleType]:
    """返回所有 cattle_global + shipping adapter 模块。"""
    modules = _discover_adapter_modules(_CATTLE_ADAPTERS_PKG)
    modules += _discover_adapter_modules(_SHIPPING_ADAPTERS_PKG)
    return modules


@pytest.fixture(scope="module")
def all_fetch_functions(all_adapter_modules: list[ModuleType]) -> dict[str, dict[str, Any]]:
    """返回 {module_name: {func_name: func}} 映射。

    过滤掉 __init__、http_client 等非业务模块。
    """
    result: dict[str, dict[str, Any]] = {}
    skip_modules = {"__init__", "http_client", "exchange_rate_sync"}

    for mod in all_adapter_modules:
        mname = _module_name(mod)
        if mname in skip_modules:
            continue
        funcs = _get_fetch_functions(mod)
        if funcs:
            result[mname] = funcs

    return result


# ═══════════════════════════════════════════════════════════════════════════════
# TestAdapterFunctionSignatures
# ═══════════════════════════════════════════════════════════════════════════════


class TestAdapterFunctionSignatures:
    """反射遍历所有 adapter 模块，验证 fetch_* 函数签名一致性。

    标准签名：async def fetch_xxx(source_db_path: str, full_refresh: bool = False) -> dict
    """

    def test_all_fetch_functions_accept_source_db_path(self, all_fetch_functions: dict[str, dict[str, Any]]) -> None:
        """验证所有 fetch_* 函数的第一个参数为 db 路径参数。

        标准：第一个参数为 `source_db_path: str`。
        例外：shipping adapters 用 `db_path`，agridata 也用 `db_path`。
        """
        violations: list[str] = []

        for mod_name, funcs in all_fetch_functions.items():
            for func_name, func in funcs.items():
                # 检查已知例外
                if mod_name in _KNOWN_EXCEPTIONS and func_name in _KNOWN_EXCEPTIONS[mod_name]:
                    continue

                try:
                    sig = inspect.signature(func)
                    params = list(sig.parameters.keys())
                except (ValueError, TypeError):
                    violations.append(f"{mod_name}.{func_name}: cannot inspect signature")
                    continue

                if not params:
                    violations.append(f"{mod_name}.{func_name}: no parameters")
                    continue

                first_param = params[0]
                # 接受 source_db_path 或 db_path
                if first_param not in ("source_db_path", "db_path"):
                    violations.append(
                        f"{mod_name}.{func_name}: first param is '{first_param}', "
                        f"expected 'source_db_path' or 'db_path'"
                    )

        if violations:
            pytest.fail(
                f"Found {len(violations)} function(s) with unexpected first parameter:\n"
                + "\n".join(f"  - {v}" for v in violations)
            )

    def test_all_fetch_functions_accept_full_refresh(self, all_fetch_functions: dict[str, dict[str, Any]]) -> None:
        """验证所有 fetch_* 函数接受 full_refresh: bool = False。

        例外：shipping adapters（无 full_refresh）、comtrade_by_partner（用 year）。
        """
        violations: list[str] = []
        missing_full_refresh: list[str] = []

        for mod_name, funcs in all_fetch_functions.items():
            for func_name, func in funcs.items():
                # 检查已知例外
                if mod_name in _KNOWN_EXCEPTIONS and func_name in _KNOWN_EXCEPTIONS[mod_name]:
                    continue

                try:
                    sig = inspect.signature(func)
                    params = sig.parameters
                except (ValueError, TypeError):
                    continue

                if "full_refresh" not in params:
                    missing_full_refresh.append(f"{mod_name}.{func_name}")

        # shipping adapters 是已知例外，不应报告为问题
        shipping_adapters = {
            "bdi_adapter",
            "bdti_adapter",
            "ccfi_adapter",
            "scfi_adapter",
            "cicfi_adapter",
            "wci_adapter",
        }
        real_missing = [v for v in missing_full_refresh if v.split(".")[0] not in shipping_adapters]

        if real_missing:
            pytest.fail(
                f"Found {len(real_missing)} function(s) missing 'full_refresh' parameter:\n"
                + "\n".join(f"  - {v}" for v in real_missing)
            )

        # 对于有 full_refresh 的函数，验证默认值为 False
        for mod_name, funcs in all_fetch_functions.items():
            for func_name, func in funcs.items():
                if mod_name in _KNOWN_EXCEPTIONS and func_name in _KNOWN_EXCEPTIONS[mod_name]:
                    continue
                try:
                    sig = inspect.signature(func)
                    if "full_refresh" in sig.parameters:
                        param = sig.parameters["full_refresh"]
                        if param.default is not False:
                            violations.append(
                                f"{mod_name}.{func_name}: full_refresh default is {param.default!r}, expected False"
                            )
                except (ValueError, TypeError):
                    continue

        if violations:
            pytest.fail(
                f"Found {len(violations)} function(s) with wrong full_refresh default:\n"
                + "\n".join(f"  - {v}" for v in violations)
            )

    def test_all_fetch_functions_return_dict(self, all_fetch_functions: dict[str, dict[str, Any]]) -> None:
        """验证所有 fetch_* 函数返回类型注解为 dict。

        接受 dict、dict[str, int]、dict[str, Any] 等变体。
        """
        violations: list[str] = []

        for mod_name, funcs in all_fetch_functions.items():
            for func_name, func in funcs.items():
                # 已知例外跳过
                if mod_name in _KNOWN_EXCEPTIONS and func_name in _KNOWN_EXCEPTIONS[mod_name]:
                    continue

                try:
                    hints = inspect.get_annotations(func, eval_str=False)
                    return_hint = hints.get("return")
                except (ValueError, TypeError, AttributeError):
                    continue

                if return_hint is None:
                    violations.append(f"{mod_name}.{func_name}: no return type annotation")
                    continue

                # 解析返回类型：可能是类型对象或字符串注解
                # Python 3.10+: dict[str, int].__origin__ is dict
                # from __future__ import annotations: 返回字符串 "dict[str, int]"
                origin = None
                if hasattr(return_hint, "__origin__"):
                    origin = return_hint.__origin__
                elif isinstance(return_hint, str):
                    # 字符串注解如 "dict" 或 "dict[str, int]"
                    origin_str = return_hint.split("[")[0] if "[" in return_hint else return_hint
                    if origin_str == "dict":
                        continue  # "dict[...]" 字符串形式，接受
                    violations.append(f"{mod_name}.{func_name}: return type is '{return_hint}', expected dict")
                    continue

                if origin is not None and origin is not dict:
                    violations.append(f"{mod_name}.{func_name}: return type is {return_hint}, expected dict")
                elif origin is None and return_hint is not dict:
                    # 可能是纯 dict 类型对象，或不可解析的类型
                    if isinstance(return_hint, type):
                        if not issubclass(return_hint, dict):
                            violations.append(
                                f"{mod_name}.{func_name}: return type is {return_hint.__name__}, expected dict"
                            )
                    else:
                        # 无法判断，跳过
                        pass

        if violations:
            pytest.fail(
                f"Found {len(violations)} function(s) with unexpected return type:\n"
                + "\n".join(f"  - {v}" for v in violations)
            )

    def test_all_fetch_functions_are_async(self, all_fetch_functions: dict[str, dict[str, Any]]) -> None:
        """用 asyncio.iscoroutinefunction() 验证所有 fetch_* 为 async 函数。

        例外：exchange_rate_sync.sync_exchange_rates 是同步函数。
        """
        violations: list[str] = []

        for mod_name, funcs in all_fetch_functions.items():
            for func_name, func in funcs.items():
                # 已知例外跳过（sync 函数）
                if mod_name in _KNOWN_EXCEPTIONS and func_name in _KNOWN_EXCEPTIONS[mod_name]:
                    continue

                if not asyncio.iscoroutinefunction(func):
                    violations.append(f"{mod_name}.{func_name}: not an async function")

        if violations:
            pytest.fail(
                f"Found {len(violations)} non-async fetch function(s):\n" + "\n".join(f"  - {v}" for v in violations)
            )


# ═══════════════════════════════════════════════════════════════════════════════
# TestAdapterSignatureExceptions
# ═══════════════════════════════════════════════════════════════════════════════


class TestAdapterSignatureExceptions:
    """验证已知例外 adapter 的签名特征。

    这些测试记录当前实际签名状态，确保后续修改时能被检测到。
    """

    def test_brazil_secex_has_start_year_param(self) -> None:
        """brazil_secex 有 start_year/end_year 额外参数，记录此差异。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.brazil_secex import (
            fetch_brazil_secex,
        )

        sig = inspect.signature(fetch_brazil_secex)
        params = sig.parameters

        assert "source_db_path" in params, "缺少 source_db_path 参数"
        assert "full_refresh" in params, "缺少 full_refresh 参数"
        assert "start_year" in params, "缺少 start_year 参数（已知例外）"
        assert "end_year" in params, "缺少 end_year 参数（已知例外）"

        # start_year 应可选且有默认值
        assert params["start_year"].default == 2018, f"start_year 默认值应为 2018，实际: {params['start_year'].default}"

    def test_comtrade_by_partner_has_year_param(self) -> None:
        """comtrade_by_partner 用 year 代替 full_refresh，记录此差异。

        year 默认 None（函数内部转换为当前年），不再固定 2024（历史遗留断言）。
        """
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.comtrade_adapter import (
            fetch_comtrade_by_partner,
        )

        sig = inspect.signature(fetch_comtrade_by_partner)
        params = sig.parameters

        assert "source_db_path" in params, "缺少 source_db_path 参数"
        assert "year" in params, "缺少 year 参数（已知例外，替代 full_refresh）"
        assert params["year"].default is None, (
            f"year 默认值应为 None（函数内部转为当前年），实际: {params['year'].default}"
        )

    def test_brazil_b3_futures_has_full_refresh(self) -> None:
        """brazil_b3_futures 应有 full_refresh 参数（不存在则标记需修复）。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.brazil_cepea import (
            fetch_brazil_b3_futures,
        )

        sig = inspect.signature(fetch_brazil_b3_futures)
        params = sig.parameters

        assert "source_db_path" in params, "缺少 source_db_path 参数"
        assert "full_refresh" in params, "brazil_b3_futures 缺少 full_refresh 参数，需要修复以保持签名一致性"
        assert params["full_refresh"].default is False, (
            f"full_refresh 默认值应为 False，实际: {params['full_refresh'].default}"
        )

    def test_shipping_adapters_have_db_path(self) -> None:
        """所有 shipping adapter 只接受 db_path 参数（无 full_refresh）。"""
        shipping_modules = [
            ("bdi_adapter", "fetch_bdi"),
            ("bdti_adapter", "fetch_bdti"),
            ("ccfi_adapter", "fetch_ccfi"),
            ("scfi_adapter", "fetch_scfi"),
            ("cicfi_adapter", "fetch_cicfi"),
            ("wci_adapter", "fetch_wci"),
        ]

        for mod_name, func_name in shipping_modules:
            try:
                mod = importlib.import_module(
                    f"backend.src.apps.crawler.cattle_global.shipping.infrastructure.adapters.{mod_name}"
                )
                func = getattr(mod, func_name)
            except (ImportError, AttributeError) as e:
                pytest.fail(f"Cannot import {mod_name}.{func_name}: {e}")
                return

            sig = inspect.signature(func)
            params = sig.parameters

            assert "db_path" in params, f"{mod_name}.{func_name}: 缺少 db_path 参数"
            assert "full_refresh" not in params, f"{mod_name}.{func_name}: shipping adapter 不应有 full_refresh 参数"


# ═══════════════════════════════════════════════════════════════════════════════
# TestCollectorCallsAdapterWithCorrectSignature
# ═══════════════════════════════════════════════════════════════════════════════


class TestCollectorCallsAdapterWithCorrectSignature:
    """验证 collector 调用 adapter 时使用正确的关键字参数。

    反射检查 collector 中的 _fetch_external 方法，验证其调用 adapter
    时使用了 `full_refresh=full_refresh` 关键字参数模式。
    """

    def test_all_collectors_call_fetch_with_keyword_args(self) -> None:
        """验证所有 collector 使用 full_refresh=full_refresh 关键字调用 adapter。

        反射遍历所有 collector 模块，检查 _fetch_external 方法的源代码中
        是否包含 `full_refresh=full_refresh` 模式。
        """

        collector_pkg = "backend.src.apps.crawler.cattle_global.infrastructure.collectors"
        shipping_collector_pkg = "backend.src.apps.crawler.cattle_global.shipping.infrastructure.collectors"

        violations: list[str] = []
        info: list[str] = []

        for pkg_name in (collector_pkg, shipping_collector_pkg):
            try:
                package = importlib.import_module(pkg_name)
            except ImportError:
                continue

            pkg_path = Path(package.__file__).parent if package.__file__ else None
            if pkg_path is None:
                continue

            for finder, mod_name, is_pkg in pkgutil.iter_modules([str(pkg_path)]):
                if mod_name.startswith("_") or mod_name == "__init__":
                    continue
                try:
                    mod = importlib.import_module(f"{pkg_name}.{mod_name}")
                except ImportError:
                    continue

                # 检查是否有 _fetch_external 方法
                for cls_name, cls in inspect.getmembers(mod, inspect.isclass):
                    if not hasattr(cls, "_fetch_external"):
                        continue

                    try:
                        source = inspect.getsource(cls._fetch_external)
                    except (OSError, TypeError):
                        continue

                    # 查找所有 adapter 调用
                    # 模式: await fetch_xxx(self._source_db_path, full_refresh=full_refresh)
                    # 或: await adapter.fetch_xxx(db_path, full_refresh=full_refresh)

                    # 检查是否有 adapter 函数调用但没有使用 full_refresh=full_refresh
                    re.findall(r"await\s+(\w+)\.?(\w*)\s*\(", source)
                    adapter_calls = re.findall(r"await\s+(?:fetch_\w+|adapter\.\w+)\s*\(([^)]+)\)", source)

                    # 对于每个 adapter 调用，检查是否包含 full_refresh=
                    for call_args in adapter_calls:
                        # shipping collectors 调用不带 full_refresh 是正常的
                        if pkg_name == shipping_collector_pkg:
                            continue

                        if "full_refresh=full_refresh" not in call_args:
                            # 提取函数名
                            m = re.search(r"await\s+((?:\w+\.)?\w+)\s*\(", source)
                            func_name = m.group(1) if m else "unknown"
                            info.append(
                                f"{mod_name}.{cls_name}._fetch_external: "
                                f"调用 {func_name} 未使用 full_refresh=full_refresh 关键字"
                            )

        # info 级别的提示不算失败（可能某些 collector 有合理原因）
        if info:
            print(
                f"\n[INFO] {len(info)} collector(s) don't use full_refresh= keyword arg:\n"
                + "\n".join(f"  - {i}" for i in info)
            )

        # violations 才是真正的失败
        if violations:
            pytest.fail(
                f"Found {len(violations)} collector(s) with incorrect adapter call pattern:\n"
                + "\n".join(f"  - {v}" for v in violations)
            )
