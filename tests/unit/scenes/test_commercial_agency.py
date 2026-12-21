"""Pruebas unitarias para el tema `editorial_bright`, perfil `agency_reel` y componentes comerciales."""

from __future__ import annotations

from pathlib import Path

from video_pipeline import scenes
from video_pipeline.design import facade as styles
from video_pipeline.domain.profiles import load_profile
from video_pipeline.scenes.asset_sync import _sync_local_image_assets, _sync_local_video_assets
from video_pipeline.scenes.css import build_scenes_css
from video_pipeline.scenes.models import SceneSpec, StoryboardSpec
from video_pipeline.scenes.schemas import COMPONENT_SCHEMAS, get_component_schema
from video_pipeline.scenes.validator import validate_storyboard


def test_editorial_bright_theme_and_agency_reel_profile() -> None:
    theme = styles.get_theme("editorial_bright")
    assert theme.color_scheme == "light"
    assert theme.bg == "#ebe5d9"
    assert theme.accent_primary == "#a53409"

    prof = load_profile("agency_reel")
    assert prof.style == "editorial_bright"
    assert prof.design == "editorial"
    assert prof.template == "explainer_scenes_9_16"


def test_commercial_components_registered_and_valid_contract() -> None:
    expected = ("split_compare", "mosaic_tunnel", "chat_prompt", "retro_hero")
    for name in expected:
        assert name in scenes.COMPONENT_REGISTRY
        assert name in COMPONENT_SCHEMAS
        assert get_component_schema(name).category == "commercial"

    sb = StoryboardSpec(
        title="Agency Commercial Demo",
        duration=12.0,
        brand="",
        category="",
        scenes=[
            SceneSpec(
                id="sc_split",
                start=0.0,
                end=3.0,
                headline="Antes y después",
                component="split_compare",
                props={
                    "top_label": "VIDEO CRUDO",
                    "bottom_label": "EDITADO",
                    "top_src": "cut.mp4",
                    "bottom_title": "Versión Agencia",
                    "bottom_subtitle": "Motion graphics y ritmo",
                },
            ),
            SceneSpec(
                id="sc_retro",
                start=3.0,
                end=6.0,
                headline="Hero Retro",
                component="retro_hero",
                props={
                    "kicker": "PARA MARKETERS",
                    "title": "AUTOMATIZACIÓN",
                    "highlight": "DE CONTENIDO",
                    "subtext": "ESCALA DIARIA",
                    "show_rainbow": True,
                },
            ),
            SceneSpec(
                id="sc_chat",
                start=6.0,
                end=9.0,
                headline="Prompt IA",
                component="chat_prompt",
                props={
                    "greeting": "Buenas noches, Paul",
                    "prompt": "Copia este reel con estilo editorial.",
                    "model_label": "Opus 5.5",
                    "theme": "dark",
                    "attachments": [{"name": "crudo.mp4"}],
                },
            ),
            SceneSpec(
                id="sc_tunnel",
                start=9.0,
                end=12.0,
                headline="Escala",
                component="mosaic_tunnel",
                props={
                    "kicker": "IMAGINATE",
                    "highlight": "CIENTOS",
                    "subtext": "DE ANUNCIOS TODOS LOS DÍAS",
                    "days": ["L", "M", "M", "J", "V", "S", "D"],
                },
            ),
        ],
    )
    report = validate_storyboard(sb)
    assert not report.errors

    html_out, gsap_out = scenes.build_storyboard_html_and_gsap(sb)
    css_out = build_scenes_css(set(expected))

    assert 'id="sc_split_sc_top_vid"' in html_out
    assert 'data-start="0.00" data-duration="3.00"' in html_out
    assert 'id="sc_retro_rh_rainbow"' in html_out
    assert 'id="sc_chat_cp_text"' in html_out
    assert 'id="sc_tunnel_mt_day_6"' in html_out

    assert "letterSpacing" not in gsap_out
    assert "transition:" not in css_out
    assert ".ng-sp-wrap" in css_out
    assert ".ng-mt-wrap" in css_out
    assert ".ng-cp-wrap" in css_out
    assert ".ng-rh-wrap" in css_out


def test_commercial_components_asset_sync_copies_images_and_videos(tmp_path: Path) -> None:
    project_dir = tmp_path / "proj"
    (project_dir / "assets" / "images").mkdir(parents=True)
    (project_dir / "assets" / "videos").mkdir(parents=True)
    (project_dir / "assets" / "images" / "mascot.png").write_bytes(b"png")
    (project_dir / "assets" / "images" / "thumb.jpg").write_bytes(b"jpg")
    (project_dir / "assets" / "videos" / "edited.mp4").write_bytes(b"mp4")
    (project_dir / "cut.mp4").write_bytes(b"cut")

    sb = StoryboardSpec(
        title="Sync Test",
        duration=6.0,
        scenes=[
            SceneSpec(
                id="s1",
                start=0.0,
                end=2.0,
                headline="Split",
                component="split_compare",
                props={"top_src": "cut.mp4", "bottom_src": "edited.mp4"},
            ),
            SceneSpec(
                id="s2",
                start=2.0,
                end=4.0,
                headline="Retro",
                component="retro_hero",
                props={"image_src": "mascot.png"},
            ),
            SceneSpec(
                id="s3",
                start=4.0,
                end=6.0,
                headline="Chat",
                component="chat_prompt",
                props={"attachments": [{"name": "crudo.mp4", "thumb": "thumb.jpg"}]},
            ),
        ],
    )
    _sync_local_image_assets(project_dir, sb)
    _sync_local_video_assets(project_dir, sb)
