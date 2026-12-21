"""Subcomando CLI `shots` (producción multi-plano declarativa: biblia + planos + música)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from video_pipeline.audio.mix import mix_storyboard_audio
from video_pipeline.domain.runtime import resolve_project_dir
from video_pipeline.scenes import (
    attach_audio_track_to_html,
    extract_sfx_events,
    inject_storyboard_into_html,
    load_storyboard,
)
from video_pipeline.scenes.compiler import extract_video_clip_audio_segments
from video_pipeline.shots import (
    build_seed_shotlist,
    compile_shotlist_to_storyboard,
    inspect_shotlist_status,
    load_shotlist,
    run_shotlist,
    validate_shotlist,
)


def _resolve_spec_path(project_dir: Path, spec_arg: str | None) -> Path:
    return Path(spec_arg) if spec_arg else project_dir / "shots.json"


def _handle_init(args: argparse.Namespace) -> None:
    p_dir = resolve_project_dir(args.project)
    dest = _resolve_spec_path(p_dir, args.spec)
    if dest.exists() and not args.force:
        raise FileExistsError(f"Ya existe '{dest}'. Usa --force para sobrescribirlo.")
    dest.parent.mkdir(parents=True, exist_ok=True)
    seed = build_seed_shotlist(preset=args.preset, title=args.title or p_dir.name)
    dest.write_text(json.dumps(seed, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[Shots] Manifiesto semilla ({args.preset}) creado -> {dest}")


def _handle_validate(args: argparse.Namespace) -> None:
    p_dir = resolve_project_dir(args.project)
    spec_path = _resolve_spec_path(p_dir, args.spec)
    spec = load_shotlist(spec_path)
    errors = validate_shotlist(spec)
    if errors:
        for err in errors:
            print(f"ERROR {err}", file=sys.stderr)
        print(f"Shotlist inválido: {len(errors)} error(es).", file=sys.stderr)
        sys.exit(1)
    print(
        f"Shotlist válido: {spec_path} "
        f"({len(spec.bible)} bible, {len(spec.shots)} planos, duración estimada {sum(s.playback_duration for s in spec.shots):.2f}s)."
    )


def _handle_status(args: argparse.Namespace) -> None:
    p_dir = resolve_project_dir(args.project)
    spec_path = _resolve_spec_path(p_dir, args.spec)
    spec = load_shotlist(spec_path)
    status = inspect_shotlist_status(p_dir, spec)
    if getattr(args, "as_json", False):
        print(json.dumps(status, indent=2, ensure_ascii=False))
        return
    print(f"=== SHOTLIST STATUS: {status['title']} ===")
    for item in status["bible"]:
        print(f"  [BIBLE:{item['status']:7}] {item['id']} ({item['kind']})")
    for item in status["shots"]:
        print(
            f"  [SHOT :{item['status']:7}] {item['id']} "
            f"({item['duration']}s -> timeline {item['playback_duration']:.2f}s)"
        )
    if status["music"]:
        m = status["music"]
        print(f"  [MUSIC:{m['status']:7}] {m['slug']}")


def _compile_project_html_and_audio(p_dir: Path, sb_path: Path, *, mix_audio: bool) -> None:
    html_path = p_dir / "index.html"
    if not html_path.is_file():
        return
    sb = load_storyboard(sb_path)
    inject_storyboard_into_html(html_path, sb)
    print(f"[Shots] Storyboard compilado en {html_path} ({len(sb.scenes)} escenas)")
    if mix_audio or sb.clip_audio:
        events = extract_sfx_events(sb, include_sub_events=True)
        clip_segs = extract_video_clip_audio_segments(p_dir, sb) if sb.clip_audio else None
        mixed_wav = mix_storyboard_audio(
            project_dir=p_dir,
            events=events,
            total_duration=sb.duration,
            music_path=sb.music,
            music_volume=sb.music_volume if sb.music_volume is not None else 0.40,
            clip_audio_segments=clip_segs,
            target_lufs=-14.0 if clip_segs else None,
        )
        attach_audio_track_to_html(html_path, mixed_wav.name, sb.duration)


def _handle_compile(args: argparse.Namespace) -> None:
    p_dir = resolve_project_dir(args.project)
    spec_path = _resolve_spec_path(p_dir, args.spec)
    spec = load_shotlist(spec_path)
    errors = validate_shotlist(spec)
    if errors:
        raise ValueError("Shotlist inválido:\n- " + "\n- ".join(errors))
    sb_path = compile_shotlist_to_storyboard(p_dir, spec)
    print(f"[Shots] Storyboard generado -> {sb_path}")
    if args.build_html:
        _compile_project_html_and_audio(p_dir, sb_path, mix_audio=bool(args.mix_audio))


def _handle_run(args: argparse.Namespace) -> None:
    p_dir = resolve_project_dir(args.project)
    spec_path = _resolve_spec_path(p_dir, args.spec)
    spec = load_shotlist(spec_path)
    only_set = (
        {tok.strip() for tok in str(args.only).split(",") if tok.strip()} if args.only else None
    )
    summary = run_shotlist(
        p_dir,
        spec,
        only=only_set,
        quality=args.quality,
        force=bool(args.force),
        dry_run=bool(args.dry_run),
        compile_storyboard=not bool(args.no_storyboard),
    )
    for act in summary.actions:
        print(f"  - {act}")
    print(
        f"[Shots] Completado (dry_run={summary.dry_run}): "
        f"bible +{len(summary.bible_generated)}/{len(summary.bible_reused)} reusados, "
        f"shots +{len(summary.shots_generated)}/{len(summary.shots_reused)} reusados."
    )
    if args.compile and not summary.dry_run and summary.storyboard_path is not None:
        _compile_project_html_and_audio(p_dir, summary.storyboard_path, mix_audio=True)


def register(subparsers: argparse._SubParsersAction) -> None:
    p_shots = subparsers.add_parser(
        "shots",
        help="Orquestador declarativo multi-plano (biblia visual + planos encadenados + música + storyboard)",
    )
    sub = p_shots.add_subparsers(dest="shots_action", required=True)

    p_init = sub.add_parser("init", help="Crear manifiesto shots.json semilla en el proyecto")
    p_init.add_argument("project", help="Ruta o nombre del proyecto")
    p_init.add_argument("--preset", choices=["anime_duel", "cinema_trailer"], default="anime_duel")
    p_init.add_argument("--title", help="Título de la producción")
    p_init.add_argument("--spec", help="Ruta destino del archivo JSON (defecto: shots.json)")
    p_init.add_argument("--force", action="store_true", help="Sobrescribir si ya existe")
    p_init.set_defaults(_handler=_handle_init)

    p_val = sub.add_parser("validate", help="Validar esquema, dependencias y límites Omni")
    p_val.add_argument("project", help="Ruta o nombre del proyecto")
    p_val.add_argument("--spec", help="Ruta a shots.json")
    p_val.set_defaults(_handler=_handle_validate)

    p_st = sub.add_parser("status", help="Mostrar estado READY/PENDING de biblia, planos y música")
    p_st.add_argument("project", help="Ruta o nombre del proyecto")
    p_st.add_argument("--spec", help="Ruta a shots.json")
    p_st.add_argument(
        "--json", dest="as_json", action="store_true", help="Salida JSON estructurada"
    )
    p_st.set_defaults(_handler=_handle_status)

    p_cmp = sub.add_parser(
        "compile", help="Compilar shots.json a storyboard.json (y opcionalmente HTML/audio)"
    )
    p_cmp.add_argument("project", help="Ruta o nombre del proyecto")
    p_cmp.add_argument("--spec", help="Ruta a shots.json")
    p_cmp.add_argument("--build-html", action="store_true", help="Inyectar también en index.html")
    p_cmp.add_argument(
        "--mix-audio",
        action="store_true",
        help="Mezclar también clip audio + música en audio_mix.wav",
    )
    p_cmp.set_defaults(_handler=_handle_compile)

    p_run = sub.add_parser("run", help="Ejecutar biblia -> planos -> música -> storyboard.json")
    p_run.add_argument("project", help="Ruta o nombre del proyecto")
    p_run.add_argument("--spec", help="Ruta a shots.json")
    p_run.add_argument("--only", help="Lista separada por comas de IDs a generar/re-rollear")
    p_run.add_argument("--quality", choices=["draft", "prod"], help="Sobrescribir calidad")
    p_run.add_argument(
        "--force", action="store_true", help="Forzar regeneración ignorando archivos y caché"
    )
    p_run.add_argument("--dry-run", action="store_true", help="Mostrar plan sin llamar a la API")
    p_run.add_argument("--no-storyboard", action="store_true", help="No escribir storyboard.json")
    p_run.add_argument(
        "--compile", action="store_true", help="Compilar también index.html y audio_mix.wav"
    )
    p_run.set_defaults(_handler=_handle_run)
