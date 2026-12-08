"""Síntesis de voz (TTS mono y multi-hablante) con Gemini TTS."""

from __future__ import annotations

import base64
import hashlib
import json
import shutil
import subprocess
import wave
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


def parse_turn_indices(raw: str | None) -> set[int]:
    """Convierte una especificación '1,3' en un conjunto de índices 1-based válidos."""
    if not raw or not raw.strip():
        return set()
    indices: set[int] = set()
    for part in raw.split(","):
        cleaned = part.strip()
        if not cleaned:
            continue
        try:
            idx = int(cleaned)
        except ValueError as exc:
            raise ValueError(
                f"Índice de turno inválido en --regenerate-turn: '{cleaned}'. Usa enteros >= 1 (ej. '1,3')."
            ) from exc
        if idx < 1:
            raise ValueError(
                f"Índice de turno inválido en --regenerate-turn: {idx}. Los turnos comienzan en 1."
            )
        indices.add(idx)
    return indices


def probe_audio_duration(audio_path: Path) -> float:
    """Mide la duración exacta en segundos de un WAV vía wave (PCM) o ffprobe."""
    if audio_path.suffix.lower() == ".wav":
        try:
            with wave.open(str(audio_path), "rb") as wf:
                frames = wf.getnframes()
                rate = wf.getframerate()
                if rate > 0:
                    return round(frames / float(rate), 3)
        except (wave.Error, OSError):
            pass
    ffprobe_bin = shutil.which("ffprobe")
    if ffprobe_bin and "ffprobe" in Path(ffprobe_bin).stem.lower():
        proc = subprocess.run(
            [
                ffprobe_bin,
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(audio_path),
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        stdout_val = getattr(proc, "stdout", None)
        if (
            getattr(proc, "returncode", 1) == 0
            and isinstance(stdout_val, str)
            and stdout_val.strip()
        ):
            try:
                return round(float(stdout_val.strip()), 3)
            except ValueError:
                pass
    return 0.0


def build_turns_timeline(
    turns: list[dict[str, str]],
    turn_wavs: list[Path],
    *,
    turn_gap: float = 0.35,
    durations: list[float] | None = None,
) -> list[dict[str, Any]]:
    """Construye la tabla cronológica determinista de turnos [{index, speaker, voice, text, start, end, duration}]."""
    resolved_durs = (
        [max(0.0, float(d)) for d in durations]
        if durations is not None
        else [probe_audio_duration(w) for w in turn_wavs]
    )
    cursor = 0.0
    entries: list[dict[str, Any]] = []
    last_idx = len(turns) - 1
    for idx, (turn, dur) in enumerate(zip(turns, resolved_durs, strict=False)):
        start_s = round(cursor, 3)
        end_s = round(cursor + dur, 3)
        entries.append(
            {
                "index": idx + 1,
                "speaker": turn.get("speaker", "Narrador"),
                "voice": turn.get("voice", ""),
                "text": turn.get("text", ""),
                "start": start_s,
                "end": end_s,
                "duration": round(dur, 3),
            }
        )
        cursor += dur
        if idx < last_idx and turn_gap > 0.0:
            cursor += turn_gap
    return entries


def write_turns_timeline(
    dest_wav: Path,
    turns_timeline: list[dict[str, Any]],
    *,
    turn_gap: float,
) -> Path:
    """Persiste `<dest_wav.stem>.timeline.json` junto al WAV concatenado."""
    timeline_path = dest_wav.with_suffix(".timeline.json")
    total_dur = turns_timeline[-1]["end"] if turns_timeline else 0.0
    payload = {
        "audio": dest_wav.name,
        "turn_gap": round(float(turn_gap), 3),
        "total_duration": round(float(total_dur), 3),
        "turns": turns_timeline,
    }
    timeline_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return timeline_path


def _compute_turn_hash(model: str, voice: str, style: str, text: str) -> str:
    payload = json.dumps(
        {"model": model, "voice": voice, "style": style, "text": text},
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def build_concat_turns_command(
    turn_wavs: list[Path],
    output_wav: Path,
    *,
    turn_gap: float = 0.35,
    ffmpeg_bin: str = "ffmpeg",
) -> list[str]:
    """
    Construye el comando FFmpeg para concatenar turnos WAV individuales normalizados
    (48 kHz estéreo) recortando silencios sobrantes e insertando una pausa exacta entre turnos.
    """
    if not turn_wavs:
        raise ValueError("Se requiere al menos un archivo WAV de turno para concatenar.")
    if turn_gap < 0.0:
        raise ValueError(f"La pausa entre turnos debe ser >= 0 (recibido: {turn_gap}).")

    cmd: list[str] = [ffmpeg_bin, "-y"]
    filter_parts: list[str] = []
    labels: list[str] = []
    last_idx = len(turn_wavs) - 1

    for idx, wav_path in enumerate(turn_wavs):
        cmd.extend(["-i", str(wav_path)])
        pad_stage = f",apad=pad_dur={turn_gap:.3f}" if (idx < last_idx and turn_gap > 0.0) else ""
        filter_parts.append(
            f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,"
            f"silenceremove=stop_periods=-1:stop_duration=0.15:stop_threshold=-45dB"
            f"{pad_stage}[t{idx}]"
        )
        labels.append(f"[t{idx}]")

    filter_parts.append(f"{''.join(labels)}concat=n={len(turn_wavs)}:v=0:a=1[out]")
    cmd.extend(
        [
            "-filter_complex",
            ";".join(filter_parts),
            "-map",
            "[out]",
            "-c:a",
            "pcm_s16le",
            str(output_wav),
        ]
    )
    return cmd


def _synthesize_single_turn(
    client: Any,
    *,
    model: str,
    text: str,
    voice: str,
    style: str | None = None,
) -> bytes:
    """Invoca Gemini TTS para un único turno y devuelve los bytes de audio decodificados."""
    entry: dict[str, Any] = {"type": "text", "text": text.strip()}
    if style and style.strip():
        entry["annotations"] = [{"type": "speech_metadata", "style": style.strip()}]
    try:
        interaction = client.interactions.create(
            model=model,
            input=[{"type": "user_input", "content": [entry]}],
            response_format={"type": "audio"},
            generation_config={"speech_config": [{"voice": voice}]},
        )
    except Exception as exc:
        raise RuntimeError(f"Error de Gemini API generando TTS: {sanitize_error(exc)}") from None

    out_audio = getattr(interaction, "output_audio", None)
    if not out_audio or not getattr(out_audio, "data", None):
        raise RuntimeError("Gemini TTS no devolvió datos de audio.")
    return base64.b64decode(out_audio.data)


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
    per_turn: bool = False,
    turn_gap: float = 0.35,
    regenerate_turns: set[int] | None = None,
    force_regenerate: bool = False,
    turns_cache_dir: str | Path | None = None,
    project: str | Path | None = None,
    channel: str | None = None,
    workspace_root: str | Path | None = None,
    output_path: str | Path | None = None,
    slug: str | None = None,
) -> GenAIMediaResult:
    """
    Genera locución simple o diálogo multi-personaje con Gemini 3.8 TTS (v1beta).
    En modo `per_turn=True`, sintetiza y cachea cada turno individualmente por hash SHA-256
    y los concatena con FFmpeg usando `turn_gap`, permitiendo regenerar turnos puntuales
    (`regenerate_turns`) sin perder tomas ya aprobadas.
    """
    clean_model = validate_model_name(model, "tts")
    if turn_gap < 0.0:
        raise ValueError(f"La pausa entre turnos debe ser >= 0 (recibido: {turn_gap}).")

    normalized_turns: list[dict[str, str]] = []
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
            st = str(item.get("style", "")).strip()
            txt = str(item["text"]).strip()
            normalized_turns.append({"speaker": sp, "voice": vc, "style": st, "text": txt})
            speaker_voices.setdefault(sp, vc)
            entry: dict[str, Any] = {"type": "text", "text": txt}
            ann: dict[str, str] = {"type": "speech_metadata", "speaker": sp}
            if st:
                ann["style"] = st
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
        st_global = (style or "").strip()
        for t in parsed_turns:
            normalized_turns.append(
                {
                    "speaker": t["speaker"],
                    "voice": sp_map[t["speaker"]],
                    "style": st_global,
                    "text": t["text"],
                }
            )
        if len(sp_map) == 1:
            only_voice = next(iter(sp_map.values()))
            for t in parsed_turns:
                entry_s: dict[str, Any] = {"type": "text", "text": t["text"]}
                if st_global:
                    entry_s["annotations"] = [{"type": "speech_metadata", "style": st_global}]
                content_items.append(entry_s)
            speech_config = [{"voice": only_voice}]
        else:
            for t in parsed_turns:
                ann_item: dict[str, str] = {"type": "speech_metadata", "speaker": t["speaker"]}
                if st_global:
                    ann_item["style"] = st_global
                content_items.append({"type": "text", "text": t["text"], "annotations": [ann_item]})
            speech_config = {"speakers": [{"speaker": s, "voice": v} for s, v in sp_map.items()]}
    else:
        if not text or not text.strip():
            raise ValueError("Debes proporcionar el texto a locutar o usar --turns-json.")
        st_single = (style or "").strip()
        normalized_turns.append(
            {"speaker": "Narrador", "voice": voice, "style": st_single, "text": text.strip()}
        )
        entry = {"type": "text", "text": text.strip()}
        if st_single:
            entry["annotations"] = [{"type": "speech_metadata", "style": st_single}]
        content_items.append(entry)
        speech_config = [{"voice": voice}]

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

    if per_turn or regenerate_turns:
        regen_set = set(regenerate_turns or ())
        cache_root = (
            Path(turns_cache_dir) if turns_cache_dir is not None else (dest.parent / ".tts_turns")
        )
        cache_root.mkdir(parents=True, exist_ok=True)

        client: Any = None
        turn_wavs: list[Path] = []
        generated_count = 0
        reused_count = 0

        for idx_1, turn in enumerate(normalized_turns, start=1):
            t_hash = _compute_turn_hash(clean_model, turn["voice"], turn["style"], turn["text"])
            turn_wav = cache_root / f"turn_{idx_1:02d}_{t_hash}.wav"
            must_generate = force_regenerate or (idx_1 in regen_set) or not turn_wav.is_file()
            if must_generate:
                if client is None:
                    require_gemini_api_key()
                    genai, _, _ = _client.load_genai_sdk()
                    client = genai.Client(http_options={"api_version": "v1beta"})
                raw_turn = _synthesize_single_turn(
                    client,
                    model=clean_model,
                    text=turn["text"],
                    voice=turn["voice"],
                    style=turn["style"],
                )
                _write_audio_output(raw_turn, turn_wav, raw_ext=".wav", normalize_wav=normalize_wav)
                generated_count += 1
            else:
                reused_count += 1
            turn_wavs.append(turn_wav)

        dest.parent.mkdir(parents=True, exist_ok=True)
        if len(turn_wavs) == 1:
            shutil.copy2(turn_wavs[0], dest)
        else:
            ffmpeg_bin = shutil.which("ffmpeg")
            if not ffmpeg_bin:
                raise FileNotFoundError(
                    "No se encontró 'ffmpeg' en PATH para concatenar los turnos TTS."
                )
            cmd = build_concat_turns_command(
                turn_wavs, dest, turn_gap=turn_gap, ffmpeg_bin=ffmpeg_bin
            )
            try:
                subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            except subprocess.CalledProcessError as exc:
                err_tail = (
                    (exc.stderr or b"").decode("utf-8", errors="replace").strip().splitlines()[-6:]
                )
                detail = "\n".join(err_tail) if err_tail else str(exc)
                raise RuntimeError(f"Error de FFmpeg concatenando turnos TTS:\n{detail}") from exc

        turns_timeline = build_turns_timeline(normalized_turns, turn_wavs, turn_gap=turn_gap)
        timeline_path = write_turns_timeline(dest, turns_timeline, turn_gap=turn_gap)

        print(
            f"[GenAI:TTS] Locución por turnos ({clean_model}: {len(turn_wavs)} turnos, "
            f"{generated_count} generados, {reused_count} desde caché, gap={turn_gap:.2f}s) "
            f"-> {dest} (timeline: {timeline_path.name})"
        )
        return GenAIMediaResult(
            kind="tts",
            model=clean_model,
            output_path=dest,
            interaction_id=None,
            mime_type="audio/wav",
        )

    require_gemini_api_key()
    genai, _, _ = _client.load_genai_sdk()
    client = genai.Client(http_options={"api_version": "v1beta"})

    try:
        interaction = client.interactions.create(
            model=clean_model,
            input=[{"type": "user_input", "content": content_items}],
            response_format={"type": "audio"},
            generation_config={"speech_config": speech_config},
        )
    except Exception as exc:
        raise RuntimeError(f"Error de Gemini API generando TTS: {sanitize_error(exc)}") from None

    out_audio = getattr(interaction, "output_audio", None)
    if not out_audio or not getattr(out_audio, "data", None):
        raise RuntimeError("Gemini TTS no devolvió datos de audio.")

    raw_bytes = base64.b64decode(out_audio.data)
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
