"""Pruebas unitarias para CSS externo retrocompatible, pipeline-3d.js y hardlinks en asset_sync."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from video_pipeline.design.facade import apply_style_to_project
from video_pipeline.domain.runtime import REPO_ROOT
from video_pipeline.scenes.asset_sync import _link_or_copy
from video_pipeline.scenes.compiler import inject_storyboard_into_html, load_storyboard


def test_external_css_design_and_storyboard_injection(tmp_path: Path) -> None:
    dest = tmp_path / "explainer_scenes_9_16"
    shutil.copytree(REPO_ROOT / "templates" / "explainer_scenes_9_16", dest)

    design_css = dest / "styles" / "design.css"
    scenes_css = dest / "styles" / "scenes.css"
    html_file = dest / "index.html"

    assert design_css.is_file()
    assert scenes_css.is_file()
    assert "<style" not in html_file.read_text(encoding="utf-8")

    # Cambiar tema y diseño debe escribir en styles/design.css sin inyectar <style> en index.html
    apply_style_to_project(dest, design_slug="editorial", theme_slug="paper_warm")
    assert "<style" not in html_file.read_text(encoding="utf-8")
    assert "#f5f1ea" in design_css.read_text(encoding="utf-8")
    assert 'data-style="paper_warm"' in html_file.read_text(encoding="utf-8")

    # Compilar storyboard debe actualizar styles/scenes.css sin inyectar <style> en index.html
    sb = load_storyboard(dest / "storyboard.json")
    inject_storyboard_into_html(html_file, sb)
    assert "<style" not in html_file.read_text(encoding="utf-8")
    assert "/* @scenes-css:start */" in scenes_css.read_text(encoding="utf-8")

    # Inyectar subtítulos cinéticos debe escribir @caption-style en styles/design.css sin tocar <style>
    from video_pipeline.captions.sync import inject_into_html

    inject_into_html(
        html_file,
        '<!-- @captions:start --><div id="captions-container"><span class="word">Hola</span></div><!-- @captions:end -->',
        "// @captions-gsap:start\n// @captions-gsap:end",
        caption_style="minimal_clean",
    )
    assert "<style" not in html_file.read_text(encoding="utf-8")
    assert "/* @caption-style:start */" in design_css.read_text(encoding="utf-8")


def test_link_or_copy_deduplicates_on_same_volume(tmp_path: Path) -> None:
    src = tmp_path / "source.js"
    dst = tmp_path / "dest.js"
    src.write_text("export const x = 1;\n", encoding="utf-8")

    _link_or_copy(src, dst)
    assert dst.is_file()
    assert os.path.samefile(src, dst)
    # Llamada idempotente no debe fallar
    _link_or_copy(src, dst)
    assert dst.read_text(encoding="utf-8") == "export const x = 1;\n"


def test_pipeline_3d_runtime_exists_and_is_deterministic() -> None:
    js_file = REPO_ROOT / "src" / "video_pipeline" / "scenes" / "js" / "pipeline-3d.js"
    assert js_file.is_file()
    text = js_file.read_text(encoding="utf-8")
    assert "preserveDrawingBuffer: true" in text
    assert "requestAnimationFrame" not in text
    assert "createDeterministicStage" in text
    assert "bindToGsapTimeline" in text
