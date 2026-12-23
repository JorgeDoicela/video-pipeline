"""Argumentos CLI para recorte de silencios, transcripción y subtítulos."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from video_pipeline.audio.beats import analyze_audio_rhythm, save_beat_analysis
from video_pipeline.audio.mix import mix_from_manifest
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
from video_pipeline.cli.commands._common import WHISPER_MODELS
from video_pipeline.design.facade import CAPTION_STYLES, DEFAULT_CAPTION_STYLE
from video_pipeline.domain.runtime import resolve_project_dir
from video_pipeline.export.analyze import analyze_reference_media


def register_cut_arguments(parser: argparse.ArgumentParser) -> None:
    """Registra los argumentos CLI de recorte de silencios en el parser indicado."""
    parser.add_argument("-i", "--input", required=True, help="Ruta al video/audio crudo")
    parser.add_argument("-o", "--output", required=True, help="Ruta al video recortado de salida")
    parser.add_argument(
        "--noise-db", type=float, default=-30.0, help="Umbral de ruido en dB (por defecto -30.0)"
    )
    parser.add_argument(
        "--min-silence",
        type=float,
        default=0.45,
        help="Duración mínima de pausa a recortar en segundos (por defecto 0.45)",
    )
    parser.add_argument(
        "--dedupe-takes",
        action="store_true",
        help="Detectar y eliminar tomas repetidas usando --transcript",
    )
    parser.add_argument(
        "--transcript",
        default=None,
        help="Ruta a transcript.json requerida cuando se usa --dedupe-takes",
    )
    from video_pipeline.audio.color import COLOR_PRESETS

    parser.add_argument(
        "--color-grade",
        default=None,
        choices=sorted(COLOR_PRESETS.keys()),
        help="Aplicar preset calibrado de corrección de color FFmpeg al archivo resultante",
    )
    parser.add_argument(
        "--lut",
        default=None,
        help="Ruta a un archivo LUT .cube para gradación de color FFmpeg",
    )


def register_transcribe_arguments(parser: argparse.ArgumentParser) -> None:
    """Registra los argumentos CLI de transcripción en el parser indicado."""
    parser.add_argument("-i", "--input", required=True, help="Ruta al archivo de audio o video")
    parser.add_argument("-o", "--output", required=True, help="Ruta al archivo JSON de salida")
    parser.add_argument(
        "-m",
        "--model",
        default="base",
        choices=list(WHISPER_MODELS),
        help="Tamaño del modelo Whisper",
    )
    parser.add_argument("-l", "--language", default="es", help="Código de idioma (es, en, auto)")
    parser.add_argument(
        "-d", "--device", default="cpu", choices=["cpu", "cuda"], help="Dispositivo de cómputo"
    )
    parser.add_argument(
        "--prompt",
        help="Prompt inicial con vocabulario técnico para guiar a Whisper (ej. 'Redis, Kubernetes, PostgreSQL')",
    )
    parser.add_argument(
        "--hotwords",
        help="Lista de palabras clave técnicas prioritarias separadas por coma",
    )
    parser.add_argument(
        "--replace",
        dest="replacements",
        action="append",
        metavar="ERRONEO=CORRECTO",
        help="Reemplazo determinista post-transcripción (ej. --replace lidis=Redis)",
    )
    parser.add_argument(
        "--script",
        help="Ruta a guion oficial (.txt o .json de turnos TTS) para alinear ortografía, tildes y precios con los timestamps de Whisper",
    )


def register_captions_arguments(parser: argparse.ArgumentParser) -> None:
    """Registra los argumentos CLI de sincronización de subtítulos en el parser indicado."""
    parser.add_argument(
        "-i", "--input", required=True, help="Ruta al archivo transcript.json de Whisper"
    )
    parser.add_argument("--inject", help="Ruta al index.html donde inyectar el código HTML y GSAP")
    parser.add_argument("--export-srt", help="Ruta donde exportar archivo de subtítulos .srt")
    parser.add_argument("--export-vtt", help="Ruta donde exportar archivo de subtítulos .vtt")
    parser.add_argument(
        "--caption-style",
        default=DEFAULT_CAPTION_STYLE,
        choices=list(CAPTION_STYLES.keys()),
        help=f"Estilo visual y de animación para subtítulos (defecto: {DEFAULT_CAPTION_STYLE})",
    )
    parser.add_argument(
        "--words-per-group",
        type=int,
        default=6,
        help="Número máximo de palabras por frase visible de 1-2 líneas balanceadas (defecto: 6)",
    )
    parser.add_argument(
        "--pause-threshold",
        type=float,
        default=0.4,
        help="Umbral de pausa en segundos para forzar cambio de frase (defecto: 0.4s)",
    )


def handle_cut(args: argparse.Namespace) -> None:
    if getattr(args, "dedupe_takes", False):
        if not getattr(args, "transcript", None):
            raise ValueError("--dedupe-takes requiere --transcript <transcript.json>.")
        from video_pipeline.audio.takes import dedupe_media_takes

        tr_data = load_transcript(Path(args.transcript))
        res = dedupe_media_takes(args.input, args.output, tr_data)
        print(
            f"[Takes] {len(res.dropped_takes)} toma(s) repetida(s) descartada(s) "
            f"({res.original_duration:.2f}s -> {res.kept_duration:.2f}s) -> {args.output}"
        )
    else:
        dur = get_media_duration(args.input)
        sil = detect_silence(args.input, args.noise_db, args.min_silence)
        keep = compute_keep_intervals(dur, sil)
        cut_and_concat(args.input, args.output, keep)

    if getattr(args, "color_grade", None) or getattr(args, "lut", None):
        import shutil

        from video_pipeline.audio.color import apply_color_grade
        from video_pipeline.audio.silence import has_video_stream

        out_path = Path(args.output)
        if not has_video_stream(str(out_path)):
            raise ValueError(
                f"No se puede aplicar --color-grade/--lut a un archivo sin pista de video: '{out_path}'."
            )
        tmp_graded = out_path.with_name(f"_graded_{out_path.name}")
        try:
            apply_color_grade(out_path, tmp_graded, preset=args.color_grade, lut_path=args.lut)
            shutil.move(str(tmp_graded), str(out_path))
        finally:
            if tmp_graded.exists():
                tmp_graded.unlink()
        print(f"[Color] Gradación aplicada -> {out_path}")


def handle_transcribe(args: argparse.Namespace) -> None:
    transcribe(
        args.input,
        args.output,
        args.model,
        args.language,
        device=args.device,
        initial_prompt=args.prompt,
        hotwords=args.hotwords,
        replacements=parse_replacements(args.replacements),
        script_path=args.script,
    )


def handle_captions(args: argparse.Namespace) -> None:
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
    scene_schemes: list[tuple[float, float, str]] | None = None
    if args.inject:
        sb_file = Path(args.inject).parent / "storyboard.json"
        if sb_file.is_file():
            try:
                from video_pipeline.scenes.compiler import (
                    align_storyboard_to_transcript,
                    extract_scene_color_schemes,
                    load_storyboard,
                )

                sb_loaded = align_storyboard_to_transcript(load_storyboard(sb_file), t_data)
                scene_schemes = extract_scene_color_schemes(sb_loaded) or None
            except (OSError, ValueError, KeyError, json.JSONDecodeError):
                scene_schemes = None
    h_code, g_code = generate_html_and_gsap(
        grps,
        caption_style=args.caption_style,
        scene_schemes=scene_schemes,
    )
    if args.inject:
        inject_into_html(
            Path(args.inject),
            h_code,
            g_code,
            caption_style=args.caption_style,
        )


def handle_sfx(args: argparse.Namespace) -> None:
    ensure_sfx_assets(force=args.force)
    ensure_music_assets(force=args.force)
    mode = "regenerados" if args.force else "verificados"
    print(
        f"[SFX] {len(SFX_GENERATORS)} efectos WAV y {len(MUSIC_GENERATORS)} camas musicales semilla {mode}."
    )


def handle_beats(args: argparse.Namespace) -> None:
    analysis = analyze_audio_rhythm(args.input)
    if args.output:
        out_path = save_beat_analysis(analysis, Path(args.output))
        print(
            f"[Beats] BPM={analysis.bpm:.1f} | {len(analysis.beats)} beats | "
            f"{len(analysis.onsets)} onsets -> {out_path}"
        )
    else:
        print(
            f"[Beats] BPM={analysis.bpm:.1f} | {len(analysis.beats)} beats | "
            f"{len(analysis.onsets)} onsets ({analysis.duration:.2f}s)"
        )


def handle_mix(args: argparse.Namespace) -> None:
    project_dir = resolve_project_dir(args.project) if args.project else None
    mix_from_manifest(
        args.manifest,
        args.output,
        project_dir=project_dir,
        duration_override=args.duration,
    )


def handle_analyze(args: argparse.Namespace) -> None:
    result = analyze_reference_media(
        args.input,
        args.output_dir,
        max_duration=args.max_duration,
        count=args.count,
        cols=args.cols,
        width=args.width,
        skip_beats=args.skip_beats,
        skip_transcribe=args.skip_transcribe,
        skip_sheet=args.skip_sheet,
        model=args.model,
        language=args.language,
    )
    if getattr(args, "global_json", False):
        print(json.dumps(result.to_dict(), ensure_ascii=False, separators=(",", ":")))
    else:
        print(
            f"[Analyze] {result.probe.width}x{result.probe.height} ({result.probe.aspect_ratio}) | "
            f"{result.probe.duration:.2f}s | BPM={result.bpm or 0:.1f} | "
            f"{result.word_count} palabras -> {result.output_dir}"
        )


def register(subparsers: argparse._SubParsersAction) -> None:
    p_caps = subparsers.add_parser(
        "captions", help="Generar y sincronizar subtítulos desde transcript.json"
    )
    register_captions_arguments(p_caps)
    p_caps.set_defaults(_handler=handle_captions)

    p_cut = subparsers.add_parser("cut", help="Recortar silencios de un video")
    register_cut_arguments(p_cut)
    p_cut.set_defaults(_handler=handle_cut)

    p_tr = subparsers.add_parser("transcribe", help="Transcribir medios con marcas temporales")
    register_transcribe_arguments(p_tr)
    p_tr.set_defaults(_handler=handle_transcribe)

    p_sfx = subparsers.add_parser(
        "sfx",
        help="Regenerar los 15 efectos de sonido WAV y 6 camas musicales semilla en assets/",
    )
    p_sfx.add_argument(
        "-f", "--force", action="store_true", help="Sobrescribir archivos existentes"
    )
    p_sfx.set_defaults(_handler=handle_sfx)

    p_beats = subparsers.add_parser(
        "beats",
        help="Analizar BPM, rejilla de beats y onsets de un audio o video (local)",
    )
    p_beats.add_argument("-i", "--input", required=True, help="Ruta al archivo de audio o video")
    p_beats.add_argument("-o", "--output", help="Ruta al archivo beats.json de salida")
    p_beats.set_defaults(_handler=handle_beats)

    p_mix = subparsers.add_parser(
        "mix",
        help="Mezclar voz, música con sidechain ducking y eventos SFX desde un manifiesto JSON (-14 LUFS)",
    )
    p_mix.add_argument(
        "-m",
        "--manifest",
        required=True,
        help="Ruta al archivo JSON de mezcla (ej. audio_mix.json)",
    )
    p_mix.add_argument(
        "-o", "--output", required=True, help="Ruta al archivo WAV maestro de salida"
    )
    p_mix.add_argument("-p", "--project", help="Proyecto opcional para resolver assets en cascada")
    p_mix.add_argument(
        "--duration",
        type=float,
        default=None,
        help="Sobrescribir la duración total definida en el manifiesto (segundos)",
    )
    p_mix.set_defaults(_handler=handle_mix)

    p_an = subparsers.add_parser(
        "analyze",
        help="Análisis forense integral de un video de referencia (probe, WAV, beats, Whisper y hoja de contacto)",
    )
    p_an.add_argument(
        "-i", "--input", required=True, help="Ruta al video de referencia (.mp4/.mov)"
    )
    p_an.add_argument(
        "-o", "--output-dir", required=True, help="Directorio donde guardar el paquete de análisis"
    )
    p_an.add_argument(
        "--max-duration",
        type=float,
        default=None,
        help="Limitar análisis de audio y hoja de contacto a los primeros N segundos",
    )
    p_an.add_argument(
        "--count",
        type=int,
        default=12,
        help="Número de fotogramas en contact_sheet.jpg (defecto: 12)",
    )
    p_an.add_argument(
        "--cols", type=int, default=4, help="Columnas de la hoja de contacto (defecto: 4)"
    )
    p_an.add_argument(
        "--width",
        type=int,
        default=1280,
        help="Ancho en píxeles de contact_sheet.jpg (defecto: 1280)",
    )
    p_an.add_argument(
        "-m",
        "--model",
        default="base",
        choices=list(WHISPER_MODELS),
        help="Modelo Whisper para transcripción",
    )
    p_an.add_argument("-l", "--language", default="es", help="Idioma para Whisper (es, en, auto)")
    p_an.add_argument("--skip-beats", action="store_true", help="Omitir análisis rítmico de beats")
    p_an.add_argument(
        "--skip-transcribe", action="store_true", help="Omitir transcripción con Whisper"
    )
    p_an.add_argument(
        "--skip-sheet", action="store_true", help="Omitir generación de contact_sheet.jpg"
    )
    p_an.set_defaults(_handler=handle_analyze)
