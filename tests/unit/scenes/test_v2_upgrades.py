"""Pruebas unitarias para temas por escena, subtítulos adaptativos, Frame 0, snap-to-beats y sub-composiciones."""

from __future__ import annotations

from pathlib import Path

import pytest

from video_pipeline.audio.mix import build_sfx_mix_command
from video_pipeline.captions.sync import generate_html_and_gsap
from video_pipeline.scenes import (
    SceneSpec,
    StoryboardSpec,
    build_storyboard_html_and_gsap,
    extract_scene_color_schemes,
    inject_storyboard_into_html,
    snap_storyboard_to_beats,
    validate_storyboard,
)


def test_scene_theme_override_and_adaptive_captions() -> None:
    sb = StoryboardSpec(
        title="Multi Act Theme",
        duration=6.0,
        scenes=[
            SceneSpec(
                id="sc_dark",
                start=0.0,
                end=3.0,
                headline="",
                component="retro_hero",
                theme="dark_violet",
                props={"title": "ACTO OSCURO", "highlight": "UNO"},
            ),
            SceneSpec(
                id="sc_light",
                start=3.0,
                end=6.0,
                headline="",
                component="mosaic_tunnel",
                theme="editorial_bright",
                props={"kicker": "ACTO CLARO", "highlight": "DOS"},
            ),
        ],
    )
    report = validate_storyboard(sb)
    assert report.valid

    html_out, _ = build_storyboard_html_and_gsap(sb)
    assert 'data-scene-theme="dark_violet"' in html_out
    assert 'data-scene-theme="editorial_bright"' in html_out
    assert "--bg: #06060a;" in html_out
    assert "--bg: #ebe5d9;" in html_out

    schemes = extract_scene_color_schemes(sb)
    assert schemes == [(0.0, 3.0, "dark"), (3.0, 6.0, "light")]

    groups = [
        [{"word": "Hola", "start": 0.5, "end": 1.2}],
        [{"word": "Mundo", "start": 4.0, "end": 4.8}],
    ]
    cap_html, _ = generate_html_and_gsap(groups, scene_schemes=schemes)
    assert 'id="cg_0" class="caption-phrase caption-on-dark"' in cap_html
    assert 'id="cg_1" class="caption-phrase caption-on-light"' in cap_html


def test_validator_rejects_invalid_scene_theme() -> None:
    sb = StoryboardSpec(
        title="Bad Theme",
        duration=3.0,
        scenes=[
            SceneSpec(
                id="sc_1",
                start=0.0,
                end=3.0,
                headline="",
                component="retro_hero",
                theme="neon_invalid",
            )
        ],
    )
    report = validate_storyboard(sb)
    assert not report.valid
    assert any(i.field == "theme" for i in report.errors)


def test_opening_scene_frame_zero_visible_in_commercial_components() -> None:
    sb = StoryboardSpec(
        title="Frame 0 Check",
        duration=3.0,
        scenes=[
            SceneSpec(
                id="sc_open",
                start=0.0,
                end=3.0,
                headline="",
                component="mosaic_tunnel",
                props={"kicker": "HOOK", "highlight": "VISIBLE"},
            )
        ],
    )
    html_out, gsap_out = build_storyboard_html_and_gsap(sb)
    # En Frame 0 (start == 0.0), el titular protagonista no debe iniciar oculto con opacity:0
    assert '<div id="sc_open_mt_hl" class="ng-mt-hl">VISIBLE</div>' in html_out
    assert 'tl.fromTo("#sc_open_mt_hl", { scale: 0.92 }' in gsap_out


def test_snap_storyboard_to_beats_respects_cue_word_and_bounds() -> None:
    sb = StoryboardSpec(
        title="Beats Snap",
        duration=9.0,
        scenes=[
            SceneSpec(id="s1", start=0.0, end=3.0, headline="", component="retro_hero"),
            SceneSpec(id="s2", start=3.0, end=6.0, headline="", component="mosaic_tunnel"),
            SceneSpec(
                id="s3",
                start=6.0,
                end=9.0,
                headline="",
                component="kinetic_typo",
                cue_word="final",
            ),
        ],
    )
    beats = [0.0, 1.5, 2.85, 4.5, 5.9, 7.5, 9.0]
    snapped = snap_storyboard_to_beats(sb, beats, max_shift=0.35)

    assert snapped.scenes[0].start == 0.0
    assert snapped.scenes[0].end == pytest.approx(2.85)
    assert snapped.scenes[1].start == pytest.approx(2.85)
    # s3 tiene cue_word -> su frontera en 6.0 NO se mueve
    assert snapped.scenes[1].end == pytest.approx(6.0)
    assert snapped.scenes[2].start == pytest.approx(6.0)
    assert snapped.scenes[2].end == pytest.approx(9.0)


def test_audio_mix_command_pads_and_trims_to_exact_duration(tmp_path: Path) -> None:
    voice = tmp_path / "voice.wav"
    voice.write_bytes(b"RIFF0000WAVE")
    out_wav = tmp_path / "audio_mix.wav"
    cmd = build_sfx_mix_command(
        voice_path=voice,
        events=[],
        total_duration=12.5,
        output_wav=out_wav,
    )
    fc = cmd[cmd.index("-filter_complex") + 1]
    assert "apad=whole_dur=12.500" in fc
    assert "atrim=0:12.500" in fc


def test_split_compositions_writes_scene_files_and_mounts_slots(tmp_path: Path) -> None:
    html_file = tmp_path / "index.html"
    styles_dir = tmp_path / "styles"
    styles_dir.mkdir()
    (styles_dir / "scenes.css").write_text(
        "/* @scenes-css:start */\n/* @scenes-css:end */\n", encoding="utf-8"
    )
    html_file.write_text(
        """<!DOCTYPE html>
<html>
<head><link rel="stylesheet" href="styles/scenes.css" data-pipeline-css="scenes" /></head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="6" data-width="1080" data-height="1920">
<!-- @scenes:start --><!-- @scenes:end -->
<!-- @captions:start --><div id="captions-container" class="caption-bar"></div><!-- @captions:end -->
</div>
<script>
const tl = gsap.timeline({ paused: true });
// @scenes-gsap:start
// @scenes-gsap:end
</script>
</body>
</html>""",
        encoding="utf-8",
    )

    sb = StoryboardSpec(
        title="Split Comp",
        duration=6.0,
        scenes=[
            SceneSpec(id="sc_a", start=0.0, end=3.0, headline="", component="retro_hero"),
            SceneSpec(id="sc_b", start=3.0, end=6.0, headline="", component="mosaic_tunnel"),
        ],
    )
    inject_storyboard_into_html(html_file, sb, split_compositions=True)

    assert (tmp_path / "compositions" / "sc_a.html").is_file()
    assert (tmp_path / "compositions" / "sc_b.html").is_file()
    root_html = html_file.read_text(encoding="utf-8")
    assert 'data-composition-id="sc_a"' in root_html
    assert 'data-composition-id="sc_b"' in root_html
    assert 'data-composition-src="./compositions/sc_a.html"' in root_html
    assert 'data-composition-src="./compositions/sc_b.html"' in root_html
    assert 'if (document.getElementById("progress-bar"))' in root_html
    sub_a = (tmp_path / "compositions" / "sc_a.html").read_text(encoding="utf-8")
    assert 'data-composition-id="sc_a"' in sub_a
    assert 'window.__timelines["sc_a"] = tl;' in sub_a


def test_validator_file_warns_on_unknown_scene_and_overlay_keys(tmp_path: Path) -> None:
    import json

    from video_pipeline.scenes.validator import validate_storyboard_file

    sb_file = tmp_path / "storyboard.json"
    sb_file.write_text(
        json.dumps(
            {
                "title": "Unknown Keys",
                "duration": 5.0,
                "scenes": [
                    {
                        "id": "s1",
                        "start": 0.0,
                        "end": 5.0,
                        "duration": 5.0,
                        "component": "retro_hero",
                        "overlays": [
                            {
                                "type": "callout_tag",
                                "position": "top_right",
                                "text": "Mal anidado",
                            }
                        ],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    report = validate_storyboard_file(sb_file)
    assert report.valid
    warn_fields = {w.field for w in report.warnings}
    assert "duration" in warn_fields
    assert "overlays[0].text" in warn_fields


def test_adaptive_captions_align_with_cue_word_scene_themes() -> None:
    from video_pipeline.scenes.compiler import align_storyboard_to_transcript

    sb = StoryboardSpec(
        title="Cue Align",
        duration=10.0,
        scenes=[
            SceneSpec(
                id="s1",
                start=0.0,
                end=2.5,
                headline="",
                component="retro_hero",
                theme="editorial_bright",
            ),
            SceneSpec(
                id="s2",
                start=2.5,
                end=5.0,
                cue_word="oscuro",
                headline="",
                component="dossier_stamp",
                theme="dark_violet",
            ),
        ],
    )
    transcript = {
        "segments": [
            {
                "words": [
                    {"word": "inicio", "start": 0.5, "end": 1.0},
                    {"word": "oscuro", "start": 6.0, "end": 6.8},
                    {"word": "final", "start": 7.5, "end": 8.5},
                ]
            }
        ]
    }
    aligned = align_storyboard_to_transcript(sb, transcript, total_duration=10.0)
    schemes = extract_scene_color_schemes(aligned)
    groups = [
        [{"word": "inicio", "start": 0.5, "end": 1.0}],
        [{"word": "final", "start": 7.5, "end": 8.5}],
    ]
    cap_html, _ = generate_html_and_gsap(groups, scene_schemes=schemes)
    assert 'id="cg_0" class="caption-phrase caption-on-light"' in cap_html
    assert 'id="cg_1" class="caption-phrase caption-on-dark"' in cap_html


def test_video_clip_talking_head_modes_timeline_terminal_rec_hud() -> None:
    sb = StoryboardSpec(
        title="Talking Head Creator",
        duration=12.0,
        scenes=[
            SceneSpec(
                id="sc_open",
                start=0.0,
                end=4.0,
                headline="",
                component="video_clip",
                props={"src": "cut.mp4", "layout_mode": "full", "sync_to_scene": True},
            ),
            SceneSpec(
                id="sc_tl",
                start=4.0,
                end=8.0,
                headline="",
                component="video_clip",
                props={
                    "src": "cut.mp4",
                    "layout_mode": "pip",
                    "panel_mode": "timeline",
                    "track_label": "NLE SYNC",
                    "sync_to_scene": True,
                },
            ),
            SceneSpec(
                id="sc_term",
                start=8.0,
                end=12.0,
                headline="",
                component="video_clip",
                props={
                    "src": "cut.mp4",
                    "layout_mode": "pip",
                    "panel_mode": "terminal",
                    "rec_hud": True,
                    "terminal_title": "Claude Code",
                    "command": "> /editar",
                    "sync_to_scene": True,
                },
            ),
        ],
    )
    report = validate_storyboard(sb)
    assert report.valid

    html_out, gsap_out = build_storyboard_html_and_gsap(sb)
    assert "ng-vid-panel-timeline" in html_out
    assert "ng-vid-panel-terminal" in html_out
    assert "ng-vid-rec-hud" in html_out
    # Playhead debe animarse con transform x (no left) para cumplir StaticGuard
    assert 'tl.fromTo("#sc_tl_vid_playhead", { x: 0 }' in gsap_out
    # Escena de apertura en t=0 no debe iniciar con opacity: 0
    assert 'tl.fromTo("#sc_open_vid_frame", { scale: 1.0 }' in gsap_out
