"""Tests unitarios para el motor declarativo multi-plano `video_pipeline.shots`."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from video_pipeline.integrations.genai.client import GenAIMediaResult
from video_pipeline.shots import (
    build_seed_shotlist,
    compile_shotlist_to_storyboard,
    inspect_shotlist_status,
    load_shotlist,
    order_bible_topologically,
    run_shotlist,
    validate_shotlist,
)


def test_seed_presets_load_and_validate_cleanly(tmp_path: Path) -> None:
    for preset in ("anime_duel", "cinema_trailer"):
        p = tmp_path / f"{preset}.json"
        p.write_text(json.dumps(build_seed_shotlist(preset, title="Test")), encoding="utf-8")
        spec = load_shotlist(p)
        assert validate_shotlist(spec) == []


def test_validate_catches_cycles_and_invalid_prev_last_frame(tmp_path: Path) -> None:
    p = tmp_path / "bad.json"
    p.write_text(
        json.dumps(
            {
                "title": "Bad",
                "bible": [
                    {"id": "a", "kind": "character", "prompt": "p", "refs": ["b"]},
                    {"id": "b", "kind": "keyframe", "prompt": "p", "refs": ["a"]},
                ],
                "shots": [
                    {
                        "id": "s1",
                        "prompt": "fight",
                        "duration": 7,
                        "first_frame": "prev_last_frame",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    spec = load_shotlist(p)
    errs = validate_shotlist(spec)
    assert any("Dependencia circular" in e for e in errs)
    assert any("prev_last_frame" in e for e in errs)


def test_topological_order_places_dependencies_first(tmp_path: Path) -> None:
    p = tmp_path / "order.json"
    p.write_text(
        json.dumps(
            {
                "title": "Order",
                "bible": [
                    {
                        "id": "kf_main",
                        "kind": "keyframe",
                        "prompt": "kf",
                        "refs": ["hero_a", "hero_b"],
                    },
                    {"id": "hero_a", "kind": "character", "prompt": "a"},
                    {"id": "hero_b", "kind": "character", "prompt": "b"},
                ],
                "shots": [{"id": "s1", "prompt": "go", "duration": 5}],
            }
        ),
        encoding="utf-8",
    )
    spec = load_shotlist(p)
    ordered_ids = [b.id for b in order_bible_topologically(spec.bible)]
    assert ordered_ids.index("hero_a") < ordered_ids.index("kf_main")
    assert ordered_ids.index("hero_b") < ordered_ids.index("kf_main")


def test_run_shotlist_dry_run_and_mocked_execution_with_prev_last_frame(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    proj = tmp_path / "my-anime"
    proj.mkdir()
    spec_path = proj / "shots.json"
    spec_path.write_text(
        json.dumps(build_seed_shotlist("anime_duel", title="Mock Duel")),
        encoding="utf-8",
    )
    spec = load_shotlist(spec_path)

    # 1. Dry-run no toca API ni disco
    dry = run_shotlist(proj, spec, dry_run=True)
    assert dry.dry_run is True
    assert any(a.startswith("PLAN bible:ref_hero_a") for a in dry.actions)
    assert any(a.startswith("PLAN shot:shot_01_clash") for a in dry.actions)
    assert dry.storyboard_path is None

    # 2. Ejecución real mockeando GenAI + extract_last_frame
    def fake_img(prompt, **kwargs):
        out = proj / "assets" / "images" / f"{kwargs['slug']}.jpg"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b"jpg")
        return GenAIMediaResult(kind="image", model="m", output_path=out, interaction_id=None)

    video_calls: list[dict] = []

    def fake_vid(prompt, **kwargs):
        video_calls.append(kwargs)
        out = proj / "assets" / "videos" / f"{kwargs['slug']}.mp4"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b"mp4")
        return GenAIMediaResult(kind="video", model="m", output_path=out, interaction_id=None)

    def fake_mus(prompt, **kwargs):
        assert kwargs.get("normalize_wav") is True
        out = proj / "assets" / "music" / f"{kwargs['slug']}.wav"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b"wav")
        return GenAIMediaResult(kind="music", model="m", output_path=out, interaction_id=None)

    def fake_last_frame(vid: Path, out: Path) -> Path:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b"png")
        return out

    monkeypatch.setattr("video_pipeline.integrations.genai.generate_genai_image", fake_img)
    monkeypatch.setattr("video_pipeline.integrations.genai.generate_genai_video", fake_vid)
    monkeypatch.setattr("video_pipeline.integrations.genai.generate_genai_music", fake_mus)
    monkeypatch.setattr("video_pipeline.shots.runner.extract_last_frame", fake_last_frame)

    summary = run_shotlist(proj, spec, dry_run=False)
    assert len(summary.bible_generated) == 3
    assert len(summary.shots_generated) == 2
    assert summary.music_generated is True
    assert summary.storyboard_path is not None and summary.storyboard_path.is_file()
    # Verificar que shot_02 recibió el último fotograma extraído de shot_01
    assert video_calls[1]["first_frame"].name == "_last_shot_01_clash.png"

    # 3. Segunda ejecución es 100% idempotente (reutiliza todo sin llamar API)
    mock_boom = MagicMock(side_effect=AssertionError("No debe volver a llamar a la API"))
    monkeypatch.setattr("video_pipeline.integrations.genai.generate_genai_video", mock_boom)
    summary2 = run_shotlist(proj, spec, dry_run=False)
    assert len(summary2.shots_reused) == 2
    assert len(summary2.bible_reused) == 3
    assert summary2.music_reused is True

    # 4. Status reporta todo READY y compilación a storyboard.json mantiene clip_audio + impact_frames
    st = inspect_shotlist_status(proj, spec)
    assert all(x["status"] == "READY" for x in st["bible"])
    assert all(x["status"] == "READY" for x in st["shots"])
    sb_path = compile_shotlist_to_storyboard(proj, spec)
    sb_data = json.loads(sb_path.read_text(encoding="utf-8"))
    assert sb_data["clip_audio"] is True
    assert sb_data["scenes"][0]["props"]["impact_frames"][0]["style"] == "bw"
    assert sb_data["scenes"][1]["transition"] == "impact_cut"


def test_shotlist_accepts_string_postfx_preset(tmp_path: Path) -> None:
    shots_file = tmp_path / "shots.json"
    shots_file.write_text(
        json.dumps(
            {
                "title": "Postfx String Test",
                "postfx": "editorial_film",
                "shots": [
                    {
                        "id": "shot_01",
                        "duration": 3,
                        "prompt": "Plano de prueba",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    spec = load_shotlist(shots_file)
    assert spec.postfx == "editorial_film"
    assert validate_shotlist(spec) == []

    bad_shots = tmp_path / "bad_shots.json"
    bad_shots.write_text(
        json.dumps(
            {
                "title": "Bad Shotlist",
                "postfx": "preset_inventado",
                "music_slug": "../escape",
                "bible": [
                    {
                        "id": "char_a",
                        "kind": "character",
                        "prompt": "Hero",
                        "slug": "../../evil",
                        "aspect_ratio": "21:9",
                    }
                ],
                "shots": [
                    {
                        "id": "shot_01",
                        "duration": 3,
                        "prompt": "Plano",
                        "slug": "../shot_evil",
                        "audio_volume": -0.5,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    bad_errors = validate_shotlist(load_shotlist(bad_shots))
    joined = "\n".join(bad_errors)
    assert "postfx.preset" in joined
    assert "music_slug" in joined
    assert "bible 'char_a': slug" in joined
    assert "bible 'char_a': aspect_ratio" in joined
    assert "shot 'shot_01': slug" in joined
    assert "audio_volume" in joined
