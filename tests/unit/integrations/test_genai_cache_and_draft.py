"""Pruebas unitarias para `--quality draft|prod` y caché SHA-256 de `integrations/genai/`."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from video_pipeline.cli.app import main
from video_pipeline.integrations.genai import (
    DEFAULT_IMAGE_MODEL,
    DEFAULT_TTS_MODEL,
    DRAFT_IMAGE_MODEL,
    DRAFT_IMAGE_SIZE,
    DRAFT_TTS_MODEL,
    DRAFT_VIDEO_RESOLUTION,
    GenAIMediaResult,
    compute_genai_cache_key,
    lookup_cached_asset,
    resolve_quality_preset,
    store_cached_asset,
)


def test_resolve_quality_preset_draft_and_prod() -> None:
    assert DRAFT_IMAGE_SIZE == "1K"
    assert resolve_quality_preset("image", quality="draft") == {
        "model": DRAFT_IMAGE_MODEL,
        "image_size": DRAFT_IMAGE_SIZE,
    }
    assert resolve_quality_preset("image", quality="prod") == {
        "model": DEFAULT_IMAGE_MODEL,
        "image_size": None,
    }
    # Override explícito del usuario prevalece incluso en draft
    assert resolve_quality_preset(
        "image", quality="draft", model="gemini-3-pro-image", image_size="2K"
    ) == {
        "model": "gemini-3-pro-image",
        "image_size": "2K",
    }
    assert resolve_quality_preset("tts", quality="draft") == {"model": DRAFT_TTS_MODEL}
    assert resolve_quality_preset("tts", quality="prod") == {"model": DEFAULT_TTS_MODEL}
    assert resolve_quality_preset("video", quality="draft")["resolution"] == DRAFT_VIDEO_RESOLUTION
    assert resolve_quality_preset("video", quality="prod")["resolution"] == "720p"


def test_cache_key_changes_when_reference_file_changes(tmp_path: Path) -> None:
    ref = tmp_path / "ref.png"
    ref.write_bytes(b"version-1")
    k1 = compute_genai_cache_key("image", DRAFT_IMAGE_MODEL, {"prompt": "hola"}, [ref])
    ref.write_bytes(b"version-2")
    k2 = compute_genai_cache_key("image", DRAFT_IMAGE_MODEL, {"prompt": "hola"}, [ref])
    assert k1 != k2


def test_cache_store_and_lookup_reuses_file(tmp_path: Path) -> None:
    out = tmp_path / "img.png"
    out.write_bytes(b"PNG-DATA")
    key = compute_genai_cache_key("image", DRAFT_IMAGE_MODEL, {"prompt": "test"})
    store_cached_asset(tmp_path, key, out, kind="image", model=DRAFT_IMAGE_MODEL)

    hit = lookup_cached_asset(tmp_path, key)
    assert hit is not None
    assert hit.resolve() == out.resolve()

    other = tmp_path / "copied.png"
    hit_copy = lookup_cached_asset(tmp_path, key, requested_output=other)
    assert hit_copy == other.resolve()
    assert other.read_bytes() == b"PNG-DATA"


def test_cli_genai_image_draft_uses_cache_and_respects_force(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    out_file = tmp_path / "hero.png"
    calls: list[dict[str, object]] = []

    def fake_gen_image(prompt: str, **kwargs: object) -> GenAIMediaResult:
        calls.append({"prompt": prompt, **kwargs})
        out_file.write_bytes(b"FAKE-PNG-BYTES")
        return GenAIMediaResult(
            kind="image",
            model=str(kwargs["model"]),
            output_path=out_file,
            interaction_id="int-1",
        )

    mock_fn = MagicMock(side_effect=fake_gen_image)
    monkeypatch.setattr("video_pipeline.cli.commands.genai.generate_genai_image", mock_fn)

    # 1ª llamada: miss de caché -> invoca API con modelo y tamaño draft
    main(["genai", "image", "ciudad minimalista", "--quality", "draft", "-o", str(out_file)])
    assert len(calls) == 1
    assert calls[0]["model"] == DRAFT_IMAGE_MODEL
    assert calls[0]["image_size"] == DRAFT_IMAGE_SIZE

    # 2ª llamada idéntica: hit de caché -> 0 llamadas nuevas a la API
    main(["genai", "image", "ciudad minimalista", "--quality", "draft", "-o", str(out_file)])
    assert len(calls) == 1
    assert "[GenAI Cache]" in capsys.readouterr().out

    # 3ª llamada con --force: ignora caché y regenera
    main(
        [
            "genai",
            "image",
            "ciudad minimalista",
            "--quality",
            "draft",
            "--force",
            "-o",
            str(out_file),
        ]
    )
    assert len(calls) == 2
