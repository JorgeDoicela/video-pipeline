"""Pruebas unitarias e integración local para el motor de rotoscopia (`video_matting.py`)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from video_pipeline.domain.runtime import resolve_ffmpeg
from video_pipeline.integrations.image import (
    VideoMatteConfig,
    compute_matte_cache_key,
    compute_output_dimensions,
    matte_video_clip,
    probe_video_stream,
    smooth_temporal_mask,
)


def _create_synthetic_chroma_mp4(
    dest: Path, *, width: int = 160, height: int = 120, fps: int = 10, duration: float = 0.5
) -> Path:
    """Genera un MP4 sintético con fondo verde (#00ff00) y sujeto rojo (#e11d48) centrado."""
    ffmpeg = resolve_ffmpeg()
    frames = max(2, int(round(fps * duration)))
    frame = np.zeros((height, width, 3), dtype=np.uint8)
    frame[:, :] = (0, 255, 0)
    frame[height // 4 : (3 * height) // 4, width // 4 : (3 * width) // 4] = (225, 29, 72)
    raw = frame.tobytes() * frames

    cmd = [
        ffmpeg,
        "-y",
        "-v",
        "error",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{width}x{height}",
        "-r",
        str(fps),
        "-i",
        "pipe:0",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        str(dest),
    ]
    subprocess.run(cmd, input=raw, check=True)
    return dest


def test_video_matte_config_validation() -> None:
    VideoMatteConfig().validate()

    with pytest.raises(ValueError, match="start"):
        VideoMatteConfig(start=-0.5).validate()
    with pytest.raises(ValueError, match="duration"):
        VideoMatteConfig(duration=0.0).validate()
    with pytest.raises(ValueError, match="fps"):
        VideoMatteConfig(fps=-10.0).validate()
    with pytest.raises(ValueError, match="max_width"):
        VideoMatteConfig(max_width=8).validate()
    with pytest.raises(ValueError, match="method"):
        VideoMatteConfig(method="invalid").validate()  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="model_name"):
        VideoMatteConfig(method="ai", model_name="unknown-net").validate()
    with pytest.raises(ValueError, match="temporal_smooth"):
        VideoMatteConfig(temporal_smooth=0.99).validate()
    with pytest.raises(ValueError, match="motion_gate"):
        VideoMatteConfig(motion_gate=0.01).validate()
    with pytest.raises(ValueError, match="edge_feather"):
        VideoMatteConfig(edge_feather=-1.0).validate()
    with pytest.raises(ValueError, match="codec"):
        VideoMatteConfig(codec="h264").validate()  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="crf"):
        VideoMatteConfig(crf=80).validate()


def test_compute_output_dimensions_always_even() -> None:
    assert compute_output_dimensions(1080, 1920) == (1080, 1920)
    assert compute_output_dimensions(1081, 1921) == (1080, 1920)
    w, h = compute_output_dimensions(1920, 1080, max_width=721)
    assert w == 720
    assert h % 2 == 0
    assert abs((w / h) - (16 / 9)) < 0.02


def test_smooth_temporal_mask_stabilizes_and_prevents_ghosting() -> None:
    prev = np.zeros((4, 4), dtype=np.float32)
    prev[:, :2] = 0.80  # zona estable con ligero ruido
    prev[:, 2:] = 0.00  # zona que sufrirá movimiento brusco

    raw = np.zeros((4, 4), dtype=np.float32)
    raw[:, :2] = 0.90  # delta = 0.10 (< motion_gate=0.35 -> suavizado activo)
    raw[:, 2:] = 1.00  # delta = 1.00 (>= motion_gate=0.35 -> cero ghosting)

    out = smooth_temporal_mask(raw, prev, temporal_smooth=0.5, motion_gate=0.35)
    assert out.dtype == np.float32
    # Zona estable suavizada entre 0.80 y 0.90
    assert 0.80 < float(out[0, 0]) < 0.90
    # Zona de movimiento rápido responde al instante sin estela fantasma
    assert float(out[0, 3]) == pytest.approx(1.0, abs=1e-5)


def test_matte_video_clip_end_to_end_vp9_alpha_and_cache(tmp_path: Path) -> None:
    src = _create_synthetic_chroma_mp4(tmp_path / "chroma.mp4")
    info = probe_video_stream(src)
    assert info.width == 160
    assert info.height == 120
    assert info.fps == pytest.approx(10.0, rel=0.1)

    out_webm = tmp_path / "subject_alpha.webm"
    cfg = VideoMatteConfig(
        start=0.0,
        duration=0.4,
        fps=10.0,
        method="color",
        key_color="#00ff00",
        tolerance=55.0,
        feather=18.0,
        temporal_smooth=0.25,
        edge_feather=0.4,
        codec="vp9",
        crf=28,
    )

    res1 = matte_video_clip(src, out_webm, config=cfg)
    assert res1.cached is False
    assert res1.output_path == out_webm
    assert res1.width == 160
    assert res1.height == 120
    assert res1.frame_count >= 3
    assert out_webm.is_file() and out_webm.stat().st_size > 0

    # Verificar canal alfa real decodificando con libvpx-vp9 (el decoder vp9 nativo de libavcodec
    # ignora alpha_mode=1 en WebM, mientras libvpx-vp9 y Chromium lo decodifican completo).
    ffmpeg = resolve_ffmpeg()
    dec = subprocess.run(
        [
            ffmpeg,
            "-v",
            "error",
            "-c:v",
            "libvpx-vp9",
            "-i",
            str(out_webm),
            "-frames:v",
            "1",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgba",
            "pipe:1",
        ],
        capture_output=True,
        check=True,
    )
    rgba = np.frombuffer(dec.stdout, dtype=np.uint8).reshape((120, 160, 4))
    # Esquina superior izquierda (fondo verde) debe ser transparente
    assert int(rgba[4, 4, 3]) < 25
    # Centro (sujeto rojo) debe ser opaco
    assert int(rgba[60, 80, 3]) > 230

    # Segunda ejecución idéntica debe reutilizar caché SHA-256
    key = compute_matte_cache_key(src, cfg)
    res2 = matte_video_clip(src, out_webm, config=cfg)
    assert res2.cached is True
    assert res2.cache_key == key

    # Con force=True debe regenerar
    res3 = matte_video_clip(src, out_webm, config=cfg, force=True)
    assert res3.cached is False


def test_matte_video_clip_ai_method_with_mocked_onnx(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from video_pipeline.integrations.image import video_matting

    src = _create_synthetic_chroma_mp4(tmp_path / "ai_src.mp4", duration=0.3)
    calls: list[str] = []

    def _fake_onnx_mask(rgb_img, *, model_path=None, model_name="rmbg-1.4", fill_holes=True):
        calls.append(model_name)
        w, h = rgb_img.size
        mask = np.zeros((h, w), dtype=np.float32)
        mask[h // 4 : (3 * h) // 4, w // 4 : (3 * w) // 4] = 1.0
        return mask

    monkeypatch.setattr(video_matting, "compute_alpha_mask_onnx", _fake_onnx_mask)

    out_webm = tmp_path / "ai_matte.webm"
    cfg = VideoMatteConfig(
        duration=0.3,
        fps=10.0,
        method="ai",
        model_name="isnet",
        temporal_smooth=0.2,
    )
    res = matte_video_clip(src, out_webm, config=cfg)
    assert res.cached is False
    assert res.frame_count >= 2
    assert len(calls) == res.frame_count
    assert set(calls) == {"isnet"}
    assert out_webm.is_file()


def test_cli_image_matte_video_dispatches(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from video_pipeline.cli import app
    from video_pipeline.cli.commands import image as cli_image

    captured: dict[str, object] = {}

    def _fake_matte(input_path, output_path, *, config, force=False):
        captured["input"] = input_path
        captured["output"] = output_path
        captured["config"] = config
        captured["force"] = force

    monkeypatch.setattr(app, "ensure_local_venv", lambda: None)
    monkeypatch.setattr(cli_image, "matte_video_clip", _fake_matte)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "video_pipeline",
            "image",
            "matte-video",
            "-i",
            str(tmp_path / "in.mp4"),
            "-o",
            str(tmp_path / "out.webm"),
            "--start",
            "1.5",
            "--duration",
            "2.0",
            "--method",
            "color",
            "--color",
            "#00ff00",
            "--temporal-smooth",
            "0.4",
            "--force",
        ],
    )
    app.main()

    assert captured["input"] == str(tmp_path / "in.mp4")
    assert captured["output"] == str(tmp_path / "out.webm")
    assert captured["force"] is True
    cfg = captured["config"]
    assert isinstance(cfg, VideoMatteConfig)
    assert cfg.start == 1.5
    assert cfg.duration == 2.0
    assert cfg.method == "color"
    assert cfg.key_color == "#00ff00"
    assert cfg.temporal_smooth == 0.4
