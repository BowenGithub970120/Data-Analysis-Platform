"""``backend_gate.py`` 的**违规身份**契约（回归测试）。

背景（为什么要专门测这个）
------------------------
门禁的基线比较必须用「与行号无关」的身份，否则会出现这种失效链：

    给文件加几行注释 → 旧违规的行号整体下移 → 门禁报"全部都是新增违规"
    → 反正修不完，习惯性 `--write-baseline` → 洗两次基线 → 门禁只剩装饰作用

这不是假说：2026-09-26 给 ``backend/src/db/engine.py`` 加几行注释（D01）时真实触发过，
当时的实现把 ``file:行号`` 直接当身份。同一天 ``architecture_gate.py`` 也修过同款缺陷。

所以这里锁死三件事：
1. 身份与行号无关；
2. 同一文件内重复的同一行**不折叠**（折叠会让存量计数无故下降，看起来像修好了）；
3. 在文件上方插入行后，整个文件的违规身份集合**逐字节不变**（端到端对照）。
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

REPO = Path(__file__).resolve().parents[2]
GATE_PATH = REPO / "backend" / "scripts" / "backend_gate.py"


def _load_gate() -> ModuleType:
    """按文件路径加载门禁脚本（``backend/scripts`` 不是包，不能用普通 import）。"""
    spec = importlib.util.spec_from_file_location("_backend_gate_under_test", GATE_PATH)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


gate = _load_gate()


class TestIdentityIgnoresLineNumber:
    def test_same_code_different_line_same_key(self):
        a = gate.Violation(file="x.py", line=1, code="conn.commit()")
        b = gate.Violation(file="x.py", line=999, code="conn.commit()")
        assert a.key == b.key

    def test_different_code_different_key(self):
        a = gate.Violation(file="x.py", line=1, code="conn.commit()")
        b = gate.Violation(file="x.py", line=1, code="cur.execute('COMMIT')")
        assert a.key != b.key

    def test_different_file_different_key(self):
        a = gate.Violation(file="x.py", line=1, code="conn.commit()")
        b = gate.Violation(file="y.py", line=1, code="conn.commit()")
        assert a.key != b.key

    def test_display_still_has_line_number(self):
        """身份不含行号，但给人看的字符串**必须**还有行号，否则没法定位。"""
        assert str(gate.Violation(file="x.py", line=42, code="conn.commit()")) == "x.py:42"

    @pytest.mark.parametrize("raw", ["    conn.commit()", "conn.commit()  ", "\tconn.commit()\n"])
    def test_whitespace_is_normalized(self, raw):
        """缩进/空白变化不是新违规。"""
        assert gate._norm(raw) == "conn.commit()"


class TestDuplicatesAreNotCollapsed:
    def test_two_identical_lines_keep_two_entries(self):
        entries = [
            gate.Violation(file="x.py", line=10, code="conn.commit()"),
            gate.Violation(file="x.py", line=20, code="conn.commit()"),
        ]
        out = gate._finalize(entries)
        assert len(out) == 2
        assert len({v.key for v in out}) == 2, "同一行内容出现两次必须是两条独立违规"

    def test_occurrence_index_is_stable_under_insertion(self):
        """第三条重要性质：编号按出现顺序，与绝对行号无关。"""
        before = gate._finalize(
            [
                gate.Violation(file="x.py", line=10, code="conn.commit()"),
                gate.Violation(file="x.py", line=30, code="conn.commit()"),
            ]
        )
        after = gate._finalize(
            [
                gate.Violation(file="x.py", line=110, code="conn.commit()"),
                gate.Violation(file="x.py", line=130, code="conn.commit()"),
            ]
        )
        assert [v.key for v in before] == [v.key for v in after]


class TestEndToEndInsertionStability:
    """端到端对照：在违规上方插入行，违规身份集合必须逐字节不变。"""

    CODE = (
        "import sqlite3\n"
        "\n"
        "\n"
        "def f(conn):\n"
        "    conn.execute('SELECT 1')\n"
        "    conn.commit()\n"
        "\n"
        "\n"
        "def g(conn):\n"
        "    conn.commit()\n"
    )

    def _scan(self, tmp_path: Path, mod: ModuleType, text: str):
        mod.REPO = tmp_path
        f = tmp_path / "sample.py"
        f.write_text(text, encoding="utf-8")
        return mod.check_commit([f])

    def test_insertion_at_top_changes_nothing(self, tmp_path, monkeypatch):
        monkeypatch.setattr(gate, "REPO", tmp_path)
        before = self._scan(tmp_path, gate, self.CODE)
        after = self._scan(tmp_path, gate, "# 注释\n# 注释\n# 注释\n" + self.CODE)

        assert len(before) == 2, "样本里应有两条 .commit() 违规"
        assert [v.key for v in before] == [v.key for v in after]
        # 行号确实下移了（证明测的是"行号变了但身份没变"）
        assert [v.line for v in before] != [v.line for v in after]

    def test_new_violation_is_still_detected(self, tmp_path, monkeypatch):
        """别把门禁修成睁眼瞎：真新增的违规必须能被识别。"""
        monkeypatch.setattr(gate, "REPO", tmp_path)
        before = {v.key for v in self._scan(tmp_path, gate, self.CODE)}
        after = self._scan(tmp_path, gate, self.CODE + "\n\ndef h(conn):\n    conn.commit()\n")
        assert {v.key for v in after} - before, "新增的 .commit() 必须产生新身份"
