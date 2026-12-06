"""Análisis rítmico local de audio (detección de onsets, BPM, rejilla de beats y curva RMS).

Opera 100% offline usando PyAV (`av`) o `wave` + `numpy`, sin dependencias externas adicionales.
"""

from __future__ import annotations

import json
import wave
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np


@dataclass(frozen=True)
class BeatAnalysis:
    """Resultado estructurado del análisis rítmico de una pista de audio o video."""

    duration: float
    bpm: float
    beats: list[float] = field(default_factory=list)
    onsets: list[float] = field(default_factory=list)
    energy_curve: list[dict[str, float]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "duration": round(float(self.duration), 3),
            "bpm": round(float(self.bpm), 2),
            "beat_count": len(self.beats),
            "onset_count": len(self.onsets),
            "beats": [round(float(t), 3) for t in self.beats],
            "onsets": [round(float(t), 3) for t in self.onsets],
            "energy_curve": self.energy_curve,
        }


def _decode_audio_mono(audio_path: Path, target_sr: int = 22050) -> tuple[np.ndarray, int]:
    """Decodifica cualquier archivo de audio/video a float32 mono en `target_sr`."""
    if not audio_path.is_file():
        raise FileNotFoundError(f"Archivo de audio no encontrado: '{audio_path}'.")

    # Fast-path determinista para WAV PCM 16-bit/8-bit
    if audio_path.suffix.lower() == ".wav":
        try:
            with wave.open(str(audio_path), "rb") as wf:
                sr = wf.getframerate()
                n_ch = wf.getnchannels()
                sampwidth = wf.getsampwidth()
                raw = wf.readframes(wf.getnframes())
            if sampwidth == 2 and raw:
                samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
                if n_ch > 1:
                    samples = samples.reshape(-1, n_ch).mean(axis=1)
                if sr != target_sr and samples.size > 0:
                    ratio = target_sr / float(sr)
                    new_len = max(1, int(round(samples.size * ratio)))
                    x_old = np.linspace(0.0, 1.0, samples.size, endpoint=False)
                    x_new = np.linspace(0.0, 1.0, new_len, endpoint=False)
                    samples = np.interp(x_new, x_old, samples).astype(np.float32)
                return samples, target_sr
        except (wave.Error, OSError):
            pass

    import av

    chunks: list[np.ndarray] = []
    with av.open(str(audio_path)) as container:
        audio_stream = next((s for s in container.streams if s.type == "audio"), None)
        if audio_stream is None:
            raise ValueError(f"El archivo '{audio_path.name}' no contiene pista de audio.")
        resampler = av.audio.resampler.AudioResampler(
            format="fltp",
            layout="mono",
            rate=target_sr,
        )
        for frame in container.decode(audio_stream):
            for resampled in resampler.resample(frame):
                arr = resampled.to_ndarray()
                if arr.ndim == 2:
                    arr = arr[0]
                chunks.append(arr.astype(np.float32, copy=False))
    if not chunks:
        return np.zeros(0, dtype=np.float32), target_sr
    return np.concatenate(chunks), target_sr


def _compute_onset_envelope(
    samples: np.ndarray,
    *,
    frame_size: int = 1024,
    hop_size: int = 512,
) -> tuple[np.ndarray, np.ndarray]:
    """Calcula la envolvente de flujo espectral positivo (onsets) y energía RMS por ventana."""
    if samples.size < frame_size:
        return np.zeros(0, dtype=np.float32), np.zeros(0, dtype=np.float32)

    n_frames = 1 + (samples.size - frame_size) // hop_size
    window = np.hanning(frame_size).astype(np.float32)
    stride = samples.strides[0]
    framed = np.lib.stride_tricks.as_strided(
        samples,
        shape=(n_frames, frame_size),
        strides=(hop_size * stride, stride),
    )
    rms = np.sqrt(np.mean(framed * framed, axis=1) + 1e-12)
    mag = np.abs(np.fft.rfft(framed * window, axis=1))
    log_mag = np.log1p(mag * 10.0)
    diff = np.diff(log_mag, axis=0, prepend=log_mag[:1])
    flux = np.maximum(0.0, diff).mean(axis=1)
    return flux.astype(np.float32), rms.astype(np.float32)


def _pick_peaks(
    envelope: np.ndarray,
    *,
    hop_sec: float,
    min_gap_sec: float = 0.16,
    threshold_sigma: float = 1.15,
) -> list[float]:
    """Extrae tiempos de picos locales adaptativos sobre la envolvente de flujo espectral."""
    if envelope.size < 3:
        return []
    mean_val = float(np.mean(envelope))
    std_val = float(np.std(envelope))
    if std_val < 1e-7:
        return []
    thresh = mean_val + threshold_sigma * std_val
    min_gap_frames = max(1, int(round(min_gap_sec / hop_sec)))

    peaks: list[int] = []
    for i in range(1, envelope.size - 1):
        val = float(envelope[i])
        if val >= thresh and val >= float(envelope[i - 1]) and val > float(envelope[i + 1]):
            if not peaks or (i - peaks[-1]) >= min_gap_frames:
                peaks.append(i)
            elif val > float(envelope[peaks[-1]]):
                peaks[-1] = i
    return [round(idx * hop_sec, 3) for idx in peaks]


def _estimate_bpm_and_grid(
    envelope: np.ndarray,
    *,
    hop_sec: float,
    duration: float,
    min_bpm: float = 65.0,
    max_bpm: float = 185.0,
) -> tuple[float, list[float]]:
    """Estima el BPM dominante mediante autocorrelación y proyecta la rejilla de beats alineada."""
    if envelope.size < 8 or duration <= 0.2:
        return 120.0, []

    centered = envelope - float(np.mean(envelope))
    if float(np.std(centered)) < 1e-7:
        return 120.0, []

    autocorr = np.correlate(centered, centered, mode="full")[centered.size - 1 :]
    min_lag = max(1, int(round((60.0 / max_bpm) / hop_sec)))
    max_lag = min(autocorr.size - 1, int(round((60.0 / min_bpm) / hop_sec)))
    if max_lag <= min_lag:
        return 120.0, []

    region = autocorr[min_lag : max_lag + 1]
    best_lag = int(np.argmax(region)) + min_lag
    period_sec = best_lag * hop_sec
    bpm = 60.0 / period_sec if period_sec > 0 else 120.0

    # Alinear fase inicial buscando el desplazamiento en [0, period_sec) con mayor suma de envolvente
    step_frames = max(1, int(round(period_sec / hop_sec)))
    best_phase = 0
    best_score = -1.0
    for phase in range(min(step_frames, envelope.size)):
        score = float(np.sum(envelope[phase::step_frames]))
        if score > best_score:
            best_score = score
            best_phase = phase

    phase_sec = best_phase * hop_sec
    beats: list[float] = []
    t = phase_sec
    while t < duration - 0.02:
        beats.append(round(t, 3))
        t += period_sec
    return round(bpm, 2), beats


def analyze_audio_rhythm(
    audio_path: Path | str,
    *,
    sample_rate: int = 22050,
    hop_size: int = 512,
    energy_step_sec: float = 0.25,
) -> BeatAnalysis:
    """Analiza un archivo de audio/video y devuelve BPM, rejilla de beats, onsets y curva de energía."""
    path = Path(audio_path)
    samples, sr = _decode_audio_mono(path, target_sr=sample_rate)
    duration = float(samples.size) / float(sr) if sr > 0 else 0.0
    if samples.size == 0 or duration <= 0.0:
        return BeatAnalysis(duration=0.0, bpm=120.0, beats=[], onsets=[], energy_curve=[])

    hop_sec = float(hop_size) / float(sr)
    flux, rms = _compute_onset_envelope(samples, frame_size=1024, hop_size=hop_size)
    onsets = _pick_peaks(flux, hop_sec=hop_sec)
    bpm, beats = _estimate_bpm_and_grid(flux, hop_sec=hop_sec, duration=duration)

    energy_curve: list[dict[str, float]] = []
    if rms.size > 0:
        max_rms = float(np.max(rms)) or 1.0
        frames_per_bin = max(1, int(round(energy_step_sec / hop_sec)))
        for start_i in range(0, rms.size, frames_per_bin):
            seg = rms[start_i : start_i + frames_per_bin]
            energy_curve.append(
                {
                    "t": round(start_i * hop_sec, 3),
                    "energy": round(float(np.mean(seg)) / max_rms, 4),
                }
            )

    return BeatAnalysis(
        duration=round(duration, 3),
        bpm=bpm,
        beats=beats,
        onsets=onsets,
        energy_curve=energy_curve,
    )


def save_beat_analysis(analysis: BeatAnalysis, output_path: Path | str) -> Path:
    """Persiste un `BeatAnalysis` como JSON legible."""
    dest = Path(output_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(
        json.dumps(analysis.to_dict(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return dest


def load_beat_analysis(json_path: Path | str) -> BeatAnalysis:
    """Carga un archivo `beats.json` previamente generado."""
    src = Path(json_path)
    if not src.is_file():
        raise FileNotFoundError(f"Archivo de beats no encontrado: '{src}'.")
    raw = json.loads(src.read_text(encoding="utf-8-sig"))
    return BeatAnalysis(
        duration=float(raw.get("duration", 0.0)),
        bpm=float(raw.get("bpm", 120.0)),
        beats=[float(t) for t in raw.get("beats", [])],
        onsets=[float(t) for t in raw.get("onsets", [])],
        energy_curve=list(raw.get("energy_curve", [])),
    )
