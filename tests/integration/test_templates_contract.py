"""Pruebas de integración que garantizan contratos HyperFrames, estética limpia y sincronía de diseño en las 7 plantillas."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from video_pipeline.design.facade import apply_style_to_project, inspect_project_design
from video_pipeline.domain.runtime import REPO_ROOT
from video_pipeline.pipeline.scaffold import AVAILABLE_TEMPLATES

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

    # Restricciones estéticas y de determinismo
    assert not re.search(r"\btransition\s*:", html), (
        f"{template_name}: contiene transition: CSS prohibido en HyperFrames"
    )
    assert not re.search(r"\bborder-left\s*:", html), (
        f"{template_name}: contiene border-left: asimétrico prohibido"
    )

    # Todos los archivos multimedia locales referenciados deben existir en disco
    for src in re.findall(r'<(?:video|audio|img|source)[^>]+src="([^"]+)"', html):
        if src.startswith(("http://", "https://", "data:")):
            continue
        assert (tpl_dir / src).is_file(), f"{template_name}: falta media local '{src}'"

    # package.json debe ser JSON válido
    pkg = json.loads(pkg_file.read_text(encoding="utf-8"))
    assert isinstance(pkg, dict) and pkg.get("name")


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
