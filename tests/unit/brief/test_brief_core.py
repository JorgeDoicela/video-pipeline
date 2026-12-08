"""Pruebas unitarias para Fase 1 de `video-pipeline brief`: modelo, exportación PROMPTS.md y estado."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from video_pipeline.brief import (
    AssetsBrief,
    BriefAssetSpec,
    evaluate_brief_status,
    export_prompts_md,
    init_assets_brief,
    load_assets_brief,
    save_assets_brief,
)
from video_pipeline.cli.app import build_parser


def test_init_load_and_status_transitions(tmp_path: Path) -> None:
    proj = tmp_path / "demo-brief"
    brief_path = init_assets_brief(proj)
    assert brief_path.is_file()
    assert (proj / "inbox").is_dir()

    brief = load_assets_brief(proj)
    assert brief.project == "demo-brief"
    assert len(brief.assets) == 3

    # Inicialmente todos están PENDING
    st0 = evaluate_brief_status(proj)
    assert st0.ready_count == 0
    assert st0.inbox_count == 0
    assert st0.pending_count == 3
    assert st0.all_ready is False

    # Colocar 1 descarga en inbox/ (por prefijo numerado) y 1 asset ya listo en assets/
    (proj / "inbox" / "01_hero_clip.mov").write_bytes(b"fake-video-bytes")
    music_target = proj / "assets" / "music" / "bg_music.wav"
    music_target.parent.mkdir(parents=True, exist_ok=True)
    music_target.write_bytes(b"RIFF-fake-wav")

    st1 = evaluate_brief_status(proj)
    by_id = {e.id: e for e in st1.entries}
    assert by_id["hero_clip"].status == "INBOX"
    assert by_id["hero_clip"].inbox_match == "01_hero_clip.mov"
    assert by_id["bg_music"].status == "READY"
    assert by_id["voiceover"].status == "PENDING"
    assert st1.ready_count == 1
    assert st1.inbox_count == 1
    assert st1.pending_count == 1


def test_export_prompts_md_renders_clean_blocks_and_turns_preview(tmp_path: Path) -> None:
    proj = tmp_path / "whatsapp-demo"
    proj.mkdir()
    (proj / "turns.json").write_text(
        json.dumps(
            [
                {"speaker": "Narrador", "voice": "Orus", "text": "Todo empieza con un mensaje."},
                {"speaker": "Narrador", "voice": "Orus", "text": "Lo envías. Llega."},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    brief = AssetsBrief(
        project="whatsapp-demo",
        assets=(
            BriefAssetSpec(
                id="dani_call",
                kind="video",
                target="assets/videos/dani_call.mp4",
                prompt="Natural webcam POV video call of Dani smiling.",
                aspect_ratio="16:9",
                duration=6,
                resolution="720p",
            ),
            BriefAssetSpec(
                id="voiceover",
                kind="tts",
                target="assets/audio/voiceover.wav",
                voice="Orus",
                turns_file="turns.json",
                turn_gap=0.45,
            ),
        ),
    )
    save_assets_brief(brief, proj / "assets_brief.json")

    prompts_path = export_prompts_md(proj)
    assert prompts_path == proj / "PROMPTS.md"
    content = prompts_path.read_text(encoding="utf-8")

    assert "## 01. `dani_call` — [ ] PENDING" in content
    assert "Natural webcam POV video call of Dani smiling." in content
    assert "inbox/01_dani_call.<ext>" in content
    assert "Narrador: Todo empieza con un mensaje." in content
    assert "uv run --no-sync video-pipeline brief ingest whatsapp-demo" in content


def test_load_assets_brief_blocks_path_traversal_and_invalid_kind(tmp_path: Path) -> None:
    bad_target = tmp_path / "bad_target.json"
    bad_target.write_text(
        json.dumps(
            {
                "project": "bad",
                "assets": [
                    {
                        "id": "clip1",
                        "kind": "video",
                        "target": "../escape.mp4",
                        "prompt": "test",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="relativa"):
        load_assets_brief(bad_target)

    bad_kind = tmp_path / "bad_kind.json"
    bad_kind.write_text(
        json.dumps(
            {
                "project": "bad",
                "assets": [{"id": "x1", "kind": "pdf", "prompt": "test"}],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="kind inválido"):
        load_assets_brief(bad_kind)


def test_cli_parses_brief_phase1_subcommands() -> None:
    parser = build_parser()

    a_init = parser.parse_args(["brief", "init", "mi-video", "--force"])
    assert a_init.subcommand == "brief"
    assert a_init.brief_action == "init"
    assert a_init.force is True

    a_exp = parser.parse_args(["brief", "export", "mi-video", "-o", "custom.md"])
    assert a_exp.brief_action == "export"
    assert a_exp.output == "custom.md"

    a_st = parser.parse_args(["brief", "status", "mi-video", "--json"])
    assert a_st.brief_action == "status"
    assert a_st.json is True
