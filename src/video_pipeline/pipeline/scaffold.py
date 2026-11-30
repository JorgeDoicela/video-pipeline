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
    THEMES,
    apply_style_to_project,
)
from video_pipeline.domain.history import record_history_event
from video_pipeline.domain.paths import (
    format_project_slug,
    resolve_workspace_root,
    sanitize_channel_path,
)
from video_pipeline.domain.profiles import load_profile
from video_pipeline.domain.runtime import REPO_ROOT

AVAILABLE_TEMPLATES = {
    "explainer_scenes_9_16": "Formato vertical 9:16 (1080x1920) multi-escena estilo Vox/Explainer con SVG animados, UI mockups y SFX",
    "explainer_scenes_16_9": "Formato horizontal 16:9 (1920x1080) multi-escena faceless para ensayos, tutoriales y explicativos",
    "short_quote_9_16": "Formato vertical 9:16 (1080x1920) para citas, versículos, reflexiones y narrativa breve",
    "short_tech_9_16": "Formato vertical 9:16 (1080x1920) para tips técnicos y código en TikTok/Reels/Shorts",
    "talking_head_9_16": "Video vertical 9:16 (1080x1920) con presentador y subtítulos en zona segura",
    "editorial_16_9": "Formato horizontal 16:9 (1920x1080) para narrativa histórica, bíblica, ensayos y puntos clave",
    "talking_head_16_9": "Video horizontal 16:9 (1920x1080) con presentador, lower-third animado y subtítulos cinéticos",
}


def sanitize_project_name(name: str) -> str:
    """Convierte el nombre en un slug válido para directorios y package.json."""
    slug = re.sub(r"[^a-zA-Z0-9_\-]+", "-", name.strip().lower())
    slug = re.sub(r"-+", "-", slug).strip("-")
    if not slug:
        raise ValueError("El nombre del proyecto no contiene caracteres alfanuméricos válidos.")
    return slug


def update_composition_duration(html_path: Path, duration: float) -> None:
    """Actualiza data-duration en el nodo raíz y en etiquetas <video>/<audio> sincronizadas."""
    if not html_path.exists():
        return
    formatted_dur = f"{round(duration, 2):g}"
    content = html_path.read_text(encoding="utf-8")
    content = re.sub(
        r'data-duration="[0-9.]+"',
        f'data-duration="{formatted_dur}"',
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

    effective_template = template or (profile_obj.template if profile_obj else "short_quote_9_16")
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
        print(
            f"Error: La plantilla '{effective_template}' no existe en {templates_dir}",
            file=sys.stderr,
        )
        print("Plantillas disponibles:", file=sys.stderr)
        for t_name, t_desc in AVAILABLE_TEMPLATES.items():
            print(f"  - {t_name}: {t_desc}", file=sys.stderr)
        sys.exit(1)

    if effective_design not in DESIGN_SYSTEMS:
        print(
            f"Error: El diseño macro '{effective_design}' no existe. Opciones: {', '.join(DESIGN_SYSTEMS.keys())}",
            file=sys.stderr,
        )
        sys.exit(1)

    if effective_style is not None and effective_style not in THEMES:
        print(
            f"Error: El estilo '{effective_style}' no existe. Estilos disponibles: {', '.join(THEMES.keys())}",
            file=sys.stderr,
        )
        sys.exit(1)

    if effective_caption_style is not None and effective_caption_style not in CAPTION_STYLES:
        print(
            f"Error: El estilo de subtítulos '{effective_caption_style}' no existe. Opciones: {', '.join(CAPTION_STYLES.keys())}",
            file=sys.stderr,
        )
        sys.exit(1)

    project_slug = format_project_slug(name, dated=dated)
    target_parent = workspace_root / channel_rel if channel_rel else workspace_root
    target_parent.mkdir(parents=True, exist_ok=True)
    target_path = target_parent / project_slug

    if target_path.exists():
        if not force:
            print(
                f"Error: El proyecto '{project_slug}' ya existe en {target_path}. Use --force para sobrescribir.",
                file=sys.stderr,
            )
            sys.exit(1)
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
    if profile_obj and sb_file.exists() and (profile_obj.brand or profile_obj.category):
        try:
            sb_data = json.loads(sb_file.read_text(encoding="utf-8"))
            if isinstance(sb_data, dict):
                if profile_obj.brand:
                    sb_data["brand"] = profile_obj.brand
                if profile_obj.category:
                    sb_data["category"] = profile_obj.category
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
        f"  2. Cambiar diseño o estilo  : uv run python core/pipeline.py style {display_target} -d editorial"
    )
    print(f"  3. Validación de estándares : pnpm exec hyperframes check {display_target}")
    print(
        f"  4. Renderizado de producción: pnpm exec hyperframes render {display_target} -o {target_path / f'video_{project_slug}.mp4'}"
    )

    return target_path
