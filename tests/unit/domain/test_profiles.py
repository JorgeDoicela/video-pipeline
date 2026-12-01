"""Pruebas de perfiles declarativos por canal/cliente y aislamiento en workspaces externos."""

import pytest

from video_pipeline.domain.paths import (
    WORKSPACE_ENV_VAR,
)
from video_pipeline.domain.profiles import (
    ChannelProfile,
    list_profiles,
    load_profile,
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
