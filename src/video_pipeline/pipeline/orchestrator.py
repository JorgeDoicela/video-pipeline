"""Orquestador end-to-end del pipeline de producción de video."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
from dataclasses import replace
from pathlib import Path

from video_pipeline.audio.mix import mix_storyboard_audio
from video_pipeline.audio.silence import (
    compute_keep_intervals,
    cut_and_concat,
    detect_silence,
    get_media_duration,
)
from video_pipeline.audio.transcribe import transcribe
from video_pipeline.captions.sync import (
    clear_captions_in_html,
    export_srt,
    export_vtt,
    extract_word_list,
    generate_html_and_gsap,
    group_words,
    inject_into_html,
    load_transcript,
)
from video_pipeline.design.facade import (
    DEFAULT_DESIGN,
    get_design_system,
)
from video_pipeline.domain.history import record_history_event
from video_pipeline.domain.paths import (
    resolve_workspace_root,
    sanitize_channel_path,
)
from video_pipeline.domain.profiles import load_profile, resolve_profile_lut_path
from video_pipeline.domain.runtime import REPO_ROOT
from video_pipeline.pipeline.scaffold import create_project, update_composition_duration
from video_pipeline.scenes import (
    align_storyboard_to_transcript,
    attach_audio_track_to_html,
    build_storyboard_from_transcript,
    extract_scene_color_schemes,
    extract_sfx_events,
    inject_storyboard_into_html,
    load_storyboard,
)


def resolve_pnpm() -> str:
    """Resuelve el ejecutable de pnpm de forma portable entre POSIX y Windows (.cmd/.exe)."""
    pnpm_bin = shutil.which("pnpm")
    if not pnpm_bin:
        raise FileNotFoundError(
            "No se encontró 'pnpm' en PATH. Instala Node.js/pnpm antes de ejecutar HyperFrames."
        )
    return pnpm_bin


def run_command(
    cmd: list[str], check: bool = True, cwd: Path | None = None
) -> subprocess.CompletedProcess:
    """Ejecuta un comando del sistema informando el binario invocado."""
    from video_pipeline.domain.runtime import is_quiet_capture_active

    print(f"[Exec] {' '.join(cmd)}")
    if is_quiet_capture_active():
        result = subprocess.run(
            cmd,
            check=False,
            cwd=str(cwd) if cwd is not None else None,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if result.stdout:
            print(result.stdout, end="")
        if result.stderr:
            print(result.stderr, end="", file=sys.stderr)
        if check and result.returncode != 0:
            raise subprocess.CalledProcessError(
                result.returncode, cmd, output=result.stdout, stderr=result.stderr
            )
        return result
    return subprocess.run(cmd, check=check, cwd=str(cwd) if cwd is not None else None)


AUDIO_EXTENSIONS = {".wav", ".mp3", ".m4a", ".aac", ".ogg", ".flac"}


def produce_pipeline(
    input_media: str,
    project_name: str,
    template: str | None = None,
    design: str | None = None,
    style: str | None = None,
    layout: str | None = None,
    motion: str | None = None,
    caption_style: str | None = None,
    overrides: dict[str, str] | None = None,
    title: str | None = None,
    whisper_model: str | None = None,
    language: str | None = None,
    noise_db: float = -30.0,
    min_silence: float = 0.45,
    auto_render: bool = False,
    force: bool = False,
    storyboard_path: str | None = None,
    auto_storyboard: bool = False,
    whisper_prompt: str | None = None,
    whisper_hotwords: str | None = None,
    replacements: dict[str, str] | None = None,
    script_path: str | Path | None = None,
    music_path: str | None = None,
    music_volume: float | None = None,
    ambient_bed: bool = False,
    voice_polish: bool = False,
    skip_cut_silence: bool = False,
    skip_sfx: bool = False,
    words_per_group: int | None = None,
    profile: str | None = None,
    channel: str | None = None,
    output_dir: str | Path | None = None,
    dated: bool = False,
    device: str = "cpu",
    allow_check_warnings: bool = False,
    dedupe_takes: bool = False,
    color_grade: str | None = None,
    lut_path: str | Path | None = None,
    reframe_aspect: str | None = None,
    reframe_method: str = "skin",
    storyboard_mode: str = "graphics",
) -> Path:
    """Ejecuta la tubería de producción completa de extremo a extremo."""
    start_time = time.time()
    input_path = Path(input_media).resolve()
    if not input_path.exists():
        raise FileNotFoundError(f"El archivo de entrada '{input_path}' no existe.")

    profile_obj = load_profile(profile, workspace_root=output_dir) if profile else None

    effective_template = template or (profile_obj.template if profile_obj else "talking_head_16_9")
    effective_design = design or (profile_obj.design if profile_obj else DEFAULT_DESIGN)
    design_obj = get_design_system(effective_design)
    resolved_style = (
        style
        if style is not None
        else (profile_obj.style if profile_obj and profile_obj.style else design_obj.default_theme)
    )
    resolved_layout = (
        layout if layout is not None else (profile_obj.layout if profile_obj else None)
    )
    resolved_motion = (
        motion if motion is not None else (profile_obj.motion if profile_obj else None)
    )
    resolved_caption_style = (
        caption_style
        if caption_style is not None
        else (
            profile_obj.caption_style
            if profile_obj and profile_obj.caption_style
            else design_obj.default_caption_style
        )
    )
    merged_overrides: dict[str, str] = dict(profile_obj.overrides) if profile_obj else {}
    if overrides:
        merged_overrides.update(overrides)

    merged_replacements: dict[str, str] = dict(profile_obj.replacements) if profile_obj else {}
    if replacements:
        merged_replacements.update(replacements)

    effective_whisper_model = whisper_model or (
        profile_obj.whisper_model if profile_obj else "base"
    )
    effective_language = language or (profile_obj.language if profile_obj else "es")
    effective_prompt = (
        whisper_prompt
        if whisper_prompt is not None
        else (profile_obj.whisper_prompt if profile_obj else None)
    )
    effective_hotwords = (
        whisper_hotwords
        if whisper_hotwords is not None
        else (profile_obj.whisper_hotwords if profile_obj else None)
    )
    effective_music_arg = (
        music_path if music_path is not None else (profile_obj.music if profile_obj else None)
    )
    effective_music_volume = (
        music_volume
        if music_volume is not None
        else (profile_obj.music_volume if profile_obj else 0.14)
    )
    effective_ambient_bed = ambient_bed or (profile_obj.ambient_bed if profile_obj else False)
    effective_voice_polish = voice_polish or (profile_obj.voice_polish if profile_obj else False)
    effective_wpg_arg = (
        words_per_group
        if words_per_group is not None
        else (profile_obj.words_per_group if profile_obj else None)
    )
    effective_channel_raw = (
        channel if channel is not None else (profile_obj.channel if profile_obj else None)
    )
    channel_rel = sanitize_channel_path(effective_channel_raw)
    effective_channel = channel_rel.as_posix() if channel_rel else ""
    workspace_root = resolve_workspace_root(
        output_dir=output_dir,
        profile_output_root=profile_obj.output_root if profile_obj else None,
    )
    effective_color_grade = (
        color_grade
        if color_grade is not None
        else (profile_obj.color_grade if profile_obj else None)
    )
    effective_lut_path: str | Path | None = lut_path
    if effective_lut_path is None and profile_obj and profile_obj.lut:
        effective_lut_path = resolve_profile_lut_path(
            profile_obj.lut, workspace_root=workspace_root
        )

    print("\n" + "=" * 65)
    print(" INICIANDO PIPELINE DE PRODUCCIÓN AUDIOVISUAL PROGRAMÁTICA")
    print("=" * 65)
    print(f"  Archivo de entrada : {input_path}")
    print(f"  Nombre del proyecto: {project_name}")
    if profile_obj:
        print(f"  Perfil de canal    : {profile_obj.slug} ({profile_obj.name})")
    if effective_channel:
        print(f"  Canal / Carpeta    : {effective_channel}")
    print(f"  Workspace raíz     : {workspace_root}")
    print(f"  Plantilla base     : {effective_template}")
    print(f"  Diseño Macro (N1)  : {effective_design}")
    print(f"  Tema Visual  (N2)  : {resolved_style}")
    print(f"  Subtítulos   (N2)  : {resolved_caption_style}")
    if merged_overrides:
        print(f"  Overrides    (N3)  : {merged_overrides}")
    print("=" * 65 + "\n")

    # Respaldar storyboard en memoria antes de create_project(force=True) para no perderlo si vivía en el proyecto
    preserved_storyboard_bytes: bytes | None = None
    if storyboard_path:
        src_sb_pre = Path(storyboard_path).resolve()
        if src_sb_pre.is_file():
            preserved_storyboard_bytes = src_sb_pre.read_bytes()

    # 1. Scaffolding del Proyecto con el Diseño Macro y Variantes Seleccionadas
    print("--> [Paso 1/5] Inicializando estructura y arquitectura de diseño del proyecto...")
    project_dir = create_project(
        name=project_name,
        template=effective_template,
        title=title,
        force=force,
        design=effective_design,
        style=resolved_style,
        layout=resolved_layout,
        motion=resolved_motion,
        caption_style=resolved_caption_style,
        overrides=merged_overrides or None,
        profile=profile,
        channel=effective_channel or None,
        output_dir=workspace_root,
        dated=dated,
        record_history=False,
    )

    # 2. Recorte Algorítmico de Silencios con FFmpeg (u omisión con --no-cut-silence)
    is_audio_only = input_path.suffix.lower() in AUDIO_EXTENSIONS
    if skip_cut_silence:
        cut_video_path = project_dir / f"cut{input_path.suffix.lower()}"
        print(
            "\n--> [Paso 2/5] Preservando pista original sin recorte de silencios (--no-cut-silence)..."
        )
        shutil.copy2(input_path, cut_video_path)
    else:
        cut_video_path = project_dir / ("cut.wav" if is_audio_only else "cut.mp4")
        print("\n--> [Paso 2/5] Analizando pausas y recortando silencios...")
        total_dur = get_media_duration(str(input_path))
        silences = detect_silence(
            str(input_path),
            noise_db=noise_db,
            min_duration=min_silence,
            total_duration=total_dur,
        )
        keep_intervals = compute_keep_intervals(total_dur, silences)
        cut_and_concat(str(input_path), str(cut_video_path), keep_intervals)

    # 2b. Auto-reencuadre inteligente (ej. 16:9 -> 9:16) y corrección de color / LUT en video
    if not is_audio_only and reframe_aspect:
        from video_pipeline.integrations.image.reframe import reframe_video

        tmp_reframe = project_dir / "_cut_reframed.mp4"
        print(
            f"\n--> [Reframe] Reencuadrando video a {reframe_aspect} (method={reframe_method})..."
        )
        try:
            rf_res = reframe_video(
                cut_video_path,
                tmp_reframe,
                target_aspect=reframe_aspect,
                method=reframe_method,
            )
            shutil.move(str(tmp_reframe), str(cut_video_path))
        finally:
            if tmp_reframe.exists():
                tmp_reframe.unlink()
        print(
            f"[Reframe] Crop {rf_res.crop_w}x{rf_res.crop_h} (x={rf_res.crop_x}, focus_x={rf_res.focus_x_norm:.2f})"
        )

    if not is_audio_only and (effective_color_grade or effective_lut_path):
        from video_pipeline.audio.color import apply_color_grade

        tmp_graded = project_dir / "_cut_graded.mp4"
        print(
            f"\n--> [Color] Aplicando gradación (preset={effective_color_grade}, lut={effective_lut_path})..."
        )
        try:
            apply_color_grade(
                cut_video_path,
                tmp_graded,
                preset=effective_color_grade,
                lut_path=effective_lut_path,
            )
            shutil.move(str(tmp_graded), str(cut_video_path))
        finally:
            if tmp_graded.exists():
                tmp_graded.unlink()

    cut_dur = get_media_duration(str(cut_video_path))
    if cut_dur > 0:
        update_composition_duration(project_dir / "index.html", cut_dur)

    # 3. Transcripción con Whisper (Timestamps palabra por palabra)
    transcript_path = project_dir / "transcript.json"
    print(f"\n--> [Paso 3/5] Transcribiendo audio con faster-whisper (device={device})...")
    tr_initial = transcribe(
        audio_path=str(cut_video_path),
        output_path=str(transcript_path),
        model_size=effective_whisper_model,
        language=effective_language,
        device=device,
        initial_prompt=effective_prompt,
        hotwords=effective_hotwords,
        replacements=merged_replacements or None,
        script_path=None if dedupe_takes else script_path,
    )

    if dedupe_takes:
        from video_pipeline.audio.takes import detect_repeated_takes

        dedupe_res = detect_repeated_takes(tr_initial, total_duration=cut_dur)
        if dedupe_res.dropped_takes:
            tmp_deduped = project_dir / f"_cut_deduped{cut_video_path.suffix}"
            try:
                cut_and_concat(str(cut_video_path), str(tmp_deduped), dedupe_res.keep_intervals)
                shutil.move(str(tmp_deduped), str(cut_video_path))
            finally:
                if tmp_deduped.exists():
                    tmp_deduped.unlink()
            cut_dur = get_media_duration(str(cut_video_path))
            if cut_dur > 0:
                update_composition_duration(project_dir / "index.html", cut_dur)
            print(
                f"[Takes] {len(dedupe_res.dropped_takes)} toma(s) repetida(s) eliminada(s) "
                f"({dedupe_res.original_duration:.2f}s -> {cut_dur:.2f}s). Re-transcribiendo corte limpio..."
            )
            transcribe(
                audio_path=str(cut_video_path),
                output_path=str(transcript_path),
                model_size=effective_whisper_model,
                language=effective_language,
                device=device,
                initial_prompt=effective_prompt,
                hotwords=effective_hotwords,
                replacements=merged_replacements or None,
                script_path=script_path,
            )
        else:
            if script_path:
                from video_pipeline.audio.align import align_transcript_to_script, load_script_text

                align_transcript_to_script(tr_initial, load_script_text(script_path))
                transcript_path.write_text(
                    json.dumps(tr_initial, ensure_ascii=False, indent=2), encoding="utf-8"
                )
            print("[Takes] Sin tomas repetidas detectadas; pista preservada.")

    # Pre-resolución de storyboard para heredar ritmo y palabras de énfasis en subtítulos
    effective_sb_path: Path | None = None
    preloaded_sb = None
    if storyboard_path:
        src_sb = Path(storyboard_path).resolve()
        dest_sb = (project_dir / "storyboard.json").resolve()
        if preserved_storyboard_bytes is not None:
            dest_sb.write_bytes(preserved_storyboard_bytes)
            effective_sb_path = dest_sb
        elif src_sb.is_file() and src_sb != dest_sb:
            shutil.copy2(src_sb, dest_sb)
            effective_sb_path = dest_sb
        else:
            effective_sb_path = src_sb
    elif not auto_storyboard and (project_dir / "storyboard.json").exists():
        effective_sb_path = project_dir / "storyboard.json"
    if effective_sb_path is not None and effective_sb_path.exists():
        preloaded_sb = load_storyboard(effective_sb_path)

    # 4. Sincronización e Inyección de Subtítulos Cinéticos
    print("\n--> [Paso 4/5] Generando e inyectando subtítulos cinéticos en HTML/GSAP...")
    transcript_data = load_transcript(transcript_path)
    words = extract_word_list(transcript_data)

    # Pre-alinear storyboard con la transcripción antes de los subtítulos para que
    # `extract_scene_color_schemes` reciba los intervalos exactos resueltos por `cue_word`.
    aligned_sb = None
    if preloaded_sb is not None:
        sb_pre = preloaded_sb
        if profile_obj:
            sb_updates: dict[str, object] = {}
            if not sb_pre.brand and profile_obj.brand:
                sb_updates["brand"] = profile_obj.brand
            if not sb_pre.category and profile_obj.category:
                sb_updates["category"] = profile_obj.category
            if sb_pre.postfx is None and profile_obj.postfx:
                from video_pipeline.scenes.postfx import parse_postfx_spec

                sb_updates["postfx"] = parse_postfx_spec(profile_obj.postfx)
            if sb_updates:
                sb_pre = replace(sb_pre, **sb_updates)
        aligned_sb = align_storyboard_to_transcript(
            sb_pre, transcript_data, total_duration=cut_dur if cut_dur > 0 else None
        )

    effective_wpg = (
        effective_wpg_arg
        if effective_wpg_arg is not None
        else (aligned_sb.words_per_group if aligned_sb and aligned_sb.words_per_group else 6)
    )
    emphasis_words = aligned_sb.emphasis_words if aligned_sb else None
    if words:
        groups = group_words(words, words_per_group=effective_wpg, pause_threshold=0.4)
        export_srt(groups, project_dir / "subtitles.srt")
        export_vtt(groups, project_dir / "subtitles.vtt")
        scene_schemes = extract_scene_color_schemes(aligned_sb) if aligned_sb is not None else None
        html_code, gsap_code = generate_html_and_gsap(
            groups,
            caption_style=resolved_caption_style,
            emphasis_words=emphasis_words,
            scene_schemes=scene_schemes or None,
        )
        inject_into_html(
            project_dir / "index.html",
            html_code,
            gsap_code,
            caption_style=resolved_caption_style,
        )
    else:
        clear_captions_in_html(project_dir / "index.html")
        print(
            "[Captions] No se detectó habla en la pista de audio; subtítulos placeholder limpiados."
        )

    # 4b. Compilación de Storyboard Multi-Escena + Mezcla de Voz y SFX (si aplica)
    if effective_sb_path is None and auto_storyboard:
        from video_pipeline.export.segments import read_composition_meta

        comp_w, comp_h, _ = read_composition_meta(project_dir / "index.html")
        detected_aspect = "16:9" if comp_w >= comp_h else "9:16"
        generated_sb = build_storyboard_from_transcript(
            transcript_data,
            title=title or project_name,
            aspect_ratio=detected_aspect,
            mode=storyboard_mode,
        )
        effective_sb_path = project_dir / "storyboard.json"
        effective_sb_path.write_text(
            json.dumps(generated_sb, indent=2, ensure_ascii=False), encoding="utf-8"
        )
    if effective_sb_path is not None:
        print(f"\n--> [Storyboard] Sincronizando escenas y audio ({effective_sb_path.name})...")
        if aligned_sb is not None:
            sb = aligned_sb
        else:
            sb = load_storyboard(effective_sb_path)
            if profile_obj:
                sb_updates = {}
                if not sb.brand and profile_obj.brand:
                    sb_updates["brand"] = profile_obj.brand
                if not sb.category and profile_obj.category:
                    sb_updates["category"] = profile_obj.category
                if sb.postfx is None and profile_obj.postfx:
                    from video_pipeline.scenes.postfx import parse_postfx_spec

                    sb_updates["postfx"] = parse_postfx_spec(profile_obj.postfx)
                if sb_updates:
                    sb = replace(sb, **sb_updates)
            sb = align_storyboard_to_transcript(
                sb, transcript_data, total_duration=cut_dur if cut_dur > 0 else None
            )
        inject_storyboard_into_html(project_dir / "index.html", sb)
        events = [] if skip_sfx else extract_sfx_events(sb, include_sub_events=True)
        effective_music = effective_music_arg or sb.music
        use_ambient = effective_ambient_bed or sb.ambient_bed
        use_voice_polish = effective_voice_polish or sb.voice_polish
        if not events and not effective_music and not use_ambient and not use_voice_polish:
            print(
                f"[AudioMix] Sin SFX ni cama adicional; vinculando pista limpia -> {cut_video_path.name}"
            )
            attach_audio_track_to_html(project_dir / "index.html", cut_video_path.name, sb.duration)
        else:
            mixed_wav = mix_storyboard_audio(
                project_dir=project_dir,
                events=events,
                total_duration=sb.duration,
                voice_path=cut_video_path,
                music_path=effective_music,
                music_volume=effective_music_volume,
                ambient_bed=use_ambient,
                voice_polish=use_voice_polish,
            )
            attach_audio_track_to_html(project_dir / "index.html", mixed_wav.name, sb.duration)
    else:
        effective_music = effective_music_arg
        use_ambient = effective_ambient_bed
        if not effective_music and not use_ambient and not effective_voice_polish:
            attach_audio_track_to_html(project_dir / "index.html", cut_video_path.name, cut_dur)
        else:
            mixed_wav = mix_storyboard_audio(
                project_dir=project_dir,
                events=[],
                total_duration=cut_dur,
                voice_path=cut_video_path,
                music_path=effective_music,
                music_volume=effective_music_volume,
                ambient_bed=use_ambient,
                voice_polish=effective_voice_polish,
            )
            attach_audio_track_to_html(project_dir / "index.html", mixed_wav.name, cut_dur)

    # 5. Auditoría de Estándares HyperFrames (WCAG AA, Motion, Layout)
    print("\n--> [Paso 5/5] Auditando estándares con hyperframes check...")
    pnpm_bin = resolve_pnpm()
    history_status = "ok"
    try:
        run_command(
            [pnpm_bin, "exec", "hyperframes", "check", str(project_dir.resolve())],
            cwd=REPO_ROOT,
        )
    except subprocess.CalledProcessError:
        if not allow_check_warnings:
            raise
        history_status = "warning"
        print(
            "\nAdvertencia: El linter de HyperFrames reportó observaciones (--allow-check-warnings activo)."
        )

    # 6. Renderizado de Producción (Opcional)
    final_output = (project_dir / f"video_{project_dir.name}.mp4").resolve()
    if auto_render:
        print("\n--> Compilando MP4 final con aceleración GPU...")
        run_command(
            [
                pnpm_bin,
                "exec",
                "hyperframes",
                "render",
                str(project_dir.resolve()),
                "-o",
                str(final_output),
            ],
            cwd=REPO_ROOT,
        )
        print(f"\n[Éxito] Video final exportado a: {final_output.resolve()}")

    record_history_event(
        workspace_root,
        action="produce",
        project_slug=project_dir.name,
        project_dir=project_dir,
        channel=effective_channel,
        profile=profile_obj.slug if profile_obj else None,
        title=title,
        template=effective_template,
        design=effective_design,
        style=resolved_style,
        layout=resolved_layout,
        motion=resolved_motion,
        duration=cut_dur if cut_dur > 0 else None,
        output_video=final_output if auto_render else None,
        status=history_status,
    )

    elapsed = time.time() - start_time
    print("\n" + "=" * 65)
    print(f" PIPELINE COMPLETADO EXITOSAMENTE ({elapsed:.1f} segundos)")
    print("=" * 65)
    print("Directorios y artefactos listos:")
    print(f"  - Escena Web   : {project_dir / 'index.html'}")
    print(
        f"  - Diseño Activo: {effective_design} (tema: {resolved_style}, subtítulos: {resolved_caption_style})"
    )
    print(f"  - Video Cortado: {cut_video_path}")
    print(f"  - Transcripción: {transcript_path}")
    srt_path = project_dir / "subtitles.srt"
    if srt_path.exists():
        print(f"  - Subtítulos   : {srt_path}")
    else:
        print("  - Subtítulos   : (sin habla detectada)")
    if auto_render:
        print(f"  - Archivo Final: {final_output}")
    else:
        print("\nComando para previsualizar:")
        print(f"  pnpm exec hyperframes preview {project_dir}")
        print("Comando para cambiar a otro Diseño Macro o ajustar opciones:")
        print(f"  uv run video-pipeline style {project_dir.name} -d editorial -s paper_warm")
        print("Comando para renderizar MP4:")
        print(f"  pnpm exec hyperframes render {project_dir} -o {final_output}")
    print("=" * 65 + "\n")
    return project_dir
