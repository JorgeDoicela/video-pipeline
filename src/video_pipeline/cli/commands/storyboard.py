"""Subcomando CLI `storyboard` (compilación multi-escena y mezcla SFX/música)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from video_pipeline.audio.beats import analyze_audio_rhythm
from video_pipeline.audio.mix import mix_storyboard_audio
from video_pipeline.audio.sfx import resolve_music_source
from video_pipeline.domain.runtime import resolve_project_dir
from video_pipeline.scenes import (
    attach_audio_track_to_html,
    extract_sfx_events,
    inject_storyboard_into_html,
    load_storyboard,
    snap_storyboard_to_beats,
    validate_storyboard_file,
)


def handle_storyboard(args: argparse.Namespace) -> None:
    p_dir = resolve_project_dir(args.project)
    spec_path = Path(args.spec) if args.spec else p_dir / "storyboard.json"
    if args.validate:
        report = validate_storyboard_file(spec_path, project_dir=p_dir)
        for warn in report.warnings:
            scope = f"[{warn.scene_id}] " if warn.scene_id else ""
            print(f"WARN {scope}{warn.field}: {warn.message}")
        for err in report.errors:
            scope = f"[{err.scene_id}] " if err.scene_id else ""
            print(f"ERROR {scope}{err.field}: {err.message}", file=sys.stderr)
        if not report.valid:
            print(
                f"Storyboard inválido: {len(report.errors)} error(es), {len(report.warnings)} advertencia(s).",
                file=sys.stderr,
            )
            sys.exit(1)
        print(f"Storyboard válido: {spec_path} (0 errores, {len(report.warnings)} advertencia(s)).")
        return

    html_path = p_dir / "index.html"
    sb = load_storyboard(spec_path)
    transcript_file = p_dir / "transcript.json"
    if transcript_file.is_file() and any(s.cue_word for s in sb.scenes):
        from video_pipeline.captions.sync import load_transcript
        from video_pipeline.scenes.compiler import align_storyboard_to_transcript

        transcript = load_transcript(transcript_file)
        transcript_dur = float(transcript.get("duration") or 0.0)
        sb = align_storyboard_to_transcript(
            sb,
            transcript,
            total_duration=max(sb.duration, transcript_dur) if transcript_dur > 0 else None,
        )
    if args.snap_to_beats:
        beat_source = resolve_music_source(args.music or sb.music, project_dir=p_dir)
        if beat_source is None and args.audio and Path(args.audio).is_file():
            beat_source = Path(args.audio)
        if beat_source is not None and beat_source.is_file():
            analysis = analyze_audio_rhythm(beat_source)
            sb = snap_storyboard_to_beats(sb, analysis.beats, max_shift=args.beats_max_shift)
            print(
                f"[Storyboard] Cortes ajustados a beats ({beat_source.name}, "
                f"BPM={analysis.bpm:.1f}, max_shift=±{args.beats_max_shift:.2f}s)"
            )
    inject_storyboard_into_html(
        html_path,
        sb,
        split_compositions=bool(getattr(args, "split_compositions", False)),
    )
    print(f"Storyboard inyectado en {html_path} ({len(sb.scenes)} escenas)")
    if args.mix_sfx or args.mix_clip_audio or sb.clip_audio:
        from video_pipeline.scenes.compiler import extract_video_clip_audio_segments

        events = extract_sfx_events(sb, include_sub_events=True)
        voice_path: Path | None = None
        if args.audio:
            voice_path = Path(args.audio)
        elif sb.audio_src:
            raw_voice = Path(sb.audio_src)
            if raw_voice.is_absolute():
                voice_path = raw_voice
            else:
                if ".." in raw_voice.parts:
                    raise ValueError(
                        f"Ruta audio_src inválida (path traversal bloqueado): '{sb.audio_src}'."
                    )
                candidate_voice = (p_dir / raw_voice).resolve()
                if not candidate_voice.is_file():
                    raise FileNotFoundError(
                        f"El archivo audio_src declarado en storyboard.json no existe: '{sb.audio_src}'."
                    )
                voice_path = candidate_voice
        use_voice_polish = bool(args.voice_polish or sb.voice_polish)
        if use_voice_polish and voice_path is None:
            print(
                "[Storyboard][WARN] voice_polish está activo pero no se indicó pista de voz "
                "(--audio ni audio_src en storyboard.json); la mezcla no incluirá voz."
            )
        use_clip_audio = bool(args.mix_clip_audio or sb.clip_audio)
        clip_segs = extract_video_clip_audio_segments(p_dir, sb) if use_clip_audio else None
        eff_music_vol = (
            args.music_volume
            if args.music_volume is not None
            else (sb.music_volume if sb.music_volume is not None else 0.14)
        )
        mixed_wav = mix_storyboard_audio(
            project_dir=p_dir,
            events=events,
            total_duration=sb.duration,
            voice_path=voice_path,
            music_path=args.music or sb.music,
            music_volume=eff_music_vol,
            ambient_bed=args.ambient_bed or sb.ambient_bed,
            voice_polish=use_voice_polish,
            clip_audio_segments=clip_segs,
            target_lufs=-14.0 if clip_segs else None,
        )
        attach_audio_track_to_html(html_path, mixed_wav.name, sb.duration)
        clip_count = len(clip_segs) if clip_segs else 0
        print(
            f"Audio mezclado en {mixed_wav} ({len(events)} eventos SFX, {clip_count} pistas de clip)"
        )


def register(subparsers: argparse._SubParsersAction) -> None:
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
        "--validate",
        action="store_true",
        help="Validar esquema de componentes, props y tiempos sin compilar ni modificar index.html",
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
        "--mix-clip-audio",
        action="store_true",
        help="Extraer y mezclar automáticamente las pistas de audio nativas de los video_clip con música y SFX",
    )
    p_sb.add_argument(
        "--music",
        help="Ruta opcional a pista musical para mezclar con ducking",
    )
    p_sb.add_argument(
        "--music-volume",
        type=float,
        default=None,
        help="Volumen base de pista musical (defecto: storyboard.music_volume o 0.14)",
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
    p_sb.add_argument(
        "--snap-to-beats",
        action="store_true",
        help="Ajustar cortes de escena sin cue_word al beat musical más cercano",
    )
    p_sb.add_argument(
        "--beats-max-shift",
        type=float,
        default=0.35,
        help="Desplazamiento máximo en segundos al ajustar cortes a beats (defecto: 0.35)",
    )
    p_sb.add_argument(
        "--split-compositions",
        action="store_true",
        help="Exportar cada escena en compositions/<id>.html y montarlas con data-composition-src",
    )
    p_sb.set_defaults(_handler=handle_storyboard)
