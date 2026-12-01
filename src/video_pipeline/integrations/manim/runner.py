"""Compilación, scaffolding y listado de escenas Manim sincronizadas con el workspace."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from video_pipeline.design.facade import DEFAULT_THEME, get_theme
from video_pipeline.domain.runtime import REPO_ROOT, resolve_project_dir
from video_pipeline.integrations.manim import doctor as _doctor
from video_pipeline.integrations.manim.palette import manim_theme_palette
from video_pipeline.integrations.manim.presets import (
    MANIM_PRESETS,
    SEED_MANIM_SCENES,
    _preset_source,
)

MANIM_SCRIPTS_DIR = REPO_ROOT / "examples" / "manim"


MANIM_VIDEOS_DIR = REPO_ROOT / "assets" / "videos"


ASPECT_RESOLUTIONS: dict[str, dict[str, tuple[int, int, int]]] = {
    "16:9": {
        "preview": (854, 480, 30),
        "hd": (1280, 720, 30),
        "prod": (1920, 1080, 60),
    },
    "9:16": {
        "preview": (480, 854, 30),
        "hd": (720, 1280, 30),
        "prod": (1080, 1920, 60),
    },
}


@dataclass(frozen=True)
class ManimRenderResult:
    """Resultado estructurado de una compilación de escena Manim."""

    script_path: Path
    scene_class: str
    output_path: Path
    aspect: str
    quality: str
    fps: int
    theme: str
    transparent: bool


def _sanitize_slug(raw: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_\-]+", "_", raw.strip().lower())
    slug = re.sub(r"_+", "_", slug).strip("_")
    if not slug:
        raise ValueError(f"El identificador '{raw}' no contiene caracteres alfanuméricos válidos.")
    return slug


def detect_scene_classes(script_path: Path) -> list[str]:
    """Extrae los nombres de clases que heredan de *Scene en un archivo Python de Manim."""
    content = script_path.read_text(encoding="utf-8")
    return re.findall(
        r"^\s*class\s+([A-Za-z_][A-Za-z0-9_]*)\s*\([^)]*Scene[^)]*\)\s*:",
        content,
        flags=re.MULTILINE,
    )


def resolve_resolution_and_fps(
    aspect: str = "16:9",
    quality: str = "prod",
    fps: int | None = None,
) -> tuple[int, int, int]:
    """Resuelve (width, height, fps) deterministas según aspecto y calidad."""
    if aspect not in ASPECT_RESOLUTIONS:
        raise ValueError(
            f"Relación de aspecto '{aspect}' inválida. Opciones: {', '.join(ASPECT_RESOLUTIONS)}."
        )
    if quality not in ASPECT_RESOLUTIONS[aspect]:
        raise ValueError(
            f"Calidad '{quality}' inválida. Opciones: {', '.join(ASPECT_RESOLUTIONS[aspect])}."
        )
    width, height, default_fps = ASPECT_RESOLUTIONS[aspect][quality]
    effective_fps = int(fps) if fps is not None else default_fps
    if effective_fps <= 0:
        raise ValueError(f"FPS inválido: {effective_fps}. Debe ser un entero positivo.")
    return width, height, effective_fps


def build_manim_render_command(
    script_path: Path,
    scene_class: str,
    *,
    media_dir: Path,
    output_filename: str,
    aspect: str = "16:9",
    quality: str = "prod",
    fps: int | None = None,
    transparent: bool = False,
    manim_bin: str = "manim",
) -> list[str]:
    """Construye el comando CLI determinista para renderizar una escena con Manim."""
    width, height, effective_fps = resolve_resolution_and_fps(aspect, quality, fps)
    cmd = [
        manim_bin,
        "render",
        str(script_path),
        scene_class,
        "--resolution",
        f"{width},{height}",
        "--fps",
        str(effective_fps),
        "--media_dir",
        str(media_dir),
        "--output_file",
        output_filename,
        "--disable_caching",
    ]
    if transparent:
        cmd.extend(["--transparent", "--format", "webm"])
    else:
        cmd.extend(["--format", "mp4"])
    return cmd


def build_manim_env(
    theme_slug: str = DEFAULT_THEME,
    overrides: dict[str, str] | None = None,
    aspect: str = "16:9",
    transparent: bool = False,
) -> dict[str, str]:
    """Prepara las variables de entorno para ejecutar Manim sincronizado con el tema del pipeline."""
    palette = manim_theme_palette(theme_slug, overrides=overrides)
    env = os.environ.copy()
    existing_pp = env.get("PYTHONPATH", "")
    pp_parts = [p for p in existing_pp.split(os.pathsep) if p]
    for extra in (str(REPO_ROOT / "src"), str(REPO_ROOT)):
        if extra not in pp_parts:
            pp_parts.insert(0, extra)
    env["PYTHONPATH"] = os.pathsep.join(pp_parts)
    env["VP_MANIM_THEME"] = palette["theme"]
    env["VP_MANIM_ASPECT"] = aspect
    env["VP_MANIM_TRANSPARENT"] = "1" if transparent else "0"
    env["VP_MANIM_PALETTE_JSON"] = json.dumps(palette)
    return env


def _locate_rendered_video(media_dir: Path, expected_stem: str, ext: str) -> Path:
    """Localiza el archivo de video generado por Manim dentro de media_dir/videos/."""
    candidates = sorted(
        media_dir.rglob(f"{expected_stem}.{ext}"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if candidates:
        return candidates[0]
    fallback = sorted(
        (p for p in media_dir.rglob(f"*.{ext}") if "partial_movie_files" not in p.parts),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if fallback:
        return fallback[0]
    raise FileNotFoundError(
        f"Manim finalizó sin generar el archivo '.{ext}' esperado en {media_dir}."
    )


def render_manim_scene(
    script_path: str | Path,
    scene_class: str | None = None,
    *,
    slug: str | None = None,
    aspect: str = "16:9",
    quality: str = "prod",
    fps: int | None = None,
    theme_slug: str = DEFAULT_THEME,
    overrides: dict[str, str] | None = None,
    transparent: bool = False,
    project: str | Path | None = None,
    channel: str | None = None,
    workspace_root: str | Path | None = None,
    output_dir: Path | None = None,
) -> ManimRenderResult:
    """
    Compila una escena Manim en un --media_dir temporal aislado y exporta el clip resultante
    al destino aislado (proyecto -> canal -> workspace -> assets/videos/<slug>.<ext>).
    """
    script = Path(script_path)
    if not script.is_file():
        from video_pipeline.domain.paths import find_asset_in_cascade

        proj_dir = resolve_project_dir(project) if project is not None else None
        script_name = script.name if script.suffix == ".py" else f"{script.name}.py"
        found_script = find_asset_in_cascade(
            "manim",
            script_name,
            project_dir=proj_dir,
            channel=channel,
            workspace_root=workspace_root,
        )
        if found_script is not None:
            script = found_script
        else:
            raise FileNotFoundError(f"No se encontró el script de Manim: '{script_path}'.")
    script = script.resolve()

    resolved_class = scene_class
    if not resolved_class:
        detected = detect_scene_classes(script)
        if not detected:
            raise ValueError(
                f"No se encontró ninguna subclase de Scene en '{script.name}'. "
                "Indica el nombre de la clase explícitamente."
            )
        resolved_class = detected[0]

    out_slug = _sanitize_slug(slug or f"{script.stem}_{resolved_class}")
    ext = "webm" if transparent else "mp4"
    _, _, effective_fps = resolve_resolution_and_fps(aspect, quality, fps)

    if output_dir is not None:
        dest_dir = Path(output_dir)
    else:
        from video_pipeline.domain.paths import resolve_asset_write_dir

        dest_dir = resolve_asset_write_dir(
            "videos",
            project=project,
            channel=channel,
            workspace_root=workspace_root,
        )
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_path = dest_dir / f"{out_slug}.{ext}"

    manim_bin = _doctor.resolve_manim()
    env = build_manim_env(
        theme_slug=theme_slug, overrides=overrides, aspect=aspect, transparent=transparent
    )

    with tempfile.TemporaryDirectory(prefix="vp_manim_") as tmp_dir:
        media_dir = Path(tmp_dir)
        cmd = build_manim_render_command(
            script_path=script,
            scene_class=resolved_class,
            media_dir=media_dir,
            output_filename=f"{out_slug}.{ext}",
            aspect=aspect,
            quality=quality,
            fps=effective_fps,
            transparent=transparent,
            manim_bin=manim_bin,
        )
        print(
            f"[Manim] Renderizando {script.name}:{resolved_class} "
            f"({aspect}, {quality}, {effective_fps}fps, tema={theme_slug})..."
        )
        subprocess.run(cmd, cwd=tmp_dir, check=True, env=env)
        rendered_file = _locate_rendered_video(media_dir, out_slug, ext)
        shutil.copy2(rendered_file, dest_path)

    print(f"[Manim] Clip exportado -> {dest_path}")
    return ManimRenderResult(
        script_path=script,
        scene_class=resolved_class,
        output_path=dest_path,
        aspect=aspect,
        quality=quality,
        fps=effective_fps,
        theme=theme_slug,
        transparent=transparent,
    )


def scaffold_manim_scene(
    slug: str,
    *,
    preset: str = "math_proof",
    theme_slug: str = DEFAULT_THEME,
    output_path: Path | None = None,
    project: str | Path | None = None,
    channel: str | None = None,
    workspace_root: str | Path | None = None,
    force: bool = False,
) -> Path:
    """Crea un archivo .py de escena Manim sincronizado con el sistema de diseño del pipeline."""
    if preset not in MANIM_PRESETS:
        raise ValueError(f"Preset '{preset}' inválido. Opciones: {', '.join(MANIM_PRESETS)}.")
    get_theme(theme_slug)

    clean_slug = _sanitize_slug(slug)
    parts = [p for p in re.split(r"[_-]+", clean_slug) if p]
    class_name = "".join(part.capitalize() for part in parts) + "Scene"
    if not class_name[0].isalpha():
        class_name = f"M{class_name}"

    if output_path is not None:
        target = output_path
    else:
        from video_pipeline.domain.paths import resolve_asset_write_dir

        target = (
            resolve_asset_write_dir(
                "manim",
                project=project,
                channel=channel,
                workspace_root=workspace_root,
            )
            / f"{clean_slug}.py"
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() and not force:
        raise FileExistsError(f"El script '{target}' ya existe. Usa --force para sobrescribir.")

    target.write_text(_preset_source(preset, class_name, theme_slug), encoding="utf-8")
    print(f"[Manim] Escena '{class_name}' creada ({preset}) -> {target}")
    return target


def seed_manim_library(
    *,
    scripts_dir: Path | None = None,
    force: bool = False,
) -> list[Path]:
    """Genera el catálogo completo de escenas semilla profesionales en examples/manim/."""
    target_dir = scripts_dir or MANIM_SCRIPTS_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    created: list[Path] = []
    for slug, (preset, theme_slug) in SEED_MANIM_SCENES.items():
        dest = target_dir / f"{slug}.py"
        if dest.exists() and not force:
            created.append(dest)
            continue
        created.append(
            scaffold_manim_scene(
                slug,
                preset=preset,
                theme_slug=theme_slug,
                output_path=dest,
                force=force,
            )
        )
    return created


def list_manim_assets(
    scripts_dir: Path | None = None,
    videos_dir: Path | None = None,
    *,
    project: str | Path | None = None,
    channel: str | None = None,
    workspace_root: str | Path | None = None,
) -> dict[str, list[str]]:
    """Lista scripts Manim y clips compilados en la cascada (proyecto -> canal -> workspace -> motor)."""
    from video_pipeline.domain.paths import resolve_asset_search_dirs

    proj_dir = resolve_project_dir(project) if project is not None else None
    s_dirs = (
        [scripts_dir]
        if scripts_dir is not None
        else resolve_asset_search_dirs(
            "manim",
            project_dir=proj_dir,
            channel=channel,
            workspace_root=workspace_root,
        )
    )
    v_dirs = (
        [videos_dir]
        if videos_dir is not None
        else resolve_asset_search_dirs(
            "videos",
            project_dir=proj_dir,
            channel=channel,
            workspace_root=workspace_root,
        )
    )
    scripts = sorted({p.name for d in s_dirs if d.exists() for p in d.glob("*.py")})
    videos = sorted(
        {
            p.name
            for d in v_dirs
            if d.exists()
            for p in d.iterdir()
            if p.is_file() and p.suffix.lower() in {".mp4", ".webm", ".mov"}
        }
    )
    return {"scripts": scripts, "videos": videos}
