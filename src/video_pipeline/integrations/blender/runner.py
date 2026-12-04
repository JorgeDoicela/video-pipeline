"""Compilación headless determinista de escenas Blender (EEVEE) con caché SHA-256 y codificación FFmpeg."""

from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from video_pipeline.domain.paths import (
    resolve_asset_write_dir,
    resolve_workspace_root,
    sanitize_channel_path,
    sanitize_slug,
)
from video_pipeline.domain.runtime import REPO_ROOT, resolve_ffmpeg, resolve_project_dir
from video_pipeline.integrations.assets.blender import resolve_blender
from video_pipeline.integrations.blender.presets import BLENDER_PRESETS, preset_source
from video_pipeline.integrations.blender.world import WORLD_MOODS

BLENDER_SCRIPTS_DIR = REPO_ROOT / "examples" / "blender"
BLENDER_CACHE_FILENAME = ".blender_cache.json"

# (width, height, default_fps, eevee_samples)
BLENDER_ASPECT_RESOLUTIONS: dict[str, dict[str, tuple[int, int, int, int]]] = {
    "16:9": {
        "draft": (640, 360, 24, 12),
        "hd": (1280, 720, 30, 24),
        "prod": (1920, 1080, 60, 48),
    },
    "9:16": {
        "draft": (360, 640, 24, 12),
        "hd": (720, 1280, 30, 24),
        "prod": (1080, 1920, 60, 48),
    },
}


@dataclass(frozen=True)
class BlenderRenderResult:
    """Resultado estructurado de una compilación de escena Blender EEVEE."""

    script_path: Path | None
    preset: str | None
    output_path: Path
    aspect: str
    quality: str
    fps: int
    duration: float
    frames: int
    mood: str
    transparent: bool
    cached: bool
    cache_key: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "script": str(self.script_path) if self.script_path else None,
            "preset": self.preset,
            "output": str(self.output_path),
            "aspect": self.aspect,
            "quality": self.quality,
            "fps": self.fps,
            "duration": self.duration,
            "frames": self.frames,
            "mood": self.mood,
            "transparent": self.transparent,
            "cached": self.cached,
            "cache_key": self.cache_key,
        }


def resolve_blender_render_spec(
    *,
    aspect: str = "9:16",
    quality: str = "draft",
    fps: int | None = None,
    samples: int | None = None,
) -> tuple[int, int, int, int]:
    """Resuelve (width, height, fps, eevee_samples) deterministas para Blender."""
    if aspect not in BLENDER_ASPECT_RESOLUTIONS:
        raise ValueError(
            f"Aspecto inválido '{aspect}'. Opciones: {', '.join(BLENDER_ASPECT_RESOLUTIONS)}."
        )
    if quality not in BLENDER_ASPECT_RESOLUTIONS[aspect]:
        raise ValueError(
            f"Calidad inválida '{quality}'. Opciones: {', '.join(BLENDER_ASPECT_RESOLUTIONS[aspect])}."
        )
    width, height, default_fps, default_samples = BLENDER_ASPECT_RESOLUTIONS[aspect][quality]
    effective_fps = int(fps) if fps is not None else default_fps
    effective_samples = int(samples) if samples is not None else default_samples
    if effective_fps <= 0:
        raise ValueError(f"FPS inválido: {effective_fps}. Debe ser entero positivo.")
    if effective_samples <= 0:
        raise ValueError(f"Samples inválidos: {effective_samples}. Debe ser entero positivo.")
    return width, height, effective_fps, effective_samples


def compute_blender_cache_key(
    *,
    source_text: str,
    params: dict[str, Any],
    aspect: str,
    quality: str,
    fps: int,
    duration: float,
    mood: str,
    transparent: bool,
) -> str:
    """Calcula un hash SHA-256 determinista del contrato completo de render de la escena."""
    payload = {
        "source_sha256": hashlib.sha256(source_text.encode("utf-8")).hexdigest(),
        "params": params,
        "aspect": aspect,
        "quality": quality,
        "fps": fps,
        "duration": round(float(duration), 3),
        "mood": mood,
        "transparent": bool(transparent),
    }
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _load_cache(cache_path: Path) -> dict[str, str]:
    if not cache_path.is_file():
        return {}
    try:
        data = json.loads(cache_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _save_cache(cache_path: Path, cache: dict[str, str]) -> None:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(
        json.dumps(cache, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def resolve_blender_script(
    script_or_slug: str | Path,
    *,
    project: str | Path | None = None,
    channel: str | None = None,
    workspace_root: str | Path | None = None,
) -> tuple[Path | None, str | None, str]:
    """
    Resuelve un script .py de Blender o preset oficial en cascada.
    Retorna `(script_path, preset_name, source_text)`.
    """
    raw = str(script_or_slug).strip()
    if raw in BLENDER_PRESETS:
        return None, raw, preset_source(raw)

    direct = Path(raw)
    if direct.is_file():
        return direct.resolve(), None, direct.read_text(encoding="utf-8")

    filename = raw if raw.endswith(".py") else f"{raw}.py"
    candidates: list[Path] = []
    if project:
        p_dir = resolve_project_dir(project)
        candidates.append(p_dir / "assets" / "blender" / filename)
        candidates.append(p_dir / "blender" / filename)

    ws_root = resolve_workspace_root(workspace_root)
    if channel:
        ch_rel = sanitize_channel_path(channel)
        if ch_rel:
            candidates.append(ws_root / ch_rel / "assets" / "blender" / filename)
    candidates.append(ws_root / "assets" / "blender" / filename)
    candidates.append(BLENDER_SCRIPTS_DIR / filename)

    for cand in candidates:
        if cand.is_file():
            return cand.resolve(), None, cand.read_text(encoding="utf-8")

    raise FileNotFoundError(
        f"No se encontró el script o preset de Blender '{raw}'. "
        f"Presets disponibles: {', '.join(BLENDER_PRESETS)}."
    )


def build_blender_render_command(
    wrapper_script: Path,
    *,
    blender_bin: str = "blender",
) -> list[str]:
    """Construye el comando CLI determinista para invocar Blender headless."""
    return [
        blender_bin,
        "--background",
        "--factory-startup",
        "--python-exit-code",
        "1",
        "--python",
        str(wrapper_script),
    ]


def build_ffmpeg_encode_command(
    frames_pattern: Path,
    output_path: Path,
    *,
    fps: int,
    transparent: bool = False,
    ffmpeg_bin: str = "ffmpeg",
) -> list[str]:
    """Construye el comando FFmpeg determinista para codificar PNGs de Blender a MP4 o WebM alfa."""
    base = [
        ffmpeg_bin,
        "-y",
        "-framerate",
        str(int(fps)),
        "-i",
        str(frames_pattern),
    ]
    if transparent:
        return [
            *base,
            "-c:v",
            "libvpx-vp9",
            "-pix_fmt",
            "yuva420p",
            "-b:v",
            "0",
            "-crf",
            "24",
            "-auto-alt-ref",
            "0",
            str(output_path),
        ]
    return [
        *base,
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-g",
        str(int(fps)),
        "-keyint_min",
        str(int(fps)),
        "-crf",
        "18",
        "-preset",
        "fast",
        "-movflags",
        "+faststart",
        str(output_path),
    ]


def _build_runner_wrapper_code(
    *,
    scene_file: Path,
    frames_prefix: Path,
    width: int,
    height: int,
    fps: int,
    frames: int,
    samples: int,
    mood: str,
    transparent: bool,
    params: dict[str, Any],
) -> str:
    src_dir = (REPO_ROOT / "src").resolve()
    return "\n".join(
        [
            "import importlib.util, json, sys",
            f"sys.path.insert(0, {str(src_dir)!r})",
            "import bpy",
            "from video_pipeline.integrations.blender.world import configure_render, reset_scene",
            "reset_scene()",
            f"spec = importlib.util.spec_from_file_location('vp_blender_scene', {str(scene_file)!r})",
            "mod = importlib.util.module_from_spec(spec)",
            "spec.loader.exec_module(mod)",
            f"params = json.loads({json.dumps(params, ensure_ascii=False)!r})",
            "if hasattr(mod, 'build_scene'):",
            f"    mod.build_scene(params, frame_start=1, frame_end={frames}, mood={mood!r}, transparent={transparent!r})",
            "configure_render(",
            f"    width={width},",
            f"    height={height},",
            f"    fps={fps},",
            "    frame_start=1,",
            f"    frame_end={frames},",
            f"    samples={samples},",
            f"    transparent={transparent!r},",
            f"    output_prefix={str(frames_prefix)!r},",
            ")",
            "bpy.ops.render.render(animation=True)",
        ]
    )


def render_blender_scene(
    script_or_preset: str | Path,
    *,
    slug: str | None = None,
    aspect: str = "9:16",
    quality: str = "draft",
    duration: float = 4.0,
    fps: int | None = None,
    mood: str = "sunset",
    transparent: bool = False,
    params: dict[str, Any] | None = None,
    project: str | Path | None = None,
    channel: str | None = None,
    workspace_root: str | Path | None = None,
    force: bool = False,
) -> BlenderRenderResult:
    """Renderiza una escena Blender (EEVEE) en tempdir aislado con caché SHA-256."""
    if duration <= 0:
        raise ValueError(f"Duración inválida ({duration}); debe ser > 0.")
    if mood not in WORLD_MOODS:
        raise ValueError(f"Mood inválido '{mood}'. Opciones: {', '.join(WORLD_MOODS)}.")

    width, height, effective_fps, samples = resolve_blender_render_spec(
        aspect=aspect, quality=quality, fps=fps
    )
    frames = max(1, int(round(duration * effective_fps)))
    effective_params = dict(params or {})

    script_path, preset_name, source_text = resolve_blender_script(
        script_or_preset,
        project=project,
        channel=channel,
        workspace_root=workspace_root,
    )

    base_name = sanitize_slug(
        slug or preset_name or (script_path.stem if script_path else "blender_scene"),
        sep="_",
    )
    ext = ".webm" if transparent else ".mp4"
    dest_dir = resolve_asset_write_dir(
        "videos",
        project=project,
        channel=channel,
        workspace_root=workspace_root,
    )
    dest_dir.mkdir(parents=True, exist_ok=True)
    output_path = (dest_dir / f"{base_name}{ext}").resolve()

    cache_key = compute_blender_cache_key(
        source_text=source_text,
        params=effective_params,
        aspect=aspect,
        quality=quality,
        fps=effective_fps,
        duration=duration,
        mood=mood,
        transparent=transparent,
    )
    cache_file = dest_dir / BLENDER_CACHE_FILENAME
    cache = _load_cache(cache_file)
    if not force and cache.get(output_path.name) == cache_key and output_path.is_file():
        return BlenderRenderResult(
            script_path=script_path,
            preset=preset_name,
            output_path=output_path,
            aspect=aspect,
            quality=quality,
            fps=effective_fps,
            duration=round(duration, 3),
            frames=frames,
            mood=mood,
            transparent=transparent,
            cached=True,
            cache_key=cache_key,
        )

    blender_bin = resolve_blender()
    ffmpeg_bin = resolve_ffmpeg()

    with tempfile.TemporaryDirectory(prefix="vp_blender_") as tmp_str:
        tmp_dir = Path(tmp_str)
        scene_file = tmp_dir / "scene_src.py"
        scene_file.write_text(source_text, encoding="utf-8")

        frames_dir = tmp_dir / "frames"
        frames_dir.mkdir(parents=True, exist_ok=True)
        frames_prefix = frames_dir / "frame_"

        wrapper_path = tmp_dir / "run_scene.py"
        wrapper_code = _build_runner_wrapper_code(
            scene_file=scene_file,
            frames_prefix=frames_prefix,
            width=width,
            height=height,
            fps=effective_fps,
            frames=frames,
            samples=samples,
            mood=mood,
            transparent=transparent,
            params=effective_params,
        )
        wrapper_path.write_text(wrapper_code, encoding="utf-8")

        cmd = build_blender_render_command(wrapper_path, blender_bin=blender_bin)
        proc = subprocess.run(cmd, cwd=tmp_dir, capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            err_tail = (proc.stderr or proc.stdout or "").strip()[-1200:]
            raise RuntimeError(f"Blender falló al renderizar '{base_name}':\n{err_tail}")

        frames_pattern = frames_dir / "frame_%04d.png"
        ff_cmd = build_ffmpeg_encode_command(
            frames_pattern,
            output_path,
            fps=effective_fps,
            transparent=transparent,
            ffmpeg_bin=ffmpeg_bin,
        )
        ff_proc = subprocess.run(ff_cmd, cwd=tmp_dir, capture_output=True, text=True, check=False)
        if ff_proc.returncode != 0:
            err_tail = (ff_proc.stderr or ff_proc.stdout or "").strip()[-1200:]
            raise RuntimeError(f"FFmpeg falló al codificar '{output_path.name}':\n{err_tail}")

    cache[output_path.name] = cache_key
    _save_cache(cache_file, cache)

    return BlenderRenderResult(
        script_path=script_path,
        preset=preset_name,
        output_path=output_path,
        aspect=aspect,
        quality=quality,
        fps=effective_fps,
        duration=round(duration, 3),
        frames=frames,
        mood=mood,
        transparent=transparent,
        cached=False,
        cache_key=cache_key,
    )


def scaffold_blender_scene(
    slug: str,
    *,
    preset: str = "crowd_formation",
    output_path: Path | None = None,
    project: str | Path | None = None,
    channel: str | None = None,
    workspace_root: str | Path | None = None,
    force: bool = False,
) -> Path:
    """Crea un nuevo script de escena Blender limpio desde un preset oficial."""
    source = preset_source(preset)
    clean_slug = sanitize_slug(slug, sep="_")
    if output_path is not None:
        target = output_path
    elif project or channel or workspace_root:
        target_dir = resolve_asset_write_dir(
            "blender",
            project=project,
            channel=channel,
            workspace_root=workspace_root,
        )
        target = target_dir / f"{clean_slug}.py"
    else:
        target = BLENDER_SCRIPTS_DIR / f"{clean_slug}.py"

    if target.exists() and not force:
        raise FileExistsError(
            f"El script de Blender ya existe: {target}. Usa --force para sobrescribir."
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(source, encoding="utf-8")
    return target


def list_blender_assets(
    *,
    project: str | Path | None = None,
    channel: str | None = None,
    workspace_root: str | Path | None = None,
) -> dict[str, list[str]]:
    """Lista presets oficiales, scripts Blender y clips renderizados en la cascada activa."""
    scripts: set[str] = set()
    videos: set[str] = set()

    search_script_dirs: list[Path] = [BLENDER_SCRIPTS_DIR]
    ws_root = resolve_workspace_root(workspace_root)
    search_script_dirs.append(ws_root / "assets" / "blender")
    if channel:
        ch_rel = sanitize_channel_path(channel)
        if ch_rel:
            search_script_dirs.append(ws_root / ch_rel / "assets" / "blender")
    if project:
        p_dir = resolve_project_dir(project)
        search_script_dirs.append(p_dir / "assets" / "blender")

    for d in search_script_dirs:
        if d.is_dir():
            for f in d.glob("*.py"):
                scripts.add(f.stem)

    vid_dir = resolve_asset_write_dir(
        "videos",
        project=project,
        channel=channel,
        workspace_root=workspace_root,
    )
    if vid_dir.is_dir():
        for ext in ("*.mp4", "*.webm"):
            for f in vid_dir.glob(ext):
                videos.add(f.name)

    return {
        "presets": sorted(BLENDER_PRESETS.keys()),
        "moods": sorted(WORLD_MOODS.keys()),
        "scripts": sorted(scripts),
        "videos": sorted(videos),
    }


__all__ = [
    "BLENDER_ASPECT_RESOLUTIONS",
    "BLENDER_CACHE_FILENAME",
    "BLENDER_SCRIPTS_DIR",
    "BlenderRenderResult",
    "build_blender_render_command",
    "build_ffmpeg_encode_command",
    "compute_blender_cache_key",
    "list_blender_assets",
    "render_blender_scene",
    "resolve_blender_render_spec",
    "resolve_blender_script",
    "scaffold_blender_scene",
]
