"""Scaffolding automatizado de proyectos desde templates/ con diseño y metadata."""

from __future__ import annotations

import html
import json
import re
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path

from video_pipeline.design.facade import (
    CAPTION_STYLES,
    DEFAULT_DESIGN,
    DESIGN_SYSTEMS,
    LAYOUT_VARIANTS,
    MOTION_PROFILES,
    THEMES,
    apply_style_to_project,
)
from video_pipeline.domain.history import record_history_event
from video_pipeline.domain.paths import (
    format_project_slug,
    resolve_workspace_root,
    sanitize_channel_path,
    sanitize_slug,
)
from video_pipeline.domain.profiles import AVAILABLE_TEMPLATES, load_profile
from video_pipeline.domain.runtime import REPO_ROOT
from video_pipeline.scenes.asset_sync import (
    sync_gsap_vendor_assets,
    sync_three_vendor_assets,
)


def sanitize_project_name(name: str) -> str:
    """Convierte el nombre en un slug válido para directorios y package.json."""
    return sanitize_slug(name, label="nombre del proyecto")


def update_composition_duration(html_path: Path, duration: float) -> None:
    """Actualiza data-duration en el nodo raíz data-composition-id='main' y en <video>/<audio> base."""
    if not html_path.exists():
        return
    formatted_dur = f"{round(duration, 2):g}"
    content = html_path.read_text(encoding="utf-8")

    def _replace_dur_in_tag(match: re.Match[str]) -> str:
        return re.sub(
            r'data-duration="[0-9.]+"',
            f'data-duration="{formatted_dur}"',
            match.group(0),
            count=1,
        )

    content = re.sub(
        r'<div\b[^>]*\bdata-composition-id="main"[^>]*>',
        _replace_dur_in_tag,
        content,
        count=1,
    )
    content = re.sub(
        r'<(?:video|audio)\b[^>]*\bdata-duration="[0-9.]+"[^>]*>',
        _replace_dur_in_tag,
        content,
    )
    html_path.write_text(content, encoding="utf-8")


def create_project(
    name: str,
    template: str | None = None,
    title: str | None = None,
    duration: float | None = None,
    force: bool = False,
    design: str | None = None,
    style: str | None = None,
    layout: str | None = None,
    motion: str | None = None,
    caption_style: str | None = None,
    overrides: dict[str, str] | None = None,
    profile: str | None = None,
    channel: str | None = None,
    output_dir: str | Path | None = None,
    dated: bool = False,
    record_history: bool = True,
) -> Path:
    base_dir = REPO_ROOT
    templates_dir = base_dir / "templates"

    profile_obj = load_profile(profile, workspace_root=output_dir) if profile else None

    effective_template = template or (
        profile_obj.template if profile_obj else "explainer_scenes_9_16"
    )
    effective_design = design or (profile_obj.design if profile_obj else DEFAULT_DESIGN)
    effective_style = style if style is not None else (profile_obj.style if profile_obj else None)
    effective_layout = (
        layout if layout is not None else (profile_obj.layout if profile_obj else None)
    )
    effective_motion = (
        motion if motion is not None else (profile_obj.motion if profile_obj else None)
    )
    effective_caption_style = (
        caption_style
        if caption_style is not None
        else (profile_obj.caption_style if profile_obj else None)
    )
    merged_overrides: dict[str, str] = dict(profile_obj.overrides) if profile_obj else {}
    if overrides:
        merged_overrides.update(overrides)

    effective_channel_raw = (
        channel if channel is not None else (profile_obj.channel if profile_obj else None)
    )
    channel_rel = sanitize_channel_path(effective_channel_raw)
    channel_str = channel_rel.as_posix() if channel_rel else ""

    workspace_root = resolve_workspace_root(
        output_dir=output_dir,
        profile_output_root=profile_obj.output_root if profile_obj else None,
        base_dir=base_dir,
    )

    template_path = templates_dir / effective_template
    if not template_path.exists():
        available = ", ".join(AVAILABLE_TEMPLATES.keys())
        raise FileNotFoundError(
            f"La plantilla '{effective_template}' no existe en {templates_dir}. "
            f"Plantillas disponibles: {available}."
        )

    if effective_design not in DESIGN_SYSTEMS:
        raise ValueError(
            f"El diseño macro '{effective_design}' no existe. Opciones: {', '.join(DESIGN_SYSTEMS.keys())}."
        )

    if effective_style is not None and effective_style not in THEMES:
        raise ValueError(
            f"El estilo '{effective_style}' no existe. Estilos disponibles: {', '.join(THEMES.keys())}."
        )

    if effective_layout is not None and effective_layout not in LAYOUT_VARIANTS:
        raise ValueError(
            f"El layout '{effective_layout}' no existe. Opciones: {', '.join(LAYOUT_VARIANTS.keys())}."
        )

    if effective_motion is not None and effective_motion not in MOTION_PROFILES:
        raise ValueError(
            f"El perfil de movimiento '{effective_motion}' no existe. "
            f"Opciones: {', '.join(MOTION_PROFILES.keys())}."
        )

    if effective_caption_style is not None and effective_caption_style not in CAPTION_STYLES:
        raise ValueError(
            f"El estilo de subtítulos '{effective_caption_style}' no existe. "
            f"Opciones: {', '.join(CAPTION_STYLES.keys())}."
        )

    project_slug = format_project_slug(name, dated=dated)
    target_parent = workspace_root / channel_rel if channel_rel else workspace_root
    target_parent.mkdir(parents=True, exist_ok=True)
    target_path = target_parent / project_slug

    if target_path.exists():
        if not force:
            raise FileExistsError(
                f"El proyecto '{project_slug}' ya existe en {target_path}. Use --force para sobrescribir."
            )
        print(f"[Scaffold] Sobrescribiendo directorio existente: {target_path}")
        shutil.rmtree(target_path)

    # Copiar plantilla excluyendo artefactos de compilación
    def ignore_patterns(dir_path: str, files: list[str]) -> list[str]:
        ignored = []
        for f in files:
            if f in {".hyperframes", ".cache", "frames", "node_modules", ".gitkeep"}:
                ignored.append(f)
        return ignored

    shutil.copytree(template_path, target_path, ignore=ignore_patterns)

    html_file = target_path / "index.html"
    tpl_html_text = html_file.read_text(encoding="utf-8") if html_file.is_file() else ""
    needs_motion_path = "MotionPathPlugin.min.js" in tpl_html_text
    gsap_plugins = ("MotionPathPlugin",) if needs_motion_path else ()

    if effective_template in {"cinema_full_bleed_16_9", "cinema_full_bleed_9_16"}:
        sync_three_vendor_assets(target_path, include_addons=True)
        sync_gsap_vendor_assets(target_path, plugins=gsap_plugins, include_fx=True)
    elif effective_template in {"one_take_16_9", "one_take_9_16"}:
        sync_gsap_vendor_assets(
            target_path, plugins=gsap_plugins, include_camera=True, include_fx=True
        )
    elif "./assets/vendor/gsap.min.js" in tpl_html_text or needs_motion_path:
        sync_gsap_vendor_assets(target_path, plugins=gsap_plugins)

    # Actualizar metadatos del proyecto en package.json antes de aplicar el estado de diseño
    pkg_file = target_path / "package.json"
    if pkg_file.exists():
        try:
            pkg_data = json.loads(pkg_file.read_text(encoding="utf-8"))
            pkg_data["name"] = f"project-{project_slug}"
            pkg_data["videoProject"] = {
                "slug": project_slug,
                "channel": channel_str,
                "profile": profile_obj.slug if profile_obj else "",
                "template": effective_template,
                "title": title or "",
                "createdAt": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
            pkg_file.write_text(json.dumps(pkg_data, indent=2) + "\n", encoding="utf-8")
        except (OSError, json.JSONDecodeError) as e:
            print(f"Advertencia al actualizar package.json: {e}", file=sys.stderr)

    # Aplicar arquitectura de diseño de 3 niveles y persistir estado en package.json
    html_file = target_path / "index.html"
    if html_file.exists():
        apply_style_to_project(
            project_or_html=target_path,
            theme_slug=effective_style,
            caption_style_slug=effective_caption_style,
            design_slug=effective_design,
            layout_slug=effective_layout,
            motion_slug=effective_motion,
            overrides=merged_overrides or None,
        )

        if duration is not None:
            update_composition_duration(html_file, duration)

        if title:
            safe_title = html.escape(title, quote=False)
            html_content = html_file.read_text(encoding="utf-8")
            if "<h1" in html_content:
                html_content = re.sub(
                    r"(<h1[^>]*>).*?(</h1>)",
                    lambda m: f"{m.group(1)}{safe_title}{m.group(2)}",
                    html_content,
                    count=1,
                    flags=re.DOTALL,
                )
            elif 'id="card-title"' in html_content:
                html_content = re.sub(
                    r'(<[^>]+id="card-title"[^>]*>).*?(</h[1-6]>)',
                    lambda m: f"{m.group(1)}{safe_title}{m.group(2)}",
                    html_content,
                    count=1,
                    flags=re.DOTALL,
                )
            html_file.write_text(html_content, encoding="utf-8")

    sb_file = target_path / "storyboard.json"
    if (
        profile_obj
        and sb_file.exists()
        and (profile_obj.brand or profile_obj.category or profile_obj.postfx)
    ):
        try:
            sb_data = json.loads(sb_file.read_text(encoding="utf-8"))
            if isinstance(sb_data, dict):
                if profile_obj.brand:
                    sb_data["brand"] = profile_obj.brand
                if profile_obj.category:
                    sb_data["category"] = profile_obj.category
                if profile_obj.postfx and not sb_data.get("postfx"):
                    sb_data["postfx"] = profile_obj.postfx
                sb_file.write_text(
                    json.dumps(sb_data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
                )
        except (OSError, json.JSONDecodeError) as e:
            print(f"Advertencia al actualizar storyboard.json: {e}", file=sys.stderr)

    if record_history:
        record_history_event(
            workspace_root,
            action="scaffold",
            project_slug=project_slug,
            project_dir=target_path,
            channel=channel_str,
            profile=profile_obj.slug if profile_obj else None,
            title=title,
            template=effective_template,
            design=effective_design,
            style=effective_style or DESIGN_SYSTEMS[effective_design].default_theme,
            layout=effective_layout,
            motion=effective_motion,
            duration=duration,
        )

    display_target = str(target_path)
    print(f"[Scaffold] Proyecto '{project_slug}' creado con éxito en: {target_path}")
    print(
        f"[Scaffold] Plantilla: {effective_template} | Diseño: {effective_design}"
        + (f" | Canal: {channel_str}" if channel_str else "")
        + (f" | Perfil: {profile_obj.slug}" if profile_obj else "")
    )
    print("\nComandos operativos:")
    print(f"  1. Vista previa interactiva : pnpm exec hyperframes preview {display_target}")
    print(
        f"  2. Cambiar diseño o estilo  : uv run video_pipeline style {display_target} -d editorial"
    )
    print(f"  3. Validación de estándares : pnpm exec hyperframes check {display_target}")
    print(
        f"  4. Renderizado de producción: pnpm exec hyperframes render {display_target} -o {target_path / f'video_{project_slug}.mp4'}"
    )

    return target_path
