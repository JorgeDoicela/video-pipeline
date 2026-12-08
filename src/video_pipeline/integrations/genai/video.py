"""Generación y edición de video con Omni Flash (Gemini Video)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from video_pipeline.integrations.assets.video_prep import prepare_video_for_hyperframes
from video_pipeline.integrations.genai import client as _client
from video_pipeline.integrations.genai.client import (
    DEFAULT_VIDEO_MODEL,
    MAX_OMNI_DURATION,
    MAX_OMNI_KEYFRAME_OR_EXTEND,
    MAX_OMNI_REF_IMAGES,
    MAX_OMNI_REF_VIDEOS_LONG,
    MAX_OMNI_REF_VIDEOS_SHORT,
    MIN_OMNI_DURATION,
    VIDEO_ASPECT_RATIOS,
    VIDEO_RESOLUTIONS,
    GenAIMediaResult,
    _append_uploaded_media,
    _resolve_asset_output_path,
    _sanitize_slug,
    _upload_and_wait_active,
    require_gemini_api_key,
    sanitize_error,
    validate_model_name,
)


def validate_omni_constraints(
    *,
    duration: int | None = None,
    aspect_ratio: str = "16:9",
    resolution: str | None = "720p",
    first_frame: str | Path | None = None,
    last_frame: str | Path | None = None,
    ref_images: list[str | Path] | None = None,
    video_input: str | Path | None = None,
    extend_video: str | Path | None = None,
    video_references: list[str | Path] | None = None,
    task: str | None = None,
    previous_interaction_id: str | None = None,
) -> tuple[str | None, str, str | None]:
    """Valida todas las restricciones oficiales de gemini-omni-1.2-flash antes de subir medios."""
    if aspect_ratio not in VIDEO_ASPECT_RATIOS:
        raise ValueError(
            f"Relación de aspecto '{aspect_ratio}' inválida para video. Usa: {', '.join(sorted(VIDEO_ASPECT_RATIOS))}."
        )
    clean_res: str | None = None
    if resolution is not None:
        clean_res = resolution.strip().lower()
        if clean_res not in VIDEO_RESOLUTIONS:
            raise ValueError(
                f"Resolución '{resolution}' inválida. Opciones: {', '.join(sorted(VIDEO_RESOLUTIONS))}."
            )

    if last_frame and not first_frame:
        raise ValueError("--last-frame requiere obligatoriamente indicar --first-frame.")

    dur_str: str | None = None
    if duration is not None:
        if not isinstance(duration, int) or isinstance(duration, bool):
            raise ValueError(f"La duración debe ser un entero (3..15). Recibido: {duration}.")
        if duration < MIN_OMNI_DURATION or duration > MAX_OMNI_DURATION:
            raise ValueError(
                f"La duración para Omni Flash debe estar entre {MIN_OMNI_DURATION} y {MAX_OMNI_DURATION} segundos (recibido {duration})."
            )
        if duration > MAX_OMNI_KEYFRAME_OR_EXTEND:
            if first_frame and last_frame:
                raise ValueError(
                    f"Las transiciones first-frame + last-frame admiten máximo {MAX_OMNI_KEYFRAME_OR_EXTEND}s (recibido {duration}s)."
                )
            if extend_video or task == "extend":
                raise ValueError(
                    f"Las extensiones de video admiten máximo {MAX_OMNI_KEYFRAME_OR_EXTEND}s por turno (recibido {duration}s)."
                )
        dur_str = f"{duration}s"

    imgs = list(ref_images or [])
    total_images = len(imgs)
    if first_frame:
        total_images += 1
    if last_frame and str(last_frame) != str(first_frame):
        total_images += 1
    if total_images > MAX_OMNI_REF_IMAGES:
        raise ValueError(
            f"Omni Flash admite hasta {MAX_OMNI_REF_IMAGES} imágenes en total (frames + referencias; recibidas {total_images})."
        )

    vrefs = list(video_references or [])
    if vrefs:
        if extend_video or video_input or previous_interaction_id or task in {"edit", "extend"}:
            raise ValueError(
                "--video-reference solo se admite al generar un video nuevo (no en edición, extensión ni turnos previos)."
            )
        max_vrefs = (
            MAX_OMNI_REF_VIDEOS_LONG
            if (duration is not None and duration > MAX_OMNI_KEYFRAME_OR_EXTEND)
            else MAX_OMNI_REF_VIDEOS_SHORT
        )
        if len(vrefs) > max_vrefs:
            raise ValueError(
                f"Se admiten máximo {max_vrefs} video(s) de referencia para {dur_str or '10s'} (recibidos {len(vrefs)})."
            )

    return dur_str, aspect_ratio, clean_res


def generate_genai_video(
    prompt: str,
    *,
    model: str = DEFAULT_VIDEO_MODEL,
    aspect_ratio: str = "16:9",
    duration: int | None = None,
    resolution: str | None = "720p",
    first_frame: str | Path | None = None,
    last_frame: str | Path | None = None,
    reference_images: list[str | Path] | None = None,
    video_input: str | Path | None = None,
    extend_video: str | Path | None = None,
    video_references: list[str | Path] | None = None,
    task: str | None = None,
    strip_audio: bool = False,
    hyperframes_ready: bool = False,
    keep_output_audio: bool = False,
    previous_interaction_id: str | None = None,
    timeout: int = 600,
    project: str | Path | None = None,
    channel: str | None = None,
    workspace_root: str | Path | None = None,
    output_path: str | Path | None = None,
    slug: str | None = None,
) -> GenAIMediaResult:
    """Genera, anima, extiende o edita un video MP4 con Gemini Omni 1.2 Flash."""
    clean_model = validate_model_name(model, "video")
    if timeout <= 0:
        raise ValueError(f"Timeout inválido: {timeout}. Debe ser mayor a 0 segundos.")

    dur_str, clean_ar, clean_res = validate_omni_constraints(
        duration=duration,
        aspect_ratio=aspect_ratio,
        resolution=resolution,
        first_frame=first_frame,
        last_frame=last_frame,
        ref_images=reference_images,
        video_input=video_input,
        extend_video=extend_video,
        video_references=video_references,
        task=task,
        previous_interaction_id=previous_interaction_id,
    )

    require_gemini_api_key()
    genai, types, _ = _client.load_genai_sdk()
    client = genai.Client(
        http_options=types.HttpOptions(api_version="v1beta", timeout=int(timeout) * 1000)
    )

    input_parts: list[dict[str, str]] = []
    f1_uri: str | None = None
    f1_mime: str | None = None
    if first_frame:
        f1_uri, f1_mime = _upload_and_wait_active(
            client, types, first_frame, default_mime="image/png", max_timeout=float(timeout)
        )
        input_parts.append({"type": "image", "uri": f1_uri, "mime_type": f1_mime})

    if last_frame:
        if str(last_frame) == str(first_frame) and f1_uri and f1_mime:
            input_parts.append({"type": "image", "uri": f1_uri, "mime_type": f1_mime})
        else:
            f2_uri, f2_mime = _upload_and_wait_active(
                client, types, last_frame, default_mime="image/png", max_timeout=float(timeout)
            )
            input_parts.append({"type": "image", "uri": f2_uri, "mime_type": f2_mime})

    if reference_images:
        _append_uploaded_media(
            input_parts,
            client,
            types,
            list(reference_images),
            part_type="image",
            default_mime="image/png",
            strip_audio=False,
            timeout=float(timeout),
        )
    if extend_video:
        _append_uploaded_media(
            input_parts,
            client,
            types,
            [extend_video],
            part_type="video",
            default_mime="video/mp4",
            strip_audio=strip_audio,
            timeout=float(timeout),
        )
    if video_input:
        _append_uploaded_media(
            input_parts,
            client,
            types,
            [video_input],
            part_type="video",
            default_mime="video/mp4",
            strip_audio=strip_audio,
            timeout=float(timeout),
        )
    if video_references:
        _append_uploaded_media(
            input_parts,
            client,
            types,
            list(video_references),
            part_type="video",
            default_mime="video/mp4",
            strip_audio=strip_audio,
            timeout=float(timeout),
        )

    prompt_text = prompt.strip()
    if extend_video and not any(
        tok in prompt_text.lower() for tok in ("extend", "extiende", "continue", "continúa")
    ):
        prompt_text = f"Extend this video. {prompt_text}".strip()
    elif (
        first_frame
        and last_frame
        and "first" not in prompt_text.lower()
        and "starting" not in prompt_text.lower()
    ):
        prompt_text = f"{prompt_text}. Use the first image as the starting frame and the second image as the final frame."
    elif (
        first_frame and "first" not in prompt_text.lower() and "starting" not in prompt_text.lower()
    ):
        prompt_text = f"{prompt_text}. Use the first image as the starting frame."

    input_parts.append({"type": "text", "text": prompt_text})

    video_fmt: dict[str, Any] = {"type": "video", "delivery": "uri"}
    if task != "extend":
        video_fmt["aspect_ratio"] = clean_ar
    if dur_str:
        video_fmt["duration"] = dur_str
    if clean_res:
        video_fmt["resolution"] = clean_res

    create_kwargs: dict[str, Any] = {
        "model": clean_model,
        "input": input_parts,
        "response_format": video_fmt,
    }
    if task and not previous_interaction_id:
        create_kwargs["generation_config"] = {"video_config": {"task": task}}
    if previous_interaction_id:
        create_kwargs["previous_interaction_id"] = previous_interaction_id

    print(
        f"[GenAI:Video] Generando con {clean_model} ({clean_ar}, {clean_res or '720p'}, {dur_str or '10s'})..."
    )
    try:
        interaction = client.interactions.create(**create_kwargs)
    except Exception as exc:
        raise RuntimeError(f"Error de Gemini API generando video: {sanitize_error(exc)}") from None

    out_vid = getattr(interaction, "output_video", None)
    if not out_vid or not getattr(out_vid, "uri", None):
        raise RuntimeError("La respuesta de Omni Flash no devolvió URI de video generado.")

    dest = _resolve_asset_output_path(
        kind_subdir="videos",
        slug=_sanitize_slug(slug or prompt),
        default_ext=".mp4",
        project=project,
        channel=channel,
        workspace_root=workspace_root,
        output_path=output_path,
    )
    try:
        download_target = getattr(out_vid, "uri", out_vid)
        video_bytes = client.files.download(file=download_target)
        dest.write_bytes(video_bytes)
    except Exception as exc:
        raise RuntimeError(
            f"Error descargando video generado desde Gemini API: {sanitize_error(exc)}"
        ) from None

    interaction_id = getattr(interaction, "id", None)
    print(f"[GenAI:Video] Video descargado -> {dest}")
    if hyperframes_ready:
        prepare_video_for_hyperframes(dest, dest, strip_audio=not keep_output_audio)
    if interaction_id:
        print(f"[GenAI:Video] Interaction ID: {interaction_id}")
    return GenAIMediaResult(
        kind="video",
        model=clean_model,
        output_path=dest,
        interaction_id=interaction_id,
        mime_type="video/mp4",
    )
