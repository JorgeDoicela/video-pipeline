"""Pruebas de integración que garantizan contratos HyperFrames, estética limpia y sincronía de diseño en las 11 plantillas."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from video_pipeline.design.facade import apply_style_to_project, inspect_project_design
from video_pipeline.domain.runtime import REPO_ROOT
from video_pipeline.pipeline.scaffold import AVAILABLE_TEMPLATES, create_project
from video_pipeline.scenes.preflight import run_composition_preflight

TEMPLATES_DIR = REPO_ROOT / "templates"


@pytest.mark.parametrize("template_name", sorted(AVAILABLE_TEMPLATES.keys()))
def test_template_complies_with_hyperframes_and_clean_aesthetics(template_name: str) -> None:
    tpl_dir = TEMPLATES_DIR / template_name
    html_file = tpl_dir / "index.html"
    pkg_file = tpl_dir / "package.json"

    assert html_file.is_file(), f"Falta index.html en templates/{template_name}"
    assert pkg_file.is_file(), f"Falta package.json en templates/{template_name}"

    html = html_file.read_text(encoding="utf-8")
    for required_token in (
        'data-composition-id="main"',
        'data-start="0"',
        "data-duration=",
        "data-width=",
        "data-height=",
        "gsap.timeline",
        "paused: true",
        "window.__timelines",
        "tl.seek(0)",
    ):
        assert required_token in html, f"{template_name}: falta '{required_token}'"

    # Restricciones estéticas y de determinismo (audita index.html y hojas CSS externas locales)
    css_contents = [html]
    for href in re.findall(r'<link\b[^>]*rel="stylesheet"[^>]*href="([^"]+)"', html):
        if href.startswith(("http://", "https://", "data:")):
            continue
        css_file = tpl_dir / href
        assert css_file.is_file(), f"{template_name}: falta hoja CSS local '{href}'"
        css_contents.append(css_file.read_text(encoding="utf-8"))
    combined_css_html = "\n".join(css_contents)

    assert not re.search(r"\btransition\s*:", combined_css_html), (
        f"{template_name}: contiene transition: CSS prohibido en HyperFrames"
    )
    assert not re.search(r"\bborder-left\s*:", combined_css_html), (
        f"{template_name}: contiene border-left: asimétrico prohibido"
    )
    assert "requestAnimationFrame" not in html, (
        f"{template_name}: contiene requestAnimationFrame prohibido en HyperFrames"
    )
    assert "letterSpacing" not in html, (
        f"{template_name}: contiene letterSpacing en GSAP (reflow prohibido)"
    )
    assert not re.search(
        r'<script\b[^>]*\bsrc=["\']https?://(?:cdn\.jsdelivr\.net|unpkg\.com|cdnjs\.cloudflare\.com)/',
        html,
    ), f"{template_name}: contiene <script> CDN externo prohibido (usa ./assets/vendor/)"

    # Todo <video>/<audio> con data-start debe declarar id único y data-duration
    seen_media_ids: set[str] = set()
    for media_tag in re.findall(r"<(?:video|audio)\b[^>]*data-start=[^>]*>", html):
        id_match = re.search(r'\bid="([^"]+)"', media_tag)
        assert id_match, f"{template_name}: etiqueta media sin id único: {media_tag}"
        assert id_match.group(1) not in seen_media_ids, (
            f"{template_name}: id de media duplicado '{id_match.group(1)}'"
        )
        seen_media_ids.add(id_match.group(1))
        assert "data-duration=" in media_tag, (
            f"{template_name}: etiqueta media sin data-duration: {media_tag}"
        )

    # Todos los archivos multimedia locales referenciados deben existir en disco
    for src in re.findall(r'<(?:video|audio|img|source)[^>]+src="([^"]+)"', html):
        if src.startswith(("http://", "https://", "data:")):
            continue
        assert (tpl_dir / src).is_file(), f"{template_name}: falta media local '{src}'"

    # package.json debe cumplir el esquema homologado en todas las plantillas
    pkg = json.loads(pkg_file.read_text(encoding="utf-8"))
    assert isinstance(pkg, dict) and pkg.get("name")
    assert pkg.get("private") is True
    assert pkg.get("type") == "module", f"{template_name}: package.json debe tener type='module'"
    assert "dependencies" not in pkg, (
        f"{template_name}: package.json no debe declarar dependencies locales"
    )
    scripts = pkg.get("scripts")
    assert isinstance(scripts, dict) and {"dev", "render", "check"}.issubset(scripts.keys()), (
        f"{template_name}: package.json debe incluir scripts dev/render/check"
    )
    assert isinstance(pkg.get("videoDesign"), dict), (
        f"{template_name}: package.json debe incluir bloque videoDesign"
    )

    # Si la plantilla incluye storyboard.json, debe cargar sin errores de esquema
    sb_file = tpl_dir / "storyboard.json"
    if sb_file.is_file():
        from video_pipeline.scenes import load_storyboard

        sb = load_storyboard(sb_file)
        assert len(sb.scenes) > 0


@pytest.mark.parametrize("template_name", sorted(AVAILABLE_TEMPLATES.keys()))
def test_template_supports_non_destructive_design_switching(
    template_name: str, tmp_path: Path
) -> None:
    dest = tmp_path / template_name
    shutil.copytree(TEMPLATES_DIR / template_name, dest)

    apply_style_to_project(dest, design_slug="editorial", theme_slug="paper_warm")
    state = inspect_project_design(dest)
    assert state["design"] == "editorial"
    assert state["style"] == "paper_warm"

    apply_style_to_project(dest, design_slug="clean", theme_slug="clean_light")
    state2 = inspect_project_design(dest)
    assert state2["design"] == "clean"
    assert state2["style"] == "clean_light"


@pytest.mark.parametrize("template_name", sorted(AVAILABLE_TEMPLATES.keys()))
def test_every_scaffolded_template_passes_static_preflight(
    template_name: str, tmp_path: Path
) -> None:
    proj = create_project(
        f"preflight-{template_name}",
        template=template_name,
        output_dir=tmp_path,
        record_history=False,
    )
    report = run_composition_preflight(proj)
    assert report.ok is True, f"{template_name} falló preflight estático: {report.errors}"
