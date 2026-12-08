"""Pruebas unitarias para Fase 3 de `video-pipeline brief`: conmutación selectiva a Gemini API."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from video_pipeline.brief import (
    AssetsBrief,
    BriefAssetSpec,
    fulfill_brief_with_api,
    save_assets_brief,
)
from video_pipeline.cli.app import build_parser


def _make_sample_brief(proj: Path) -> Path:
    proj.mkdir(parents=True, exist_ok=True)
    brief = AssetsBrief(
        project="hybrid-api",
        assets=(
            BriefAssetSpec(
                id="dani_call",
                kind="video",
                target="assets/videos/dani_call.mp4",
                prompt="Webcam call",
                aspect_ratio="16:9",
                duration=6,
                resolution="720p",
            ),
            BriefAssetSpec(
                id="caller_3",
                kind="image",
                target="assets/images/caller_3.jpg",
                prompt="Portrait",
                aspect_ratio="16:9",
                size="1K",
            ),
            BriefAssetSpec(
                id="bg_music",
                kind="music",
                target="assets/music/bg_music.wav",
                prompt="Warm instrumental",
            ),
            BriefAssetSpec(
                id="voiceover",
                kind="tts",
                target="assets/audio/voiceover.wav",
                prompt="Hola mundo",
                voice="Orus",
            ),
            BriefAssetSpec(
                id="local_sfx",
                kind="audio",
                target="assets/audio/local_sfx.wav",
                prompt="Local foley",
            ),
        ),
    )
    return save_assets_brief(brief, proj / "assets_brief.json")


def test_fulfill_skips_ready_items_and_respects_dry_run_and_filters(tmp_path: Path) -> None:
    proj = tmp_path / "proj"
    _make_sample_brief(proj)

    # Marcar dani_call como ya ingerido gratis desde inbox/
    ready_vid = proj / "assets" / "videos" / "dani_call.mp4"
    ready_vid.parent.mkdir(parents=True, exist_ok=True)
    ready_vid.write_bytes(b"already-ready-mp4")

    dry = fulfill_brief_with_api(proj, quality="draft", dry_run=True)
    by_id = {r.id: r for r in dry.records}
    assert by_id["dani_call"].action == "skipped_ready"
    assert by_id["caller_3"].action == "would_generate"
    assert by_id["bg_music"].action == "would_generate"
    assert by_id["voiceover"].action == "would_generate"
    assert by_id["local_sfx"].action == "skipped_unsupported"
    assert dry.generated_count == 3

    only_rep = fulfill_brief_with_api(proj, only_ids=["bg_music"], dry_run=True)
    by_only = {r.id: r for r in only_rep.records}
    assert by_only["bg_music"].action == "would_generate"
    assert by_only["caller_3"].action == "skipped_filtered"

    with pytest.raises(ValueError, match="no declarados"):
        fulfill_brief_with_api(proj, only_ids=["inexistente"], dry_run=True)


def test_fulfill_dry_run_validates_missing_turns_file(tmp_path: Path) -> None:
    proj = tmp_path / "proj-missing-turns"
    proj.mkdir()
    brief = AssetsBrief(
        project="proj-missing-turns",
        assets=(
            BriefAssetSpec(
                id="vo",
                kind="tts",
                target="assets/audio/vo.wav",
                turns_file="turns_missing.json",
            ),
        ),
    )
    save_assets_brief(brief, proj / "assets_brief.json")
    with pytest.raises(FileNotFoundError, match="turns_missing.json"):
        fulfill_brief_with_api(proj, dry_run=True)


def test_fulfill_dispatches_only_pending_assets_to_genai(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    proj = tmp_path / "proj-run"
    _make_sample_brief(proj)

    # bg_music ya existe -> NO debe llamar a generate_genai_music
    mus = proj / "assets" / "music" / "bg_music.wav"
    mus.parent.mkdir(parents=True, exist_ok=True)
    mus.write_bytes(b"free-web-music")

    calls: list[tuple[str, Path]] = []

    def _fake_video(*args, **kwargs):
        out = Path(kwargs["output_path"])
        out.write_bytes(b"mp4")
        calls.append(("video", out))
        return SimpleNamespace(output_path=out)

    def _fake_image(*args, **kwargs):
        out = Path(kwargs["output_path"])
        out.write_bytes(b"jpg")
        calls.append(("image", out))
        return SimpleNamespace(output_path=out)

    def _fake_tts(*args, **kwargs):
        out = Path(kwargs["output_path"])
        out.write_bytes(b"wav")
        calls.append(("tts", out))
        return SimpleNamespace(output_path=out)

    def _fake_music(*args, **kwargs):
        raise AssertionError("No debe invocar music porque bg_music ya estaba READY")

    monkeypatch.setattr("video_pipeline.integrations.genai.generate_genai_video", _fake_video)
    monkeypatch.setattr("video_pipeline.integrations.genai.generate_genai_image", _fake_image)
    monkeypatch.setattr("video_pipeline.integrations.genai.generate_genai_tts", _fake_tts)
    monkeypatch.setattr("video_pipeline.integrations.genai.generate_genai_music", _fake_music)

    rep = fulfill_brief_with_api(proj, quality="draft")
    assert rep.generated_count == 3
    assert [c[0] for c in calls] == ["video", "image", "tts"]
    assert (proj / "assets" / "videos" / "dani_call.mp4").is_file()
    assert (proj / "assets" / "images" / "caller_3.jpg").is_file()
    assert (proj / "assets" / "audio" / "voiceover.wav").is_file()


def test_cli_parses_brief_fulfill() -> None:
    parser = build_parser()
    args = parser.parse_args(
        [
            "brief",
            "fulfill",
            "mi-video",
            "--only",
            "dani_call,bg_music",
            "--kind",
            "video,music",
            "--quality",
            "draft",
            "--dry-run",
            "--force",
            "--json",
        ]
    )
    assert args.subcommand == "brief"
    assert args.brief_action == "fulfill"
    assert args.only == "dani_call,bg_music"
    assert args.kind == "video,music"
    assert args.quality == "draft"
    assert args.dry_run is True
    assert args.force is True
    assert args.json is True
