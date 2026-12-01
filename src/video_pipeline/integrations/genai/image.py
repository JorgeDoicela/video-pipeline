"""Generación y edición de imágenes con Nano Banana (Gemini Image)."""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Any

from video_pipeline.integrations.genai import client as _client
from video_pipeline.integrations.genai.client import (
    DEFAULT_IMAGE_MODEL,
    IMAGE_ASPECT_RATIOS,
    IMAGE_SIZES,
    MAX_NANO_BANANA_REFS,
    GenAIMediaResult,
    _build_inline_image_part,
    _resolve_asset_output_path,
    _sanitize_slug,
    require_gemini_api_key,
    sanitize_error,
    validate_model_name,
)


def generate_genai_image(
    prompt: str,
    *,
    reference_images: list[str | Path] | None = None,
    model: str = DEFAULT_IMAGE_MODEL,
    aspect_ratio: str | None = None,
    image_size: str | None = None,
    mime_type: str | None = None,
    previous_interaction_id: str | None = None,
    project: str | Path | None = None,
    channel: str | None = None,
    workspace_root: str | Path | None = None,
    output_path: str | Path | None = None,
    slug: str | None = None,
) -> GenAIMediaResult:
    """Genera o edita una imagen con Nano Banana 2.1 mediante la Interactions API."""
    clean_model = validate_model_name(model, "image")
    refs = list(reference_images or [])
    if len(refs) > MAX_NANO_BANANA_REFS:
        raise ValueError(
            f"Nano Banana admite hasta {MAX_NANO_BANANA_REFS} imágenes de referencia (recibidas {len(refs)})."
        )
    if aspect_ratio and aspect_ratio not in IMAGE_ASPECT_RATIOS:
        raise ValueError(f"Aspect ratio '{aspect_ratio}' inválido para imagen.")
    if image_size and image_size not in IMAGE_SIZES:
        raise ValueError(f"Tamaño '{image_size}' inválido. Usa: {', '.join(sorted(IMAGE_SIZES))}.")
    if mime_type is not None and mime_type not in {"image/jpeg"}:
        raise ValueError(
            "Para response_format.mime_type solo se soporta 'image/jpeg' (omite --mime para PNG nativo)."
        )

    require_gemini_api_key()
    genai, _, _ = _client.load_genai_sdk()

    input_payload: str | list[dict[str, str]]
    if refs:
        input_payload = [{"type": "text", "text": prompt}] + [
            _build_inline_image_part(p) for p in refs
        ]
    else:
        input_payload = prompt

    resp_format: dict[str, Any] = {"type": "image"}
    if mime_type:
        resp_format["mime_type"] = mime_type
    if aspect_ratio:
        resp_format["aspect_ratio"] = aspect_ratio
    if image_size:
        resp_format["image_size"] = image_size

    create_kwargs: dict[str, Any] = {
        "model": clean_model,
        "input": input_payload,
        "response_format": resp_format,
    }
    if previous_interaction_id:
        create_kwargs["previous_interaction_id"] = previous_interaction_id

    client = genai.Client()
    try:
        interaction = client.interactions.create(**create_kwargs)
    except Exception as exc:
        raise RuntimeError(f"Error de Gemini API generando imagen: {sanitize_error(exc)}") from None

    out_img = getattr(interaction, "output_image", None)
    if not out_img or not getattr(out_img, "data", None):
        raise RuntimeError("La respuesta de Gemini API no devolvió bytes de imagen.")

    out_mime = getattr(out_img, "mime_type", None) or mime_type or "image/png"
    ext = ".jpg" if "jpeg" in out_mime else (".webp" if "webp" in out_mime else ".png")
    dest = _resolve_asset_output_path(
        kind_subdir="images",
        slug=_sanitize_slug(slug or prompt),
        default_ext=ext,
        project=project,
        channel=channel,
        workspace_root=workspace_root,
        output_path=output_path,
    )
    dest.write_bytes(base64.b64decode(out_img.data))

    interaction_id = getattr(interaction, "id", None)
    print(f"[GenAI:Image] Guardada ({clean_model}) -> {dest}")
    if interaction_id:
        print(f"[GenAI:Image] Interaction ID: {interaction_id}")
    return GenAIMediaResult(
        kind="image",
        model=clean_model,
        output_path=dest,
        interaction_id=interaction_id,
        mime_type=out_mime,
    )
