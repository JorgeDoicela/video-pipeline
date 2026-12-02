"""Pruebas unitarias para el generador de hojas de contacto (`preview-sheet`)."""

from __future__ import annotations

from pathlib import Path

import pytest

from video_pipeline.export.preview import (
    build_preview_sheet_command,
    compute_default_timestamps,
    generate_preview_sheet,
    parse_times_argument,
    resolve_project_video,
)


def test_compute_default_timestamps() -> None:
    times = compute_default_timestamps(20.0, count=4)
    assert len(times) == 4
    assert times[0] == pytest.approx(2.0, abs=0.05)
    assert times[-1] == pytest.approx(17.6, abs=0.05)
    assert times == sorted(times)


def test_parse_times_argument_valid_and_invalid() -> None:
    assert parse_times_argument("1.5, 4, 9.25") == [1.5, 4.0, 9.25]
    with pytest.raises(ValueError):
        parse_times_argument("-1, 2")
    with pytest.raises(ValueError):
        parse_times_argument(" , ")


def test_build_preview_sheet_command_uses_fast_seek_and_tile(tmp_path: Path) -> None:
    video = tmp_path / "video_demo.mp4"
    out = tmp_path / "preview_sheet.jpg"
    cmd, grid = build_preview_sheet_command(
        "ffmpeg", video, out, [1.0, 5.0, 9.0, 13.0], cols=2, width=1280
    )
    assert grid == "2x2"
    assert cmd.count("-ss") == 4
    assert cmd.count("-i") == 4
    fc_idx = cmd.index("-filter_complex")
    fc = cmd[fc_idx + 1]
    assert "trim=end_frame=1" in fc
    assert "tile=2x2" in fc
    assert "concat=n=4:v=1:a=0" in fc
    assert str(out) == cmd[-1]


def test_resolve_project_video_prefers_canonical_name(tmp_path: Path) -> None:
    proj = tmp_path / "mi-video"
    proj.mkdir()
    (proj / "a_other.mp4").write_bytes(b"fake")
    canonical = proj / "video_mi-video.mp4"
    canonical.write_bytes(b"fake")
    assert resolve_project_video(proj) == canonical


def test_generate_preview_sheet_with_real_template_fixture(tmp_path: Path) -> None:
    from video_pipeline.domain.runtime import REPO_ROOT

    fixture_video = REPO_ROOT / "templates" / "talking_head_16_9" / "cut.mp4"
    out_img = tmp_path / "sheet.jpg"
    res = generate_preview_sheet(
        tmp_path,
        video_path=fixture_video,
        output_path=out_img,
        times=[0.05, 0.15, 0.25, 0.35],
        cols=2,
        width=960,
    )
    assert res.output_path == out_img
    assert out_img.is_file()
    assert out_img.stat().st_size > 1000
    assert res.grid == "2x2"
