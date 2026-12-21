"""
Pruebas unitarias para el módulo de creación de proyectos y sanitización de slugs.
"""

import json
import shutil

import pytest

from video_pipeline.pipeline.scaffold import (
    AVAILABLE_TEMPLATES,
    create_project,
    sanitize_project_name,
)


def test_available_templates_catalog():
    assert set(AVAILABLE_TEMPLATES) == {
        "short_quote_9_16",
        "short_tech_9_16",
        "talking_head_9_16",
        "editorial_16_9",
        "talking_head_16_9",
        "explainer_scenes_9_16",
        "explainer_scenes_16_9",
        "cinema_full_bleed_9_16",
        "cinema_full_bleed_16_9",
        "one_take_9_16",
        "one_take_16_9",
    }


def test_sanitize_project_name():
    assert sanitize_project_name("Mi Proyecto de Video!") == "mi-proyecto-de-video"
    assert sanitize_project_name("  TEST---123__abc  ") == "test-123__abc"
    assert sanitize_project_name("arquitectura-cqrs") == "arquitectura-cqrs"


def test_sanitize_project_name_empty():
    with pytest.raises(ValueError):
        sanitize_project_name("!@#$%^&*()")


def test_create_project_lifecycle_with_styles(tmp_path, monkeypatch):
    # Redirigir directorio projects a tmp_path para pruebas aisladas
    base_dir = tmp_path / "video-pipeline"
    projects_dir = base_dir / "projects"
    templates_dir = base_dir / "templates"
    templates_dir.mkdir(parents=True)
    projects_dir.mkdir(parents=True)

    # Crear una plantilla simulada compatible con tokens
    test_tmpl = templates_dir / "short_quote_9_16"
    test_tmpl.mkdir()
    (test_tmpl / "index.html").write_text(
        '<style>:root { --bg: #09090b; }</style><div id="root" data-composition-id="main" data-duration="10"><h1>Original</h1></div>',
        encoding="utf-8",
    )
    (test_tmpl / "package.json").write_text('{"name": "template"}', encoding="utf-8")

    monkeypatch.setattr("video_pipeline.pipeline.scaffold.REPO_ROOT", base_dir)

    # Ejecutar creación de proyecto con estilo clean_light y caracteres especiales en título
    proj_path = create_project(
        name="test-scaffold-unit",
        template="short_quote_9_16",
        title=r"Nuevo & <Titulo> \1 Inyectado",
        duration=15.5,
        style="clean_light",
        caption_style="minimal_clean",
    )

    assert proj_path.exists()
    html_content = (proj_path / "index.html").read_text(encoding="utf-8")
    assert 'data-duration="15.5"' in html_content
    assert 'data-style="clean_light"' in html_content
    assert "--bg: #f8fafc;" in html_content
    assert r"<h1>Nuevo &amp; &lt;Titulo&gt; \1 Inyectado</h1>" in html_content

    pkg_data = json.loads((proj_path / "package.json").read_text(encoding="utf-8"))
    assert pkg_data["videoStyle"] == "clean_light"
    assert pkg_data["captionStyle"] == "minimal_clean"

    shutil.rmtree(proj_path)


def test_scaffold_cinema_full_bleed_syncs_three_vendor_assets(tmp_path):
    proj_path = create_project(
        name="test-cinema-3d",
        template="cinema_full_bleed_16_9",
        title="Demo 3D",
        output_dir=tmp_path,
        record_history=False,
    )
    vendor = proj_path / "assets" / "vendor"
    assert (vendor / "gsap.min.js").is_file()
    assert (vendor / "pipeline-fx.js").is_file()
    assert (vendor / "three.module.js").is_file()
    assert (vendor / "three.core.js").is_file()
    assert (vendor / "pipeline-3d.js").is_file()
    assert (vendor / "addons" / "loaders" / "GLTFLoader.js").is_file()
    assert (vendor / "addons" / "utils" / "BufferGeometryUtils.js").is_file()
    assert (vendor / "addons" / "utils" / "SkeletonUtils.js").is_file()
    assert (proj_path / "audio_mix.json").is_file()
    html_content = (proj_path / "index.html").read_text(encoding="utf-8")
    assert "Demo 3D" in html_content
    assert "./assets/vendor/gsap.min.js" in html_content
    shutil.rmtree(proj_path)


def test_scaffold_explainer_scenes_syncs_local_gsap_and_motion_path(tmp_path):
    proj_path = create_project(
        name="test-explainer-offline",
        template="explainer_scenes_16_9",
        output_dir=tmp_path,
        record_history=False,
    )
    vendor = proj_path / "assets" / "vendor"
    assert (vendor / "gsap.min.js").is_file()
    assert (vendor / "MotionPathPlugin.min.js").is_file()
    shutil.rmtree(proj_path)


def test_scaffold_default_template_is_explainer_scenes_9_16(tmp_path):
    proj_path = create_project(
        name="test-default-tpl",
        output_dir=tmp_path,
        record_history=False,
    )
    assert (proj_path / "storyboard.json").is_file()
    assert (proj_path / "assets" / "vendor" / "MotionPathPlugin.min.js").is_file()
    html_text = (proj_path / "index.html").read_text(encoding="utf-8")
    assert 'data-width="1080"' in html_text
    assert 'data-height="1920"' in html_text
    shutil.rmtree(proj_path)
