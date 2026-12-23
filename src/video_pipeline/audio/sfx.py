"""
Generador procedural de efectos de sonido (SFX) en formato WAV PCM 48kHz 16-bit.
Crea activos de audio limpios sin dependencias externas para transiciones de GSAP.
"""

import math
import os
import random
import struct
import tempfile
import wave
from pathlib import Path

from video_pipeline.domain.runtime import REPO_ROOT

SAMPLE_RATE = 48000


def write_wav(path: Path, samples: list[float]):
    """Escribe una lista de floats en [-1.0, 1.0] a un archivo WAV PCM 16-bit estéreo de forma atómica."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=path.parent, prefix=f".{path.stem}_", suffix=".tmp.wav", delete=False
        ) as tmp_fh:
            tmp_path = Path(tmp_fh.name)
        with wave.open(str(tmp_path), "w") as wav_file:
            wav_file.setnchannels(2)  # Stereo
            wav_file.setsampwidth(2)  # 16 bits
            wav_file.setframerate(SAMPLE_RATE)

            raw_bytes = bytearray()
            for s in samples:
                # Clamping
                clamped = max(-1.0, min(1.0, s))
                val = int(clamped * 32767.0)
                frame = struct.pack("<hh", val, val)
                raw_bytes.extend(frame)

            wav_file.writeframes(raw_bytes)
        os.replace(tmp_path, path)
    except Exception:
        if tmp_path is not None and tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise
    print(f"[SFX] Generado: {path.name} ({len(samples) / SAMPLE_RATE:.2f}s)")


def generate_pop(path: Path):
    duration = 0.09
    num_samples = int(SAMPLE_RATE * duration)
    samples = []
    for i in range(num_samples):
        t = i / SAMPLE_RATE
        # Frecuencia cae de 700Hz a 160Hz
        freq = 160.0 + 540.0 * math.exp(-35.0 * t)
        phase = 2.0 * math.pi * freq * t
        env = math.exp(-28.0 * t)
        val = math.sin(phase) * env * 0.75
        samples.append(val)
    write_wav(path, samples)


def generate_click(path: Path):
    duration = 0.03
    num_samples = int(SAMPLE_RATE * duration)
    samples = []
    for i in range(num_samples):
        t = i / SAMPLE_RATE
        freq = 1400.0 * math.exp(-80.0 * t)
        phase = 2.0 * math.pi * freq * t
        env = math.exp(-120.0 * t)
        val = math.sin(phase) * env * 0.65
        samples.append(val)
    write_wav(path, samples)


def generate_beep(path: Path):
    duration = 0.08
    num_samples = int(SAMPLE_RATE * duration)
    samples = []
    freq = 920.0
    for i in range(num_samples):
        t = i / SAMPLE_RATE
        # Envelope con ataque y caída suaves
        attack = min(1.0, t / 0.008)
        decay = min(1.0, (duration - t) / 0.015)
        env = attack * decay
        val = math.sin(2.0 * math.pi * freq * t) * env * 0.45
        samples.append(val)
    write_wav(path, samples)


def generate_chime(path: Path):
    duration = 0.85
    num_samples = int(SAMPLE_RATE * duration)
    samples = []
    # Acorde mayor brillante: C5, E5, G5, C6
    notes = [523.25, 659.25, 783.99, 1046.50]
    weights = [0.25, 0.22, 0.20, 0.18]

    for i in range(num_samples):
        t = i / SAMPLE_RATE
        env = math.exp(-4.5 * t)
        val = 0.0
        for f, w in zip(notes, weights, strict=False):
            val += math.sin(2.0 * math.pi * f * t) * w
        samples.append(val * env * 0.8)
    write_wav(path, samples)


def generate_whoosh(path: Path):
    duration = 0.38
    num_samples = int(SAMPLE_RATE * duration)
    samples = []
    rng = random.Random(42)

    # Ruido filtrado y moldeado con envolvente Gaussiana
    for i in range(num_samples):
        t = i / SAMPLE_RATE
        # Campana centrada en 0.18s
        env = math.exp(-pow((t - 0.18) / 0.085, 2))
        noise = rng.uniform(-1.0, 1.0)
        # Tono armónico barriendo
        sweep_freq = 280.0 + 900.0 * math.sin(math.pi * (t / duration))
        sweep = math.sin(2.0 * math.pi * sweep_freq * t) * 0.4
        val = (noise * 0.5 + sweep) * env * 0.65
        samples.append(val)
    write_wav(path, samples)


def generate_sub_hit(path: Path) -> None:
    """Genera un impacto grave cinematográfico (85Hz -> 32Hz) para transiciones de alto impacto."""
    duration = 0.55
    num_samples = int(SAMPLE_RATE * duration)
    samples: list[float] = []
    phase = 0.0
    for i in range(num_samples):
        t = i / SAMPLE_RATE
        freq = 32.0 + 53.0 * math.exp(-10.0 * t)
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        attack = min(1.0, t / 0.008)
        env = attack * math.exp(-5.5 * t)
        val = math.tanh(math.sin(phase) * 1.4) * env * 0.85
        samples.append(val)
    write_wav(path, samples)


def generate_glitch(path: Path) -> None:
    """Genera un pulso digital corto tipo interferencia/alerta para consolas."""
    duration = 0.16
    num_samples = int(SAMPLE_RATE * duration)
    samples: list[float] = []
    rng = random.Random(108)
    held = 0.0
    for i in range(num_samples):
        t = i / SAMPLE_RATE
        if i % 140 == 0:
            held = rng.uniform(-1.0, 1.0)
        carrier = 1.0 if math.sin(2.0 * math.pi * 240.0 * t) >= 0 else -1.0
        env = math.exp(-14.0 * t) * (1.0 if (i // 1200) % 2 == 0 else 0.45)
        samples.append((held * 0.65 + carrier * 0.35) * env * 0.55)
    write_wav(path, samples)


def generate_scan(path: Path) -> None:
    """Genera un barrido electrónico limpio para escáneres láser, radares y rayos X."""
    duration = 0.34
    num_samples = int(SAMPLE_RATE * duration)
    samples: list[float] = []
    phase = 0.0
    for i in range(num_samples):
        t = i / SAMPLE_RATE
        freq = 340.0 + 680.0 * math.sin(math.pi * (t / duration))
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        mod = 0.75 + 0.25 * math.sin(2.0 * math.pi * 28.0 * t)
        env = math.sin(math.pi * (t / duration)) ** 1.4
        samples.append(math.sin(phase) * mod * env * 0.48)
    write_wav(path, samples)


def generate_drone(path: Path) -> None:
    """Genera una cama ambiental grave cinemática (4.0s, ciclo exacto loopable sin clics)."""
    duration = 4.0
    num_samples = int(SAMPLE_RATE * duration)
    samples: list[float] = []
    for i in range(num_samples):
        t = i / SAMPLE_RATE
        # Frecuencias múltiplo exacto de 0.25Hz para fase continua en loop de 4.0s
        f1 = math.sin(2.0 * math.pi * 55.0 * t) * 0.52
        f2 = math.sin(2.0 * math.pi * 110.0 * t) * 0.28
        f3 = math.sin(2.0 * math.pi * 165.0 * t) * 0.12
        lfo = 0.72 + 0.28 * math.sin(2.0 * math.pi * 0.5 * t)
        samples.append((f1 + f2 + f3) * lfo * 0.55)
    write_wav(path, samples)


def generate_shutter(path: Path) -> None:
    """Genera un doble clic mecánico de obturador de cámara para capturas de pantalla."""
    duration = 0.14
    num_samples = int(SAMPLE_RATE * duration)
    samples: list[float] = []
    rng = random.Random(77)
    for i in range(num_samples):
        t = i / SAMPLE_RATE
        burst1 = math.exp(-(((t - 0.015) / 0.008) ** 2))
        burst2 = math.exp(-(((t - 0.068) / 0.010) ** 2)) * 0.85
        noise = rng.uniform(-1.0, 1.0)
        metallic = (
            math.sin(2.0 * math.pi * 2600.0 * t) * 0.35
            + math.sin(2.0 * math.pi * 1150.0 * t) * 0.25
        )
        samples.append((noise * 0.65 + metallic) * (burst1 + burst2) * 0.72)
    write_wav(path, samples)


def generate_riser(path: Path) -> None:
    """Genera un ascenso de tensión filtrado (1.1s) para revelaciones narrativas."""
    duration = 1.10
    num_samples = int(SAMPLE_RATE * duration)
    samples: list[float] = []
    rng = random.Random(303)
    phase = 0.0
    for i in range(num_samples):
        t = i / SAMPLE_RATE
        p = t / duration
        freq = 110.0 + 720.0 * (p**2.2)
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        env = (p**1.6) * min(1.0, (duration - t) / 0.04)
        noise = rng.uniform(-1.0, 1.0) * 0.32 * p
        samples.append((math.sin(phase) * 0.68 + noise) * env * 0.62)
    write_wav(path, samples)


def generate_boom(path: Path) -> None:
    """Genera un sub-impacto cinematográfico grave (0.85s) para titulares o giros clave."""
    duration = 0.85
    num_samples = int(SAMPLE_RATE * duration)
    samples: list[float] = []
    phase = 0.0
    for i in range(num_samples):
        t = i / SAMPLE_RATE
        freq = 28.0 + 68.0 * math.exp(-7.5 * t)
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        attack = min(1.0, t / 0.006)
        env = attack * math.exp(-3.8 * t)
        punch = math.sin(2.0 * math.pi * 140.0 * t) * math.exp(-32.0 * t) * 0.35
        samples.append(math.tanh((math.sin(phase) + punch) * 1.5) * env * 0.88)
    write_wav(path, samples)


def generate_keyclick(path: Path) -> None:
    """Genera una pulsación mecánica nítida de teclado (0.045s)."""
    duration = 0.045
    num_samples = int(SAMPLE_RATE * duration)
    samples: list[float] = []
    rng = random.Random(909)
    for i in range(num_samples):
        t = i / SAMPLE_RATE
        env = math.exp(-95.0 * t)
        body = math.sin(2.0 * math.pi * 1850.0 * t) * 0.45
        tick = rng.uniform(-1.0, 1.0) * 0.55
        samples.append((body + tick) * env * 0.68)
    write_wav(path, samples)


def generate_powerdown(path: Path) -> None:
    """Genera una caída de tono tipo apagón CRT o reinicio forzado de sistema (0.55s)."""
    duration = 0.55
    num_samples = int(SAMPLE_RATE * duration)
    samples: list[float] = []
    phase = 0.0
    for i in range(num_samples):
        t = i / SAMPLE_RATE
        p = t / duration
        freq = 540.0 * ((1.0 - p) ** 2.4) + 38.0
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        env = min(1.0, t / 0.01) * ((1.0 - p) ** 0.85)
        samples.append(math.sin(phase) * env * 0.62)
    write_wav(path, samples)


def generate_alarm(path: Path) -> None:
    """Genera un doble pulso táctico de advertencia/alerta de sistema (0.36s)."""
    duration = 0.36
    num_samples = int(SAMPLE_RATE * duration)
    samples: list[float] = []
    for i in range(num_samples):
        t = i / SAMPLE_RATE
        in_p1 = 0.0 <= t < 0.13
        in_p2 = 0.19 <= t < 0.34
        if not (in_p1 or in_p2):
            samples.append(0.0)
            continue
        local_t = t if in_p1 else (t - 0.19)
        env = min(1.0, local_t / 0.008) * math.exp(-6.0 * local_t)
        val = (
            math.sin(2.0 * math.pi * 880.0 * t) * 0.6 + math.sin(2.0 * math.pi * 1320.0 * t) * 0.25
        )
        samples.append(val * env * 0.55)
    write_wav(path, samples)


def generate_music_tension_pulse(path: Path) -> None:
    """Cama musical procedural oscura (8.0s loopable, 120 BPM) para ciberseguridad e investigación."""
    duration = 8.0
    num_samples = int(SAMPLE_RATE * duration)
    samples: list[float] = []
    # Progresión de bajos (múltiplos exactos de 0.125Hz para loop sin clics)
    bass_notes = [55.0, 55.0, 44.0, 49.0]  # A1, A1, F1 aprox, G1 aprox
    for i in range(num_samples):
        t = i / SAMPLE_RATE
        bar_idx = int(t // 2.0) % len(bass_notes)
        f_bass = bass_notes[bar_idx]
        beat_phase = (t % 0.5) / 0.5
        pulse_env = math.exp(-5.5 * beat_phase)
        bass = (
            math.sin(2.0 * math.pi * f_bass * t) * 0.55
            + math.sin(2.0 * math.pi * (f_bass * 2.0) * t) * 0.22
        ) * (0.45 + 0.55 * pulse_env)
        pad = (
            math.sin(2.0 * math.pi * 220.0 * t) * 0.14
            + math.sin(2.0 * math.pi * 262.0 * t) * 0.10
            + math.sin(2.0 * math.pi * 330.0 * t) * 0.08
        ) * (0.75 + 0.25 * math.sin(2.0 * math.pi * 0.25 * t))
        tick = math.sin(2.0 * math.pi * 1600.0 * t) * math.exp(-65.0 * beat_phase) * 0.08
        samples.append((bass + pad + tick) * 0.55)
    write_wav(path, samples)


def generate_music_tech_minimal(path: Path) -> None:
    """Cama musical limpia y minimalista (8.0s loopable) para arquitectura, código y tutoriales."""
    duration = 8.0
    num_samples = int(SAMPLE_RATE * duration)
    samples: list[float] = []
    roots = [65.0, 73.0, 82.0, 73.0]
    for i in range(num_samples):
        t = i / SAMPLE_RATE
        root = roots[int(t // 2.0) % len(roots)]
        fifth = root * 1.5
        beat_p = (t % 0.5) / 0.5
        soft_pulse = 0.65 + 0.35 * math.exp(-4.0 * beat_p)
        val = (
            math.sin(2.0 * math.pi * root * t) * 0.42
            + math.sin(2.0 * math.pi * fifth * t) * 0.24
            + math.sin(2.0 * math.pi * (root * 4.0) * t) * 0.10 * math.exp(-7.0 * beat_p)
        )
        samples.append(val * soft_pulse * 0.52)
    write_wav(path, samples)


def generate_music_editorial_warm(path: Path) -> None:
    """Cama ambiental cálida y sobria (8.0s loopable) para ensayos, historia y documentales."""
    duration = 8.0
    num_samples = int(SAMPLE_RATE * duration)
    samples: list[float] = []
    for i in range(num_samples):
        t = i / SAMPLE_RATE
        swell = 0.72 + 0.28 * math.sin(2.0 * math.pi * 0.125 * t)
        chord = (
            math.sin(2.0 * math.pi * 130.0 * t) * 0.36
            + math.sin(2.0 * math.pi * 195.0 * t) * 0.24
            + math.sin(2.0 * math.pi * 260.0 * t) * 0.18
            + math.sin(2.0 * math.pi * 325.0 * t) * 0.12
        )
        samples.append(chord * swell * 0.48)
    write_wav(path, samples)


def generate_music_worship_pad(path: Path) -> None:
    """Cama ambiental cálida y reverente (8.0s loopable, sin percusión) para iglesia y reflexión."""
    duration = 8.0
    num_samples = int(SAMPLE_RATE * duration)
    samples: list[float] = []
    # Progresión suave IV -> I -> V -> vi en frecuencias múltiplo de 0.125 Hz para loop sin clics
    chords = [
        (174.5, 220.0, 261.5, 349.0),
        (130.5, 196.0, 261.5, 329.5),
        (196.0, 247.0, 293.5, 392.0),
        (220.0, 261.5, 329.5, 440.0),
    ]
    for i in range(num_samples):
        t = i / SAMPLE_RATE
        bar_pos = (t % 2.0) / 2.0
        bar_idx = int(t // 2.0) % len(chords)
        f1, f2, f3, f4 = chords[bar_idx]
        # Envolvente suave tipo respiración de pad que evita saltos entre acordes
        bar_env = 0.55 + 0.45 * math.sin(math.pi * bar_pos)
        shimmer = 0.85 + 0.15 * math.sin(2.0 * math.pi * 0.25 * t)
        val = (
            math.sin(2.0 * math.pi * f1 * t) * 0.34
            + math.sin(2.0 * math.pi * f2 * t) * 0.26
            + math.sin(2.0 * math.pi * f3 * t) * 0.20
            + math.sin(2.0 * math.pi * f4 * t) * 0.12
        )
        samples.append(val * bar_env * shimmer * 0.46)
    write_wav(path, samples)


def generate_music_commercial_upbeat(path: Path) -> None:
    """Cama musical cálida y dinámica (8.0s loopable, 120 BPM) para comerciales y anuncios."""
    duration = 8.0
    num_samples = int(SAMPLE_RATE * duration)
    samples: list[float] = []
    # Progresión brillante I -> V -> vi -> IV
    roots = [130.5, 196.0, 220.0, 174.5]
    for i in range(num_samples):
        t = i / SAMPLE_RATE
        root = roots[int(t // 2.0) % len(roots)]
        beat_p = (t % 0.5) / 0.5
        eighth_p = (t % 0.25) / 0.25
        kick_env = math.exp(-14.0 * beat_p)
        pluck_env = math.exp(-9.0 * eighth_p)
        kick = math.sin(2.0 * math.pi * (52.0 + 48.0 * kick_env) * t) * kick_env * 0.26
        bass = (
            math.sin(2.0 * math.pi * (root * 0.5) * t)
            * (0.45 + 0.55 * math.exp(-4.0 * beat_p))
            * 0.32
        )
        pluck = (
            math.sin(2.0 * math.pi * (root * 2.0) * t) * 0.24
            + math.sin(2.0 * math.pi * (root * 2.5) * t) * 0.16
            + math.sin(2.0 * math.pi * (root * 3.0) * t) * 0.10
        ) * pluck_env
        samples.append((kick + bass + pluck) * 0.54)
    write_wav(path, samples)


def generate_music_cinematic_ambient(path: Path) -> None:
    """Cama orquestal ambiental profunda (8.0s loopable) para intros 3D y documentales."""
    duration = 8.0
    num_samples = int(SAMPLE_RATE * duration)
    samples: list[float] = []
    for i in range(num_samples):
        t = i / SAMPLE_RATE
        swell = 0.65 + 0.35 * math.sin(2.0 * math.pi * 0.125 * t - math.pi / 2.0)
        sub = math.sin(2.0 * math.pi * 65.0 * t) * 0.36
        fifth = math.sin(2.0 * math.pi * 97.5 * t) * 0.24
        octave = math.sin(2.0 * math.pi * 130.0 * t) * 0.20
        air = (
            math.sin(2.0 * math.pi * 390.0 * t)
            * 0.08
            * (0.6 + 0.4 * math.sin(2.0 * math.pi * 0.25 * t))
        )
        samples.append((sub + fifth + octave + air) * swell * 0.50)
    write_wav(path, samples)


SFX_GENERATORS = {
    "whoosh": generate_whoosh,
    "pop": generate_pop,
    "click": generate_click,
    "chime": generate_chime,
    "beep": generate_beep,
    "sub_hit": generate_sub_hit,
    "glitch": generate_glitch,
    "scan": generate_scan,
    "drone": generate_drone,
    "shutter": generate_shutter,
    "riser": generate_riser,
    "boom": generate_boom,
    "keyclick": generate_keyclick,
    "powerdown": generate_powerdown,
    "alarm": generate_alarm,
}

MUSIC_GENERATORS = {
    "tension_pulse": generate_music_tension_pulse,
    "tech_minimal": generate_music_tech_minimal,
    "editorial_warm": generate_music_editorial_warm,
    "worship_pad": generate_music_worship_pad,
    "commercial_upbeat": generate_music_commercial_upbeat,
    "cinematic_ambient": generate_music_cinematic_ambient,
}


def ensure_sfx_assets(audio_dir: Path | None = None, *, force: bool = False) -> dict[str, Path]:
    """
    Garantiza que los 15 efectos WAV base existan en disco y autodescubre además
    cualquier archivo .wav personalizado ubicado en assets/audio/ sin sobrescribirlo.
    Si force=True, regenera los 15 efectos semilla manteniendo los personalizados intactos.
    """
    target_dir = audio_dir or (REPO_ROOT / "assets" / "audio")
    target_dir.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}
    for slug, generator in SFX_GENERATORS.items():
        wav_path = target_dir / f"{slug}.wav"
        if force or not wav_path.exists():
            generator(wav_path)
        paths[slug] = wav_path
    for custom_wav in sorted(target_dir.glob("*.wav")):
        paths.setdefault(custom_wav.stem.lower(), custom_wav)
    return paths


def ensure_music_assets(music_dir: Path | None = None, *, force: bool = False) -> dict[str, Path]:
    """
    Garantiza que las bases musicales procedurales existan en assets/music/ y
    autodescubre además cualquier pista .wav personalizada sin sobrescribirla.
    Si force=True, regenera las 6 camas semilla manteniendo las personalizadas intactas.
    """
    target_dir = music_dir or (REPO_ROOT / "assets" / "music")
    target_dir.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}
    for slug, generator in MUSIC_GENERATORS.items():
        wav_path = target_dir / f"{slug}.wav"
        if force or not wav_path.exists():
            generator(wav_path)
        paths[slug] = wav_path
    for custom_wav in sorted(target_dir.glob("*.wav")):
        paths.setdefault(custom_wav.stem.lower(), custom_wav)
    return paths


def resolve_music_source(
    music_spec: str | Path | None,
    music_dir: Path | None = None,
    *,
    project_dir: Path | None = None,
) -> Path | None:
    """
    Resuelve un preset musical, una ruta local o un slug personalizado buscando en cascada:
    proyecto -> canal -> workspace externo -> assets/music/ del motor.
    """
    if not music_spec:
        return None
    raw = str(music_spec).strip()
    if not raw or raw.lower() == "none":
        return None
    key = raw.lower().removesuffix(".wav")
    if key in MUSIC_GENERATORS:
        return ensure_music_assets(music_dir)[key]
    candidate = Path(raw)
    if candidate.exists():
        return candidate
    if project_dir is not None and not candidate.is_absolute():
        if ".." in candidate.parts:
            raise ValueError(f"Ruta musical inválida (path traversal bloqueado): '{music_spec}'.")
        project_candidate = (project_dir / candidate).resolve()
        if project_candidate.is_file():
            return project_candidate
    if music_dir is not None:
        for name in (raw, f"{key}.wav", f"{key}.mp3"):
            assets_candidate = music_dir / name
            if assets_candidate.exists():
                return assets_candidate
    else:
        from video_pipeline.domain.paths import find_asset_in_cascade

        found = find_asset_in_cascade(
            "music", (raw, f"{key}.wav", f"{key}.mp3"), project_dir=project_dir
        )
        if found is not None:
            return found
    raise FileNotFoundError(
        f"No se encontró la pista musical '{music_spec}'. Presets disponibles: {', '.join(MUSIC_GENERATORS)}"
    )
