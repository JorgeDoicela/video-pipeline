#!/usr/bin/env python3
"""
Mezclador determinista de pista de voz y efectos de sonido (SFX) mediante FFmpeg.
Posiciona cada efecto de sonido en el milisegundo exacto de su evento GSAP con limitación de picos.
"""

import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from video_pipeline.audio.sfx import ensure_sfx_assets, resolve_music_source
from video_pipeline.domain.paths import resolve_asset_search_dirs


@dataclass(frozen=True)
class SfxEvent:
    """Representa un disparo de efecto de sonido en un instante exacto del timeline."""

    sfx: str
    time_sec: float
    volume: float = 0.35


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
    "loudnorm=I=-14:TP=-1.5:LRA=11"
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
                f"apad=whole_dur={total_duration:.3f},atrim=0:{total_duration:.3f},"
                "volume=1.0,asplit=2[base][sc]"
            )
        else:
            filter_parts.append(
                f"[0:a]aresample=48000,aformat=channel_layouts=stereo,{polish_stage}"
                f"apad=whole_dur={total_duration:.3f},atrim=0:{total_duration:.3f},"
                "volume=1.0[base]"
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

    if len(mix_labels) == 1:
        filter_parts.append("[base]alimiter=limit=0.95[out]")
    else:
        inputs_str = "".join(mix_labels)
        filter_parts.append(
            f"{inputs_str}amix=inputs={len(mix_labels)}:duration=first:"
            "dropout_transition=0:normalize=0,alimiter=limit=0.95[out]"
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
    )
    with tempfile.TemporaryDirectory(prefix="vp_mix_") as tmp_dir:
        fc_idx = cmd.index("-filter_complex")
        filter_graph = cmd[fc_idx + 1]
        if len(filter_graph) > 4000:
            script_path = Path(tmp_dir) / "filter_complex.txt"
            script_path.write_text(filter_graph, encoding="utf-8")
            cmd[fc_idx] = "-filter_complex_script"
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
    polish_info = " + voice-polish" if (voice_polish and voice_path is not None) else ""
    print(
        f"[AudioMix] Mezcla generada ({len(resolved_events)} SFX{bed_info}{polish_info}) -> {output_wav.name}"
    )
    return output_wav
