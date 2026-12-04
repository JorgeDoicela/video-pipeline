"""Subcomandos CLI para el motor de escenas 3D narrativas en Blender (EEVEE)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from video_pipeline.cli.commands._common import add_target_workspace_arguments
from video_pipeline.integrations.blender import (
    BLENDER_ASPECT_RESOLUTIONS,
    BLENDER_PRESETS,
    WORLD_MOODS,
    check_blender_environment,
    list_blender_assets,
    render_blender_scene,
    scaffold_blender_scene,
)


def register_blender_subparsers(
    parser: argparse.ArgumentParser, dest: str = "blender_action"
) -> None:
    sub = parser.add_subparsers(dest=dest, help="Operaciones del motor Blender EEVEE integrado")

    p_doc = sub.add_parser("doctor", help="Verificar instalación de Blender, EEVEE y FFmpeg")
    p_doc.add_argument("--json", action="store_true", help="Imprimir diagnóstico en JSON")

    p_presets = sub.add_parser(
        "presets", help="Listar los presets 3D y moods atmosféricos disponibles"
    )
    p_presets.add_argument("--json", action="store_true", help="Exportar presets y moods en JSON")

    p_list = sub.add_parser(
        "list", help="Listar presets, scripts Blender y clips renderizados en la cascada activa"
    )
    add_target_workspace_arguments(p_list, "blender", mode="read")
    p_list.add_argument("--json", action="store_true", help="Exportar inventario en JSON")

    p_new = sub.add_parser("new", help="Crear un script de escena Blender desde un preset oficial")
    p_new.add_argument("slug", help="Nombre/slug del script (ej. pista_atardecer)")
    p_new.add_argument(
        "--preset",
        default="crowd_formation",
        choices=list(BLENDER_PRESETS),
        help="Preset base de escena 3D",
    )
    add_target_workspace_arguments(p_new, "blender")
    p_new.add_argument("-o", "--output", help="Ruta alternativa para guardar el archivo .py")
    p_new.add_argument("-f", "--force", action="store_true", help="Sobrescribir si ya existe")

    p_ren = sub.add_parser(
        "render",
        help="Renderizar un preset o script Blender (EEVEE) a MP4/WebM con caché SHA-256",
    )
    p_ren.add_argument("script", help="Nombre de preset oficial o ruta al script .py de Blender")
    p_ren.add_argument("--slug", help="Nombre base del clip de salida (sin extensión)")
    p_ren.add_argument(
        "--aspect",
        default="9:16",
        choices=list(BLENDER_ASPECT_RESOLUTIONS),
        help="Formato 9:16 o 16:9",
    )
    p_ren.add_argument(
        "--quality",
        default="draft",
        choices=["draft", "hd", "prod"],
        help="Calidad EEVEE (draft=rápido 360p24, hd=720p30, prod=1080p60)",
    )
    p_ren.add_argument("--duration", type=float, default=4.0, help="Duración exacta en segundos")
    p_ren.add_argument("--fps", type=int, default=None, help="FPS explícitos (sobrescribe preset)")
    p_ren.add_argument(
        "--mood",
        default="sunset",
        choices=list(WORLD_MOODS),
        help="Atmósfera e iluminación base",
    )
    p_ren.add_argument(
        "--params",
        default="{}",
        help='Objeto JSON con parámetros de la escena (ej. \'{"rows":18,"cols":14}\')',
    )
    p_ren.add_argument(
        "--transparent",
        action="store_true",
        help="Exportar con canal alfa transparente (.webm VP9)",
    )
    p_ren.add_argument(
        "-f", "--force", action="store_true", help="Ignorar caché SHA-256 y forzar re-render"
    )
    p_ren.add_argument("--json", action="store_true", help="Imprimir resultado en JSON")
    add_target_workspace_arguments(p_ren, "videos")


def dispatch_blender_action(
    args: argparse.Namespace,
    parser: argparse.ArgumentParser | None = None,
    action_attr: str = "blender_action",
) -> None:
    action = getattr(args, action_attr, None)
    if not action:
        if parser is not None:
            parser.print_help()
        return

    as_json = bool(getattr(args, "json", False) or getattr(args, "global_json", False))

    if action == "doctor":
        info = check_blender_environment()
        if as_json:
            print(json.dumps(info, ensure_ascii=False, separators=(",", ":")))
        else:
            print("\n=== DIAGNÓSTICO BLENDER EEVEE ===")
            for key, val in info.items():
                print(f"  - {key:<18} : {val}")
            print()
        if not info["blender_available"]:
            sys.exit(1)
        return

    if action == "presets":
        payload = {
            "presets": BLENDER_PRESETS,
            "moods": {k: v["description"] for k, v in WORLD_MOODS.items()},
        }
        if as_json:
            print(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
            return
        print("\n=== PRESETS DE ESCENAS BLENDER ===")
        for name, desc in BLENDER_PRESETS.items():
            print(f"  - {name:<20} : {desc}")
        print("\n=== MOODS ATMOSFÉRICOS ===")
        for name, cfg in WORLD_MOODS.items():
            print(f"  - {name:<20} : {cfg['description']}")
        print()
        return

    if action == "list":
        inv = list_blender_assets(
            project=getattr(args, "project", None),
            channel=getattr(args, "channel", None),
            workspace_root=getattr(args, "output_dir", None),
        )
        if as_json:
            print(json.dumps(inv, ensure_ascii=False, separators=(",", ":")))
            return
        print("\n=== INVENTARIO BLENDER ===")
        print(f"  Presets : {', '.join(inv['presets'])}")
        print(f"  Moods   : {', '.join(inv['moods'])}")
        print(f"  Scripts : {', '.join(inv['scripts']) or '(ninguno)'}")
        print(f"  Clips   : {', '.join(inv['videos']) or '(ninguno)'}")
        print()
        return

    if action == "new":
        created = scaffold_blender_scene(
            slug=args.slug,
            preset=args.preset,
            output_path=Path(args.output) if args.output else None,
            project=getattr(args, "project", None),
            channel=getattr(args, "channel", None),
            workspace_root=getattr(args, "output_dir", None),
            force=args.force,
        )
        print(f"[Blender] Escena creada en {created}")
        return

    if action == "render":
        try:
            parsed_params = json.loads(args.params)
            if not isinstance(parsed_params, dict):
                raise ValueError("--params debe ser un objeto JSON.")
        except json.JSONDecodeError as exc:
            raise ValueError(f"JSON inválido en --params: {exc}") from exc

        res = render_blender_scene(
            args.script,
            slug=args.slug,
            aspect=args.aspect,
            quality=args.quality,
            duration=args.duration,
            fps=args.fps,
            mood=args.mood,
            transparent=args.transparent,
            params=parsed_params,
            project=getattr(args, "project", None),
            channel=getattr(args, "channel", None),
            workspace_root=getattr(args, "output_dir", None),
            force=args.force,
        )
        if as_json:
            print(
                json.dumps({"ok": True, **res.to_dict()}, ensure_ascii=False, separators=(",", ":"))
            )
        else:
            status = "CACHÉ" if res.cached else "RENDERIZADO"
            print(
                f"[Blender] {status}: {res.output_path} "
                f"({res.aspect} {res.quality} {res.fps}fps {res.duration}s)"
            )
        return


def register(subparsers: argparse._SubParsersAction) -> None:
    p_blender = subparsers.add_parser(
        "blender",
        help="Motor de escenas 3D narrativas con Blender (EEVEE + caché SHA-256)",
    )
    register_blender_subparsers(p_blender, dest="blender_action")
    p_blender.set_defaults(
        _handler=lambda args, _p=p_blender: dispatch_blender_action(args, _p, "blender_action")
    )
