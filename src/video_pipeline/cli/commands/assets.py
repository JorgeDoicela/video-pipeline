"""Subcomandos CLI para gestión de assets abiertos (Iconify, mapas, audio CC0, Blender 3D)."""

from __future__ import annotations

import argparse
import json

from video_pipeline.domain.paths import resolve_project_dir
from video_pipeline.integrations.assets import (
    ensure_base_icons,
    ensure_base_models,
    fetch_audio_cc0,
    fetch_icon,
    fetch_map,
    fetch_model,
    list_local_assets,
    prepare_video_for_hyperframes,
)
from video_pipeline.scenes.asset_sync import sync_three_vendor_assets


def register_assets_subparsers(
    parser: argparse.ArgumentParser,
    dest: str = "asset_action",
) -> None:
    """Registra los subcomandos de gestión de assets en el parser indicado."""
    sub = parser.add_subparsers(dest=dest, help="Acción sobre assets")

    p_list = sub.add_parser(
        "list", help="Listar assets disponibles en la cascada (proyecto, canal, workspace y motor)"
    )
    p_list.add_argument("-p", "--project", help="Incluir assets de un proyecto específico")
    p_list.add_argument(
        "--channel", help="Incluir assets de un canal o cliente (<workspace>/<canal>/assets/)"
    )
    p_list.add_argument("--output-dir", help="Workspace externo a incluir en la búsqueda")
    p_list.add_argument("--json", action="store_true", help="Emitir inventario en formato JSON")

    p_seed = sub.add_parser(
        "seed-icons", help="Generar/restaurar los 18 iconos técnicos vectoriales SVG base"
    )
    p_seed.add_argument("-f", "--force", action="store_true", help="Sobrescribir si ya existen")

    p_icon = sub.add_parser(
        "icon", help="Descargar icono o logo SVG desde Iconify (Lucide/Tabler/Simple Icons)"
    )
    p_icon.add_argument(
        "spec",
        help="Identificador del icono (ej. 'shield-alert', 'lucide:cpu', 'tabler:radar-2', 'simple-icons:linux')",
    )
    p_icon.add_argument("-n", "--name", help="Nombre de archivo destino sin extensión (opcional)")
    p_icon.add_argument("-p", "--project", help="Proyecto destino (<proyecto>/assets/icons/)")
    p_icon.add_argument(
        "--channel", help="Canal o cliente destino (<workspace>/<canal>/assets/icons/)"
    )
    p_icon.add_argument(
        "--output-dir", help="Workspace externo destino (<workspace>/assets/icons/)"
    )
    p_icon.add_argument("-f", "--force", action="store_true", help="Sobrescribir si ya existe")

    p_map = sub.add_parser(
        "map", help="Compilar mapa vectorial SVG real desde Natural Earth GeoJSON (CC0)"
    )
    p_map.add_argument(
        "country",
        help="País(es) o código(s) ISO separados por coma a destacar (ej. 'PRK', 'North Korea', 'RUS')",
    )
    p_map.add_argument(
        "-n", "--name", help="Slug destino en assets/maps/<name>.svg (ej. 'north_korea')"
    )
    p_map.add_argument(
        "-c",
        "--context",
        help="Países vecinos de contexto secundario separados por coma (ej. 'KOR,JPN')",
    )
    p_map.add_argument("--geojson", help="Ruta local o URL alternativa a archivo GeoJSON")
    p_map.add_argument("-p", "--project", help="Proyecto destino (<proyecto>/assets/maps/)")
    p_map.add_argument(
        "--channel", help="Canal o cliente destino (<workspace>/<canal>/assets/maps/)"
    )
    p_map.add_argument("--output-dir", help="Workspace externo destino (<workspace>/assets/maps/)")
    p_map.add_argument("-f", "--force", action="store_true", help="Sobrescribir si ya existe")

    p_audio = sub.add_parser(
        "audio", help="Descargar y normalizar SFX o música CC0 a WAV 48kHz 16-bit"
    )
    p_audio.add_argument(
        "name", help="Nombre destino del asset (ej. 'camera_shutter' o 'dark_pulse')"
    )
    p_audio.add_argument("--url", help="URL directa al archivo de audio CC0 (.wav, .ogg, .mp3)")
    p_audio.add_argument(
        "--file",
        dest="source_path",
        help="Ruta a un archivo de audio local (.wav, .mp3, .ogg, .flac, .m4a) para importar y normalizar",
    )
    p_audio.add_argument(
        "--freesound", help="Consulta de texto en Freesound API v2 (filtra solo CC0)"
    )
    p_audio.add_argument(
        "--type",
        choices=["sfx", "music"],
        default="sfx",
        help="Destino del audio: 'sfx' (assets/audio/) o 'music' (assets/music/)",
    )
    p_audio.add_argument(
        "--max-duration",
        type=float,
        default=None,
        help="Recortar duración máxima en segundos al normalizar con FFmpeg",
    )
    p_audio.add_argument(
        "-p", "--project", help="Proyecto destino (<proyecto>/assets/audio|music/)"
    )
    p_audio.add_argument(
        "--channel", help="Canal o cliente destino (<workspace>/<canal>/assets/audio|music/)"
    )
    p_audio.add_argument(
        "--output-dir", help="Workspace externo destino (<workspace>/assets/audio|music/)"
    )
    p_audio.add_argument("-f", "--force", action="store_true", help="Sobrescribir si ya existe")

    p_model = sub.add_parser(
        "model",
        help="Descargar, importar o compilar con Blender modelo 3D glTF/GLB hacia assets/models/",
    )
    p_model.add_argument("name", help="Nombre destino del modelo (ej. 'shield_3d' o 'lamb')")
    p_model.add_argument("--url", help="URL directa al modelo 3D abierto (.glb o .gltf)")
    p_model.add_argument(
        "--file",
        dest="source_path",
        help="Ruta a un archivo local .glb/.gltf/.blend/.obj/.fbx/.stl",
    )
    p_model.add_argument(
        "--blender-script",
        help="Ruta a un script Python (bpy) para generar y exportar el modelo .glb con Blender headless",
    )
    p_model.add_argument(
        "--decimate",
        type=float,
        default=None,
        help="Ratio opcional de simplificación poligonal en Blender (0.05 a 1.0) para wireframe limpio",
    )
    p_model.add_argument("-p", "--project", help="Proyecto destino (<proyecto>/assets/models/)")
    p_model.add_argument(
        "--channel", help="Canal o cliente destino (<workspace>/<canal>/assets/models/)"
    )
    p_model.add_argument(
        "--output-dir", help="Workspace externo destino (<workspace>/assets/models/)"
    )
    p_model.add_argument("-f", "--force", action="store_true", help="Sobrescribir si ya existe")

    p_prep = sub.add_parser(
        "prep-video",
        help="Normalizar cualquier MP4/MOV para HyperFrames (30 fps, keyframes cada 1s, yuv420p, sin audio)",
    )
    p_prep.add_argument("-i", "--input", required=True, help="Video fuente a normalizar")
    p_prep.add_argument(
        "-o", "--output", help="Ruta de salida (omitir para reemplazar de forma atómica in-place)"
    )
    p_prep.add_argument("--fps", type=int, default=30, help="FPS constantes (defecto: 30)")
    p_prep.add_argument("--gop", type=int, default=30, help="Intervalo de keyframe (defecto: 30)")
    p_prep.add_argument(
        "--keep-audio", action="store_true", help="Conservar la pista de audio en lugar de quitarla"
    )
    p_prep.add_argument("--crf", type=int, default=18, help="Calidad x264 CRF 0..51 (defecto: 18)")

    p_sync3d = sub.add_parser(
        "sync-3d",
        help="Sincronizar runtime ESM de Three.js, pipeline-3d.js y GLTFLoader en <proyecto>/assets/vendor/",
    )
    p_sync3d.add_argument(
        "project",
        help="Ruta o slug del proyecto destino (resuelto contra VIDEO_PIPELINE_WORKSPACE)",
    )
    p_sync3d.add_argument(
        "--no-addons",
        action="store_true",
        help="Omitir addons de carga glTF (GLTFLoader, BufferGeometryUtils, SkeletonUtils)",
    )

    p_seed_models = sub.add_parser(
        "seed-models",
        help="Generar los 6 modelos 3D universales base (.glb) en assets/models/ usando Blender headless",
    )
    p_seed_models.add_argument(
        "-f", "--force", action="store_true", help="Sobrescribir si ya existen"
    )


def dispatch_assets_action(args: argparse.Namespace, action_attr: str = "asset_action") -> None:
    """Ejecuta la acción de assets seleccionada en un argparse.Namespace."""
    act = getattr(args, action_attr, None)
    proj_arg = getattr(args, "project", None)
    ch_arg = getattr(args, "channel", None)
    ws_arg = getattr(args, "output_dir", None)
    if not act or act == "list":
        inv = list_local_assets(project=proj_arg, channel=ch_arg, workspace_root=ws_arg)
        if getattr(args, "json", False):
            print(json.dumps(inv, indent=2, ensure_ascii=False))
        else:
            for k, items in inv.items():
                print(f"[{k.upper()}] ({len(items)}): {', '.join(items)}")
        return

    if act == "seed-icons":
        ensure_base_icons(force=getattr(args, "force", False))
    elif act == "seed-models":
        ensure_base_models(force=getattr(args, "force", False))
    elif act == "icon":
        fetch_icon(
            args.spec,
            name=args.name,
            force=args.force,
            project=proj_arg,
            channel=ch_arg,
            workspace_root=ws_arg,
        )
    elif act == "prep-video":
        prepare_video_for_hyperframes(
            args.input,
            args.output,
            fps=args.fps,
            gop=args.gop,
            strip_audio=not args.keep_audio,
            crf=args.crf,
        )
    elif act == "sync-3d":
        target_dir = resolve_project_dir(args.project)
        synced = sync_three_vendor_assets(target_dir, include_addons=not args.no_addons)
        print(
            f"[Assets:3D] {len(synced)} archivos Three.js sincronizados en {target_dir / 'assets' / 'vendor'}"
        )
    elif act == "map":
        fetch_map(
            country_queries=args.country,
            name=args.name,
            context_queries=args.context,
            geojson_source=args.geojson,
            force=args.force,
            project=proj_arg,
            channel=ch_arg,
            workspace_root=ws_arg,
        )
    elif act == "prep-video":
        prepare_video_for_hyperframes(
            args.input,
            args.output,
            fps=args.fps,
            gop=args.gop,
            strip_audio=not args.keep_audio,
            crf=args.crf,
        )
    elif act == "sync-3d":
        target_dir = resolve_project_dir(args.project)
        synced = sync_three_vendor_assets(target_dir, include_addons=not args.no_addons)
        print(
            f"[Assets:3D] {len(synced)} archivos Three.js sincronizados en {target_dir / 'assets' / 'vendor'}"
        )
    elif act == "audio":
        fetch_audio_cc0(
            name=args.name,
            url=args.url,
            freesound_query=args.freesound,
            source_path=getattr(args, "source_path", None),
            kind=args.type,
            max_duration=args.max_duration,
            force=args.force,
            project=proj_arg,
            channel=ch_arg,
            workspace_root=ws_arg,
        )
    elif act == "prep-video":
        prepare_video_for_hyperframes(
            args.input,
            args.output,
            fps=args.fps,
            gop=args.gop,
            strip_audio=not args.keep_audio,
            crf=args.crf,
        )
    elif act == "sync-3d":
        target_dir = resolve_project_dir(args.project)
        synced = sync_three_vendor_assets(target_dir, include_addons=not args.no_addons)
        print(
            f"[Assets:3D] {len(synced)} archivos Three.js sincronizados en {target_dir / 'assets' / 'vendor'}"
        )
    elif act == "model":
        fetch_model(
            name=args.name,
            url=args.url,
            source_path=args.source_path,
            blender_script=getattr(args, "blender_script", None),
            decimate_ratio=getattr(args, "decimate", None),
            force=args.force,
            project=proj_arg,
            channel=ch_arg,
            workspace_root=ws_arg,
        )
    elif act == "prep-video":
        prepare_video_for_hyperframes(
            args.input,
            args.output,
            fps=args.fps,
            gop=args.gop,
            strip_audio=not args.keep_audio,
            crf=args.crf,
        )
    elif act == "sync-3d":
        target_dir = resolve_project_dir(args.project)
        synced = sync_three_vendor_assets(target_dir, include_addons=not args.no_addons)
        print(
            f"[Assets:3D] {len(synced)} archivos Three.js sincronizados en {target_dir / 'assets' / 'vendor'}"
        )


def register(subparsers: argparse._SubParsersAction) -> None:
    p_assets = subparsers.add_parser(
        "assets",
        help="Descargar y gestionar assets abiertos (Iconify SVG, mapas Natural Earth CC0, audio CC0 y modelos 3D glTF/GLB)",
    )
    register_assets_subparsers(p_assets, dest="asset_action")
    p_assets.set_defaults(_handler=lambda a: dispatch_assets_action(a, action_attr="asset_action"))
