"""render/tempstore.py 测试：周期清扫的 TTL 语义、命名匹配、删除/刷新。真文件，不 mock。"""
from __future__ import annotations

import os
from datetime import datetime, timedelta

import pytest

from render.tempstore import (
    _scan_and_clean,
    build_temp_path,
    delete,
    is_temp_file,
    touch,
)

_NOW = datetime(2026, 6, 24, 12, 0, 0)
_NAME = "table_20260624_114940_123456.png"


def _make(directory, name: str, age_minutes: float):
    path = directory / name
    path.write_bytes(b"x")
    stamp = (_NOW - timedelta(minutes=age_minutes)).timestamp()
    os.utime(path, (stamp, stamp))
    return path


class TestScanAndClean:
    @pytest.mark.parametrize(
        ("ttl", "age", "deleted"),
        [
            (-1, 10_000, False),  # 永久保留
            (0, 2, True),  # 尽快删除，但最短保留 1 分钟
            (0, 0.5, False),
            (5, 10.3, True),
            (5, 0.3, False),
        ],
    )
    def test_ttl(self, tmp_path, ttl, age, deleted):
        path = _make(tmp_path, _NAME, age)
        _scan_and_clean(str(tmp_path), ttl, _now=_NOW)
        assert path.exists() is not deleted

    def test_skip_non_temp_files(self, tmp_path):
        """非渲染产物文件名跳过，即使很旧。"""
        foreign = _make(tmp_path, "random.txt", 10_000)
        mine = _make(tmp_path, _NAME, 10_000)
        _scan_and_clean(str(tmp_path), 0, _now=_NOW)
        assert foreign.exists()
        assert not mine.exists()


def test_build_temp_path_creates_usable_dir(tmp_path):
    path = build_temp_path(str(tmp_path), "table", ".png")
    assert path.startswith(str(tmp_path / "temp" / "table_"))
    assert path.endswith(".png")
    assert is_temp_file(path)
    with open(path, "wb") as handle:
        handle.write(b"x")


class TestIsTempFile:
    @pytest.mark.parametrize("prefix", ["code", "table", "expr", "html", "mermaid"])
    def test_matches_plugin_patterns(self, prefix):
        assert is_temp_file(f"{prefix}_20260624_114940_123456.png")

    def test_matches_basename_of_full_path(self):
        assert is_temp_file("/data/temp/code_20260624_114940_123456.png")

    @pytest.mark.parametrize(
        "name", ["random.txt", "code_20260624.png", "user_photo.png"]
    )
    def test_rejects_foreign_names(self, name):
        assert not is_temp_file(name)


def test_delete_removes_and_ignores_missing(tmp_path):
    keep = tmp_path / "a.png"
    keep.write_bytes(b"x")
    gone = tmp_path / "b.md"
    gone.write_bytes(b"x")
    delete([str(tmp_path / "missing.png"), str(keep), str(gone)])
    assert not keep.exists()
    assert not gone.exists()


def test_touch_refreshes_mtime_and_ignores_missing(tmp_path):
    path = _make(tmp_path, _NAME, 10_000)
    touch([str(tmp_path / "missing.png"), str(path)])
    assert path.stat().st_mtime > _NOW.timestamp()
