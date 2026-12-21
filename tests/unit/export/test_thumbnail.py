"""Pruebas unitarias para el generador local de miniaturas (`export/thumbnail.py`)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from video_pipeline.domain.runtime import resolve_ffmpeg
from video_pipeline.export.thumbnail import generate_thumbnail


def _make_sample_mp4(dest: Path) -> Path:
    frame = np.zeros((180, 320, 3), dtype=np.uint8)
    frame[:, :] = (32, 64, 128)
    frame[40:140, 80:240] = (240, 90, 26)
    subprocess.run(
        [
            resolve_ffmpeg(),
            "-y",
            "-v",
            "error",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            "320x180",
            "-r",
            "10",
            "-i",
            "pipe:0",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(dest),
        ],
        input=frame.tobytes() * 8,
        check=True,
    )
    return dest


def test_generate_thumbnail_16_9_and_9_16(tmp_path: Path) -> None:
    video = _make_sample_mp4(tmp_path / "cut.mp4")

    res_16 = generate_thumbnail(
        tmp_path,
        video_path=video,
        at_seconds=0.1,
        kicker="AGENCIA LOCAL",
        title="VIDEO PROGRAMÁTICO",
        aspect_ratio="16:9",
        theme_slug="editorial_bright",
    )
    assert res_16.output_path.is_file()
    assert (res_16.width, res_16.height) == (1280, 720)
    with Image.open(res_16.output_path) as im:
        assert im.size == (1280, 720)

    res_9 = generate_thumbnail(
        tmp_path,
        video_path=video,
        at_seconds=0.1,
        title="REEL PRO",
        aspect_ratio="9:16",
        theme_slug="dark_violet",
    )
    assert res_9.output_path.is_file()
    assert (res_9.width, res_9.height) == (1080, 1920)


def test_generate_thumbnail_validation(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="aspect_ratio"):
        generate_thumbnail(tmp_path, aspect_ratio="21:9")
    with pytest.raises(ValueError, match="at_seconds"):
        generate_thumbnail(tmp_path, at_seconds=-1.0)
