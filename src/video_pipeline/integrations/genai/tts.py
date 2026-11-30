"""Síntesis de voz (TTS mono y multi-hablante) con Gemini TTS."""

from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Any

from video_pipeline.integrations.genai import client as _client
from video_pipeline.integrations.genai.client import (
    DEFAULT_TTS_MODEL,
    GenAIMediaResult,
    _resolve_asset_output_path,
    _sanitize_slug,
    _write_audio_output,
    require_gemini_api_key,
    sanitize_error,
    validate_model_name,
)


def _parse_speakers_map(raw_speakers: str) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for pair in raw_speakers.split(","):
        item = pair.strip()
        if not item:
            continue
        if "=" not in item:
            raise ValueError(
                f"Formato inválido en --speakers: '{item}'. Usa 'Personaje=Voz' (ej. 'Coco=Puck,Fresa=Kore')."
            )
        speaker, voice = item.split("=", 1)
        s_clean, v_clean = speaker.strip(), voice.strip()
        if not s_clean or not v_clean:
            raise ValueError(f"Par inválido en --speakers: '{item}'.")
        mapping[s_clean] = v_clean
    if not mapping:
        raise ValueError("Debes indicar al menos un locutor en --speakers.")
    return mapping


def _parse_dialogue_lines(text: str, valid_speakers: list[str]) -> list[dict[str, str]]:
    """Convierte líneas 'Personaje: texto' en turnos estructurados para multi-speaker TTS."""
    turns: list[dict[str, str]] = []
    speaker_lut = {s.lower(): s for s in valid_speakers}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if ":" in line:
            head, body = line.split(":", 1)
            matched = speaker_lut.get(head.strip().lower())
            if matched:
                turns.append({"speaker": matched, "text": body.strip()})
                continue
        if turns:
            turns[-1]["text"] = f"{turns[-1]['text']} {line}".strip()
        else:
            turns.append({"speaker": valid_speakers[0], "text": line})
    return turns


def generate_genai_tts(
    text: str | None = None,
    *,
    turns_file: str | Path | None = None,
    voice: str = "Kore",
    style: str | None = None,
    speakers: str | None = None,
    model: str = DEFAULT_TTS_MODEL,
    normalize_wav: bool = True,
    project: str | Path | None = None,
    channel: str | None = None,
    workspace_root: str | Path | None = None,
    output_path: str | Path | None = None,
    slug: str | None = None,
) -> GenAIMediaResult:
    """
    Genera locución simple o diálogo multi-personaje con Gemini 3.8 TTS (v1beta).
    Opcionalmente normaliza a WAV PCM 48kHz 16-bit estéreo para el pipeline.
    """
    clean_model = validate_model_name(model, "tts")
    content_items: list[dict[str, Any]] = []
    speech_config: Any

    if turns_file is not None:
        turns_path = Path(turns_file)
        if not turns_path.is_file():
            raise FileNotFoundError(f"No se encontró el archivo de turnos JSON: '{turns_file}'.")
        raw_turns = json.loads(turns_path.read_text(encoding="utf-8"))
        if not isinstance(raw_turns, list) or not raw_turns:
            raise ValueError(f"El archivo '{turns_file}' debe contener una lista JSON no vacía.")
        speaker_voices: dict[str, str] = {}
        for idx, item in enumerate(raw_turns):
            if not isinstance(item, dict) or not item.get("speaker") or not item.get("text"):
                raise ValueError(
                    f"Turno #{idx + 1} inválido en '{turns_file}': requiere 'speaker' y 'text'."
                )
            sp = str(item["speaker"]).strip()
            vc = str(item.get("voice", voice)).strip() or voice
            speaker_voices.setdefault(sp, vc)
            entry: dict[str, Any] = {"type": "text", "text": str(item["text"]).strip()}
            ann: dict[str, str] = {"type": "speech_metadata", "speaker": sp}
            if item.get("style"):
                ann["style"] = str(item["style"]).strip()
            entry["annotations"] = [ann]
            content_items.append(entry)
        if len(speaker_voices) == 1:
            only_voice = next(iter(speaker_voices.values()))
            for entry in content_items:
                entry["annotations"][0].pop("speaker", None)
                if len(entry["annotations"][0]) == 1:
                    entry.pop("annotations")
            speech_config = [{"voice": only_voice}]
        else:
            speech_config = {
                "speakers": [{"speaker": s, "voice": v} for s, v in speaker_voices.items()]
            }
    elif speakers:
        if not text or not text.strip():
            raise ValueError("Debes proporcionar texto de diálogo junto con --speakers.")
        sp_map = _parse_speakers_map(speakers)
        parsed_turns = _parse_dialogue_lines(text, list(sp_map.keys()))
        if len(sp_map) == 1:
            only_voice = next(iter(sp_map.values()))
            for t in parsed_turns:
                entry_s: dict[str, Any] = {"type": "text", "text": t["text"]}
                if style:
                    entry_s["annotations"] = [{"type": "speech_metadata", "style": style}]
                content_items.append(entry_s)
            speech_config = [{"voice": only_voice}]
        else:
            for t in parsed_turns:
                ann_item: dict[str, str] = {"type": "speech_metadata", "speaker": t["speaker"]}
                if style:
                    ann_item["style"] = style
                content_items.append({"type": "text", "text": t["text"], "annotations": [ann_item]})
            speech_config = {"speakers": [{"speaker": s, "voice": v} for s, v in sp_map.items()]}
    else:
        if not text or not text.strip():
            raise ValueError("Debes proporcionar el texto a locutar o usar --turns-json.")
        entry = {"type": "text", "text": text.strip()}
        if style:
            entry["annotations"] = [{"type": "speech_metadata", "style": style.strip()}]
        content_items.append(entry)
        speech_config = [{"voice": voice}]

    require_gemini_api_key()
    genai, _, errors = _client.load_genai_sdk()
    client = genai.Client(http_options={"api_version": "v1beta"})

    try:
        interaction = client.interactions.create(
            model=clean_model,
            input=[{"type": "user_input", "content": content_items}],
            response_format={"type": "audio"},
            generation_config={"speech_config": speech_config},
        )
    except Exception as exc:
        raise RuntimeError(f"Error de Gemini API generando TTS: {sanitize_error(exc)}") from exc

    out_audio = getattr(interaction, "output_audio", None)
    if not out_audio or not getattr(out_audio, "data", None):
        raise RuntimeError("Gemini TTS no devolvió datos de audio.")

    raw_bytes = base64.b64decode(out_audio.data)
    default_slug = (
        slug or (Path(turns_file).stem if turns_file is not None else None) or (text or "locucion")
    )
    dest = _resolve_asset_output_path(
        kind_subdir="audio",
        slug=_sanitize_slug(default_slug),
        default_ext=".wav",
        project=project,
        channel=channel,
        workspace_root=workspace_root,
        output_path=output_path,
    )

    _write_audio_output(raw_bytes, dest, raw_ext=".wav", normalize_wav=normalize_wav)

    interaction_id = getattr(interaction, "id", None)
    print(f"[GenAI:TTS] Locución guardada ({clean_model}) -> {dest}")
    return GenAIMediaResult(
        kind="tts",
        model=clean_model,
        output_path=dest,
        interaction_id=interaction_id,
        mime_type="audio/wav",
    )
