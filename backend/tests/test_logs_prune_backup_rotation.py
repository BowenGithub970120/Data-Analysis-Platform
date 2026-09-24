"""``prune_logs.py`` 备份轮转的安全边界（2026-09-24）。

为什么单独立测：这是**删除文件**的操作，而且跑在「每周自动执行」的定时任务路径上。
边界写错＝静默吃掉用户的备份，且不会有任何报错。所以这里逐条锁死
「什么会删」与「什么绝不能碰」。
"""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from prune_logs import BACKUP_PREFIX, prune_backups  # noqa: E402


def _mk_backup(root: Path, name: str) -> Path:
    """造一个「像备份」的目录（含 logs.db 文件）。"""
    d = root / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "logs.db").write_bytes(b"fake-db")
    return d


def _names(root: Path) -> set[str]:
    return {p.name for p in root.iterdir()}


class TestPruneBackups:
    def test_keeps_only_latest_n(self, tmp_path):
        names = [f"{BACKUP_PREFIX}2026092{i}_000000" for i in range(1, 6)]
        for n in names:
            _mk_backup(tmp_path, n)

        removed = prune_backups(tmp_path, keep=3)

        assert sorted(p.name for p in removed) == names[:2]
        assert _names(tmp_path) == set(names[2:])

    def test_never_touches_other_prefixes(self, tmp_path):
        """``logs_shrink_*`` / ``manual_*`` / 用户自有备份一律不碰 —— 哪怕数量超标。"""
        untouched = (
            "logs_shrink_20260924_000000",
            "manual_logs_prune_20260924_2035",
            "my_own_backup",
        )
        for n in untouched:
            _mk_backup(tmp_path, n)
        for i in range(1, 6):
            _mk_backup(tmp_path, f"{BACKUP_PREFIX}2026092{i}_000000")

        prune_backups(tmp_path, keep=1)

        assert set(untouched) <= _names(tmp_path)

    def test_ignores_files_not_dirs(self, tmp_path):
        stray = tmp_path / f"{BACKUP_PREFIX}stray.txt"
        stray.write_text("not a dir", encoding="utf-8")
        _mk_backup(tmp_path, f"{BACKUP_PREFIX}20260924_000000")
        _mk_backup(tmp_path, f"{BACKUP_PREFIX}20260925_000000")

        removed = prune_backups(tmp_path, keep=1)

        assert [p.name for p in removed] == [f"{BACKUP_PREFIX}20260924_000000"]
        assert stray.exists()

    def test_keep_zero_disables_rotation(self, tmp_path):
        for i in range(1, 4):
            _mk_backup(tmp_path, f"{BACKUP_PREFIX}2026092{i}_000000")

        assert prune_backups(tmp_path, keep=0) == []
        assert len(list(tmp_path.iterdir())) == 3

    def test_fewer_than_keep_removes_nothing(self, tmp_path):
        _mk_backup(tmp_path, f"{BACKUP_PREFIX}20260924_000000")

        assert prune_backups(tmp_path, keep=3) == []
        assert len(list(tmp_path.iterdir())) == 1

    def test_missing_dir_is_safe(self, tmp_path):
        assert prune_backups(tmp_path / "does-not-exist", keep=1) == []
