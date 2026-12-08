"""Generación de música instrumental/vocal con Gemini Lyria."""

from __future__ import annotations

import base64
from pathlib import Path

from video_pipeline.integrations.genai import client as _client
from video_pipeline.integrations.genai.client import (
    DEFAULT_MUSIC_MODEL,
    GenAIMediaResult,
    _build_inline_image_part,
    _resolve_asset_output_path,
    _sanitize_slug,
    _write_audio_output,
    require_gemini_api_key,
    sanitize_error,
    validate_model_name,
)


def generate_genai_music(
    prompt: str,
    *,
    reference_images: list[str | Path] | None = None,
    model: str = DEFAULT_MUSIC_MODEL,
    normalize_wav: bool = True,
    project: str | Path | None = None,
    channel: str | None = None,
    workspace_root: str | Path | None = None,
    output_path: str | Path | None = None,
    slug: str | None = None,
) -> GenAIMediaResult:
    """Genera música original con Lyria 3.5 y la exporta en assets/music/."""
    clean_model = validate_model_name(model, "music")
    require_gemini_api_key()
    genai, _, _ = _client.load_genai_sdk()

    refs = list(reference_images or [])
    input_payload: str | list[dict[str, str]]
    if refs:
        input_payload = [{"type": "text", "text": prompt}] + [
            _build_inline_image_part(p) for p in refs
        ]
    else:
        input_payload = prompt

    client = genai.Client(http_options={"api_version": "v1beta"})
    try:
        interaction = client.interactions.create(
            model=clean_model,
            input=input_payload,
        )
    except Exception as exc:
        raise RuntimeError(f"Error de Gemini API generando música: {sanitize_error(exc)}") from None

    out_audio = getattr(interaction, "output_audio", None)
    if not out_audio or not getattr(out_audio, "data", None):
        raise RuntimeError("Lyria 3.5 no devolvió pista de audio.")

    raw_bytes = base64.b64decode(out_audio.data)
    out_mime = getattr(out_audio, "mime_type", None) or "audio/mp3"
    ext = ".wav" if normalize_wav else (".wav" if "wav" in out_mime else ".mp3")
    dest = _resolve_asset_output_path(
        kind_subdir="music",
        slug=_sanitize_slug(slug or prompt),
        default_ext=ext,
        project=project,
        channel=channel,
        workspace_root=workspace_root,
        output_path=output_path,
    )

    raw_ext = ".wav" if "wav" in out_mime else ".mp3"
    _write_audio_output(raw_bytes, dest, raw_ext=raw_ext, normalize_wav=normalize_wav)

    lyrics = getattr(interaction, "output_text", None)
    interaction_id = getattr(interaction, "id", None)
    print(f"[GenAI:Music] Pista guardada ({clean_model}) -> {dest}")
    return GenAIMediaResult(
        kind="music",
        model=clean_model,
        output_path=dest,
        interaction_id=interaction_id,
        mime_type="audio/wav" if normalize_wav else out_mime,
        extra_text=lyrics,
    )
