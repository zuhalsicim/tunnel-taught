# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Result files that a stopped run left behind."""
import pytest

from tunnel_taught import records


def test_a_last_line_cut_short_is_taken_off_and_the_rest_is_kept(tmp_path):
    path = tmp_path / "runs.jsonl"
    path.write_bytes(b'{"a": 1}\n{"a": 2}\n{"a": ')
    assert records.read(path) == [{"a": 1}, {"a": 2}]
    assert path.read_bytes() == b'{"a": 1}\n{"a": 2}\n'


def test_a_broken_line_before_others_is_an_error(tmp_path):
    path = tmp_path / "runs.jsonl"
    path.write_bytes(b'{"a": 1}\nWarp 1.20 initialized\n{"a": 2}\n')
    with pytest.raises(ValueError, match="line 2"):
        records.read(path)


def test_no_file_is_no_rows(tmp_path):
    assert records.read(tmp_path / "none.jsonl") == []
