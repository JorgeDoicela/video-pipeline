"""Tests unitarios para micro-edición de acción en video_clip y transiciones hard_cut/impact_cut."""

from __future__ import annotations

import json
from pathlib import Path

from video_pipeline.scenes.compiler import (
    build_storyboard_html_and_gsap,
    load_storyboard,
)
from video_pipeline.scenes.events import resolve_storyboard_events


def test_hard_cut_and_impact_cut_suppress_prev_fadeout(tmp_path: Path) -> None:
    sb_file = tmp_path / "storyboard.json"
    sb_file.write_text(
        json.dumps(
            {
                "title": "Action Cut",
                "duration": 9.0,
                "aspect_ratio": "16:9",
                "presentation": "full_bleed",
                "clip_audio": True,
                "clip_audio_volume": 1.05,
                "music_volume": 0.42,
                "scenes": [
                    {
                        "id": "s1",
                        "start": 0.0,
                        "end": 3.0,
                        "headline": "",
                        "component": "video_clip",
                        "transition": "hard_cut",
                        "props": {
                            "src": "a.mp4",
                            "layout_mode": "full",
                            "ken_burns": False,
                            "object_position": "center top",
                        },
                    },
                    {
                        "id": "s2",
                        "start": 3.0,
                        "end": 6.0,
                        "headline": "",
                        "component": "video_clip",
                        "transition": "hard_cut",
                        "props": {
                            "src": "b.mp4",
                            "layout_mode": "full",
                            "ken_burns": False,
                            "impact_frames": [{"at": 1.2, "style": "bw", "duration": 0.08}],
                            "camera_shakes": [{"at": 1.2, "intensity": 20, "duration": 0.24}],
                        },
                    },
                    {
                        "id": "s3",
                        "start": 6.0,
                        "end": 9.0,
                        "headline": "",
                        "component": "video_clip",
                        "transition": "impact_cut",
                        "props": {"src": "c.mp4", "layout_mode": "full", "ken_burns": False},
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    sb = load_storyboard(sb_file)
    assert sb.clip_audio is True
    assert sb.clip_audio_volume == 1.05
    assert sb.music_volume == 0.42

    html, gsap = build_storyboard_html_and_gsap(sb)
    assert "object-position: center top;" in html
    assert 'tl.set("#s1", { display: "none", opacity: 0 }, 3.000);' in gsap
    assert 'tl.set("#s2", { display: "flex", opacity: 1 }, 3.000);' in gsap
    assert 'tl.set("#s2", { display: "none", opacity: 0 }, 6.000);' in gsap
    assert "grayscale(1) contrast(3.0) brightness(2.2)" in gsap
    # Impact frame en 3.0 + 1.2 = 4.200 -> 4.280
    assert (
        'tl.set("#s2_vid_el", { filter: "grayscale(1) contrast(3.4) brightness(1.35)" }, 4.200);'
        in gsap
    )
    assert 'tl.set("#s2_vid_el", { filter: "none" }, 4.280);' in gsap
    # Camera shake determinista en #s2_vid_wrap (aislado de ken_burns en #s2_vid_frame)
    assert 'tl.to("#s2_vid_wrap"' in gsap
    assert "x: 0, y: 0, rotation: 0, scale: 1" in gsap


def test_camera_shakes_do_not_overlap_ken_burns_target(tmp_path: Path) -> None:
    sb_file = tmp_path / "storyboard.json"
    sb_file.write_text(
        json.dumps(
            {
                "title": "No Scale Overlap",
                "duration": 6.0,
                "aspect_ratio": "9:16",
                "presentation": "full_bleed",
                "scenes": [
                    {
                        "id": "sc1",
                        "start": 0.0,
                        "end": 6.0,
                        "headline": "",
                        "component": "video_clip",
                        "props": {
                            "src": "a.mp4",
                            "layout_mode": "full",
                            "ken_burns": True,
                            "camera_shakes": [{"at": 2.0, "intensity": 12, "duration": 0.25}],
                        },
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    sb = load_storyboard(sb_file)
    _, gsap = build_storyboard_html_and_gsap(sb)
    assert 'tl.fromTo("#sc1_vid_frame", { scale: 1.0 }, { scale: 1.03' in gsap
    assert 'tl.to("#sc1_vid_wrap"' in gsap
    assert 'tl.to("#sc1_vid_frame"' not in gsap


def test_resolve_storyboard_events_resolves_beats_in_video_clip_action_props(
    tmp_path: Path,
) -> None:
    sb_file = tmp_path / "storyboard.json"
    sb_file.write_text(
        json.dumps(
            {
                "title": "Beat Sync Action",
                "duration": 6.0,
                "aspect_ratio": "16:9",
                "scenes": [
                    {
                        "id": "s1",
                        "start": 2.0,
                        "end": 6.0,
                        "headline": "",
                        "component": "video_clip",
                        "props": {
                            "src": "a.mp4",
                            "layout_mode": "full",
                            "impact_frames": [{"beat": 2, "style": "flash", "duration": 0.06}],
                            "camera_shakes": [{"beat": 3, "intensity": 16, "duration": 0.22}],
                        },
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    sb = load_storyboard(sb_file)
    resolved = resolve_storyboard_events(sb, beats=[0.5, 1.5, 3.25, 4.75])
    imp = resolved.scenes[0].props["impact_frames"][0]
    shk = resolved.scenes[0].props["camera_shakes"][0]
    assert imp["at"] == 1.25
    assert shk["at"] == 2.75
