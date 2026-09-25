"""
回归测试：beeftochina 爬虫 ChromeDriver 版本匹配修复

被修复的 Bug：
    _create_driver_with_cached_chromedriver 原本在缓存目录里始终取"最新"
    chromedriver（149），不管浏览器主版本（151），导致
    SessionNotCreatedException: This version of ChromeDriver only supports
    Chrome version 149 / Current browser version is 151.0.7922.76。

修复要点：
    1) _detect_chrome_major_version(chrome_path): 探测本机 Chrome 主版本号。
       策略1：读 Windows 注册表 BLBeacon/version；策略2：退化为
       chrome.exe --version（10s 超时 + CREATE_NO_WINDOW）；失败返回 None。
    2) _create_driver_with_cached_chromedriver(options): 按 Chrome 主版本
       在缓存目录中只选主版本号 == chrome_major 的最新 chromedriver；
       缓存未命中 -> 回退 webdriver.Chrome(options=options)（Selenium Manager
       自动下载匹配版本）。用 exe.exists() 跳过损坏/缺 exe 的缓存文件夹。

测试策略（零网络 / 零真实浏览器会话依赖）：
    - 真实探测用例只命中注册表 / 本地 chrome.exe --version，不联网、不启动会话。
    - 缓存匹配 / 回退 / 损坏跳过用例：mock 本地缓存目录 + mock webdriver.Chrome，
      仅验证"选了哪个路径 / 是否回退到 webdriver.Chrome"的控制流。
"""

import os
import sys
import tempfile
from contextlib import ExitStack, contextmanager
from pathlib import Path as _RealPath
from types import SimpleNamespace
from unittest import mock

import pytest

# 将 crawler.py 所在目录加入 sys.path，使 `import crawler` 稳定可用。
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_BEEF_DIR = os.path.dirname(_THIS_DIR)  # .../crawlers/beeftochina
if _BEEF_DIR not in sys.path:
    sys.path.insert(0, _BEEF_DIR)

import crawler as crawler_mod  # noqa: E402
from crawler import BeefToChinaCrawler  # noqa: E402

# --------------------------------------------------------------------------- #
# 测试辅助
# --------------------------------------------------------------------------- #
REAL_CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"


def make_inst():
    """构造一个不经过 __init__（避免建库/联网）的裸实例，仅用于调用目标方法。"""
    return BeefToChinaCrawler.__new__(BeefToChinaCrawler)


def make_options(binary_location=None):
    """构造一个最小 Options 替身，仅需提供 binary_location 属性。"""
    return SimpleNamespace(binary_location=binary_location)


def build_cache(tmp_root, structure):
    """在 tmp_root/.cache/selenium/chromedriver/win64 下构建缓存目录树。

    structure: list of (版本目录名, 是否包含 chromedriver.exe)
    返回缓存根目录路径（_RealPath）。
    """
    cache = _RealPath(tmp_root) / ".cache" / "selenium" / "chromedriver" / "win64"
    cache.mkdir(parents=True, exist_ok=True)
    for name, has_exe in structure:
        d = cache / name
        d.mkdir(parents=True, exist_ok=True)
        if has_exe:
            (d / "chromedriver.exe").write_bytes(b"MZ")  # 伪 exe，仅用于 exists() 判定
    return cache


@contextmanager
def patch_webdriver_and_home(td, chrome_major):
    """组合三个 patch 的上下文管理器：

    - 用 mock 替换 crawler.webdriver（避免真实启动浏览器会话 / 联网下载）。
    - 将 pathlib.Path.home 指向 td，使缓存目录落在临时目录内。
    - 将 _detect_chrome_major_version 直接返回 chrome_major（默认 151）。

    yield 的是被 mock 替换后的 crawler.webdriver（MagicMock）。
    """
    with ExitStack() as stack:
        mwd = stack.enter_context(mock.patch.object(crawler_mod, "webdriver"))
        stack.enter_context(mock.patch("pathlib.Path.home", return_value=_RealPath(td)))
        stack.enter_context(
            mock.patch.object(
                BeefToChinaCrawler,
                "_detect_chrome_major_version",
                return_value=chrome_major,
            )
        )
        yield mwd


def selected_path_from(result_mock):
    """从 webdriver.Chrome 的 mock 调用中提取被选中的 chromedriver 路径。

    命中缓存时调用 webdriver.Chrome(service=..., options=...)，Service.path 即路径；
    回退 Selenium Manager 时调用 webdriver.Chrome(options=...)，无 service。
    """
    kwargs = result_mock.Chrome.call_args.kwargs
    service = kwargs.get("service")
    if service is None:
        return None
    return getattr(service, "path", None)


# --------------------------------------------------------------------------- #
# 1) _detect_chrome_major_version
# --------------------------------------------------------------------------- #
class TestDetectChromeMajorVersion:
    def test_real_chrome_path_returns_major_version(self):
        """真实 Chrome 路径应探测到一个合理的主版本号（命中注册表或本地 chrome.exe）。

        该用例为真实调用（不 mock），但只读取注册表 / 本地进程版本号，
        不联网、不启动浏览器会话。

        ⚠️ 断言必须写成**不变量**，不能写死具体版本号：
        原实现写的是 `assert major == 151`（本机当时是 Chrome 151），
        本机 Chrome 升到 153 后该用例立刻变成假失败（2026-09-26 实测 assert 153 == 151）。
        这类"与机器环境耦合的断言"会在每次 Chrome 自动更新后变红，
        而红灯与代码质量无关 —— 属于典型的脆断言。
        现在只断言"探测出来的是个合理的主版本号"，并在失败信息里带上实际值。
        """
        inst = make_inst()
        major = inst._detect_chrome_major_version(REAL_CHROME)
        assert major is not None, "应能从注册表或本地 chrome.exe 探测到主版本号"
        assert isinstance(major, int), f"主版本号应为 int，实际 {type(major).__name__}"
        assert 100 <= major <= 999, f"主版本号应在 100..999 之间，实际 {major}"

    def test_fault_tolerance_returns_none_when_all_strategies_fail(self):
        """容错：当注册表与 chrome.exe 两种策略都失败时返回 None。

        说明：函数采用"注册表优先"策略，注册表探测与 chrome_path 参数无关，
        因此在装有 Chrome 的机器上，即便传入不存在的 chrome_path，注册表仍会
        返回真实主版本号（151）。要触发 None 分支，必须令注册表探测失败，
        且 chrome_path 不存在（从而跳过 chrome.exe --version 策略）。
        """
        inst = make_inst()
        with mock.patch("winreg.OpenKey", side_effect=OSError("registry unavailable")):
            major = inst._detect_chrome_major_version(r"C:\nope\chrome.exe")
        assert major is None

    def test_returns_none_for_missing_path_when_registry_unavailable(self):
        """等价覆盖：注册表不可用 + 不存在的 chrome_path -> None（明确断言）。"""
        inst = make_inst()
        with mock.patch("winreg.OpenKey", side_effect=OSError("no reg")):
            assert inst._detect_chrome_major_version(r"C:\missing\chrome.exe") is None


# --------------------------------------------------------------------------- #
# 2) _create_driver_with_cached_chromedriver —— 缓存匹配 / 回退 / 损坏跳过
# --------------------------------------------------------------------------- #
class TestCreateDriverWithCachedChromedriver:
    @pytest.fixture(autouse=True)
    def _require_selenium(self):
        """本类用例要 mock `webdriver.Chrome` 来验证"选哪个路径 / 是否回退"的控制流，
        因此需要 selenium 可导入。环境未装 selenium 时跳过（SKIP 而非 FAIL）：
        被测的生产逻辑本身不依赖 selenium 在该环境可用，报 FAIL 是环境问题伪装成代码问题。
        """
        pytest.importorskip("selenium", reason="控制流用例需要 mock webdriver.Chrome")

    def test_cache_hit_selects_matching_major_version_only(self):
        """Chrome 主版本=151 时，只选 151 的缓存，绝不强行用 149 或 150。"""
        inst = make_inst()
        with tempfile.TemporaryDirectory() as td:
            build_cache(
                td,
                [
                    ("149.0.1.0", True),
                    ("150.0.1.0", True),
                    ("151.0.2.0", True),
                ],
            )
            opts = make_options(binary_location=REAL_CHROME)
            with patch_webdriver_and_home(td, chrome_major=151) as mwd:
                inst._create_driver_with_cached_chromedriver(opts)

            assert mwd.Chrome.called, "应调用 webdriver.Chrome"
            sel = selected_path_from(mwd)
            assert sel is not None, "应命中缓存 chromedriver（携带 service）"
            assert "151" in sel, f"应选 151 缓存，实际: {sel}"
            assert "149" not in sel, f"BUG：绝不能使用 chromedriver 149，实际: {sel}"
            assert "150" not in sel, f"BUG：不应使用 chromedriver 150，实际: {sel}"

    def test_cache_miss_falls_back_to_selenium_manager(self):
        """缓存中只有 149/150，Chrome 主版本=151，缓存未命中 -> 回退 Selenium Manager。"""
        inst = make_inst()
        with tempfile.TemporaryDirectory() as td:
            build_cache(
                td,
                [
                    ("149.0.1.0", True),
                    ("150.0.1.0", True),
                ],
            )
            opts = make_options(binary_location=REAL_CHROME)
            with patch_webdriver_and_home(td, chrome_major=151) as mwd:
                inst._create_driver_with_cached_chromedriver(opts)

            assert mwd.Chrome.called
            kwargs = mwd.Chrome.call_args.kwargs
            # 回退路径为 webdriver.Chrome(options=options)，不带 service
            assert "service" not in kwargs, "缓存未命中必须回退到 webdriver.Chrome(options=options)"
            assert kwargs.get("options") is opts

    def test_corrupted_cache_folder_skipped(self):
        """损坏缓存（缺 chromedriver.exe）应被 exe.exists() 跳过，不影响命中 151。"""
        inst = make_inst()
        with tempfile.TemporaryDirectory() as td:
            build_cache(
                td,
                [
                    ("149.0.1.0", True),
                    ("150.0.1.0", False),  # 损坏：无 chromedriver.exe
                    ("151.0.2.0", True),
                ],
            )
            opts = make_options(binary_location=REAL_CHROME)
            with patch_webdriver_and_home(td, chrome_major=151) as mwd:
                inst._create_driver_with_cached_chromedriver(opts)

            assert mwd.Chrome.called
            sel = selected_path_from(mwd)
            assert sel is not None, "应命中缓存 chromedriver"
            assert "151" in sel, f"应选 151 缓存，实际: {sel}"
            assert "149" not in sel, f"BUG：绝不能使用 chromedriver 149，实际: {sel}"
            assert "150" not in sel, "损坏的 150.0.1.0 应被 exe.exists() 跳过"

    def test_newest_matching_major_version_selected(self):
        """同一主版本存在多个小版本时，应选"最新"的那个（151.0.3.0）。"""
        inst = make_inst()
        with tempfile.TemporaryDirectory() as td:
            build_cache(
                td,
                [
                    ("151.0.1.0", True),
                    ("151.0.3.0", True),
                    ("151.0.2.0", True),
                    ("149.0.1.0", True),
                ],
            )
            opts = make_options(binary_location=REAL_CHROME)
            with patch_webdriver_and_home(td, chrome_major=151) as mwd:
                inst._create_driver_with_cached_chromedriver(opts)

            sel = selected_path_from(mwd)
            assert sel is not None
            assert "151.0.3.0" in sel, f"应选最新 151.0.3.0，实际: {sel}"
            assert "149" not in sel

    def test_detect_returns_none_falls_back_to_selenium_manager(self):
        """无法探测 Chrome 版本（detect=None）时，应回退 Selenium Manager。"""
        inst = make_inst()
        with tempfile.TemporaryDirectory() as td:
            build_cache(td, [("149.0.1.0", True)])
            opts = make_options(binary_location=REAL_CHROME)
            with patch_webdriver_and_home(td, chrome_major=None) as mwd:
                inst._create_driver_with_cached_chromedriver(opts)

            assert mwd.Chrome.called
            kwargs = mwd.Chrome.call_args.kwargs
            assert "service" not in kwargs, "detect=None 必须回退到 webdriver.Chrome(options=options)"
            assert kwargs.get("options") is opts

    def test_never_uses_wrong_major_when_only_lower_present(self):
        """仅存在 149 缓存且 Chrome=151 时，绝不能强行用 149，必须回退。"""
        inst = make_inst()
        with tempfile.TemporaryDirectory() as td:
            build_cache(td, [("149.0.0.0", True)])
            opts = make_options(binary_location=REAL_CHROME)
            with patch_webdriver_and_home(td, chrome_major=151) as mwd:
                inst._create_driver_with_cached_chromedriver(opts)

            kwargs = mwd.Chrome.call_args.kwargs
            assert "service" not in kwargs, "主版本不匹配必须回退，不得强行使用 149"
            # 进一步确认 webdriver.Chrome 收到的 options 就是传入的 options
            assert kwargs.get("options") is opts
