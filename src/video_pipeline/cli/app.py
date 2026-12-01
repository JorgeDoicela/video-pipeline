"""Punto de entrada CLI principal unificado de `video-pipeline`."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from video_pipeline.audio.mix import mix_storyboard_audio
from video_pipeline.audio.sfx import (
    MUSIC_GENERATORS,
    SFX_GENERATORS,
    ensure_music_assets,
    ensure_sfx_assets,
)
from video_pipeline.audio.silence import (
    compute_keep_intervals,
    cut_and_concat,
    detect_silence,
    get_media_duration,
)
from video_pipeline.audio.transcribe import parse_replacements, transcribe
from video_pipeline.captions.sync import (
    export_srt,
    export_vtt,
    extract_word_list,
    generate_html_and_gsap,
    group_words,
    inject_into_html,
    load_transcript,
)
from video_pipeline.cli.commands.assets import (
    dispatch_assets_action,
    register_assets_subparsers,
)
from video_pipeline.cli.commands.design import add_design_arguments
from video_pipeline.cli.commands.export_nle import register_nle_arguments
from video_pipeline.cli.commands.genai import dispatch_genai_action, register_genai_subparsers
from video_pipeline.cli.commands.image import dispatch_image_action, register_image_subparsers
from video_pipeline.cli.commands.manim import dispatch_manim_action, register_manim_subparsers
from video_pipeline.cli.commands.media import (
    register_captions_arguments,
    register_cut_arguments,
    register_transcribe_arguments,
)
from video_pipeline.cli.commands.project import register_scaffold_arguments
from video_pipeline.cli.commands.workspace import (
    dispatch_profiles_action,
    register_profiles_subparsers,
)
from video_pipeline.design.facade import (
    apply_style_to_project,
    inspect_project_design,
    parse_set_overrides,
    print_catalog,
)
from video_pipeline.domain.history import (
    load_history,
    print_history_table,
    record_history_event,
)
from video_pipeline.domain.paths import (
    infer_workspace_root_from_project,
    resolve_workspace_root,
)
from video_pipeline.domain.runtime import (
    REPO_ROOT,
    ensure_local_venv,
    ensure_repo_root_on_path,
    resolve_project_dir,
)
from video_pipeline.export import export_nle_package
from video_pipeline.pipeline.orchestrator import produce_pipeline, resolve_pnpm, run_command
from video_pipeline.pipeline.scaffold import AVAILABLE_TEMPLATES, create_project
from video_pipeline.scenes import (
    attach_audio_track_to_html,
    extract_sfx_events,
    inject_storyboard_into_html,
    load_storyboard,
)


def main():
    ensure_repo_root_on_path()
    ensure_local_venv()
    parser = argparse.ArgumentParser(
        description="Orquestador Maestro del Pipeline de Video Programático con IA",
    )
    subparsers = parser.add_subparsers(dest="subcommand", help="Comandos disponibles")

    # Subcomando: produce
    p_produce = subparsers.add_parser(
        "produce", help="Ejecutar pipeline completo de principio a fin"
    )
    p_produce.add_argument("-i", "--input", required=True, help="Video o audio crudo de entrada")
    p_produce.add_argument("-p", "--project", required=True, help="Nombre del proyecto destino")
    p_produce.add_argument(
        "-t",
        "--template",
        default=None,
        choices=list(AVAILABLE_TEMPLATES.keys()),
        help="Plantilla base para el proyecto (defecto: del perfil o talking_head_16_9)",
    )
    p_produce.add_argument(
        "--profile",
        help="Perfil de canal/cliente en profiles/<slug>.json o ruta directa",
    )
    p_produce.add_argument(
        "--channel",
        help="Subcarpeta de canal o cliente (ej. tech, editorial, clientes/acme)",
    )
    p_produce.add_argument(
        "--output-dir",
        help="Directorio raíz del workspace de proyectos (o variable VIDEO_PIPELINE_WORKSPACE)",
    )
    p_produce.add_argument(
        "--dated",
        action="store_true",
        help="Prefijar fecha YYYY-MM-DD_ al nombre del directorio del proyecto",
    )
    add_design_arguments(p_produce, default_design=None)
    p_produce.add_argument("--title", help="Título principal para inyectar en la composición")
    p_produce.add_argument(
        "--model", default=None, help="Modelo de Whisper (tiny, base, small, medium)"
    )
    p_produce.add_argument("--language", default=None, help="Idioma para transcripción")
    p_produce.add_argument(
        "--noise-db", type=float, default=-30.0, help="Umbral de ruido para corte (dB)"
    )
    p_produce.add_argument(
        "--min-silence", type=float, default=0.45, help="Duración mínima de silencio (s)"
    )
    p_produce.add_argument(
        "--storyboard",
        help="Ruta opcional a storyboard.json para sincronizar escenas y mezclar SFX con la voz",
    )
    p_produce.add_argument(
        "--auto-storyboard",
        action="store_true",
        help="Generar storyboard.json automáticamente a partir de transcript.json",
    )
    p_produce.add_argument(
        "--prompt",
        help="Prompt inicial de vocabulario técnico para guiar a Whisper (ej. 'Redis, Kubernetes')",
    )
    p_produce.add_argument(
        "--hotwords",
        help="Palabras clave técnicas prioritarias para Whisper separadas por coma",
    )
    p_produce.add_argument(
        "--replace",
        dest="replacements",
        action="append",
        metavar="ERRONEO=CORRECTO",
        help="Corrección determinista de términos en transcripción (ej. --replace lidis=Redis)",
    )
    p_produce.add_argument(
        "--music",
        help="Ruta opcional a pista de música/ambiente para mezclar con ducking automático",
    )
    p_produce.add_argument(
        "--music-volume",
        type=float,
        default=None,
        help="Volumen base de la pista musical/ambiental (defecto: del perfil o 0.14)",
    )
    p_produce.add_argument(
        "--ambient-bed",
        action="store_true",
        help="Activar cama ambiental sintética grave (drone.wav) con ducking automático",
    )
    p_produce.add_argument(
        "--voice-polish",
        action="store_true",
        help="Aplicar cadena de limpieza vocal de estudio FFmpeg (highpass, afftdn, compresor y loudnorm -14 LUFS)",
    )
    p_produce.add_argument(
        "--no-cut-silence",
        action="store_true",
        help="Preservar el audio/video original sin recortar pausas ni silencios",
    )
    p_produce.add_argument(
        "--no-sfx",
        action="store_true",
        help="Suprimir todos los SFX sintéticos del storyboard y conservar la pista limpia",
    )
    p_produce.add_argument(
        "--words-per-group",
        type=int,
        default=None,
        help="Máximo de palabras por bloque de subtítulo de 1-2 líneas balanceadas (defecto: storyboard o 6)",
    )
    p_produce.add_argument(
        "--auto-render", action="store_true", help="Compilar MP4 automáticamente al concluir"
    )
    p_produce.add_argument(
        "-f", "--force", action="store_true", help="Sobrescribir proyecto si ya existe"
    )

    # Subcomando: captions
    p_caps = subparsers.add_parser(
        "captions", help="Generar y sincronizar subtítulos desde transcript.json"
    )
    register_captions_arguments(p_caps)

    # Subcomando: cut
    p_cut = subparsers.add_parser("cut", help="Recortar silencios de un video")
    register_cut_arguments(p_cut)

    # Subcomando: transcribe
    p_tr = subparsers.add_parser("transcribe", help="Transcribir medios con marcas temporales")
    register_transcribe_arguments(p_tr)

    # Subcomando: scaffold
    p_sc = subparsers.add_parser("scaffold", help="Crear nuevo proyecto desde plantilla")
    register_scaffold_arguments(p_sc)

    # Subcomando: style
    p_st = subparsers.add_parser(
        "style",
        help="Conmutar entre Diseños Macro, opciones internas o ajustes puntuales sin perder datos",
    )
    p_st.add_argument(
        "project",
        nargs="?",
        help="Nombre o ruta del proyecto a estilizar (omitir si se usa --list)",
    )
    add_design_arguments(p_st, default_design=None)
    p_st.add_argument(
        "--reset-overrides",
        action="store_true",
        help="Limpiar ajustes individuales (--set) previos del proyecto",
    )
    p_st.add_argument(
        "-l", "--list", action="store_true", help="Listar catálogo completo de los 3 niveles"
    )
    p_st.add_argument(
        "--inspect",
        action="store_true",
        help="Inspeccionar el estado de diseño activo del proyecto",
    )
    p_st.add_argument("--json", action="store_true", help="Exportar catálogo en JSON")

    # Subcomando: check
    p_chk = subparsers.add_parser("check", help="Auditar proyecto con HyperFrames linter")
    p_chk.add_argument("project", help="Ruta o nombre del proyecto")

    # Subcomando: render
    p_rnd = subparsers.add_parser("render", help="Renderizar proyecto a MP4")
    p_rnd.add_argument("project", help="Ruta o nombre del proyecto")
    p_rnd.add_argument("-o", "--output", help="Ruta del video MP4 de salida")

    # Subcomando: storyboard
    p_sb = subparsers.add_parser(
        "storyboard",
        help="Compilar storyboard multi-escena en index.html y mezclar pista SFX",
    )
    p_sb.add_argument("project", help="Ruta o nombre del proyecto")
    p_sb.add_argument(
        "--spec",
        help="Ruta a storyboard.json (por defecto: <proyecto>/storyboard.json)",
    )
    p_sb.add_argument(
        "--audio",
        help="Ruta opcional de pista de voz (WAV/MP3/M4A) para mezclar con SFX",
    )
    p_sb.add_argument(
        "--mix-sfx",
        action="store_true",
        help="Mezclar eventos SFX (y voz si se indica --audio) en audio_mix.wav",
    )
    p_sb.add_argument(
        "--music",
        help="Ruta opcional a pista musical para mezclar con ducking",
    )
    p_sb.add_argument(
        "--music-volume",
        type=float,
        default=0.14,
        help="Volumen base de pista musical (defecto: 0.14)",
    )
    p_sb.add_argument(
        "--ambient-bed",
        action="store_true",
        help="Activar cama ambiental sintética (drone.wav) con ducking",
    )
    p_sb.add_argument(
        "--voice-polish",
        action="store_true",
        help="Aplicar limpieza vocal de estudio FFmpeg (highpass, afftdn, compresor y loudnorm -14 LUFS)",
    )

    # Subcomando: assets
    p_assets = subparsers.add_parser(
        "assets",
        help="Descargar y gestionar assets abiertos (Iconify SVG, mapas Natural Earth CC0, audio CC0 y modelos 3D glTF/GLB)",
    )
    register_assets_subparsers(p_assets, dest="asset_action")

    # Subcomando: image
    p_image = subparsers.add_parser(
        "image",
        help="Recortar, convertir y quitar el fondo de imágenes (rembg IA local ONNX / color, crop, convert)",
    )
    register_image_subparsers(p_image, dest="image_action")

    # Subcomando: manim
    p_manim = subparsers.add_parser(
        "manim",
        help="Crear, diagnosticar y renderizar escenas Manim sincronizadas con los temas del pipeline",
    )
    register_manim_subparsers(p_manim, dest="manim_action")

    # Subcomando: genai (opcional bajo demanda)
    p_genai = subparsers.add_parser(
        "genai",
        help="Conector opcional bajo demanda para Google Gemini API (Nano Banana, Omni Flash, TTS, Lyria)",
    )
    register_genai_subparsers(p_genai, dest="genai_action")

    # Subcomando: export-nle
    p_nle = subparsers.add_parser(
        "export-nle",
        help="Exportar paquete editable para DaVinci Resolve / Premiere (clips por escena, capas alfa, stems WAV y timeline.fcpxml)",
    )
    register_nle_arguments(p_nle)

    # Subcomando: profiles
    p_profiles = subparsers.add_parser(
        "profiles",
        help="Gestionar perfiles de canal y cliente (profiles/*.json)",
    )
    register_profiles_subparsers(p_profiles, dest="profile_action")

    # Subcomando: sfx
    p_sfx = subparsers.add_parser(
        "sfx",
        help="Regenerar los 15 efectos de sonido WAV y 3 camas musicales semilla en assets/",
    )
    p_sfx.add_argument(
        "-f", "--force", action="store_true", help="Sobrescribir archivos existentes"
    )

    # Subcomando: history
    p_hist = subparsers.add_parser(
        "history",
        help="Consultar el historial de videos producidos y renderizados (catalog.jsonl)",
    )
    p_hist.add_argument("--channel", help="Filtrar historial por canal (ej. tech)")
    p_hist.add_argument("--profile", help="Filtrar historial por slug de perfil")
    p_hist.add_argument("--limit", type=int, default=20, help="Máximo de registros a mostrar")
    p_hist.add_argument("--output-dir", help="Directorio raíz del workspace a consultar")
    p_hist.add_argument("--json", action="store_true", help="Exportar historial en JSON")

    args = parser.parse_args()

    if not args.subcommand:
        parser.print_help()
        sys.exit(0)

    if args.subcommand == "produce":
        parsed_overrides = parse_set_overrides(args.overrides)
        parsed_replacements = parse_replacements(args.replacements)
        produce_pipeline(
            input_media=args.input,
            project_name=args.project,
            template=args.template,
            design=args.design,
            style=args.style,
            layout=args.layout,
            motion=args.motion,
            caption_style=args.caption_style,
            overrides=parsed_overrides,
            title=args.title,
            whisper_model=args.model,
            language=args.language,
            noise_db=args.noise_db,
            min_silence=args.min_silence,
            auto_render=args.auto_render,
            force=args.force,
            storyboard_path=args.storyboard,
            auto_storyboard=args.auto_storyboard,
            whisper_prompt=args.prompt,
            whisper_hotwords=args.hotwords,
            replacements=parsed_replacements,
            music_path=args.music,
            music_volume=args.music_volume,
            ambient_bed=args.ambient_bed,
            voice_polish=args.voice_polish,
            skip_cut_silence=args.no_cut_silence,
            skip_sfx=args.no_sfx,
            words_per_group=args.words_per_group,
            profile=args.profile,
            channel=args.channel,
            output_dir=args.output_dir,
            dated=args.dated,
        )
    elif args.subcommand == "cut":
        dur = get_media_duration(args.input)
        sil = detect_silence(args.input, args.noise_db, args.min_silence)
        keep = compute_keep_intervals(dur, sil)
        cut_and_concat(args.input, args.output, keep)
    elif args.subcommand == "transcribe":
        transcribe(
            args.input,
            args.output,
            args.model,
            args.language,
            device=args.device,
            initial_prompt=args.prompt,
            hotwords=args.hotwords,
            replacements=parse_replacements(args.replacements),
        )
    elif args.subcommand == "captions":
        t_data = load_transcript(Path(args.input))
        w_list = extract_word_list(t_data)
        grps = group_words(
            w_list,
            words_per_group=args.words_per_group,
            pause_threshold=args.pause_threshold,
        )
        if args.export_srt:
            export_srt(grps, Path(args.export_srt))
        if args.export_vtt:
            export_vtt(grps, Path(args.export_vtt))
        h_code, g_code = generate_html_and_gsap(grps, caption_style=args.caption_style)
        if args.inject:
            inject_into_html(
                Path(args.inject),
                h_code,
                g_code,
                caption_style=args.caption_style,
            )
    elif args.subcommand == "scaffold":
        parsed_overrides = parse_set_overrides(args.overrides)
        create_project(
            args.name,
            args.template,
            args.title,
            args.duration,
            args.force,
            design=args.design,
            style=args.style,
            layout=args.layout,
            motion=args.motion,
            caption_style=args.caption_style,
            overrides=parsed_overrides,
            profile=args.profile,
            channel=args.channel,
            output_dir=args.output_dir,
            dated=args.dated,
        )
    elif args.subcommand == "style":
        try:
            if args.list or not args.project:
                print_catalog(as_json=args.json)
            elif args.inspect:
                state = inspect_project_design(args.project)
                print(json.dumps(state, indent=2, ensure_ascii=False))
            else:
                parsed_overrides = parse_set_overrides(args.overrides)
                apply_style_to_project(
                    project_or_html=args.project,
                    theme_slug=args.style,
                    caption_style_slug=args.caption_style,
                    design_slug=args.design,
                    layout_slug=args.layout,
                    motion_slug=args.motion,
                    overrides=parsed_overrides,
                    reset_overrides=args.reset_overrides,
                )
        except (FileNotFoundError, ValueError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            sys.exit(1)
    elif args.subcommand == "check":
        p_dir = resolve_project_dir(args.project).resolve()
        run_command([resolve_pnpm(), "exec", "hyperframes", "check", str(p_dir)], cwd=REPO_ROOT)
    elif args.subcommand == "render":
        p_dir = resolve_project_dir(args.project).resolve()
        out = (
            str(Path(args.output).resolve())
            if args.output
            else str(p_dir / f"video_{p_dir.name}.mp4")
        )
        run_command(
            [resolve_pnpm(), "exec", "hyperframes", "render", str(p_dir), "-o", out],
            cwd=REPO_ROOT,
        )
        pkg_meta: dict = {}
        pkg_file = p_dir / "package.json"
        if pkg_file.exists():
            try:
                pkg_meta = json.loads(pkg_file.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                pkg_meta = {}
        v_proj = pkg_meta.get("videoProject", {})
        v_design = pkg_meta.get("videoDesign", {})
        record_history_event(
            infer_workspace_root_from_project(p_dir, v_proj.get("channel")),
            action="render",
            project_slug=p_dir.name,
            project_dir=p_dir,
            channel=v_proj.get("channel"),
            profile=v_proj.get("profile"),
            title=v_proj.get("title"),
            template=v_proj.get("template"),
            design=v_design.get("design"),
            style=v_design.get("style"),
            layout=v_design.get("layout"),
            motion=v_design.get("motion"),
            output_video=out,
        )
    elif args.subcommand == "storyboard":
        p_dir = resolve_project_dir(args.project)
        spec_path = Path(args.spec) if args.spec else p_dir / "storyboard.json"
        html_path = p_dir / "index.html"
        sb = load_storyboard(spec_path)
        inject_storyboard_into_html(html_path, sb)
        print(f"Storyboard inyectado en {html_path} ({len(sb.scenes)} escenas)")
        if args.mix_sfx:
            events = extract_sfx_events(sb, include_sub_events=True)
            voice_path = Path(args.audio) if args.audio else None
            mixed_wav = mix_storyboard_audio(
                project_dir=p_dir,
                events=events,
                total_duration=sb.duration,
                voice_path=voice_path,
                music_path=args.music or sb.music,
                music_volume=args.music_volume,
                ambient_bed=args.ambient_bed or sb.ambient_bed,
                voice_polish=args.voice_polish or sb.voice_polish,
            )
            attach_audio_track_to_html(html_path, mixed_wav.name, sb.duration)
            print(f"Audio mezclado en {mixed_wav} ({len(events)} eventos SFX)")
    elif args.subcommand == "assets":
        dispatch_assets_action(args, action_attr="asset_action")
    elif args.subcommand == "image":
        dispatch_image_action(args, parser=p_image, action_attr="image_action")
    elif args.subcommand == "manim":
        dispatch_manim_action(args, parser=p_manim, action_attr="manim_action")
    elif args.subcommand == "genai":
        dispatch_genai_action(args, parser=p_genai, action_attr="genai_action")
    elif args.subcommand == "export-nle":
        try:
            export_nle_package(
                args.project,
                output_dir=args.output,
                cuts=args.cuts,
                split_layers=args.split_layers,
                alpha_format=args.alpha_format,
                fps=args.fps,
                rerender=args.rerender,
            )
        except (FileNotFoundError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            sys.exit(1)
    elif args.subcommand == "profiles":
        dispatch_profiles_action(args, action_attr="profile_action")
    elif args.subcommand == "sfx":
        ensure_sfx_assets(force=args.force)
        ensure_music_assets(force=args.force)
        mode = "regenerados" if args.force else "verificados"
        print(
            f"[SFX] {len(SFX_GENERATORS)} efectos WAV y {len(MUSIC_GENERATORS)} camas musicales semilla {mode}."
        )
    elif args.subcommand == "history":
        ws_root = resolve_workspace_root(output_dir=args.output_dir)
        records = load_history(
            ws_root,
            channel=args.channel,
            profile=args.profile,
            limit=args.limit,
        )
        print_history_table(records, as_json=args.json)


if __name__ == "__main__":
    main()
