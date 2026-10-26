"""``architecture_gate`` 的**覆盖能力**契约（元测试）——防 B08a/B08b 重演。

背景（为什么要专门测门禁自己）
------------------------------
- B08a（2026-09-25）：跨 app 判据只匹配 import 路径首段，DDD 迁移后首段恒为
  业务子目录名 ⇒ **116 条跨 app 引用、规则覆盖 0 条**，"门禁绿灯 ≠ 合规"。
- B08b（2026-10-12）：``_CROSS_IMPORT`` 第二组对
  ``from backend.src.apps.<x> import <name>`` 捕获为空，旧实现整类放行
  —— 与 B08a 同款：规则在跑，但这整类写法从未被检查过。

两次事故的共同签名：**规则存在 ≠ 规则在工作**。所以这里锁死四件事：

1. 每种 import 写法（api 面 / 私有层 / 持久层 / 顶层模块 / 顶层符号 /
   括号跨行 / 星号 / 整包 import）都有确定性判定；
2. 真实代码树的扫描计数不低于地板值（正则仍匹配真实 import 风格）；
3. B08b 的洞在真实数据上已闭合（backtrader_engine 的顶层符号再导出被判违规）；
4. ALLOWLIST 豁免语义不变（补强不改变存量门禁输出）。
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

REPO = Path(__file__).resolve().parents[2]
GATE_PATH = REPO / "backend" / "scripts" / "architecture_gate.py"

# B08a 哨兵：真实树 cross-app import 正则仍命中真实 import 风格（实测 ~104 行）。
# 违规数可因合规而合法归零，但 raw 匹配数不会凭空消失；一旦骤降 = 正则与真实
# import 风格脱节（B08a 签名），须 Review。地板留足余量。
CROSS_APP_RAW_FLOOR = 50


def _load_gate() -> ModuleType:
    """按文件路径加载门禁脚本（``backend/scripts`` 不是包，不能用普通 import）。"""
    spec = importlib.util.spec_from_file_location("_architecture_gate_under_test", GATE_PATH)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


gate = _load_gate()


@pytest.fixture(autouse=True)
def _clear_gate_caches():
    """门禁的顶层名/再导出缓存按 APPS_DIR 寻址，换树必须清（防跨测试串味）。"""
    gate._TOP_NAMES_CACHE.clear()
    gate._INIT_REEXPORT_CACHE.clear()
    yield
    gate._TOP_NAMES_CACHE.clear()
    gate._INIT_REEXPORT_CACHE.clear()


@pytest.fixture
def synthetic_apps(tmp_path, monkeypatch):
    """合成两棵 app 树，直查判定能力（不碰真实代码树）。

    alpha：__init__ 同时从 api/ 与 application/ 再导出（公共面与私有面混杂）
    beta ：__init__ 无再导出；含 api/domain/infrastructure 层与 events/config 顶层模块
    """
    apps = tmp_path / "apps"
    (apps / "alpha" / "api").mkdir(parents=True)
    (apps / "alpha" / "application").mkdir(parents=True)
    (apps / "beta" / "api").mkdir(parents=True)
    (apps / "beta" / "domain").mkdir(parents=True)
    (apps / "beta" / "infrastructure").mkdir(parents=True)
    (apps / "alpha" / "__init__.py").write_text(
        "from .api.routes import alpha_router\nfrom .application.svc import AlphaService\n",
        encoding="utf-8",
    )
    (apps / "alpha" / "api" / "__init__.py").write_text("", encoding="utf-8")
    (apps / "alpha" / "application" / "__init__.py").write_text("", encoding="utf-8")
    (apps / "beta" / "__init__.py").write_text('"""beta ctx"""\n', encoding="utf-8")
    (apps / "beta" / "api" / "__init__.py").write_text("", encoding="utf-8")
    (apps / "beta" / "domain" / "__init__.py").write_text("", encoding="utf-8")
    (apps / "beta" / "infrastructure" / "__init__.py").write_text("", encoding="utf-8")
    (apps / "beta" / "events.py").write_text("", encoding="utf-8")
    (apps / "beta" / "config.py").write_text("", encoding="utf-8")
    monkeypatch.setattr(gate, "APPS_DIR", apps)
    return apps


class TestSubNonEmptyForms:
    """既有形态（sub 非空）判定不回归。"""

    @pytest.mark.parametrize(
        ("sub", "expect_violation"),
        [
            ("api.routes", False),
            ("api", False),
            ("domain.models", True),
            ("application.commands", True),
            ("infrastructure.adapters.x", True),
            ("infrastructure.persistence.db_modules", True),
            ("events", True),  # 顶层模块不是公共面
        ],
    )
    def test_classify(self, synthetic_apps, sub, expect_violation):
        kind = gate._classify_cross_app(sub, "beta", None)
        assert bool(kind) is expect_violation, f"sub={sub!r} → {kind!r}"


class TestTopLevelSymbolForms:
    """B08b 形态（sub 为空）：每种写法都有确定性判定。"""

    @pytest.mark.parametrize(
        ("names", "expect_violation"),
        [
            (["api"], False),  # 顶层 api 子包 = 公共面
            (["domain"], True),  # 顶层 domain 子包 = 私有层
            (["infrastructure"], True),
            (["events"], True),  # 顶层模块（非 api/）
            (["config"], True),
            (["NotRegistered"], True),  # 未登记符号（不在 __init__ 再导出表里）
            (["*"], True),  # 星号无法静态判定
            (None, True),  # 括号跨行不配对等无法静态解析
        ],
    )
    def test_symbol_import_on_beta(self, synthetic_apps, names, expect_violation):
        kind = gate._classify_symbol_import("beta", names)
        assert bool(kind) is expect_violation, f"names={names!r} → {kind!r}"

    def test_symbol_import_resolves_init_reexports(self, synthetic_apps):
        """符号经 __init__ 再导出时，按**来源层**判定，而非符号名本身。"""
        assert gate._classify_symbol_import("alpha", ["alpha_router"]) is None  # 来源 api/
        assert gate._classify_symbol_import("alpha", ["AlphaService"])  # 来源 application/

    def test_package_import(self, synthetic_apps):
        """整包 import：__init__ 再导出含非 api 来源即违规。"""
        assert gate._classify_package_import("alpha")  # 含 application 再导出
        assert gate._classify_package_import("beta") is None  # 无再导出


class TestScanSourceEndToEnd:
    """经 _scan_source 全路径（含 ALLOWLIST 语义）的端到端判定。"""

    def test_from_api_allowed(self, synthetic_apps):
        assert gate._scan_source("monitor", "m.py", "from backend.src.apps.beta import api\n") == []

    def test_from_top_level_module_flagged(self, synthetic_apps):
        v = gate._scan_source("monitor", "m.py", "from backend.src.apps.beta import events\n")
        assert len(v) == 1 and "顶层模块 events" in v[0]

    def test_parenthesized_multiline_flagged(self, synthetic_apps):
        """括号跨行形态（backtest_execution.py:246 的同款）必须被解析，不是放行。"""
        src = "from backend.src.apps.beta import (\n    api,\n    events,\n)\n"
        v = gate._scan_source("monitor", "m.py", src)
        assert len(v) == 1 and "events" in v[0]

    def test_star_import_flagged(self, synthetic_apps):
        v = gate._scan_source("monitor", "m.py", "from backend.src.apps.beta import *\n")
        assert len(v) == 1

    def test_bare_package_import_flagged(self, synthetic_apps):
        assert gate._scan_source("monitor", "m.py", "import backend.src.apps.alpha\n")
        assert gate._scan_source("monitor", "m.py", "import backend.src.apps.beta\n") == []

    def test_allowlist_still_exempts(self):
        """补强后 ALLOWLIST 语义不变（真实代码树）：backtest → backtrader_engine 仍豁免。"""
        src = "from backend.src.apps.backtrader_engine import BacktraderEngine\n"
        assert gate._scan_source("backtest", "x.py", src) == []
        # 未豁免的源 app 引同一目标 → 必须被抓（证明判定真的在工作）
        assert gate._scan_source("monitor", "x.py", src)


class TestRealTreeCoverage:
    """真实代码树：B08b 洞已闭合 + 扫描覆盖非零。"""

    def test_b08b_hole_closed_on_real_data(self):
        """backtrader_engine 的顶层符号（engine/strategies 再导出）现在判违规。"""
        assert gate._classify_symbol_import("backtrader_engine", ["BacktraderEngine"])
        assert gate._classify_symbol_import("backtrader_engine", ["get_strategy_list"])
        assert gate._classify_symbol_import("backtrader_engine", ["create_data_feed"])

    def test_allowlisted_pair_unchanged(self):
        """真实树上 5 处存量顶层 import 全部在 ALLOWLIST 边上，扫描输出不含它们。"""
        v = gate.check_cross_context_persistence()
        leaked = [x for x in v if "backtest → backtrader_engine" in x and "再导出" in x]
        assert not leaked, f"ALLOWLIST 豁免被破坏：{leaked}"

    def test_real_scan_count_above_floor(self):
        """B08a 哨兵：真实树 cross-app import 正则仍能匹配真实 import 风格。

        历史教训（B08a）：跨 app 判据只匹配 import 路径首段，DDD 迁移后首段恒为
        业务子目录名 ⇒ 116 条跨 app 引用、规则覆盖 0 条，"门禁绿灯 ≠ 合规"。
        这里锁死"正则仍覆盖真实 import 风格"：统计真实树上被 ``_CROSS_IMPORT`` 正则
        命中的 cross-app import 行数。违规数可因合规而合法归零，但 raw 匹配数不会
        凭空消失；一旦骤降即说明正则与真实 import 风格脱节，须 Review。
        """
        raw = 0
        for p in gate.iter_py(gate.APPS_DIR):
            try:
                src = p.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            for m in gate._CROSS_IMPORT.finditer(src):
                owner = p.relative_to(gate.APPS_DIR).as_posix().split("/")[0]
                if m.group(1) != owner:
                    raw += 1
        assert raw >= CROSS_APP_RAW_FLOOR, (
            f"真实树 cross-app import 仅命中 {raw} 处（地板 {CROSS_APP_RAW_FLOOR}）："
            "正则可能已与真实 import 风格脱节（B08a 签名），先 Review 再下调地板"
        )
