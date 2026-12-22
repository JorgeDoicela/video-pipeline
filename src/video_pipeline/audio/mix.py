#!/usr/bin/env python3
"""
Mezclador determinista de pista de voz y efectos de sonido (SFX) mediante FFmpeg.
Posiciona cada efecto de sonido en el milisegundo exacto de su evento GSAP con limitación de picos.
"""

import json
import math
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from video_pipeline.audio.sfx import ensure_sfx_assets, resolve_music_source
from video_pipeline.domain.paths import find_asset_in_cascade, resolve_asset_search_dirs


@dataclass(frozen=True)
class SfxEvent:
    """Representa un disparo de efecto de sonido en un instante exacto del timeline."""

    sfx: str
    time_sec: float
    volume: float = 0.35


@dataclass(frozen=True)
class ClipAudioSegment:
    """Representa un segmento de audio nativo extraído de un clip de video del storyboard."""

    src: Path
    timeline_start: float
    duration: float
    clip_start: float = 0.0
    speed: float = 1.0
    volume: float = 1.0


def _build_atempo_chain(speed: float) -> str:
    """Construye una cadena válida de filtros FFmpeg `atempo` (rango 0.5..2.0 por etapa)."""
    factor = max(0.25, min(4.0, float(speed)))
    stages: list[str] = []
    while factor > 2.0 + 1e-4:
        stages.append("atempo=2.0")
        factor /= 2.0
    while factor < 0.5 - 1e-4:
        stages.append("atempo=0.5")
        factor /= 0.5
    if abs(factor - 1.0) > 1e-3:
        stages.append(f"atempo={factor:.4f}")
    return ",".join(stages)


def has_audio_stream(media_path: Path) -> bool:
    """Comprueba con ffprobe si un archivo multimedia contiene al menos una pista de audio."""
    ffprobe_bin = shutil.which("ffprobe")
    if not ffprobe_bin or not media_path.is_file():
        return False
    res = subprocess.run(
        [
            ffprobe_bin,
            "-v",
            "error",
            "-select_streams",
            "a:0",
            "-show_entries",
            "stream=codec_type",
            "-of",
            "default=nw=1:nk=1",
            str(media_path),
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return res.returncode == 0 and "audio" in res.stdout.lower()


@dataclass(frozen=True)
class VoiceTrackSpec:
    """Configuración de la pista de voz principal en un manifiesto de mezcla."""

    src: str
    gain_db: float = 0.0
    polish: bool = False


@dataclass(frozen=True)
class MusicTrackSpec:
    """Configuración de la cama musical en un manifiesto de mezcla."""

    src: str
    gain_db: float = -16.0
    fade_in: float = 0.35
    fade_out: float = 0.8
    ducking: bool = True


@dataclass(frozen=True)
class SfxTrackEvent:
    """Evento declarativo de efecto de sonido en un manifiesto JSON."""

    name: str
    at: float
    gain_db: float = -9.0


@dataclass(frozen=True)
class AudioMixManifest:
    """Manifiesto declarativo de mezcla multicapa (voz + música + SFX + loudnorm)."""

    duration: float
    voice: VoiceTrackSpec | None = None
    music: MusicTrackSpec | None = None
    sfx: tuple[SfxTrackEvent, ...] = ()
    target_lufs: float | None = -14.0


def _db_to_linear(gain_db: float) -> float:
    return math.pow(10.0, float(gain_db) / 20.0)


def load_audio_mix_manifest(manifest_path: Path | str) -> AudioMixManifest:
    """Carga y valida un archivo JSON de mezcla declarativa (audio_mix.json)."""
    path = Path(manifest_path)
    if not path.is_file():
        raise FileNotFoundError(f"No se encontró el manifiesto de mezcla: '{path}'.")
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"El manifiesto '{path}' debe ser un objeto JSON.")

    duration_raw = raw.get("duration")
    if duration_raw is None or float(duration_raw) <= 0:
        raise ValueError("El manifiesto de mezcla requiere 'duration' numérico mayor a 0.")
    duration = float(duration_raw)

    target_lufs_raw = raw.get("target_lufs", -14.0)
    target_lufs = None if target_lufs_raw is None else float(target_lufs_raw)

    voice: VoiceTrackSpec | None = None
    raw_voice = raw.get("voice")
    if raw_voice is not None:
        if not isinstance(raw_voice, dict) or not str(raw_voice.get("src", "")).strip():
            raise ValueError("La sección 'voice' debe ser un objeto con campo 'src' no vacío.")
        voice = VoiceTrackSpec(
            src=str(raw_voice["src"]).strip(),
            gain_db=float(raw_voice.get("gain_db", 0.0)),
            polish=bool(raw_voice.get("polish", False)),
        )

    music: MusicTrackSpec | None = None
    raw_music = raw.get("music")
    if raw_music is not None:
        if not isinstance(raw_music, dict) or not str(raw_music.get("src", "")).strip():
            raise ValueError("La sección 'music' debe ser un objeto con campo 'src' no vacío.")
        fade_in = float(raw_music.get("fade_in", 0.35))
        fade_out = float(raw_music.get("fade_out", 0.8))
        if fade_in < 0 or fade_out < 0:
            raise ValueError("Los valores 'fade_in' y 'fade_out' en 'music' deben ser >= 0.")
        music = MusicTrackSpec(
            src=str(raw_music["src"]).strip(),
            gain_db=float(raw_music.get("gain_db", -16.0)),
            fade_in=fade_in,
            fade_out=fade_out,
            ducking=bool(raw_music.get("ducking", True)),
        )

    sfx_items: list[SfxTrackEvent] = []
    raw_sfx = raw.get("sfx", [])
    if raw_sfx is not None:
        if not isinstance(raw_sfx, list):
            raise ValueError("La sección 'sfx' debe ser una lista JSON.")
        for idx, item in enumerate(raw_sfx):
            if not isinstance(item, dict):
                raise ValueError(f"Evento SFX #{idx + 1} inválido: debe ser un objeto JSON.")
            name = str(item.get("name") or item.get("src") or item.get("sfx") or "").strip()
            if not name:
                raise ValueError(f"Evento SFX #{idx + 1} inválido: falta campo 'name' o 'src'.")
            at_val = item.get("at", item.get("time_sec"))
            if at_val is None:
                raise ValueError(f"Evento SFX #{idx + 1} ('{name}') inválido: falta campo 'at'.")
            at = float(at_val)
            if at < 0:
                raise ValueError(
                    f"Evento SFX #{idx + 1} ('{name}') inválido: 'at' debe ser >= 0 (recibido: {at})."
                )
            if "gain_db" in item:
                gain_db = float(item["gain_db"])
            elif "volume" in item:
                vol = max(1e-4, float(item["volume"]))
                gain_db = 20.0 * math.log10(vol)
            else:
                gain_db = -9.0
            sfx_items.append(SfxTrackEvent(name=name, at=at, gain_db=gain_db))

    return AudioMixManifest(
        duration=duration,
        voice=voice,
        music=music,
        sfx=tuple(sfx_items),
        target_lufs=target_lufs,
    )


def resolve_ffmpeg() -> str:
    """Resuelve el binario ffmpeg disponible en el sistema."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise FileNotFoundError(
            "No se encontró 'ffmpeg' en PATH. Instala FFmpeg para mezclar pistas de audio y SFX."
        )
    return ffmpeg_bin


VOICE_POLISH_FILTER_CHAIN = (
    "highpass=f=80,"
    "afftdn=nf=-25,"
    "acompressor=threshold=-18dB:ratio=3:attack=10:release=120:makeup=2,"
    "loudnorm=I=-14:TP=-1.5:LRA=11,"
    "aresample=48000"
)


def build_sfx_mix_command(
    voice_path: Path | None,
    events: list[tuple[Path, float, float]],
    total_duration: float,
    output_wav: Path,
    ffmpeg_bin: str = "ffmpeg",
    music_path: Path | None = None,
    music_volume: float = 0.14,
    voice_polish: bool = False,
    clip_audio_segments: list[ClipAudioSegment] | None = None,
    target_lufs: float | None = None,
) -> list[str]:
    """
    Construye el comando FFmpeg con filter_complex para mezclar voz (o silencio base),
    cadena opcional de limpieza vocal de estudio (voice_polish), cama musical/ambiental
    opcional con ducking dinámico (sidechaincompress) y múltiples eventos SFX posicionados
    con adelay y protección anti-clipping (alimiter).
    """
    if total_duration <= 0:
        raise ValueError(f"La duración total debe ser positiva (recibido: {total_duration}).")

    cmd: list[str] = [ffmpeg_bin, "-y"]
    filter_parts: list[str] = []

    if voice_path is not None:
        cmd.extend(["-i", str(voice_path)])
        polish_stage = f"{VOICE_POLISH_FILTER_CHAIN}," if voice_polish else ""
        if music_path is not None:
            filter_parts.append(
                f"[0:a]aresample=48000,aformat=channel_layouts=stereo,{polish_stage}"
                f"asetpts=N/SR/TB,apad=whole_dur={total_duration:.3f},"
                f"atrim=0:{total_duration:.3f},volume=1.0,asplit=2[base][sc]"
            )
        else:
            filter_parts.append(
                f"[0:a]aresample=48000,aformat=channel_layouts=stereo,{polish_stage}"
                f"asetpts=N/SR/TB,apad=whole_dur={total_duration:.3f},"
                f"atrim=0:{total_duration:.3f},volume=1.0[base]"
            )
    else:
        cmd.extend(
            ["-f", "lavfi", "-t", f"{total_duration:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
        )
        filter_parts.append("[0:a]acopy[base]")

    mix_labels = ["[base]"]
    next_input_idx = 1

    if music_path is not None:
        cmd.extend(["-stream_loop", "-1", "-i", str(music_path)])
        m_idx = next_input_idx
        next_input_idx += 1
        fade_in_d = min(0.35, total_duration / 2.0)
        fade_out_d = min(0.5, total_duration / 2.0)
        fade_out_st = max(0.0, total_duration - fade_out_d)
        if voice_path is not None:
            filter_parts.append(
                f"[{m_idx}:a]aresample=48000,aformat=channel_layouts=stereo,"
                f"atrim=0:{total_duration:.3f},afade=t=in:st=0:d={fade_in_d:g},"
                f"afade=t=out:st={fade_out_st:.3f}:d={fade_out_d:g},volume={music_volume:.2f}[music_raw]"
            )
            filter_parts.append(
                "[music_raw][sc]sidechaincompress="
                "threshold=0.025:ratio=5:attack=20:release=280[music_bed]"
            )
        else:
            filter_parts.append(
                f"[{m_idx}:a]aresample=48000,aformat=channel_layouts=stereo,"
                f"atrim=0:{total_duration:.3f},afade=t=in:st=0:d={fade_in_d:g},"
                f"afade=t=out:st={fade_out_st:.3f}:d={fade_out_d:g},volume={music_volume:.2f}[music_bed]"
            )
        mix_labels.append("[music_bed]")

    valid_events = [
        (wav_path, max(0.0, t_sec), vol)
        for wav_path, t_sec, vol in events
        if 0.0 <= t_sec < total_duration
    ]

    for offset, (wav_path, t_sec, vol) in enumerate(valid_events):
        in_idx = next_input_idx + offset
        cmd.extend(["-i", str(wav_path)])
        delay_ms = int(round(t_sec * 1000))
        label = f"sfx_{offset + 1}"
        filter_parts.append(
            f"[{in_idx}:a]aresample=48000,aformat=channel_layouts=stereo,"
            f"volume={vol:.2f},adelay={delay_ms}|{delay_ms}[{label}]"
        )
        mix_labels.append(f"[{label}]")
    next_input_idx += len(valid_events)

    valid_clip_segs = [
        seg
        for seg in (clip_audio_segments or [])
        if 0.0 <= seg.timeline_start < total_duration and seg.duration > 0.05 and seg.volume > 0.0
    ]
    for c_idx, seg in enumerate(valid_clip_segs):
        in_idx = next_input_idx + c_idx
        cmd.extend(["-i", str(seg.src)])
        eff_dur = min(seg.duration, total_duration - seg.timeline_start)
        spd = max(0.25, min(4.0, float(seg.speed)))
        src_dur = max(0.05, eff_dur * spd)
        atempo_str = _build_atempo_chain(spd)
        atempo_part = f",{atempo_str}" if atempo_str else ""
        fade_in_d = min(0.05, eff_dur / 4.0)
        fade_out_d = min(0.06, eff_dur / 4.0)
        fade_out_st = max(0.0, eff_dur - fade_out_d)
        delay_ms = int(round(seg.timeline_start * 1000))
        label = f"clip_a_{c_idx + 1}"
        filter_parts.append(
            f"[{in_idx}:a]aresample=48000,aformat=channel_layouts=stereo,"
            f"atrim=start={max(0.0, seg.clip_start):.3f}:duration={src_dur:.3f},"
            f"asetpts=PTS-STARTPTS{atempo_part},"
            f"atrim=0:{eff_dur:.3f},"
            f"afade=t=in:st=0:d={fade_in_d:.3f},"
            f"afade=t=out:st={fade_out_st:.3f}:d={fade_out_d:.3f},"
            f"volume={seg.volume:.2f},adelay={delay_ms}|{delay_ms}[{label}]"
        )
        mix_labels.append(f"[{label}]")

    loudnorm_stage = (
        f"loudnorm=I={target_lufs:g}:TP=-1.5:LRA=11,aresample=48000,"
        if target_lufs is not None
        else ""
    )
    if len(mix_labels) == 1:
        filter_parts.append(
            f"[base]{loudnorm_stage}alimiter=limit=0.95,asetpts=PTS-STARTPTS,"
            f"apad=whole_dur={total_duration:.3f},atrim=0:{total_duration:.3f}[out]"
        )
    else:
        inputs_str = "".join(mix_labels)
        filter_parts.append(
            f"{inputs_str}amix=inputs={len(mix_labels)}:duration=first:"
            f"dropout_transition=0:normalize=0,{loudnorm_stage}alimiter=limit=0.95,"
            f"asetpts=N/SR/TB,apad=whole_dur={total_duration:.3f},"
            f"atrim=0:{total_duration:.3f}[out]"
        )

    cmd.extend(
        [
            "-filter_complex",
            ";".join(filter_parts),
            "-map",
            "[out]",
            "-t",
            f"{total_duration:.3f}",
            "-c:a",
            "pcm_s16le",
            "-ar",
            "48000",
            "-ac",
            "2",
            str(output_wav),
        ]
    )
    return cmd


def mix_storyboard_audio(
    project_dir: Path,
    events: list[SfxEvent],
    total_duration: float,
    voice_path: Path | None = None,
    output_name: str = "audio_mix.wav",
    music_path: Path | str | None = None,
    music_volume: float = 0.14,
    ambient_bed: bool = False,
    voice_polish: bool = False,
    clip_audio_segments: list[ClipAudioSegment] | None = None,
    target_lufs: float | None = None,
) -> Path:
    """Genera los SFX faltantes y mezcla la pista de audio final (voz + cama + SFX) en el proyecto."""
    sfx_map = ensure_sfx_assets()
    # Autodescubrir SFX personalizados en cascada (proyecto -> canal -> workspace) con prioridad
    for audio_dir in reversed(resolve_asset_search_dirs("audio", project_dir=project_dir)):
        if audio_dir.exists():
            for custom_wav in sorted(audio_dir.glob("*.wav")):
                sfx_map[custom_wav.stem.lower()] = custom_wav

    resolved_events: list[tuple[Path, float, float]] = []
    for ev in events:
        sfx_key = ev.sfx.strip().lower()
        if sfx_key not in sfx_map:
            print(
                f"[AudioMix] Advertencia: SFX '{ev.sfx}' no reconocido, omitido.", file=sys.stderr
            )
            continue
        resolved_events.append((sfx_map[sfx_key], ev.time_sec, ev.volume))

    effective_music = resolve_music_source(music_path, project_dir=project_dir)
    if effective_music is None and ambient_bed and "drone" in sfx_map:
        effective_music = sfx_map["drone"]

    if Path(output_name).name != output_name or output_name in {".", ".."}:
        raise ValueError(f"Nombre de salida inválido para mezcla de audio: '{output_name}'.")
    output_wav = project_dir / output_name
    ffmpeg_bin = resolve_ffmpeg()
    cmd = build_sfx_mix_command(
        voice_path=voice_path,
        events=resolved_events,
        total_duration=total_duration,
        output_wav=output_wav,
        ffmpeg_bin=ffmpeg_bin,
        music_path=effective_music,
        music_volume=music_volume,
        voice_polish=voice_polish,
        clip_audio_segments=clip_audio_segments,
        target_lufs=target_lufs,
    )
    with tempfile.TemporaryDirectory(prefix="vp_mix_") as tmp_dir:
        fc_idx = cmd.index("-filter_complex")
        filter_graph = cmd[fc_idx + 1]
        if len(filter_graph) > 4000:
            script_path = Path(tmp_dir) / "filter_complex.txt"
            script_path.write_text(filter_graph, encoding="utf-8")
            cmd[fc_idx] = "-/filter_complex"
            cmd[fc_idx + 1] = str(script_path)
        try:
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        except subprocess.CalledProcessError as exc:
            err_tail = (
                (exc.stderr or b"").decode("utf-8", errors="replace").strip().splitlines()[-8:]
            )
            detail = "\n".join(err_tail) if err_tail else str(exc)
            raise RuntimeError(
                f"Error de FFmpeg al mezclar audio ({output_wav.name}):\n{detail}"
            ) from exc
    bed_info = f" + cama ({effective_music.name})" if effective_music else ""
    clip_info = f" + {len(clip_audio_segments)} clip(s)" if clip_audio_segments else ""
    polish_info = " + voice-polish" if (voice_polish and voice_path is not None) else ""
    print(
        f"[AudioMix] Mezcla generada ({len(resolved_events)} SFX{clip_info}{bed_info}{polish_info}) -> {output_wav.name}"
    )
    return output_wav


def _resolve_manifest_audio_file(
    src: str,
    *,
    kind: str,
    base_dir: Path | None,
    project_dir: Path | None,
) -> Path:
    """Resuelve una referencia de audio relativa al manifiesto, al proyecto o vía cascada de assets."""
    raw = Path(src)
    if raw.is_absolute() and raw.is_file():
        return raw
    if base_dir is not None:
        candidate = (base_dir / raw).resolve()
        if candidate.is_file():
            return candidate
    if project_dir is not None:
        candidate = (project_dir / raw).resolve()
        if candidate.is_file():
            return candidate
    if kind == "music":
        resolved_music = resolve_music_source(src, project_dir=project_dir)
        if resolved_music is not None and resolved_music.is_file():
            return resolved_music
    found = find_asset_in_cascade(kind, raw.name, project_dir=project_dir)
    if found is not None and found.is_file():
        return found
    if not raw.suffix:
        found_wav = find_asset_in_cascade(kind, f"{raw.name}.wav", project_dir=project_dir)
        if found_wav is not None and found_wav.is_file():
            return found_wav
    raise FileNotFoundError(
        f"No se encontró el archivo de {kind} '{src}' declarado en el manifiesto."
    )


def build_manifest_mix_command(
    *,
    total_duration: float,
    output_wav: Path,
    voice_path: Path | None = None,
    voice_gain_db: float = 0.0,
    voice_polish: bool = False,
    music_path: Path | None = None,
    music_gain_db: float = -16.0,
    music_fade_in: float = 0.35,
    music_fade_out: float = 0.8,
    music_ducking: bool = True,
    sfx_events: list[tuple[Path, float, float]] | None = None,
    target_lufs: float | None = -14.0,
    ffmpeg_bin: str = "ffmpeg",
) -> list[str]:
    """
    Construye el comando FFmpeg para una mezcla declarativa completa:
    voz (opcional, con ganancia/polish) + música (con fade_in/fade_out y sidechain ducking)
    + eventos SFX posicionados con adelay + loudnorm opcional y limitador de picos.
    """
    if total_duration <= 0:
        raise ValueError(f"La duración total debe ser positiva (recibido: {total_duration}).")

    cmd: list[str] = [ffmpeg_bin, "-y"]
    filter_parts: list[str] = []

    if voice_path is not None:
        cmd.extend(["-i", str(voice_path)])
        polish_stage = f"{VOICE_POLISH_FILTER_CHAIN}," if voice_polish else ""
        v_lin = _db_to_linear(voice_gain_db)
        if music_path is not None and music_ducking:
            filter_parts.append(
                f"[0:a]aresample=48000,aformat=channel_layouts=stereo,{polish_stage}"
                f"apad=whole_dur={total_duration:.3f},atrim=0:{total_duration:.3f},"
                f"volume={v_lin:.4f},asplit=2[base][sc]"
            )
        else:
            filter_parts.append(
                f"[0:a]aresample=48000,aformat=channel_layouts=stereo,{polish_stage}"
                f"apad=whole_dur={total_duration:.3f},atrim=0:{total_duration:.3f},"
                f"volume={v_lin:.4f}[base]"
            )
    else:
        cmd.extend(
            ["-f", "lavfi", "-t", f"{total_duration:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
        )
        filter_parts.append("[0:a]acopy[base]")

    mix_labels = ["[base]"]
    next_input_idx = 1

    if music_path is not None:
        cmd.extend(["-stream_loop", "-1", "-i", str(music_path)])
        m_idx = next_input_idx
        next_input_idx += 1
        m_lin = _db_to_linear(music_gain_db)
        fade_in_d = min(max(0.0, music_fade_in), total_duration / 2.0)
        fade_out_d = min(max(0.0, music_fade_out), total_duration / 2.0)
        fade_out_st = max(0.0, total_duration - fade_out_d)
        fade_chain = ""
        if fade_in_d > 0:
            fade_chain += f",afade=t=in:st=0:d={fade_in_d:.3f}"
        if fade_out_d > 0:
            fade_chain += f",afade=t=out:st={fade_out_st:.3f}:d={fade_out_d:.3f}"
        if voice_path is not None and music_ducking:
            filter_parts.append(
                f"[{m_idx}:a]aresample=48000,aformat=channel_layouts=stereo,"
                f"atrim=0:{total_duration:.3f}{fade_chain},volume={m_lin:.4f}[music_raw]"
            )
            filter_parts.append(
                "[music_raw][sc]sidechaincompress="
                "threshold=0.025:ratio=5:attack=20:release=280[music_bed]"
            )
        else:
            filter_parts.append(
                f"[{m_idx}:a]aresample=48000,aformat=channel_layouts=stereo,"
                f"atrim=0:{total_duration:.3f}{fade_chain},volume={m_lin:.4f}[music_bed]"
            )
        mix_labels.append("[music_bed]")

    valid_events = [
        (wav_path, max(0.0, t_sec), gain_db)
        for wav_path, t_sec, gain_db in (sfx_events or [])
        if 0.0 <= t_sec < total_duration
    ]
    for offset, (wav_path, t_sec, gain_db) in enumerate(valid_events):
        in_idx = next_input_idx + offset
        cmd.extend(["-i", str(wav_path)])
        delay_ms = int(round(t_sec * 1000))
        s_lin = _db_to_linear(gain_db)
        label = f"sfx_{offset + 1}"
        filter_parts.append(
            f"[{in_idx}:a]aresample=48000,aformat=channel_layouts=stereo,"
            f"volume={s_lin:.4f},adelay={delay_ms}|{delay_ms}[{label}]"
        )
        mix_labels.append(f"[{label}]")

    master_tail = (
        f"loudnorm=I={target_lufs:.1f}:TP=-1.5:LRA=11,alimiter=limit=0.95"
        if target_lufs is not None
        else "alimiter=limit=0.95"
    )
    if len(mix_labels) == 1:
        filter_parts.append(f"[base]{master_tail}[out]")
    else:
        inputs_str = "".join(mix_labels)
        filter_parts.append(
            f"{inputs_str}amix=inputs={len(mix_labels)}:duration=first:"
            f"dropout_transition=0:normalize=0,{master_tail}[out]"
        )

    cmd.extend(
        [
            "-filter_complex",
            ";".join(filter_parts),
            "-map",
            "[out]",
            "-t",
            f"{total_duration:.3f}",
            "-c:a",
            "pcm_s16le",
            "-ar",
            "48000",
            "-ac",
            "2",
            str(output_wav),
        ]
    )
    return cmd


def _run_ffmpeg_mix_command(cmd: list[str], output_wav: Path) -> None:
    """Ejecuta el comando FFmpeg con soporte automático de filter_complex externo (>4000 chars)."""
    with tempfile.TemporaryDirectory(prefix="vp_mix_") as tmp_dir:
        fc_idx = cmd.index("-filter_complex")
        filter_graph = cmd[fc_idx + 1]
        if len(filter_graph) > 4000:
            script_path = Path(tmp_dir) / "filter_complex.txt"
            script_path.write_text(filter_graph, encoding="utf-8")
            cmd[fc_idx] = "-/filter_complex"
            cmd[fc_idx + 1] = str(script_path)
        try:
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        except subprocess.CalledProcessError as exc:
            err_tail = (
                (exc.stderr or b"").decode("utf-8", errors="replace").strip().splitlines()[-8:]
            )
            detail = "\n".join(err_tail) if err_tail else str(exc)
            raise RuntimeError(
                f"Error de FFmpeg al mezclar audio ({output_wav.name}):\n{detail}"
            ) from exc


def mix_from_manifest(
    manifest_or_path: AudioMixManifest | Path | str,
    output_wav: Path | str,
    *,
    project_dir: Path | None = None,
    duration_override: float | None = None,
) -> dict[str, Any]:
    """
    Ejecuta una mezcla de audio declarativa desde un AudioMixManifest o archivo JSON
    y devuelve un resumen estructurado con la ruta de salida y pistas mezcladas.
    """
    base_dir: Path | None = None
    if isinstance(manifest_or_path, AudioMixManifest):
        manifest = manifest_or_path
    else:
        m_path = Path(manifest_or_path).resolve()
        base_dir = m_path.parent
        manifest = load_audio_mix_manifest(m_path)

    total_duration = (
        float(duration_override) if duration_override is not None else manifest.duration
    )
    if total_duration <= 0:
        raise ValueError(f"La duración total debe ser positiva (recibido: {total_duration}).")

    voice_path: Path | None = None
    if manifest.voice is not None:
        voice_path = _resolve_manifest_audio_file(
            manifest.voice.src,
            kind="audio",
            base_dir=base_dir,
            project_dir=project_dir,
        )

    music_path: Path | None = None
    if manifest.music is not None:
        music_path = _resolve_manifest_audio_file(
            manifest.music.src,
            kind="music",
            base_dir=base_dir,
            project_dir=project_dir,
        )

    sfx_map = ensure_sfx_assets()
    for audio_dir in reversed(resolve_asset_search_dirs("audio", project_dir=project_dir)):
        if audio_dir.exists():
            for custom_wav in sorted(audio_dir.glob("*.wav")):
                sfx_map[custom_wav.stem.lower()] = custom_wav

    resolved_sfx: list[tuple[Path, float, float]] = []
    for ev in manifest.sfx:
        key = ev.name.strip().lower()
        if key in sfx_map:
            resolved_sfx.append((sfx_map[key], ev.at, ev.gain_db))
        else:
            ev_path = _resolve_manifest_audio_file(
                ev.name,
                kind="audio",
                base_dir=base_dir,
                project_dir=project_dir,
            )
            resolved_sfx.append((ev_path, ev.at, ev.gain_db))

    dest = Path(output_wav)
    dest.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg_bin = resolve_ffmpeg()
    cmd = build_manifest_mix_command(
        total_duration=total_duration,
        output_wav=dest,
        voice_path=voice_path,
        voice_gain_db=manifest.voice.gain_db if manifest.voice else 0.0,
        voice_polish=manifest.voice.polish if manifest.voice else False,
        music_path=music_path,
        music_gain_db=manifest.music.gain_db if manifest.music else -16.0,
        music_fade_in=manifest.music.fade_in if manifest.music else 0.35,
        music_fade_out=manifest.music.fade_out if manifest.music else 0.8,
        music_ducking=manifest.music.ducking if manifest.music else True,
        sfx_events=resolved_sfx,
        target_lufs=manifest.target_lufs,
        ffmpeg_bin=ffmpeg_bin,
    )
    _run_ffmpeg_mix_command(cmd, dest)

    print(
        f"[AudioMix] Manifiesto mezclado ({total_duration:.2f}s, {len(resolved_sfx)} SFX) -> {dest}"
    )
    return {
        "output": str(dest),
        "duration": total_duration,
        "voice": str(voice_path) if voice_path else None,
        "music": str(music_path) if music_path else None,
        "sfx_count": len(resolved_sfx),
        "target_lufs": manifest.target_lufs,
    }
