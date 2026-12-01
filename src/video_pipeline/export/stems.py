"""Corte exacto al frame y exportación de stems WAV independientes vía FFmpeg."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from video_pipeline.audio.mix import SfxEvent, build_sfx_mix_command
from video_pipeline.audio.sfx import ensure_sfx_assets, resolve_music_source
from video_pipeline.export.segments import ExportedStem
from video_pipeline.scenes import extract_sfx_events, load_storyboard


def _run_ffmpeg(cmd: list[str], context: str) -> None:
    """Ejecuta FFmpeg y expone el error real de stderr si falla."""
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    except subprocess.CalledProcessError as exc:
        err_text = ""
        if exc.stderr:
            decoded = exc.stderr.decode("utf-8", errors="replace").strip().splitlines()
            err_text = " | ".join(decoded[-4:])
        raise RuntimeError(f"FFmpeg falló al {context}: {err_text or exc}") from exc


def _cut_video_segment(
    ffmpeg_bin: str,
    source_video: Path,
    dest_video: Path,
    start_frame: int,
    frame_count: int,
    fps: int,
    *,
    alpha: bool = False,
) -> None:
    """Recorta un tramo exacto al fotograma sin pista de audio (el audio va en stems)."""
    start_sec = start_frame / fps
    cmd = [
        ffmpeg_bin,
        "-hide_banner",
        "-y",
        "-ss",
        f"{start_sec:.6f}",
        "-i",
        str(source_video),
        "-frames:v",
        str(frame_count),
        "-r",
        str(fps),
        "-an",
    ]
    if alpha:
        if dest_video.suffix.lower() == ".mov":
            cmd.extend(["-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le"])
        else:
            cmd.extend(["-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "18"])
    else:
        cmd.extend(["-c:v", "libx264", "-crf", "16", "-preset", "fast", "-pix_fmt", "yuv420p"])
    cmd.append(str(dest_video))
    _run_ffmpeg(cmd, f"recortar {dest_video.name}")


def _has_audio_stream(media_path: Path) -> bool:
    """Verifica mediante ffprobe si un medio contiene al menos una pista de audio real."""
    ffprobe_bin = shutil.which("ffprobe")
    if not ffprobe_bin:
        return True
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
            "default=noprint_wrappers=1:nokey=1",
            str(media_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    return bool(res.stdout.strip())


def _export_audio_stems(
    project_dir: Path,
    stems_dir: Path,
    total_duration: float,
    ffmpeg_bin: str,
) -> list[ExportedStem]:
    """Exporta las pistas de audio independientes (voz, música, SFX o master) en WAV 48kHz."""
    stems_dir.mkdir(parents=True, exist_ok=True)
    exported: list[ExportedStem] = []

    voice_candidate: Path | None = None
    for name in ("cut.wav", "cut.mp3", "cut.m4a", "cut.mp4"):
        p = project_dir / name
        if p.is_file() and _has_audio_stream(p):
            voice_candidate = p
            break

    sb_path = project_dir / "storyboard.json"
    sb = load_storyboard(sb_path) if sb_path.is_file() else None

    # 1. Stem de voz
    if voice_candidate is not None:
        voice_out = stems_dir / "stem_voz.wav"
        cmd = build_sfx_mix_command(
            voice_path=voice_candidate,
            events=[],
            total_duration=total_duration,
            output_wav=voice_out,
            ffmpeg_bin=ffmpeg_bin,
            voice_polish=bool(sb.voice_polish) if sb else False,
        )
        _run_ffmpeg(cmd, "exportar stem_voz.wav")
        exported.append(ExportedStem("voz", "Voz", voice_out, total_duration))

    # 2. Stem de música / cama ambiental
    if sb is not None:
        from video_pipeline.domain.paths import resolve_asset_search_dirs

        sfx_map = ensure_sfx_assets()
        for audio_dir in reversed(resolve_asset_search_dirs("audio", project_dir=project_dir)):
            if audio_dir.exists():
                for custom_wav in sorted(audio_dir.glob("*.wav")):
                    sfx_map[custom_wav.stem.lower()] = custom_wav

        music_src: Path | None = (
            resolve_music_source(sb.music, project_dir=project_dir) if sb.music else None
        )
        if music_src is None and sb.ambient_bed and "drone" in sfx_map:
            music_src = sfx_map["drone"]
        if music_src is not None:
            music_out = stems_dir / "stem_musica.wav"
            cmd = build_sfx_mix_command(
                voice_path=None,
                events=[],
                total_duration=total_duration,
                output_wav=music_out,
                ffmpeg_bin=ffmpeg_bin,
                music_path=music_src,
                music_volume=0.20,
            )
            _run_ffmpeg(cmd, "exportar stem_musica.wav")
            exported.append(
                ExportedStem("musica", f"Música ({music_src.stem})", music_out, total_duration)
            )

        # 3. Stem de SFX posicionados
        events: list[SfxEvent] = extract_sfx_events(sb, include_sub_events=True)
        resolved_ev = [
            (sfx_map[ev.sfx.strip().lower()], ev.time_sec, ev.volume)
            for ev in events
            if ev.sfx.strip().lower() in sfx_map
        ]
        if resolved_ev:
            sfx_out = stems_dir / "stem_sfx.wav"
            cmd = build_sfx_mix_command(
                voice_path=None,
                events=resolved_ev,
                total_duration=total_duration,
                output_wav=sfx_out,
                ffmpeg_bin=ffmpeg_bin,
            )
            _run_ffmpeg(cmd, "exportar stem_sfx.wav")
            exported.append(ExportedStem("sfx", "Efectos SFX", sfx_out, total_duration))

    # Respaldo para composiciones full-bleed sin storyboard pero con audio_mix.wav
    if not exported:
        audio_mix = project_dir / "audio_mix.wav"
        if audio_mix.is_file():
            master_out = stems_dir / "stem_master.wav"
            shutil.copy2(audio_mix, master_out)
            exported.append(ExportedStem("master", "Audio Master", master_out, total_duration))

    return exported
