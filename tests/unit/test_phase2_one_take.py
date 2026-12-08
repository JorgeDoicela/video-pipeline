"""Pruebas unitarias y de scaffold para Fase 2: templates one_take_* y runtime createOneTakeCamera."""

from __future__ import annotations

from pathlib import Path

import pytest

from video_pipeline.audio.mix import load_audio_mix_manifest
from video_pipeline.domain.profiles import AVAILABLE_TEMPLATES
from video_pipeline.domain.runtime import REPO_ROOT
from video_pipeline.pipeline.scaffold import create_project


@pytest.mark.parametrize("template_name", ["one_take_16_9", "one_take_9_16"])
def test_scaffold_one_take_syncs_vendor_and_valid_manifest(
    template_name: str, tmp_path: Path
) -> None:
    assert template_name in AVAILABLE_TEMPLATES

    proj = create_project(
        f"demo-{template_name}",
        template=template_name,
        title="Demo One-Take",
        output_dir=tmp_path,
        record_history=False,
    )

    html_file = proj / "index.html"
    assert html_file.is_file()
    lines = html_file.read_text(encoding="utf-8").splitlines()
    assert len(lines) < 200, "index.html debe mantenerse modular y compacto (<200 líneas)"
    assert "createOneTakeCamera" in html_file.read_text(encoding="utf-8")

    # Vendor offline sincronizado automáticamente
    assert (proj / "assets" / "vendor" / "gsap.min.js").is_file()
    assert (proj / "assets" / "vendor" / "pipeline-camera.js").is_file()

    # Hojas CSS modulares
    assert (proj / "styles" / "design.css").is_file()
    assert (proj / "styles" / "one-take.css").is_file()

    # Manifiesto de mezcla declarativa válido
    manifest = load_audio_mix_manifest(proj / "audio_mix.json")
    assert manifest.duration == pytest.approx(12.0)
    assert manifest.music is not None
    assert len(manifest.sfx) >= 1


def test_pipeline_camera_runtime_exposes_one_take_api() -> None:
    cam_js = (
        REPO_ROOT / "src" / "video_pipeline" / "scenes" / "js" / "pipeline-camera.js"
    ).read_text(encoding="utf-8")
    for token in (
        "function createOneTakeCamera(",
        "function coords(",
        "function setFocus(",
        "function focusOn(",
        "data-layout-allow-overflow",
        "createOneTakeCamera,",
    ):
        assert token in cam_js
