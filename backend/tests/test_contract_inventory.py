"""C15：契约清单 --check 漂移校验测试。

直接加载 scripts/contract_inventory.py 模块（绕过 import 路径问题），
覆盖：
  - build_inventory 能列出所有 app 与暴露面统计
  - 基线一致时 --check 返回 0
  - 暴露面漂移（改 app.yaml）时 --check 返回 1 并打印 DRIFT
  - 基线缺失时 --check 返回 1
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
_spec = importlib.util.spec_from_file_location("contract_inventory", SCRIPTS_DIR / "contract_inventory.py")
ci = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ci)


def _make_apps(tmp_path: Path) -> Path:
    apps = tmp_path / "apps"
    (apps / "app_a").mkdir(parents=True)
    (apps / "app_a" / "app.yaml").write_text(
        "app: app_a\nrouters:\n  - a.health\n  - a.metrics\nskip:\n  - a.internal\n",
        encoding="utf-8",
    )
    (apps / "app_b").mkdir(parents=True)
    (apps / "app_b" / "app.yaml").write_text(
        "app: app_b\nrouters:\n  - b.crud\n",
        encoding="utf-8",
    )
    return apps


def test_build_inventory_lists_all_apps(tmp_path: Path) -> None:
    apps = _make_apps(tmp_path)
    text = ci.build_inventory(apps)
    assert "app_a" in text and "app_b" in text
    assert "### app_a" in text and "### app_b" in text
    # 共 2 个 app，3 个 router 模块，1 个显式 skip
    assert "共 2 个 app" in text
    assert "3 个 router" in text
    assert "1 个显式 skip" in text


def test_check_passes_when_baseline_matches(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    apps = _make_apps(tmp_path)
    baseline = tmp_path / "baseline.md"
    # 先生成基线
    assert ci.main(["--out", str(baseline), "--apps-dir", str(apps)]) == 0
    capsys.readouterr()  # 清掉生成阶段的输出
    # 再 --check 应稳定通过
    assert ci.main(["--check", "--out", str(baseline), "--apps-dir", str(apps)]) == 0
    assert "OK" in capsys.readouterr().out


def test_check_fails_on_drift(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    apps = _make_apps(tmp_path)
    baseline = tmp_path / "baseline.md"
    assert ci.main(["--out", str(baseline), "--apps-dir", str(apps)]) == 0
    capsys.readouterr()
    # 暴露面漂移：app_a 新增一个 router
    (apps / "app_a" / "app.yaml").write_text(
        "app: app_a\nrouters:\n  - a.health\n  - a.metrics\n  - a.new\nskip:\n  - a.internal\n",
        encoding="utf-8",
    )
    rc = ci.main(["--check", "--out", str(baseline), "--apps-dir", str(apps)])
    assert rc == 1
    assert "DRIFT" in capsys.readouterr().err


def test_check_fails_when_baseline_missing(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    apps = _make_apps(tmp_path)
    missing = tmp_path / "does_not_exist.md"
    rc = ci.main(["--check", "--out", str(missing), "--apps-dir", str(apps)])
    assert rc == 1
    assert "基线缺失" in capsys.readouterr().err
