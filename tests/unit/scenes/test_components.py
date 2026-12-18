"""Pruebas de los 30 componentes narrativos de scenes/components/ y sincronización de assets."""

from pathlib import Path

import pytest

from video_pipeline.domain.runtime import REPO_ROOT
from video_pipeline.scenes import (
    COMPONENT_REGISTRY,
    SceneSpec,
    StoryboardSpec,
    build_storyboard_html_and_gsap,
    extract_sfx_events,
    inject_storyboard_into_html,
)


def test_all_registered_components_render_valid_html_and_gsap():
    for comp_name in COMPONENT_REGISTRY:
        scene = SceneSpec(
            id=f"test_{comp_name}",
            start=0.0,
            end=3.0,
            headline=f"Escena {comp_name}",
            component=comp_name,
            badge="PRUEBA",
            props={},
        )
        sb = StoryboardSpec(title="Test", duration=3.0, scenes=[scene])
        markup, js_code = build_storyboard_html_and_gsap(sb)
        assert f'id="test_{comp_name}"' in markup
        assert "tl." in js_code
        assert "transition:" not in markup.lower()


def test_component_registry_includes_universal_primitives():
    expected = {
        "phone_mockup",
        "network_graph",
        "terminal_grid",
        "connector_flow",
        "stat_callout",
        "timeline_steps",
        "comparison_split",
        "quote_focus",
        "bar_chart",
        "code_spotlight",
        "icon_spotlight",
        "radar_map",
        "xray_scanner",
        "system_alert",
        "hex_inspector",
        "desktop_monitor",
        "keyboard_type",
        "padlock_denied",
        "file_cards",
        "toggle_alert",
        "conveyor_factory",
        "cta_card",
        "canvas_fx",
        "image_cutout",
        "infinite_canvas",
        "svg_draw",
        "scene_3d",
        "video_clip",
        "manim_clip",
        "blender_clip",
        "custom_scene",
        "counter_hud",
        "dossier_stamp",
        "code_ide_live",
        "kinetic_typo",
        "segmented_bar",
        "push_notifications",
        "subject_depth",
        "split_compare",
        "mosaic_tunnel",
        "chat_prompt",
        "retro_hero",
    }
    assert expected == set(COMPONENT_REGISTRY.keys())


def test_stat_callout_and_phone_app_grid_and_hero_top_render():
    s1 = SceneSpec(
        id="s_grid",
        start=0.0,
        end=3.0,
        headline="",
        component="phone_mockup",
        accent="danger",
        atmosphere="sunburst",
        props={"mode": "app_grid", "alert_text": "PRÓXIMA CAPTURA 00:02"},
    )
    s2 = SceneSpec(
        id="s_stat",
        start=3.0,
        end=6.0,
        headline="Disponibilidad",
        component="stat_callout",
        accent="secondary",
        atmosphere="grid",
        props={"value": "99.9%", "label": "SLA Producción", "note": "Cero caídas"},
    )
    sb = StoryboardSpec(
        title="Hero Test",
        duration=6.0,
        caption_position="hero_top",
        brand="hack4u.io",
        category="CIBERSEGURIDAD",
        ambient_bed=True,
        scenes=[s1, s2],
    )
    markup, js_code = build_storyboard_html_and_gsap(sb)
    assert "99.9%" in markup
    assert "SLA Producción" in markup
    assert "PRÓXIMA CAPTURA 00:02" in markup
    assert 'id="brand-bar"' in markup
    assert "hack4u.io" in markup
    assert "CIBERSEGURIDAD" in markup
    assert "--scene-accent: var(--accent-danger);" in markup
    assert "#atmosphere-grid" in js_code

    sub_events = extract_sfx_events(sb, include_sub_events=True)
    assert len(sub_events) > 2


def test_new_production_components_and_deterministic_canvas_fx(tmp_path: Path):
    sb = StoryboardSpec(
        title="Production Suite",
        duration=16.0,
        camera_motion=True,
        film_grain=True,
        music="tension_pulse",
        scenes=[
            SceneSpec(
                id="sc_tg",
                start=0.0,
                end=4.0,
                headline="",
                component="toggle_alert",
                props={"label": "PROTECCIÓN", "crt_reboot": True},
            ),
            SceneSpec(
                id="sc_fac",
                start=4.0,
                end=8.0,
                headline="",
                component="conveyor_factory",
                props={"caption": "DE FÁBRICA"},
            ),
            SceneSpec(
                id="sc_cta",
                start=8.0,
                end=12.0,
                headline="",
                component="cta_card",
                props={"cta_text": "COMPARTIR"},
            ),
            SceneSpec(
                id="sc_fx",
                start=12.0,
                end=16.0,
                headline="",
                component="canvas_fx",
                props={"effect": "matrix", "title": "FLUJO DETERMINISTA"},
            ),
        ],
    )
    html_out, gsap_out = build_storyboard_html_and_gsap(sb)
    assert "sc_tg_tg_crt" in html_out
    assert "sc_fac_press" in html_out
    assert "sc_cta_cta_alert" in html_out
    assert "sc_fx_canvas" in html_out
    assert "requestAnimationFrame" not in gsap_out
    assert "onUpdate: () => draw(proxy.p)" in gsap_out
    assert "scale: 1.028" in gsap_out

    # Verificar que los 5 mapas SVG reales existen en assets/maps/
    maps_dir = REPO_ROOT / "assets" / "maps"
    for preset in ("korea", "world", "europe", "americas", "asia"):
        assert (maps_dir / f"{preset}.svg").exists()

    # Verificar inyección de data-film-grain="true"
    src_html = REPO_ROOT / "templates" / "explainer_scenes_9_16" / "index.html"
    html_file = tmp_path / "index.html"
    html_file.write_text(src_html.read_text(encoding="utf-8"), encoding="utf-8")
    inject_storyboard_into_html(html_file, sb)
    injected = html_file.read_text(encoding="utf-8")
    scenes_css_file = tmp_path / "styles" / "scenes.css"
    scenes_css = (
        scenes_css_file.read_text(encoding="utf-8") if scenes_css_file.exists() else injected
    )
    assert 'data-film-grain="true"' in injected
    assert ".ng-canvas-el" in scenes_css


def test_infinite_canvas_svg_draw_and_scene_3d_deterministic(tmp_path: Path, monkeypatch):

    fake_repo = tmp_path / "fake_repo"
    three_build = fake_repo / "node_modules" / "three" / "build"
    three_build.mkdir(parents=True)
    (three_build / "three.module.js").write_text("// stub three.module.js\n", encoding="utf-8")
    (three_build / "three.core.js").write_text("// stub three.core.js\n", encoding="utf-8")
    mp_dir = (
        fake_repo
        / "node_modules"
        / "hyperframes"
        / "dist"
        / "vendor"
        / "npm"
        / "gsap@3.15.0"
        / "dist"
    )
    mp_dir.mkdir(parents=True)
    (mp_dir / "MotionPathPlugin.min.js").write_text("// stub MotionPathPlugin\n", encoding="utf-8")
    monkeypatch.setattr("video_pipeline.scenes.asset_sync.REPO_ROOT", fake_repo)

    sb = StoryboardSpec(
        title="Advanced Motion & 3D",
        duration=15.0,
        voice_polish=True,
        scenes=[
            SceneSpec(
                id="sc_map",
                start=0.0,
                end=5.0,
                headline="Mapa Continuo",
                component="infinite_canvas",
                props={
                    "zoom_out_end": True,
                    "nodes": [
                        {"tag": "01", "title": "Raíz", "detail": "Fundamento", "x": 500, "y": 500},
                        {
                            "tag": "02",
                            "title": "Fruto",
                            "detail": "Resultado",
                            "x": 1500,
                            "y": 1400,
                        },
                    ],
                },
            ),
            SceneSpec(
                id="sc_draw",
                start=5.0,
                end=10.0,
                headline="Trazos Vivos",
                component="svg_draw",
                props={
                    "writing_head": True,
                    "paths": [
                        {"d": "M 80 500 Q 440 200 800 120", "at": 0.2, "duration": 1.2},
                    ],
                    "strike_through": {"text": "Mérito propio", "x": 440, "y": 240, "at": 1.8},
                },
            ),
            SceneSpec(
                id="sc_3d",
                start=10.0,
                end=15.0,
                headline="Escena 3D",
                component="scene_3d",
                props={
                    "preset": "scales",
                    "render_style": "edges",
                    "dot_grid": True,
                    "camera_orbit": True,
                },
            ),
        ],
    )

    html_out, gsap_out = build_storyboard_html_and_gsap(sb)
    assert "sc_map_ic_world" in html_out
    assert "sc_map_conn_0" in html_out
    assert "MotionPathPlugin" in gsap_out
    assert "sc_draw_path_0" in html_out
    assert "sc_draw_strike_line" in html_out
    assert "sc_3d_canvas3d" in html_out
    assert "preserveDrawingBuffer: true" in html_out
    assert "requestAnimationFrame" not in html_out
    assert "requestAnimationFrame" not in gsap_out
    assert 'window.__hf3d["sc_3d"]' in gsap_out

    src_html = REPO_ROOT / "templates" / "explainer_scenes_9_16" / "index.html"
    proj_dir = tmp_path / "proj_3d"
    proj_dir.mkdir()
    html_file = proj_dir / "index.html"
    html_file.write_text(src_html.read_text(encoding="utf-8"), encoding="utf-8")

    inject_storyboard_into_html(html_file, sb)
    injected = html_file.read_text(encoding="utf-8")
    scenes_css_file = proj_dir / "styles" / "scenes.css"
    scenes_css = (
        scenes_css_file.read_text(encoding="utf-8") if scenes_css_file.exists() else injected
    )
    assert "<!-- @three-runtime:start -->" in injected
    assert '"three": "./assets/vendor/three.module.js"' in injected
    assert "MotionPathPlugin.min.js" in injected
    assert ".ng-ic-viewport" in scenes_css
    assert ".ng-draw-svg" in scenes_css
    assert ".ng-3d-canvas" in scenes_css
    assert (proj_dir / "assets" / "vendor" / "three.module.js").exists()
    assert (proj_dir / "assets" / "vendor" / "three.core.js").exists()
    assert (proj_dir / "assets" / "vendor" / "MotionPathPlugin.min.js").exists()

    # Fail-fast si falta node_modules/three en lugar de omitir silenciosamente
    empty_repo = tmp_path / "empty_repo"
    empty_repo.mkdir()
    monkeypatch.setattr("video_pipeline.scenes.asset_sync.REPO_ROOT", empty_repo)
    proj_missing = tmp_path / "proj_3d_missing"
    proj_missing.mkdir()
    html_missing = proj_missing / "index.html"
    html_missing.write_text(src_html.read_text(encoding="utf-8"), encoding="utf-8")
    with pytest.raises(FileNotFoundError, match="pnpm install"):
        inject_storyboard_into_html(html_missing, sb)


def test_video_clip_hybrid_component_modes_and_asset_sync(tmp_path: Path):
    sb = StoryboardSpec(
        title="Hybrid Video + Explainer",
        duration=12.0,
        scenes=[
            SceneSpec(
                id="sc_vfull",
                start=0.0,
                end=4.0,
                headline="Intro Presentador",
                component="video_clip",
                props={"src": "cut.mp4", "layout_mode": "full", "title": "Bienvenida"},
            ),
            SceneSpec(
                id="sc_vpip",
                start=4.0,
                end=8.0,
                headline="Análisis en Vivo",
                component="video_clip",
                props={
                    "src": "cut.mp4",
                    "layout_mode": "pip",
                    "tag": "EN VIVO",
                    "title": "Puntos Clave",
                    "items": ["Paso 1", "Paso 2"],
                },
            ),
            SceneSpec(
                id="sc_vcard",
                start=8.0,
                end=12.0,
                headline="Demostración",
                component="video_clip",
                props={"src": "demo.mp4", "layout_mode": "card", "subtitle": "Clip B-Roll"},
            ),
        ],
    )
    html_out, gsap_out = build_storyboard_html_and_gsap(sb)
    assert 'data-start="0.00" data-duration="4.00"' in html_out
    assert 'data-start="4.00" data-duration="4.00"' in html_out
    assert 'data-start="8.00" data-duration="4.00"' in html_out
    assert "ng-vid-mode-full" in html_out
    assert "ng-vid-mode-pip" in html_out
    assert "ng-vid-mode-card" in html_out
    assert "sc_vpip_vitem_0" in gsap_out

    src_html = REPO_ROOT / "templates" / "explainer_scenes_9_16" / "index.html"
    proj_dir = tmp_path / "proj_hybrid"
    proj_dir.mkdir()
    html_file = proj_dir / "index.html"
    html_file.write_text(src_html.read_text(encoding="utf-8"), encoding="utf-8")

    # Sin demo.mp4 en cascada debe fallar explícitamente (cero fallback silencioso a cut.mp4)
    with pytest.raises(FileNotFoundError, match="demo.mp4"):
        inject_storyboard_into_html(html_file, sb)

    # Con demo.mp4 presente en el proyecto o cascada, la sincronización culmina con éxito
    (proj_dir / "assets" / "videos").mkdir(parents=True, exist_ok=True)
    (proj_dir / "assets" / "videos" / "demo.mp4").write_bytes(b"\x00\x00\x00\x18ftypmp42")
    inject_storyboard_into_html(html_file, sb)
    assert (proj_dir / "cut.mp4").exists()
    assert (proj_dir / "assets" / "videos" / "demo.mp4").exists()
