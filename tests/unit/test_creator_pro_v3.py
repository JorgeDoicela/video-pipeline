"""Pruebas unitarias para la Suite Creator Pro v3: tomas repetidas, color/LUT, reframe y talking_head."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from video_pipeline.audio.color import COLOR_PRESETS, build_color_filter
from video_pipeline.audio.takes import detect_repeated_takes
from video_pipeline.integrations.image.reframe import (
    compute_reframe_crop,
    estimate_subject_center_x,
)
from video_pipeline.scenes import StoryboardSpec, load_storyboard, validate_storyboard
from video_pipeline.scenes.auto_storyboard import build_storyboard_from_transcript


def test_detect_repeated_takes_drops_false_start_and_duplicate_take() -> None:
    transcript = {
        "duration": 12.0,
        "segments": [
            {
                "words": [
                    # Toma 1: falsa partida
                    {"word": "Hoy", "start": 0.2, "end": 0.4},
                    {"word": "vamos", "start": 0.45, "end": 0.7},
                    {"word": "a", "start": 0.75, "end": 0.85},
                    # Pausa > 0.45s -> Toma 2: frase completa buena
                    {"word": "Hoy", "start": 1.6, "end": 1.8},
                    {"word": "vamos", "start": 1.85, "end": 2.1},
                    {"word": "a", "start": 2.15, "end": 2.25},
                    {"word": "editar", "start": 2.3, "end": 2.7},
                    {"word": "en", "start": 2.75, "end": 2.9},
                    {"word": "local.", "start": 2.95, "end": 3.4},
                    # Toma 3: repetida completa (error)
                    {"word": "Sin", "start": 4.2, "end": 4.4},
                    {"word": "abrir", "start": 4.45, "end": 4.8},
                    {"word": "editores", "start": 4.85, "end": 5.3},
                    {"word": "manuales.", "start": 5.35, "end": 5.9},
                    # Toma 4: repetición final buena
                    {"word": "Sin", "start": 6.8, "end": 7.0},
                    {"word": "abrir", "start": 7.05, "end": 7.4},
                    {"word": "editores", "start": 7.45, "end": 7.9},
                    {"word": "manuales.", "start": 7.95, "end": 8.5},
                ]
            }
        ],
    }

    res = detect_repeated_takes(transcript)
    assert len(res.dropped_takes) == 2
    assert res.dropped_takes[0].reason == "false_start_prefix"
    assert res.dropped_takes[1].reason == "repeated_take"
    assert len(res.keep_intervals) == 2
    # Conserva toma 2 (~1.6..3.4) y toma 4 (~6.8..8.5)
    assert res.keep_intervals[0][0] == pytest.approx(1.52, abs=0.05)
    assert res.keep_intervals[1][0] == pytest.approx(6.72, abs=0.05)


def test_detect_repeated_takes_zero_false_positives_on_distinct_sentences() -> None:
    transcript = {
        "duration": 8.0,
        "segments": [
            {
                "words": [
                    {"word": "Primero", "start": 0.2, "end": 0.6},
                    {"word": "grabamos", "start": 0.65, "end": 1.1},
                    {"word": "el", "start": 1.15, "end": 1.3},
                    {"word": "video.", "start": 1.35, "end": 1.8},
                    {"word": "Luego", "start": 2.6, "end": 3.0},
                    {"word": "aplicamos", "start": 3.05, "end": 3.6},
                    {"word": "subtítulos", "start": 3.65, "end": 4.2},
                    {"word": "limpios.", "start": 4.25, "end": 4.8},
                ]
            }
        ],
    }
    res = detect_repeated_takes(transcript)
    assert res.dropped_takes == []
    assert res.keep_intervals == [(0.0, 8.0)]


def test_color_filter_presets_and_cube_lut_validation(tmp_path: Path) -> None:
    for preset in COLOR_PRESETS:
        vf = build_color_filter(preset=preset)
        assert "eq=" in vf

    lut_file = tmp_path / "studio.cube"
    lut_file.write_text("TITLE Test\nLUT_3D_SIZE 2\n", encoding="utf-8")
    vf_both = build_color_filter(preset="warm_editorial", lut_path=lut_file)
    assert "colorbalance=" in vf_both
    assert "lut3d=file='" in vf_both

    quoted_lut = tmp_path / "jorge's_look.cube"
    quoted_lut.write_text("TITLE Test\nLUT_3D_SIZE 2\n", encoding="utf-8")
    vf_quoted = build_color_filter(lut_path=quoted_lut)
    assert "jorge'\\''s_look.cube" in vf_quoted

    with pytest.raises(ValueError, match="Preset de color desconocido"):
        build_color_filter(preset="invalid_look")
    with pytest.raises(ValueError, match="extensión '.cube'"):
        bad_lut = tmp_path / "look.txt"
        bad_lut.write_text("x", encoding="utf-8")
        build_color_filter(lut_path=bad_lut)


def test_reframe_crop_geometry_and_skin_center_detection() -> None:
    # 1920x1080 -> 9:16 centrado a la derecha (focus_x = 0.78)
    cx, cy, cw, ch = compute_reframe_crop(1920, 1080, target_ratio=(9, 16), focus_x_norm=0.78)
    assert cy == 0
    assert ch == 1080
    assert cw == 608
    assert cw % 2 == 0 and cx % 2 == 0
    assert cx > 900
    assert cx + cw <= 1920

    # Imagen sintética con bloque de tono de piel en el lado derecho (x ~ 0.75)
    arr = np.full((180, 320, 3), 24, dtype=np.uint8)
    arr[30:90, 215:265] = [215, 165, 130]
    img = Image.fromarray(arr, mode="RGB")
    est_x = estimate_subject_center_x(img, method="skin")
    assert est_x is not None
    assert 0.68 <= est_x <= 0.82


def test_reframe_rembg_method_uses_internal_onnx_processor(monkeypatch) -> None:
    arr = np.full((120, 200, 3), 18, dtype=np.uint8)
    img = Image.fromarray(arr, mode="RGB")

    def fake_onnx_mask(pil_img, model_name="isnet-general-use"):
        # compute_alpha_mask_onnx devuelve float32 normalizado en [0.0, 1.0]
        mask = np.zeros((pil_img.height, pil_img.width), dtype=np.float32)
        mask[10:70, 30:70] = 1.0  # sujeto centrado en x ~ 50 / 200 = 0.25
        return mask

    monkeypatch.setattr(
        "video_pipeline.integrations.image.reframe.compute_alpha_mask_onnx",
        fake_onnx_mask,
    )
    est_x = estimate_subject_center_x(img, method="rembg")
    assert est_x is not None
    assert 0.22 <= est_x <= 0.28


def test_detect_repeated_takes_catches_zero_pause_inline_restart() -> None:
    transcript = {
        "duration": 6.0,
        "segments": [
            {
                "words": [
                    {"word": "Este", "start": 0.0, "end": 0.3},
                    {"word": "reel", "start": 0.3, "end": 0.6},
                    {"word": "lo", "start": 0.6, "end": 0.8},
                    {"word": "editó", "start": 0.8, "end": 1.1},
                    # Reinicio inmediato (0.02s de pausa) sin silencio largo
                    {"word": "Este", "start": 1.12, "end": 1.4},
                    {"word": "reel", "start": 1.4, "end": 1.7},
                    {"word": "lo", "start": 1.7, "end": 1.9},
                    {"word": "editó", "start": 1.9, "end": 2.2},
                    {"word": "Claude.", "start": 2.2, "end": 2.7},
                ]
            }
        ],
    }
    res = detect_repeated_takes(transcript)
    assert len(res.dropped_takes) == 1
    assert res.dropped_takes[0].reason == "false_start_prefix"
    assert res.keep_intervals[0][0] == pytest.approx(1.04, abs=0.05)


def test_auto_storyboard_talking_head_mode_validates_cleanly(tmp_path: Path) -> None:
    import json

    transcript = {
        "duration": 15.0,
        "segments": [
            {"start": 0.0, "end": 3.5, "text": "Hoy te muestro cómo edito mis videos."},
            {"start": 3.6, "end": 7.5, "text": "Uso Claude Code y una terminal local."},
            {"start": 7.6, "end": 11.2, "text": "Esto ahorra 80% de tiempo cada semana."},
            {"start": 11.3, "end": 15.0, "text": "Pruébalo en tu próximo reel vertical."},
        ],
    }
    raw_sb = build_storyboard_from_transcript(
        transcript,
        title="Creator Demo",
        aspect_ratio="9:16",
        mode="talking_head",
    )
    assert raw_sb["presentation"] == "full_bleed"
    assert raw_sb["caption_position"] == "bottom"
    assert len(raw_sb["scenes"]) == 4
    assert all(sc["component"] == "video_clip" for sc in raw_sb["scenes"])
    assert all(sc["props"]["sync_to_scene"] is True for sc in raw_sb["scenes"])
    assert raw_sb["scenes"][0]["props"]["layout_mode"] == "full"
    assert raw_sb["scenes"][1]["props"]["panel_mode"] == "terminal"
    assert any(ov["type"] == "counter_hud" for ov in raw_sb["scenes"][2].get("overlays", []))

    sb_path = tmp_path / "storyboard.json"
    sb_path.write_text(json.dumps(raw_sb, indent=2), encoding="utf-8")
    spec: StoryboardSpec = load_storyboard(sb_path)
    report = validate_storyboard(spec)
    assert report.valid
