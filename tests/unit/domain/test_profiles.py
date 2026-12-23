"""Pruebas de perfiles declarativos por canal/cliente y aislamiento en workspaces externos."""

import os

import pytest

from video_pipeline.domain.paths import (
    WORKSPACE_ENV_VAR,
)
from video_pipeline.domain.profiles import (
    ChannelProfile,
    list_profiles,
    load_profile,
    resolve_profile_lut_path,
    save_profile,
)
from video_pipeline.domain.runtime import REPO_ROOT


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


def test_profile_color_grade_and_lut_validation_and_resolution(tmp_path):
    ws = tmp_path / "studio"
    lut_dir = ws / "assets" / "luts"
    lut_dir.mkdir(parents=True)
    lut_file = lut_dir / "mi_cara_bn.cube"
    lut_file.write_text("LUT_3D_SIZE 2\n", encoding="utf-8")

    prof = ChannelProfile(
        slug="jorge_camara",
        name="Jorge Talking Head",
        template="explainer_scenes_9_16",
        design="editorial",
        style="dark_violet",
        postfx="editorial_film",
        color_grade="cinema_clean",
        lut="mi_cara_bn.cube",
    )
    saved = save_profile(prof, profiles_dir=tmp_path)
    loaded = load_profile(saved)
    assert loaded.color_grade == "cinema_clean"
    assert loaded.lut == "mi_cara_bn.cube"
    assert loaded.postfx == "editorial_film"

    resolved = resolve_profile_lut_path(loaded.lut, workspace_root=ws)
    assert resolved == lut_file.resolve()

    bad_grade = tmp_path / "bad_grade.json"
    bad_grade.write_text(
        '{"slug": "bad_grade", "color_grade": "sepia_inventado"}', encoding="utf-8"
    )
    with pytest.raises(ValueError, match="color_grade"):
        load_profile(bad_grade)

    bad_lut_ext = tmp_path / "bad_lut_ext.json"
    bad_lut_ext.write_text('{"slug": "bad_lut_ext", "lut": "look.png"}', encoding="utf-8")
    with pytest.raises(ValueError, match=r"\.cube"):
        load_profile(bad_lut_ext)

    bad_lut_trav = tmp_path / "bad_lut_trav.json"
    bad_lut_trav.write_text('{"slug": "bad_lut_trav", "lut": "../escape.cube"}', encoding="utf-8")
    with pytest.raises(ValueError, match="path traversal"):
        load_profile(bad_lut_trav)

    with pytest.raises(ValueError, match="path traversal"):
        resolve_profile_lut_path("../escape.cube", workspace_root=ws)

    with pytest.raises(ValueError, match="path traversal"):
        resolve_profile_lut_path("..\\escape.cube", workspace_root=ws)

    for unsafe_lut in ("\\evil.cube", "D:evil.cube"):
        with pytest.raises(ValueError, match="path traversal"):
            resolve_profile_lut_path(unsafe_lut, workspace_root=ws)
    if os.name == "nt":
        with pytest.raises(ValueError, match="path traversal"):
            resolve_profile_lut_path("/evil.cube", workspace_root=ws)

    with pytest.raises(ValueError, match=r"\.cube"):
        resolve_profile_lut_path("look.png", workspace_root=ws)

    missing_resolved = resolve_profile_lut_path("pendiente.cube", workspace_root=ws)
    assert missing_resolved == (ws / "assets" / "luts" / "pendiente.cube").resolve()


def test_profiles_init_cli_supports_declarative_look_flags(tmp_path):
    from video_pipeline.cli.app import build_parser

    ws = tmp_path / "studio_cli"
    parser = build_parser()
    args = parser.parse_args(
        [
            "profiles",
            "init",
            "jorge_bn",
            "--name",
            "Jorge BN",
            "--output-dir",
            str(ws),
            "--postfx",
            "editorial_film",
            "--color-grade",
            "cinema_clean",
            "--lut",
            "camara_bn.cube",
        ]
    )
    args._handler(args)

    loaded = load_profile("jorge_bn", workspace_root=ws)
    assert loaded.postfx == "editorial_film"
    assert loaded.color_grade == "cinema_clean"
    assert loaded.lut == "camara_bn.cube"
