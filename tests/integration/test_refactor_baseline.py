"""Tests de caracterización (golden y contrato CLI) — Línea base de refactorización.

Estos tests congelan el comportamiento observable (HTML, CSS, GSAP, FCPXML, registro
de componentes, cascada de workspace y contrato de los 17 subcomandos CLI) antes de
iniciar la reorganización arquitectónica, garantizando cero pérdida de funcionalidad.
"""

from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

import pytest

from video_pipeline import export as nle_export
from video_pipeline import scenes
from video_pipeline.design import facade as styles
from video_pipeline.domain import paths as workspace
from video_pipeline.domain.runtime import REPO_ROOT

EXPECTED_CLI_COMMANDS = (
    "produce",
    "captions",
    "cut",
    "transcribe",
    "scaffold",
    "style",
    "check",
    "render",
    "storyboard",
    "shots",
    "catalog",
    "preview-sheet",
    "thumbnail",
    "assets",
    "artcraft",
    "blender",
    "image",
    "manim",
    "genai",
    "export-nle",
    "profiles",
    "sfx",
    "beats",
    "analyze",
    "history",
)

EXPECTED_COMPONENTS = (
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
)

GOLDEN_STORYBOARD_HASHES = {
    "explainer_scenes_9_16": {
        "html": "55761832cd33a16b91cb72c945863751aa09718cf21540f099ae68fc263a9d7a",
        "gsap": "f80a84b0c4b262c3f387a74f41af8daa77438fa56c82aed6fd1e8d97d01b01d5",
        "css": "d0bbc8b7c8fe462ad21ba21ea74cfdf5274cd0a4bca1283d4107855ac23a5df3",
    },
    "explainer_scenes_16_9": {
        "html": "a365600cc24995a29be794b7e6ca43bcb9c3578693aa2d68c8badefcb1e0d094",
        "gsap": "dc384650c67bda3d8e4a49ddd8ffd0db6b2d63885634c7b1b05c98a1991bc592",
        "css": "1b162fc074f9b5f29fbc750ddb9888fb535bd54b67629fe5c8787ed6e46a5fec",
    },
}

GOLDEN_ALL_SCENES_CSS_HASH = "7aa4fafed2e6b5f5a435a6cb9375690b972a6bab9d4d9856c2b3138bd7637eaf"

GOLDEN_STYLE_HASHES = {
    "cinematic:clean_light": "c3df49ea4134a7a75a6c886b256b83ee13aa81748ce8421e6aa2d35a259ccfa5",
    "cinematic:dark_violet": "35a270ae31b9f4671eee5dd83fa45e5bcba6cd2758b250bc5fcf54809696865d",
    "cinematic:editorial_bright": "9dbc9977a368e675ab9a924a15e028f923aa3d3933fe379445b97cb3d9e795d0",
    "cinematic:paper_warm": "f101421bf76877e632ecdd84829f94cf2854f904d623bcd951baa2d5705de22d",
    "clean:clean_light": "16802774cac702aee316add4b5f96ffcc2bc8a00d471fe72c39f89e92b8a8ca7",
    "clean:dark_violet": "0c17a6f68ef334ed5f30d255ce158d4a75180303c87f7a5db7d87b7a69079c03",
    "clean:editorial_bright": "a3c001a52b381b3e42ae09baecba776a34f1410678d6d8c272b58bb2aebede41",
    "clean:paper_warm": "4ac70a129210cb545744c9db5d864e4a2cdc9e5c20fd09239182c091f3e9ac65",
    "editorial:clean_light": "702e381ef12d02a80ffa7729f8ad2d5a330f122b13956486923d2dd45c132ffa",
    "editorial:dark_violet": "f327d5d242d775b170f4898e8af123bcfce491a13e50aee2c0e685135c85204f",
    "editorial:editorial_bright": "20f183f9d6345b94f085c3651339999c3292eef98da5a2287497c2304b8561c0",
    "editorial:paper_warm": "e6de517895e8a4955a87e15aff912c1889038323b0ef8342f03bcaa134753f11",
}

GOLDEN_FCPXML_HASH = "00605eb0406490b0fef3c8a03745f0553201fdedf445858d89c86e55c133323c"


def _sha256(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def test_component_registry_exact_contract() -> None:
    assert tuple(scenes.COMPONENT_REGISTRY.keys()) == EXPECTED_COMPONENTS
    assert len(scenes.COMPONENT_REGISTRY) == 42


@pytest.mark.parametrize("template_name", ["explainer_scenes_9_16", "explainer_scenes_16_9"])
def test_storyboard_compilation_golden(template_name: str) -> None:
    sb_path = REPO_ROOT / "templates" / template_name / "storyboard.json"
    storyboard = scenes.load_storyboard(sb_path)
    html, gsap = scenes.build_storyboard_html_and_gsap(storyboard)
    used_components = {scene.component for scene in storyboard.scenes}
    css = scenes.build_scenes_css(used_components)

    expected = GOLDEN_STORYBOARD_HASHES[template_name]
    assert _sha256(html) == expected["html"]
    assert _sha256(gsap) == expected["gsap"]
    assert _sha256(css) == expected["css"]


def test_all_scenes_css_golden() -> None:
    assert _sha256(scenes.build_scenes_css(None)) == GOLDEN_ALL_SCENES_CSS_HASH


def test_design_system_matrix_golden() -> None:
    layout = styles.get_layout_variant(styles.DEFAULT_LAYOUT)
    caption_style = styles.get_caption_style(styles.DEFAULT_CAPTION_STYLE)
    for design_key in sorted(styles.DESIGN_SYSTEMS.keys()):
        design = styles.get_design_system(design_key)
        for theme_key in sorted(styles.THEMES.keys()):
            theme = styles.get_theme(theme_key)
            combined = (
                styles.build_root_css_block(theme, design, layout)
                + "\n"
                + styles.generate_design_structural_css(design, layout)
                + "\n"
                + styles.generate_caption_css(caption_style)
            )
            assert _sha256(combined) == GOLDEN_STYLE_HASHES[f"{design_key}:{theme_key}"]


def test_fcpxml_generation_golden() -> None:
    seg = nle_export.TimelineSegment(index=1, slug="intro", label="Intro", start=0.0, end=3.5)
    clip = nle_export.ExportedClip(
        segment=seg,
        video_path=Path("clips/01_intro.mp4"),
        overlay_path=None,
    )
    stem = nle_export.ExportedStem(
        kind="voice",
        label="Voice",
        path=Path("stems/voice.wav"),
        duration=3.5,
    )
    xml = nle_export.build_fcpxml(
        project_name="golden_demo",
        width=1080,
        height=1920,
        fps=30,
        total_duration=3.5,
        clips=[clip],
        stems=[stem],
    )
    cwd_uri = Path.cwd().resolve().as_uri().rstrip("/")
    assert f"{cwd_uri}/clips/01_intro.mp4" in xml
    assert f"{cwd_uri}/stems/voice.wav" in xml
    normalized_xml = xml.replace(cwd_uri, "file:///WORKSPACE")
    assert _sha256(normalized_xml) == GOLDEN_FCPXML_HASH


def test_workspace_asset_cascade_folder_name_agnostic(tmp_path: Path) -> None:
    custom_engine = tmp_path / "renamed-engine-folder"
    custom_ws = tmp_path / "external-client-studio"
    project_dir = custom_ws / "canal-a" / "ep01"
    for d in [
        project_dir / "assets" / "icons",
        custom_ws / "canal-a" / "assets" / "icons",
        custom_ws / "assets" / "icons",
        custom_engine / "assets" / "icons",
    ]:
        d.mkdir(parents=True, exist_ok=True)

    search_dirs = workspace.resolve_asset_search_dirs(
        "icons",
        project_dir=project_dir,
        channel="canal-a",
        workspace_root=custom_ws,
        base_dir=custom_engine,
    )
    assert search_dirs[0] == (project_dir / "assets" / "icons").resolve()
    assert (custom_ws / "canal-a" / "assets" / "icons").resolve() in search_dirs
    assert (custom_ws / "assets" / "icons").resolve() in search_dirs
    assert search_dirs[-1] == (custom_engine / "assets" / "icons").resolve()


def test_cli_subcommands_contract() -> None:
    proc = subprocess.run(
        [sys.executable, "-m", "video_pipeline", "--help"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    for cmd in EXPECTED_CLI_COMMANDS:
        assert cmd in proc.stdout, f"Falta subcomando CLI en --help: {cmd}"


def test_cli_sfx_subcommand_dispatches(monkeypatch: pytest.MonkeyPatch) -> None:
    from video_pipeline.cli import app
    from video_pipeline.cli.commands import media

    calls: list[tuple[str, bool]] = []
    monkeypatch.setattr(app, "ensure_local_venv", lambda: None)
    monkeypatch.setattr(
        media, "ensure_sfx_assets", lambda *, force=False: calls.append(("sfx", force)) or {}
    )
    monkeypatch.setattr(
        media, "ensure_music_assets", lambda *, force=False: calls.append(("music", force)) or {}
    )
    monkeypatch.setattr(sys, "argv", ["video-pipeline", "sfx", "--force"])
    app.main()
    assert calls == [("sfx", True), ("music", True)]
