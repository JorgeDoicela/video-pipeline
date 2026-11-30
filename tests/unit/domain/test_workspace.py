"""
Pruebas unitarias para la capa de Workspace, Perfiles de Canal/Cliente e Historial (video_pipeline.domain).
"""

import json
from datetime import date

import pytest

from video_pipeline.audio.sfx import resolve_music_source
from video_pipeline.domain.history import load_history, record_history_event
from video_pipeline.domain.paths import (
    WORKSPACE_ENV_VAR,
    find_asset_in_cascade,
    format_project_slug,
    infer_workspace_root_from_project,
    resolve_asset_search_dirs,
    resolve_asset_write_dir,
    resolve_workspace_root,
    sanitize_channel_path,
)
from video_pipeline.domain.profiles import (
    ChannelProfile,
    list_profiles,
    load_profile,
    save_profile,
)
from video_pipeline.domain.runtime import REPO_ROOT, resolve_project_dir
from video_pipeline.integrations.assets import fetch_icon, list_local_assets
from video_pipeline.integrations.genai import _resolve_asset_output_path
from video_pipeline.integrations.manim import list_manim_assets, scaffold_manim_scene
from video_pipeline.pipeline.scaffold import create_project
from video_pipeline.scenes import SceneSpec, StoryboardSpec, inject_storyboard_into_html


def test_seed_profiles_catalog_is_valid():
    profiles = list_profiles()
    slugs = {p.slug for p in profiles}
    assert {"tech_short", "editorial_essay", "client_clean"}.issubset(slugs)

    tech = load_profile("tech_short")
    assert tech.channel == "tech"
    assert tech.design == "cinematic"
    assert tech.style == "dark_violet"
    assert tech.voice_polish is True

    client = load_profile("client_clean")
    assert client.template == "talking_head_16_9"
    assert client.overrides["caption_text"] == "#f8fafc"
    assert client.overrides["caption_active"] == "#38bdf8"


def test_sanitize_channel_path_allows_nested_and_blocks_traversal():
    assert sanitize_channel_path("tech").as_posix() == "tech"
    assert sanitize_channel_path("Clientes / Acme Corp").as_posix() == "clientes/acme-corp"
    assert sanitize_channel_path("") is None
    assert sanitize_channel_path(None) is None

    for bad in ["../escape", "tech/../../etc", "/abs/path", "C:\\Windows"]:
        with pytest.raises(ValueError):
            sanitize_channel_path(bad)


def test_format_project_slug_dated():
    ref = date(2026, 11, 26)
    assert format_project_slug("Redis Cache!", dated=True, ref_date=ref) == "2026-11-26_redis-cache"
    # No duplica prefijo si ya trae fecha
    assert (
        format_project_slug("2026-11-26_redis-cache", dated=True, ref_date=ref)
        == "2026-11-26_redis-cache"
    )


def test_save_and_load_custom_profile_validation(tmp_path):
    prof = ChannelProfile(
        slug="canal_finanzas",
        name="Canal Finanzas",
        channel="finanzas",
        template="editorial_16_9",
        design="editorial",
        style="paper_warm",
        overrides={"accent_primary": "#047857"},
        replacements={"etefe": "ETF"},
    )
    saved = save_profile(prof, profiles_dir=tmp_path)
    assert saved.exists()

    loaded = load_profile("canal_finanzas", profiles_dir=tmp_path)
    assert loaded.overrides == {"accent_primary": "#047857"}
    assert loaded.replacements == {"etefe": "ETF"}

    with pytest.raises(FileExistsError):
        save_profile(prof, profiles_dir=tmp_path, force=False)

    # Perfil con diseño o plantilla inválida falla validación
    bad_file = tmp_path / "roto.json"
    bad_file.write_text('{"slug": "roto", "design": "inventado"}', encoding="utf-8")
    with pytest.raises(ValueError, match="inválido"):
        load_profile(bad_file)

    bad_tpl = tmp_path / "roto_tpl.json"
    bad_tpl.write_text('{"slug": "roto_tpl", "template": "no_existe"}', encoding="utf-8")
    with pytest.raises(ValueError, match="plantilla"):
        load_profile(bad_tpl)


def test_resolve_workspace_root_precedence_and_runtime_lookup(tmp_path, monkeypatch):
    env_ws = tmp_path / "env_studio"
    profile_ws = tmp_path / "profile_studio"
    cli_ws = tmp_path / "cli_studio"

    monkeypatch.setenv(WORKSPACE_ENV_VAR, str(env_ws))
    assert resolve_workspace_root(base_dir=tmp_path) == env_ws
    assert (
        resolve_workspace_root(profile_output_root=str(profile_ws), base_dir=tmp_path) == profile_ws
    )
    assert (
        resolve_workspace_root(
            output_dir=cli_ws, profile_output_root=str(profile_ws), base_dir=tmp_path
        )
        == cli_ws
    )

    # resolve_project_dir encuentra proyectos dentro de VIDEO_PIPELINE_WORKSPACE
    proj_dir = env_ws / "tech" / "2026-11-26_demo"
    proj_dir.mkdir(parents=True)
    assert resolve_project_dir("tech/2026-11-26_demo", base_dir=tmp_path) == proj_dir


def test_create_project_with_profile_channel_external_workspace_and_history(tmp_path):
    external_ws = tmp_path / "video-studio"
    proj_path = create_project(
        name="Arquitectura Redis",
        profile="tech_short",
        channel="clientes/acme",
        output_dir=external_ws,
        dated=True,
        title="Redis en Producción",
        overrides={"accent_primary": "#34d399"},
    )

    assert proj_path.parent == external_ws / "clientes" / "acme"
    assert proj_path.name.endswith("_arquitectura-redis")

    pkg = json.loads((proj_path / "package.json").read_text(encoding="utf-8"))
    assert pkg["videoProject"]["channel"] == "clientes/acme"
    assert pkg["videoProject"]["profile"] == "tech_short"
    assert pkg["videoDesign"]["design"] == "cinematic"
    assert pkg["videoDesign"]["overrides"]["accent_primary"] == "#34d399"

    sb = json.loads((proj_path / "storyboard.json").read_text(encoding="utf-8"))
    assert sb["category"] == "TECNOLOGIA"

    # Historial registrado automáticamente en <workspace>/catalog.jsonl
    records = load_history(external_ws)
    assert len(records) == 1
    assert records[0]["action"] == "scaffold"
    assert records[0]["channel"] == "clientes/acme"
    assert records[0]["profile"] == "tech_short"


def test_history_filtering_and_ordering(tmp_path):
    p1 = tmp_path / "tech" / "vid-1"
    p2 = tmp_path / "editorial" / "vid-2"
    p1.mkdir(parents=True)
    p2.mkdir(parents=True)

    record_history_event(
        tmp_path,
        action="scaffold",
        project_slug="vid-1",
        project_dir=p1,
        channel="tech",
        profile="tech_short",
    )
    record_history_event(
        tmp_path,
        action="produce",
        project_slug="vid-2",
        project_dir=p2,
        channel="editorial",
        profile="editorial_essay",
        duration=42.5,
    )

    all_recs = load_history(tmp_path)
    assert [r["project"] for r in all_recs] == ["vid-2", "vid-1"]
    assert len(load_history(tmp_path, channel="tech")) == 1
    assert len(load_history(tmp_path, profile="editorial_essay")) == 1
    assert len(load_history(tmp_path, limit=1)) == 1


def test_infer_workspace_root_from_nested_channel_project(tmp_path):
    ws = tmp_path / "video-studio"
    proj = ws / "clientes" / "acme" / "2026-11-26_demo"
    proj.mkdir(parents=True)
    assert infer_workspace_root_from_project(proj, "clientes/acme") == ws
    assert infer_workspace_root_from_project(ws / "solo-slug", "") == ws


def test_profiles_isolated_in_external_workspace_without_touching_repo(tmp_path, monkeypatch):
    studio = tmp_path / "video-studio"
    monkeypatch.setenv(WORKSPACE_ENV_VAR, str(studio))

    acme = ChannelProfile(
        slug="cliente_acme_test",
        name="Acme Corp",
        channel="clientes/acme",
        template="explainer_scenes_16_9",
        design="clean",
        style="clean_light",
        brand="ACME",
    )
    saved = save_profile(acme)
    assert saved == studio / "profiles" / "cliente_acme_test.json"
    assert not (REPO_ROOT / "profiles" / "cliente_acme_test.json").exists()

    loaded = load_profile("cliente_acme_test")
    assert loaded.brand == "ACME"

    all_slugs = {p.slug for p in list_profiles()}
    assert "cliente_acme_test" in all_slugs
    assert "tech_short" in all_slugs


def test_asset_cascade_precedence_and_write_isolation(tmp_path, monkeypatch):
    studio = tmp_path / "video-studio"
    monkeypatch.setenv(WORKSPACE_ENV_VAR, str(studio))

    proj = create_project(
        name="campana-q4",
        template="explainer_scenes_16_9",
        channel="clientes/acme",
        output_dir=studio,
    )
    channel_dir = studio / "clientes" / "acme"

    search_dirs = resolve_asset_search_dirs("icons", project_dir=proj)
    assert search_dirs[0] == proj / "assets" / "icons"
    assert search_dirs[1] == channel_dir / "assets" / "icons"
    assert search_dirs[2] == studio / "clientes" / "assets" / "icons"
    assert search_dirs[3] == studio / "assets" / "icons"
    assert search_dirs[-1] == REPO_ROOT / "assets" / "icons"

    # Precedencia: workspace < canal < proyecto
    (studio / "assets" / "icons").mkdir(parents=True)
    (studio / "assets" / "icons" / "marca.svg").write_text("<svg>ws</svg>", encoding="utf-8")
    assert (
        find_asset_in_cascade("icons", "marca.svg", project_dir=proj)
        == studio / "assets" / "icons" / "marca.svg"
    )

    (channel_dir / "assets" / "icons").mkdir(parents=True)
    (channel_dir / "assets" / "icons" / "marca.svg").write_text("<svg>ch</svg>", encoding="utf-8")
    assert (
        find_asset_in_cascade("icons", "marca.svg", project_dir=proj)
        == channel_dir / "assets" / "icons" / "marca.svg"
    )

    (proj / "assets" / "icons").mkdir(parents=True)
    (proj / "assets" / "icons" / "marca.svg").write_text("<svg>proj</svg>", encoding="utf-8")
    assert (
        find_asset_in_cascade("icons", "marca.svg", project_dir=proj)
        == proj / "assets" / "icons" / "marca.svg"
    )

    # Escritura aislada: nunca apunta al repo cuando hay proyecto o workspace externo
    assert resolve_asset_write_dir("icons", project=proj) == proj / "assets" / "icons"
    assert resolve_asset_write_dir("icons") == studio / "assets" / "icons"

    # fetch_icon, genai y manim respetan el workspace externo sin escribir en REPO_ROOT/assets/
    icon_out = fetch_icon("lucide:server", name="server_acme_ws")
    assert icon_out == studio / "assets" / "icons" / "server_acme_ws.svg"
    assert not (REPO_ROOT / "assets" / "icons" / "server_acme_ws.svg").exists()

    genai_out = _resolve_asset_output_path(
        kind_subdir="images", slug="hero_acme", default_ext=".png"
    )
    assert genai_out == studio / "assets" / "images" / "hero_acme.png"

    manim_out = scaffold_manim_scene("acme_chart")
    assert manim_out == studio / "assets" / "manim" / "acme_chart.py"
    assert not (REPO_ROOT / "assets" / "manim" / "acme_chart.py").exists()

    inv = list_local_assets(project=proj)
    assert "server_acme_ws" in inv["icons"]
    assert "marca" in inv["icons"]


def test_storyboard_and_audio_resolve_client_assets_from_external_workspace(tmp_path, monkeypatch):
    studio = tmp_path / "video-studio"
    monkeypatch.setenv(WORKSPACE_ENV_VAR, str(studio))

    proj = create_project(
        name="lanzamiento-acme",
        template="explainer_scenes_16_9",
        channel="clientes/acme",
        output_dir=studio,
    )
    channel_dir = studio / "clientes" / "acme"

    # Assets privados del negocio en su carpeta de canal y del estudio (fuera del repo)
    (channel_dir / "assets" / "icons").mkdir(parents=True)
    (channel_dir / "assets" / "icons" / "logo_acme.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/></svg>',
        encoding="utf-8",
    )
    (studio / "assets" / "maps").mkdir(parents=True)
    (studio / "assets" / "maps" / "region_acme.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 500"><rect id="acme-region" width="100" height="100"/></svg>',
        encoding="utf-8",
    )
    (channel_dir / "assets" / "images").mkdir(parents=True)
    (channel_dir / "assets" / "images" / "producto_acme.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    (channel_dir / "assets" / "music").mkdir(parents=True)
    (channel_dir / "assets" / "music" / "jingle_acme.wav").write_bytes(b"RIFF....WAVE")

    sb = StoryboardSpec(
        title="Lanzamiento Acme",
        duration=9.0,
        aspect_ratio="16:9",
        scenes=[
            SceneSpec(
                id="s1",
                start=0.0,
                end=3.0,
                component="icon_spotlight",
                headline="Identidad Acme",
                props={"icon": "logo_acme", "label": "ACME"},
            ),
            SceneSpec(
                id="s2",
                start=3.0,
                end=6.0,
                component="radar_map",
                headline="Cobertura Regional",
                props={"map_preset": "region_acme", "region": "LATAM"},
            ),
            SceneSpec(
                id="s3",
                start=6.0,
                end=9.0,
                component="image_cutout",
                headline="Producto Estrella",
                props={"src": "producto_acme.png"},
            ),
        ],
    )
    inject_storyboard_into_html(proj / "index.html", sb)

    html_out = (proj / "index.html").read_text(encoding="utf-8")
    assert '<circle cx="12" cy="12" r="9"/>' in html_out
    assert 'id="acme-region"' in html_out
    assert (proj / "assets" / "images" / "producto_acme.png").is_file()
    assert not (REPO_ROOT / "assets" / "images" / "producto_acme.png").exists()

    resolved_music = resolve_music_source("jingle_acme", project_dir=proj)
    assert resolved_music == channel_dir / "assets" / "music" / "jingle_acme.wav"


def test_nested_channel_asset_inheritance_and_channel_write_and_manim_list(tmp_path, monkeypatch):
    studio = tmp_path / "video-studio"
    monkeypatch.setenv(WORKSPACE_ENV_VAR, str(studio))

    proj = create_project(
        name="reel-producto-a",
        template="explainer_scenes_9_16",
        channel="clientes/acme/producto-a",
        output_dir=studio,
    )

    # Logo corporativo de Acme guardado a nivel de negocio padre (clientes/acme)
    icon_out = fetch_icon("lucide:shield", name="logo_padre_acme", channel="clientes/acme")
    assert icon_out == studio / "clientes" / "acme" / "assets" / "icons" / "logo_padre_acme.svg"
    assert not (REPO_ROOT / "assets" / "icons" / "logo_padre_acme.svg").exists()

    # El proyecto en clientes/acme/producto-a hereda automáticamente el logo de clientes/acme
    found = find_asset_in_cascade("icons", "logo_padre_acme.svg", project_dir=proj)
    assert found == icon_out

    # list_manim_assets incluye scripts del workspace externo
    scaffold_manim_scene("grafica_acme")
    manim_inv = list_manim_assets(project=proj)
    assert "grafica_acme.py" in manim_inv["scripts"]
    assert not (REPO_ROOT / "assets" / "manim" / "grafica_acme.py").exists()


def test_channel_and_workspace_parity_for_assets_manim_and_genai(tmp_path, monkeypatch):
    import argparse
    import base64
    from pathlib import Path
    from types import SimpleNamespace

    from video_pipeline.cli.commands.genai import dispatch_genai_action, register_genai_subparsers
    from video_pipeline.cli.commands.manim import (
        dispatch_manim_action,
        register_manim_subparsers,
    )
    from video_pipeline.integrations.assets import list_local_assets
    from video_pipeline.integrations.manim import render_manim_scene

    studio = tmp_path / "clientes-studio"
    monkeypatch.delenv(WORKSPACE_ENV_VAR, raising=False)

    # 1. Manim CLI: new + list con --channel y --output-dir (sin tocar REPO_ROOT)
    manim_parser = argparse.ArgumentParser()
    register_manim_subparsers(manim_parser)
    args_new = manim_parser.parse_args(
        [
            "new",
            "flujo_acme",
            "--channel",
            "clientes/acme",
            "--output-dir",
            str(studio),
        ]
    )
    dispatch_manim_action(args_new)
    expected_script = studio / "clientes" / "acme" / "assets" / "manim" / "flujo_acme.py"
    assert expected_script.is_file()
    assert not (REPO_ROOT / "assets" / "manim" / "flujo_acme.py").exists()

    # Sub-canal hereda el script del canal padre en la cascada de lectura
    inherited_script = find_asset_in_cascade(
        "manim",
        "flujo_acme.py",
        channel="clientes/acme/producto-b",
        workspace_root=studio,
    )
    assert inherited_script == expected_script

    manim_inv = list_manim_assets(channel="clientes/acme/producto-b", workspace_root=studio)
    assert "flujo_acme.py" in manim_inv["scripts"]

    # 2. Manim render resuelve script y escribe video aislado por channel + workspace_root
    def fake_run(cmd, check=True, env=None):
        media_idx = cmd.index("--media_dir") + 1
        out_idx = cmd.index("--output_file") + 1
        out_file = Path(cmd[media_idx]) / "videos" / "1080p60" / cmd[out_idx]
        out_file.parent.mkdir(parents=True, exist_ok=True)
        out_file.write_bytes(b"FAKE_MP4")
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr("video_pipeline.integrations.manim.doctor.resolve_manim", lambda: "manim")
    monkeypatch.setattr("video_pipeline.integrations.manim.runner.subprocess.run", fake_run)

    res_manim = render_manim_scene(
        "flujo_acme",
        slug="flujo_acme_clip",
        channel="clientes/acme",
        workspace_root=studio,
    )
    expected_video = studio / "clientes" / "acme" / "assets" / "videos" / "flujo_acme_clip.mp4"
    assert res_manim.output_path == expected_video
    assert expected_video.is_file()
    assert not (REPO_ROOT / "assets" / "videos" / "flujo_acme_clip.mp4").exists()

    # 3. GenAI CLI: image con --channel y --output-dir escribe aislado en el canal del negocio
    class FakeClient:
        def __init__(self, **kwargs):
            self.interactions = SimpleNamespace(create=self._create)

        def _create(self, **kwargs):
            return SimpleNamespace(
                id="v1_img_acme",
                output_image=SimpleNamespace(
                    data=base64.b64encode(b"FAKE_PNG_ACME").decode("ascii"),
                    mime_type="image/png",
                ),
            )

    fake_sdk = (
        SimpleNamespace(Client=FakeClient),
        SimpleNamespace(),
        SimpleNamespace(APIError=Exception),
    )
    monkeypatch.setenv("GEMINI_API_KEY", "AIzaUnitTestingKey000000000000000000")
    monkeypatch.setattr("video_pipeline.integrations.genai.client.load_genai_sdk", lambda: fake_sdk)

    genai_parser = argparse.ArgumentParser()
    register_genai_subparsers(genai_parser)
    args_img = genai_parser.parse_args(
        [
            "image",
            "Producto estrella Acme",
            "--slug",
            "hero_acme",
            "--channel",
            "clientes/acme",
            "--output-dir",
            str(studio),
        ]
    )
    dispatch_genai_action(args_img)
    expected_img = studio / "clientes" / "acme" / "assets" / "images" / "hero_acme.png"
    assert expected_img.is_file()
    assert expected_img.read_bytes() == b"FAKE_PNG_ACME"
    assert not (REPO_ROOT / "assets" / "images" / "hero_acme.png").exists()

    # 4. assets list con channel + workspace_root descubre el asset del negocio padre
    inv_assets = list_local_assets(channel="clientes/acme/producto-b", workspace_root=studio)
    assert "hero_acme.png" in inv_assets["images"]
