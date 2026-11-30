#!/usr/bin/env python3
"""Fachada de transición hacia `video_pipeline.integrations.manim` (Fase 4-5)."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
for _candidate in (_ROOT / "src", _ROOT):
    if _candidate.is_dir() and str(_candidate) not in sys.path:
        sys.path.insert(0, str(_candidate))

from video_pipeline.design.facade import DEFAULT_THEME, THEMES, parse_set_overrides  # noqa: E402
from video_pipeline.domain.runtime import ensure_local_venv, ensure_repo_root_on_path  # noqa: E402
from video_pipeline.integrations.manim import (  # noqa: E402, F401
    ASPECT_RESOLUTIONS,
    MANIM_PRESETS,
    MANIM_SCRIPTS_DIR,
    MANIM_VIDEOS_DIR,
    SEED_MANIM_SCENES,
    ManimRenderResult,
    _locate_rendered_video,
    _preset_source,
    _sanitize_slug,
    apply_pipeline_background,
    build_manim_env,
    build_manim_render_command,
    build_scene_header,
    check_manim_environment,
    detect_scene_classes,
    get_pipeline_palette,
    is_transparent_render,
    is_vertical_aspect,
    list_manim_assets,
    manim_theme_palette,
    render_manim_scene,
    resolve_manim,
    resolve_resolution_and_fps,
    scaffold_manim_scene,
    seed_manim_library,
)

ensure_repo_root_on_path()


def register_manim_subparsers(parser: argparse.ArgumentParser, dest: str = "manim_action") -> None:
    sub = parser.add_subparsers(dest=dest, help="Operaciones del motor Manim integrado")

    sub.add_parser("doctor", help="Verificar instalación de Manim, FFmpeg y LaTeX opcional")

    p_list = sub.add_parser(
        "list", help="Listar scripts Manim y clips disponibles en la cascada activa"
    )
    p_list.add_argument("-p", "--project", help="Incluir assets de un proyecto específico")
    p_list.add_argument(
        "--channel", help="Incluir assets de un canal o cliente (<workspace>/<canal>/assets/)"
    )
    p_list.add_argument("--output-dir", help="Workspace externo a incluir en la búsqueda")
    p_list.add_argument("--json", action="store_true", help="Exportar inventario en JSON")

    p_presets = sub.add_parser(
        "presets", help="Listar los presets profesionales disponibles para 'manim new'"
    )
    p_presets.add_argument("--json", action="store_true", help="Exportar presets en JSON")

    p_seed = sub.add_parser(
        "seed", help="Generar la biblioteca de escenas semilla profesionales en assets/manim/"
    )
    p_seed.add_argument(
        "-f", "--force", action="store_true", help="Sobrescribir scripts semilla existentes"
    )

    p_new = sub.add_parser("new", help="Crear una escena Manim lista y sincronizada con los temas")
    p_new.add_argument("slug", help="Nombre/slug del archivo (ej. fourier_transform)")
    p_new.add_argument(
        "--preset",
        default="math_proof",
        choices=list(MANIM_PRESETS),
        help="Plantilla inicial de escena Manim",
    )
    p_new.add_argument("-s", "--style", default=DEFAULT_THEME, choices=list(THEMES))
    p_new.add_argument("-p", "--project", help="Proyecto destino (<proyecto>/assets/manim/)")
    p_new.add_argument(
        "--channel", help="Canal o cliente destino (<workspace>/<canal>/assets/manim/)"
    )
    p_new.add_argument("--output-dir", help="Workspace externo destino (<workspace>/assets/manim/)")
    p_new.add_argument("-o", "--output", help="Ruta alternativa para guardar el archivo .py")
    p_new.add_argument("-f", "--force", action="store_true", help="Sobrescribir si ya existe")

    p_ren = sub.add_parser(
        "render",
        help="Compilar una escena Manim a MP4/WebM y copiarla al destino aislado (proyecto, canal o workspace)",
    )
    p_ren.add_argument("script", help="Ruta al script .py o nombre en assets/manim/")
    p_ren.add_argument(
        "scene_class",
        nargs="?",
        default=None,
        help="Clase Scene a renderizar (por defecto detecta la primera del archivo)",
    )
    p_ren.add_argument("--slug", help="Nombre base del clip de salida (sin extensión)")
    p_ren.add_argument(
        "--aspect", default="16:9", choices=list(ASPECT_RESOLUTIONS), help="Formato 16:9 o 9:16"
    )
    p_ren.add_argument(
        "--quality",
        default="prod",
        choices=["preview", "hd", "prod"],
        help="Calidad de renderizado (preview=480p30, hd=720p30, prod=1080p60)",
    )
    p_ren.add_argument("--fps", type=int, default=None, help="FPS explícitos (sobrescribe preset)")
    p_ren.add_argument("-s", "--style", default=DEFAULT_THEME, choices=list(THEMES))
    p_ren.add_argument("--set", dest="overrides", action="append", metavar="CLAVE=VALOR")
    p_ren.add_argument(
        "--transparent",
        action="store_true",
        help="Exportar con canal alfa transparente (.webm) para superponer en HyperFrames",
    )
    p_ren.add_argument(
        "-p",
        "--project",
        help="Proyecto destino donde copiar el clip (<proyecto>/assets/videos/)",
    )
    p_ren.add_argument(
        "--channel",
        help="Canal o cliente destino (<workspace>/<canal>/assets/videos/)",
    )
    p_ren.add_argument(
        "--output-dir",
        help="Workspace externo destino (<workspace>/assets/videos/)",
    )


def dispatch_manim_action(
    args: argparse.Namespace,
    parser: argparse.ArgumentParser | None = None,
    action_attr: str = "manim_action",
) -> None:
    action = getattr(args, action_attr, None)
    if not action:
        if parser is not None:
            parser.print_help()
        return

    try:
        if action == "doctor":
            info = check_manim_environment()
            print(json.dumps(info, indent=2, ensure_ascii=False))
            if not info["manim_available"]:
                sys.exit(1)
            return

        if action == "list":
            inv = list_manim_assets(
                project=getattr(args, "project", None),
                channel=getattr(args, "channel", None),
                workspace_root=getattr(args, "output_dir", None),
            )
            if getattr(args, "json", False):
                print(json.dumps(inv, indent=2, ensure_ascii=False))
                return
            print("\n=== INVENTARIO MANIM ===")
            print(f"  Scripts (assets/manim/) : {', '.join(inv['scripts']) or '(ninguno)'}")
            print(f"  Clips   (assets/videos/): {', '.join(inv['videos']) or '(ninguno)'}")
            print()
            return

        if action == "presets":
            if getattr(args, "json", False):
                print(json.dumps(MANIM_PRESETS, indent=2, ensure_ascii=False))
                return
            print("\n=== PRESETS PROFESIONALES DE MANIM ===")
            for name, desc in MANIM_PRESETS.items():
                print(f"  - {name:<18} : {desc}")
            print()
            return

        if action == "seed":
            seeded = seed_manim_library(force=args.force)
            print(
                f"[Manim] Catálogo semilla listo ({len(seeded)} escena(s)) en {MANIM_SCRIPTS_DIR}"
            )
            return

        if action == "new":
            scaffold_manim_scene(
                slug=args.slug,
                preset=args.preset,
                theme_slug=args.style,
                output_path=Path(args.output) if args.output else None,
                project=getattr(args, "project", None),
                channel=getattr(args, "channel", None),
                workspace_root=getattr(args, "output_dir", None),
                force=args.force,
            )
            return

        if action == "render":
            parsed_ov = parse_set_overrides(args.overrides)
            render_manim_scene(
                script_path=args.script,
                scene_class=args.scene_class,
                slug=args.slug,
                aspect=args.aspect,
                quality=args.quality,
                fps=args.fps,
                theme_slug=args.style,
                overrides=parsed_ov or None,
                transparent=args.transparent,
                project=args.project,
                channel=getattr(args, "channel", None),
                workspace_root=getattr(args, "output_dir", None),
            )
            return
    except (FileNotFoundError, FileExistsError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)


def main() -> None:
    ensure_local_venv()
    parser = argparse.ArgumentParser(
        description="Conector Manim Community integrado con video-pipeline"
    )
    register_manim_subparsers(parser)
    args = parser.parse_args()
    dispatch_manim_action(args, parser=parser)


if __name__ == "__main__":
    main()
