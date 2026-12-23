"""Subcomandos CLI para la integración opcional con la suite local ArtCraft (CLI + MCP)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from video_pipeline.integrations.artcraft import (
    ARTCRAFT_APPS,
    PHOTOCRAFT_PRESETS,
    SOUNDCRAFT_PRESETS,
    VALID_EFFECTCRAFT_CHANNELS,
    VALID_EFFECTCRAFT_FORMATS,
    VALID_EFFECTCRAFT_QUALITIES,
    VALID_EFFECTCRAFT_RESOLUTIONS,
    VALID_MCP_MODES,
    VALID_PHOTOCRAFT_METADATA,
    VALID_SOUNDCRAFT_BIT_DEPTHS,
    build_mcp_config,
    check_artcraft_environment,
    inspect_audio_with_soundcraft,
    inspect_image_with_photocraft,
    list_artcraft_specs,
    parse_engine_commands,
    probe_installed_artcraft_apps,
    process_audio_with_soundcraft,
    process_image_with_photocraft,
    render_with_effectcraft,
    write_mcp_config,
)


def register_artcraft_subparsers(
    parser: argparse.ArgumentParser, dest: str = "artcraft_action"
) -> None:
    sub = parser.add_subparsers(
        dest=dest, help="Operaciones de diagnóstico, pruebas, producción y MCP de ArtCraft"
    )

    p_doc = sub.add_parser(
        "doctor", help="Verificar binarios CLI instalados, versiones y router MCP de ArtCraft"
    )
    p_doc.add_argument(
        "--app",
        action="append",
        choices=list(ARTCRAFT_APPS),
        help="Limitar diagnóstico a una o más apps específicas (repetible)",
    )
    p_doc.add_argument("--json", action="store_true", help="Imprimir diagnóstico en JSON")

    p_list = sub.add_parser(
        "list", help="Listar el catálogo de apps ArtCraft soportadas y su rol en video_pipeline"
    )
    p_list.add_argument("--json", action="store_true", help="Exportar catálogo en JSON")

    p_probe = sub.add_parser(
        "probe",
        help="Ejecutar una prueba de humo no destructiva contra el motor real de las apps instaladas",
    )
    p_probe.add_argument(
        "--app",
        action="append",
        choices=list(ARTCRAFT_APPS),
        help="Probar una o más apps específicas (por defecto: todas las instaladas)",
    )
    p_probe.add_argument(
        "--timeout",
        type=int,
        default=20,
        help="Timeout máximo en segundos por app (defecto: 20)",
    )
    p_probe.add_argument("--json", action="store_true", help="Imprimir resultado en JSON")

    p_mcp = sub.add_parser(
        "mcp-config",
        help="Generar configuración JSON de servidores MCP con roots de seguridad acotados",
    )
    p_mcp.add_argument(
        "--mode",
        default="apps",
        choices=list(VALID_MCP_MODES),
        help="apps (un servidor MCP por app instalada) o unified (craft-ai-mcp del Launcher)",
    )
    p_mcp.add_argument(
        "--app",
        action="append",
        choices=list(ARTCRAFT_APPS),
        help="Incluir solo estas apps en modo apps (repetible)",
    )
    p_mcp.add_argument(
        "--gui",
        action="store_true",
        help="Omitir --headless para permitir puente con ventanas abiertas cuando el usuario lo autorice",
    )
    p_mcp.add_argument(
        "-p",
        "--project",
        help="Acotar roots de lectura/escritura a un proyecto concreto",
    )
    p_mcp.add_argument(
        "--output-dir",
        help="Workspace externo alternativo (sobrescribe VIDEO_PIPELINE_WORKSPACE)",
    )
    p_mcp.add_argument(
        "--read-root",
        action="append",
        default=[],
        help="Directorio adicional de solo lectura permitido al MCP (repetible)",
    )
    p_mcp.add_argument(
        "--write-root",
        action="append",
        default=[],
        help="Directorio adicional de escritura permitido al MCP (repetible)",
    )
    p_mcp.add_argument(
        "--include-missing",
        action="store_true",
        help="Incluir también apps no instaladas usando el nombre de comando genérico",
    )
    p_mcp.add_argument(
        "-w",
        "--write",
        help="Guardar el JSON generado en una ruta de archivo en disco",
    )
    p_mcp.add_argument("--json", action="store_true", help="Imprimir JSON compacto")

    # --- SoundCraft ---
    p_sound = sub.add_parser(
        "sound",
        help="Procesar, normalizar o masterizar audio de forma headless con SoundCraft",
    )
    p_sound.add_argument("-i", "--input", required=True, help="Archivo de audio o sesión .scraft")
    p_sound.add_argument("-o", "--output", help="Ruta de salida (.wav, .flac, .aiff)")
    p_sound.add_argument(
        "--info",
        action="store_true",
        help="Solo inspeccionar metadatos del archivo con soundcraft-cli info",
    )
    p_sound.add_argument(
        "--preset",
        default="convert",
        choices=list(SOUNDCRAFT_PRESETS),
        help="Preset SoundCraft: convert, voice_polish o master_broadcast",
    )
    p_sound.add_argument("--rate", type=int, default=None, help="Sample rate destino en Hz")
    p_sound.add_argument(
        "--bit-depth",
        default="24",
        choices=list(VALID_SOUNDCRAFT_BIT_DEPTHS),
        help="Profundidad de bits (16, 24, 32f)",
    )
    p_sound.add_argument(
        "--normalize",
        action="store_true",
        help="Normalizar pico a -0.1 dBFS (en preset convert)",
    )
    p_sound.add_argument(
        "--cmd",
        action="append",
        default=[],
        help="Comando arbitrario de motor SoundCraft `ID[=JSON]` (repetible)",
    )
    p_sound.add_argument(
        "--commands-file",
        help="Archivo JSON o JSONL con comandos arbitrarios de motor SoundCraft",
    )
    p_sound.add_argument("-f", "--force", action="store_true", help="Ignorar caché SHA-256")
    p_sound.add_argument("--json", action="store_true", help="Imprimir resultado en JSON")

    # --- EffectCraft ---
    p_effect = sub.add_parser(
        "effect",
        help="Renderizar composiciones o plantillas VFX headless con EffectCraft (WebM/ProRes alfa)",
    )
    p_effect.add_argument("--project", dest="ec_project", help="Archivo .ecproj de EffectCraft")
    p_effect.add_argument("--template", help="Plantilla .ectemplate de EffectCraft")
    p_effect.add_argument("--values", help="Ruta JSON con valores para --template")
    p_effect.add_argument(
        "--demo", action="store_true", help="Usar el proyecto demo integrado de EffectCraft"
    )
    p_effect.add_argument("-o", "--output", required=True, help="Ruta del video o frame de salida")
    p_effect.add_argument("--comp", help="Nombre o id de composición (por defecto: activa)")
    p_effect.add_argument(
        "--format",
        dest="ec_format",
        choices=list(VALID_EFFECTCRAFT_FORMATS),
        help="Formato explícito (por defecto se infiere de la extensión de --output)",
    )
    p_effect.add_argument(
        "--channels",
        default="rgba",
        choices=list(VALID_EFFECTCRAFT_CHANNELS),
        help="Canales rgb o rgba (con canal alfa)",
    )
    p_effect.add_argument(
        "--quality",
        default="best",
        choices=list(VALID_EFFECTCRAFT_QUALITIES),
        help="Calidad de render: draft o best",
    )
    p_effect.add_argument(
        "--resolution",
        default="full",
        choices=list(VALID_EFFECTCRAFT_RESOLUTIONS),
        help="Resolución: full, half, third o quarter",
    )
    p_effect.add_argument("--fps", type=int, default=None, help="FPS de render")
    p_effect.add_argument("--start", type=float, default=None, help="Segundo de inicio")
    p_effect.add_argument("--end", type=float, default=None, help="Segundo de fin")
    p_effect.add_argument(
        "--frame-only",
        action="store_true",
        help="Renderizar un único fotograma (render-frame) en lugar de video",
    )
    p_effect.add_argument(
        "--time",
        dest="time_sec",
        type=float,
        default=None,
        help="Tiempo en segundos para --frame-only",
    )
    p_effect.add_argument("--gpu", action="store_true", help="Habilitar aceleración GPU")
    p_effect.add_argument("-f", "--force", action="store_true", help="Ignorar caché SHA-256")
    p_effect.add_argument("--json", action="store_true", help="Imprimir resultado en JSON")

    # --- PhotoCraft ---
    p_photo = sub.add_parser(
        "photo",
        help="Inspeccionar, convertir o retocar imágenes/PSD de forma headless con PhotoCraft",
    )
    p_photo.add_argument("-i", "--input", required=True, help="Imagen o documento PSD/.pcraft")
    p_photo.add_argument("-o", "--output", help="Ruta de imagen de salida")
    p_photo.add_argument(
        "--info",
        action="store_true",
        help="Solo inspeccionar dimensiones y árbol de capas con photocraft-cli info",
    )
    p_photo.add_argument(
        "--preset",
        default="convert",
        choices=list(PHOTOCRAFT_PRESETS),
        help="Preset PhotoCraft: convert, thumbnail_pop, editorial_clean o sharpen_crisp",
    )
    p_photo.add_argument("--quality", type=int, default=None, help="Calidad JPEG/WebP (1-100)")
    p_photo.add_argument(
        "--metadata",
        default="scrub",
        choices=list(VALID_PHOTOCRAFT_METADATA),
        help="Política de metadatos en exportación plana (all, none, scrub)",
    )
    p_photo.add_argument("--gpu", action="store_true", help="Preferir GPU en PhotoCraft")
    p_photo.add_argument(
        "--cmd",
        action="append",
        default=[],
        help="Comando arbitrario de motor PhotoCraft `ID[=JSON]` (repetible)",
    )
    p_photo.add_argument(
        "--commands-file",
        help="Archivo JSON o JSONL con comandos arbitrarios de motor PhotoCraft",
    )
    p_photo.add_argument("-f", "--force", action="store_true", help="Ignorar caché SHA-256")
    p_photo.add_argument("--json", action="store_true", help="Imprimir resultado en JSON")


def dispatch_artcraft_action(
    args: argparse.Namespace,
    parser: argparse.ArgumentParser | None = None,
    action_attr: str = "artcraft_action",
) -> None:
    action = getattr(args, action_attr, None)
    if not action:
        if parser is not None:
            parser.print_help()
        return

    as_json = bool(getattr(args, "json", False) or getattr(args, "global_json", False))

    if action == "doctor":
        info = check_artcraft_environment(apps=args.app)
        if as_json:
            print(json.dumps(info, ensure_ascii=False, separators=(",", ":")))
        else:
            print("\n=== DIAGNÓSTICO ARTCRAFT (CLI + MCP) ===")
            print(
                f"  Apps listas : {info['ready_count']}/{info['total_checked']} "
                f"({', '.join(info['installed_apps']) or 'ninguna'})"
            )
            launcher_txt = info["launcher_mcp_path"] or "no encontrado"
            print(f"  Launcher MCP: {launcher_txt}")
            for app_id, detail in info["apps"].items():
                status = "OK" if detail["available"] else "NO INSTALADA"
                ver = detail["version"] or "-"
                path = detail["executable"] or f"(env: {detail['env_var']})"
                print(f"  - {app_id:<12} [{status:<12}] v{ver:<8} {path}")
            print()
        if not info["ready"]:
            sys.exit(1)
        return

    if action == "list":
        specs = [spec.to_dict() for spec in list_artcraft_specs()]
        if as_json:
            print(json.dumps({"apps": specs}, ensure_ascii=False, separators=(",", ":")))
            return
        print("\n=== CATÁLOGO ARTCRAFT SOPORTADO ===")
        for item in specs:
            print(
                f"  - {item['app_id']:<12} ({item['display_name']}, prioridad={item['priority']})"
            )
            print(f"    Rol: {item['role']}")
            print(f"    CLI: {item['cli_name']} | Env: {item['env_var']}")
        print()
        return

    if action == "probe":
        results = probe_installed_artcraft_apps(apps=args.app, timeout=args.timeout)
        payload = {
            "ok": bool(results) and all(r.ok for r in results),
            "probed_count": len(results),
            "results": [r.to_dict() for r in results],
        }
        if as_json:
            print(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
        else:
            print("\n=== PRUEBA DE HUMO (PROBE) ARTCRAFT ===")
            if not results:
                print("  No se detectó ninguna aplicación ArtCraft instalada.")
            for res in results:
                tag = "OK" if res.ok else "FAIL"
                ver = res.version or "-"
                cmd_txt = " ".join(res.probe_command)
                extra = (
                    f"{res.items_detected} líneas ({res.duration_ms}ms)"
                    if res.ok
                    else (res.error or "error desconocido")
                )
                print(f"  - {res.app_id:<12} [{tag:<4}] v{ver:<8} `{cmd_txt}` -> {extra}")
            print()
        if not payload["ok"]:
            sys.exit(1)
        return

    if action == "mcp-config":
        config = build_mcp_config(
            mode=args.mode,
            apps=args.app,
            headless=not args.gui,
            project=args.project,
            workspace_root=args.output_dir,
            extra_read_roots=args.read_root,
            extra_write_roots=args.write_root,
            include_missing=args.include_missing,
        )
        if args.write:
            saved = write_mcp_config(config, Path(args.write))
            if as_json:
                print(
                    json.dumps(
                        {"ok": True, "written": str(saved), "servers": list(config["mcpServers"])},
                        ensure_ascii=False,
                        separators=(",", ":"),
                    )
                )
            else:
                print(
                    f"[ArtCraft] Configuración MCP guardada en {saved} "
                    f"({len(config['mcpServers'])} servidor(es))."
                )
            return

        if as_json:
            print(json.dumps(config, ensure_ascii=False, separators=(",", ":")))
        else:
            print(json.dumps(config, indent=2, ensure_ascii=False))
        return

    if action == "sound":
        if args.info:
            info = inspect_audio_with_soundcraft(args.input)
            if as_json:
                print(json.dumps(info, ensure_ascii=False, separators=(",", ":")))
            else:
                print(json.dumps(info, indent=2, ensure_ascii=False))
            return
        if not args.output:
            raise ValueError("Debes indicar -o/--output (o usar --info para solo inspeccionar).")
        custom_cmds = parse_engine_commands(
            cmd_specs=args.cmd,
            commands_file=args.commands_file,
        )
        res = process_audio_with_soundcraft(
            args.input,
            args.output,
            preset=args.preset,
            sample_rate=args.rate,
            bit_depth=args.bit_depth,
            normalize=args.normalize,
            commands=custom_cmds or None,
            force=args.force,
        )
        if as_json:
            print(
                json.dumps({"ok": True, **res.to_dict()}, ensure_ascii=False, separators=(",", ":"))
            )
        else:
            status = "CACHÉ" if res.cached else "PROCESADO"
            print(
                f"[SoundCraft] {status}: {res.output_path} "
                f"(preset={res.preset}, {res.duration_ms}ms)"
            )
        return

    if action == "effect":
        res = render_with_effectcraft(
            args.output,
            project_path=args.ec_project,
            template_path=args.template,
            template_values=args.values,
            demo=args.demo,
            comp=args.comp,
            fmt=args.ec_format,
            channels=args.channels,
            quality=args.quality,
            resolution=args.resolution,
            fps=args.fps,
            start=args.start,
            end=args.end,
            frame_only=args.frame_only,
            time_sec=args.time_sec,
            gpu=args.gpu,
            force=args.force,
        )
        if as_json:
            print(
                json.dumps({"ok": True, **res.to_dict()}, ensure_ascii=False, separators=(",", ":"))
            )
        else:
            status = "CACHÉ" if res.cached else "RENDERIZADO"
            print(
                f"[EffectCraft] {status}: {res.output_path} "
                f"(format={res.fmt}, channels={res.channels}, {res.duration_ms}ms)"
            )
        return

    if action == "photo":
        if args.info:
            info = inspect_image_with_photocraft(args.input)
            if as_json:
                print(json.dumps(info, ensure_ascii=False, separators=(",", ":")))
            else:
                print(json.dumps(info, indent=2, ensure_ascii=False))
            return
        if not args.output:
            raise ValueError("Debes indicar -o/--output (o usar --info para solo inspeccionar).")
        custom_cmds = parse_engine_commands(
            cmd_specs=args.cmd,
            commands_file=args.commands_file,
        )
        res = process_image_with_photocraft(
            args.input,
            args.output,
            preset=args.preset,
            commands=custom_cmds or None,
            quality=args.quality,
            metadata=args.metadata,
            gpu=args.gpu,
            force=args.force,
        )
        if as_json:
            print(
                json.dumps({"ok": True, **res.to_dict()}, ensure_ascii=False, separators=(",", ":"))
            )
        else:
            status = "CACHÉ" if res.cached else "PROCESADO"
            print(
                f"[PhotoCraft] {status}: {res.output_path} "
                f"(preset={res.preset}, cmds={res.commands_count}, {res.duration_ms}ms)"
            )
        return


def register(subparsers: argparse._SubParsersAction) -> None:
    p_artcraft = subparsers.add_parser(
        "artcraft",
        help="Integración opcional con la suite local ArtCraft (EffectCraft, PhotoCraft, SoundCraft, etc.)",
    )
    register_artcraft_subparsers(p_artcraft, dest="artcraft_action")
    p_artcraft.set_defaults(
        _handler=lambda args, _p=p_artcraft: dispatch_artcraft_action(args, _p, "artcraft_action")
    )
