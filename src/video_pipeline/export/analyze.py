"""Analizador forense integral de videos de referencia (ffprobe, WAV, beats, Whisper y hoja de contacto)."""

from __future__ import annotations

import json
import math
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from video_pipeline.audio.beats import analyze_audio_rhythm, save_beat_analysis
from video_pipeline.audio.transcribe import transcribe
from video_pipeline.domain.runtime import resolve_ffmpeg
from video_pipeline.export.preview import (
    MAX_PREVIEW_COLS,
    MAX_PREVIEW_FRAMES,
    MAX_PREVIEW_WIDTH,
    compute_default_timestamps,
    generate_preview_sheet,
    resolve_ffprobe,
)


@dataclass(frozen=True)
class MediaProbeInfo:
    """Metadatos técnicos estructurados de un video o audio de referencia."""

    width: int
    height: int
    aspect_ratio: str
    fps: float
    duration: float
    has_audio: bool
    sample_rate: int | None = None
    channels: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "width": self.width,
            "height": self.height,
            "aspect_ratio": self.aspect_ratio,
            "fps": round(self.fps, 3),
            "duration": round(self.duration, 3),
            "has_audio": self.has_audio,
            "sample_rate": self.sample_rate,
            "channels": self.channels,
        }


@dataclass(frozen=True)
class ReferenceAnalysisResult:
    """Resultado consolidado del análisis forense de un medio de referencia."""

    media_path: Path
    output_dir: Path
    probe: MediaProbeInfo
    analysis_json_path: Path
    audio_path: Path | None = None
    beats_path: Path | None = None
    transcript_path: Path | None = None
    contact_sheet_path: Path | None = None
    bpm: float | None = None
    beat_count: int = 0
    word_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": True,
            "command": "analyze",
            "media": str(self.media_path),
            "output_dir": str(self.output_dir),
            "probe": self.probe.to_dict(),
            "audio": str(self.audio_path) if self.audio_path else None,
            "beats": str(self.beats_path) if self.beats_path else None,
            "transcript": str(self.transcript_path) if self.transcript_path else None,
            "contact_sheet": str(self.contact_sheet_path) if self.contact_sheet_path else None,
            "analysis_json": str(self.analysis_json_path),
            "bpm": round(self.bpm, 2) if self.bpm is not None else None,
            "beat_count": self.beat_count,
            "word_count": self.word_count,
        }


def _parse_rate(raw: str | None) -> float:
    if not raw:
        return 0.0
    if "/" in raw:
        num_s, den_s = raw.split("/", 1)
        try:
            den = float(den_s)
            return float(num_s) / den if den > 0 else 0.0
        except ValueError:
            return 0.0
    try:
        return float(raw)
    except ValueError:
        return 0.0


def _compute_aspect_ratio(width: int, height: int) -> str:
    if width <= 0 or height <= 0:
        return "unknown"
    g = math.gcd(width, height)
    return f"{width // g}:{height // g}"


def probe_media_info(media_path: Path, ffmpeg_bin: str | None = None) -> MediaProbeInfo:
    """Inspecciona resolución, FPS, duración y pistas de audio vía `ffprobe -print_format json`."""
    target = Path(media_path)
    if not target.is_file():
        raise FileNotFoundError(f"Archivo de referencia no encontrado: '{target}'.")

    ffprobe = resolve_ffprobe(ffmpeg_bin)
    cmd = [
        ffprobe,
        "-v",
        "error",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(target),
    ]
    proc = subprocess.run(cmd, check=False, capture_output=True, text=True)
    if proc.returncode != 0 or not proc.stdout.strip():
        raise RuntimeError(
            f"ffprobe falló al analizar '{target}': {proc.stderr.strip() or 'sin salida'}"
        )

    payload = json.loads(proc.stdout)
    streams = payload.get("streams") or []
    fmt = payload.get("format") or {}

    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    width = int(v_stream.get("width", 0)) if v_stream else 0
    height = int(v_stream.get("height", 0)) if v_stream else 0
    fps = _parse_rate(
        (v_stream.get("avg_frame_rate") or v_stream.get("r_frame_rate")) if v_stream else None
    )

    dur_raw = (
        fmt.get("duration")
        or (v_stream.get("duration") if v_stream else None)
        or (a_stream.get("duration") if a_stream else None)
    )
    duration = float(dur_raw) if dur_raw is not None else 0.0

    sample_rate = int(a_stream["sample_rate"]) if a_stream and a_stream.get("sample_rate") else None
    channels = int(a_stream["channels"]) if a_stream and a_stream.get("channels") else None

    return MediaProbeInfo(
        width=width,
        height=height,
        aspect_ratio=_compute_aspect_ratio(width, height),
        fps=fps,
        duration=duration,
        has_audio=a_stream is not None,
        sample_rate=sample_rate,
        channels=channels,
    )


def extract_reference_audio(
    media_path: Path,
    output_wav: Path,
    *,
    max_duration: float | None = None,
    ffmpeg_bin: str | None = None,
) -> Path:
    """Extrae pista estéreo PCM 44.1 kHz desde `media_path` hacia `output_wav`."""
    ffmpeg = ffmpeg_bin or resolve_ffmpeg()
    output_wav.parent.mkdir(parents=True, exist_ok=True)
    cmd = [ffmpeg, "-y", "-i", str(media_path)]
    if max_duration is not None and max_duration > 0:
        cmd.extend(["-t", f"{max_duration:.3f}"])
    cmd.extend(["-vn", "-acodec", "pcm_s16le", "-ar", "44100", "-ac", "2", str(output_wav)])
    proc = subprocess.run(cmd, check=False, capture_output=True, text=True)
    if proc.returncode != 0 or not output_wav.is_file():
        raise RuntimeError(
            f"FFmpeg falló al extraer audio de '{media_path}': {proc.stderr.strip()}"
        )
    return output_wav


def analyze_reference_media(
    media_path: str | Path,
    output_dir: str | Path,
    *,
    max_duration: float | None = None,
    count: int = 12,
    cols: int = 4,
    width: int = 1280,
    skip_beats: bool = False,
    skip_transcribe: bool = False,
    skip_sheet: bool = False,
    model: str = "base",
    language: str = "es",
    ffmpeg_bin: str | None = None,
) -> ReferenceAnalysisResult:
    """
    Ejecuta análisis forense completo de un video de referencia en un solo paso:
    metadatos ffprobe, extracción WAV, beats/BPM, transcripción Whisper y hoja de contacto etiquetada.
    """
    if max_duration is not None and max_duration <= 0:
        raise ValueError(f"max_duration debe ser > 0 (recibido: {max_duration}).")
    if count < 1 or count > MAX_PREVIEW_FRAMES:
        raise ValueError(f"count debe estar entre 1 y {MAX_PREVIEW_FRAMES} (recibido: {count}).")
    if cols < 1 or cols > MAX_PREVIEW_COLS:
        raise ValueError(f"cols debe estar entre 1 y {MAX_PREVIEW_COLS} (recibido: {cols}).")
    if width < 160 or width > MAX_PREVIEW_WIDTH:
        raise ValueError(f"width debe estar entre 160 y {MAX_PREVIEW_WIDTH} (recibido: {width}).")

    src = Path(media_path).resolve()
    out = Path(output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)

    probe = probe_media_info(src, ffmpeg_bin=ffmpeg_bin)
    effective_dur = (
        min(probe.duration, max_duration)
        if (max_duration is not None and max_duration > 0 and probe.duration > 0)
        else probe.duration
    )

    audio_path: Path | None = None
    beats_path: Path | None = None
    transcript_path: Path | None = None
    contact_sheet_path: Path | None = None
    bpm: float | None = None
    beat_count = 0
    word_count = 0

    if probe.has_audio and (not skip_beats or not skip_transcribe):
        audio_path = extract_reference_audio(
            src,
            out / "audio.wav",
            max_duration=max_duration,
            ffmpeg_bin=ffmpeg_bin,
        )

    if audio_path is not None and not skip_beats:
        beat_res = analyze_audio_rhythm(audio_path)
        beats_path = save_beat_analysis(beat_res, out / "beats.json")
        bpm = beat_res.bpm
        beat_count = len(beat_res.beats)

    if audio_path is not None and not skip_transcribe:
        tr_out = out / "transcript.json"
        tr_data = transcribe(str(audio_path), str(tr_out), model_size=model, language=language)
        transcript_path = tr_out
        if isinstance(tr_data, dict):
            word_count = sum(
                len(seg.get("words") or [])
                for seg in (tr_data.get("segments") or [])
                if isinstance(seg, dict)
            )

    if not skip_sheet and probe.width > 0 and effective_dur > 0:
        times = compute_default_timestamps(effective_dur, count=count)
        sheet_res = generate_preview_sheet(
            out,
            video_path=src,
            output_path=out / "contact_sheet.jpg",
            times=times,
            cols=cols,
            width=width,
            stamp_timestamps=True,
        )
        contact_sheet_path = sheet_res.output_path

    analysis_json_path = out / "analysis.json"
    result = ReferenceAnalysisResult(
        media_path=src,
        output_dir=out,
        probe=probe,
        analysis_json_path=analysis_json_path,
        audio_path=audio_path,
        beats_path=beats_path,
        transcript_path=transcript_path,
        contact_sheet_path=contact_sheet_path,
        bpm=bpm,
        beat_count=beat_count,
        word_count=word_count,
    )
    analysis_json_path.write_text(
        json.dumps(result.to_dict(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return result
