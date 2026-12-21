"""Ejecutor idempotente de `shots.json`: biblia visual, planos encadenados, música y storyboard."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from video_pipeline.audio.mix import resolve_ffmpeg
from video_pipeline.shots.loader import order_bible_topologically, validate_shotlist
from video_pipeline.shots.models import (
    PREV_LAST_FRAME_TOKEN,
    BibleAssetSpec,
    ShotlistSpec,
    ShotRunSummary,
)


def _find_existing_image(project_dir: Path, slug: str) -> Path | None:
    img_dir = project_dir / "assets" / "images"
    for ext in (".jpg", ".png", ".jpeg", ".webp"):
        cand = img_dir / f"{slug}{ext}"
        if cand.is_file():
            return cand
    return None


def _find_existing_video(project_dir: Path, slug: str) -> Path | None:
    cand = project_dir / "assets" / "videos" / f"{slug}.mp4"
    return cand if cand.is_file() else None


def _find_existing_music(project_dir: Path, slug: str) -> Path | None:
    mus_dir = project_dir / "assets" / "music"
    for ext in (".wav", ".mp3"):
        cand = mus_dir / f"{slug}{ext}"
        if cand.is_file():
            return cand
    return None


def extract_last_frame(video_path: Path, output_image: Path) -> Path:
    """Extrae el último fotograma real de `video_path` vía FFmpeg para continuidad entre planos."""
    if not video_path.is_file():
        raise FileNotFoundError(
            f"No existe el video fuente para extraer último fotograma: '{video_path}'."
        )
    output_image.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg_bin = resolve_ffmpeg()
    cmd = [
        ffmpeg_bin,
        "-hide_banner",
        "-y",
        "-sseof",
        "-0.12",
        "-i",
        str(video_path),
        "-update",
        "1",
        "-frames:v",
        "1",
        str(output_image),
    ]
    res = subprocess.run(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if res.returncode != 0 or not output_image.is_file():
        raise RuntimeError(
            f"Error extrayendo último fotograma de '{video_path.name}': {res.stderr.strip()}"
        )
    return output_image


def _resolve_image_ref(
    ref: str,
    *,
    project_dir: Path,
    bible_paths: dict[str, Path],
) -> Path:
    if ref in bible_paths and bible_paths[ref].is_file():
        return bible_paths[ref]
    p = Path(ref)
    if p.is_absolute() and p.is_file():
        return p
    for cand in (project_dir / ref, project_dir / "assets" / "images" / ref):
        if cand.is_file():
            return cand
    found = _find_existing_image(project_dir, ref)
    if found is not None:
        return found
    raise FileNotFoundError(
        f"No se pudo resolver la imagen de referencia '{ref}' en '{project_dir}'."
    )


def inspect_shotlist_status(project_dir: Path, spec: ShotlistSpec) -> dict[str, Any]:
    """Inspecciona qué assets de biblia, planos y música existen ya en disco."""
    bible_status = []
    for b in spec.bible:
        found = _find_existing_image(project_dir, b.effective_slug)
        bible_status.append(
            {
                "id": b.id,
                "kind": b.kind,
                "status": "READY" if found else "PENDING",
                "path": str(found) if found else None,
            }
        )

    shots_status = []
    for sh in spec.shots:
        found = _find_existing_video(project_dir, sh.effective_slug)
        shots_status.append(
            {
                "id": sh.id,
                "duration": sh.duration,
                "playback_duration": sh.playback_duration,
                "status": "READY" if found else "PENDING",
                "path": str(found) if found else None,
            }
        )

    music_found = _find_existing_music(project_dir, spec.music_slug) if spec.music_prompt else None
    return {
        "title": spec.title,
        "bible": bible_status,
        "shots": shots_status,
        "music": (
            {
                "slug": spec.music_slug,
                "status": "READY" if music_found else "PENDING",
                "path": str(music_found) if music_found else None,
            }
            if spec.music_prompt
            else None
        ),
    }


def compile_shotlist_to_storyboard(
    project_dir: Path,
    spec: ShotlistSpec,
    *,
    output_path: Path | None = None,
) -> Path:
    """Compila un `ShotlistSpec` en `storyboard.json` listo para `video-pipeline storyboard`."""
    scenes_list: list[dict[str, Any]] = []
    cursor = 0.0
    for sh in spec.shots:
        dur = sh.playback_duration
        end_t = round(cursor + dur, 3)
        props: dict[str, Any] = {
            "src": f"{sh.effective_slug}.mp4",
            "layout_mode": "full",
            "muted": True,
            "ken_burns": sh.ken_burns,
        }
        if sh.clip_start is not None:
            props["clip_start"] = sh.clip_start
        if sh.clip_end is not None:
            props["clip_end"] = sh.clip_end
        if abs(sh.speed - 1.0) > 0.01:
            props["speed"] = sh.speed
        if abs(sh.audio_volume - 1.0) > 0.01:
            props["audio_volume"] = sh.audio_volume
        if sh.object_position:
            props["object_position"] = sh.object_position
        if sh.impact_frames:
            props["impact_frames"] = list(sh.impact_frames)
        if sh.camera_shakes:
            props["camera_shakes"] = list(sh.camera_shakes)

        scenes_list.append(
            {
                "id": sh.id,
                "start": round(cursor, 3),
                "end": end_t,
                "headline": "",
                "component": "video_clip",
                "transition": sh.transition,
                "sfx": "none",
                "props": props,
            }
        )
        cursor = end_t

    sb_payload: dict[str, Any] = {
        "title": spec.title,
        "duration": round(cursor, 3),
        "aspect_ratio": spec.aspect_ratio,
        "presentation": "full_bleed",
        "atmosphere": "clean",
        "camera_motion": False,
        "film_grain": False,
        "clip_audio": spec.clip_audio,
        "clip_audio_volume": spec.clip_audio_volume,
        "music_volume": spec.music_volume,
        "scenes": scenes_list,
    }
    if spec.music_prompt:
        music_found = _find_existing_music(project_dir, spec.music_slug)
        sb_payload["music"] = music_found.name if music_found else f"{spec.music_slug}.wav"
    if spec.postfx:
        sb_payload["postfx"] = spec.postfx

    dest = output_path or (project_dir / "storyboard.json")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(sb_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return dest


def run_shotlist(
    project_dir: Path,
    spec: ShotlistSpec,
    *,
    only: set[str] | None = None,
    quality: str | None = None,
    force: bool = False,
    dry_run: bool = False,
    compile_storyboard: bool = True,
) -> ShotRunSummary:
    """
    Ejecuta el pipeline completo de `shots.json`:
      1. Genera assets de la biblia en orden topológico (`gemini-nano-banana-2.1`).
      2. Genera planos de video en orden (`gemini-omni-1.2-flash`), extrayendo
         automáticamente el último fotograma del plano previo cuando `first_frame='prev_last_frame'`.
      3. Genera música original (`lyria-3.5`) si `music_prompt` está declarado.
      4. Compila `storyboard.json` listo para `video-pipeline storyboard --mix-sfx --mix-clip-audio`.
    """
    errors = validate_shotlist(spec)
    if errors:
        raise ValueError("Shotlist inválido:\n- " + "\n- ".join(errors))

    from video_pipeline.integrations.genai import (
        generate_genai_image,
        generate_genai_music,
        generate_genai_video,
        resolve_quality_preset,
    )

    eff_quality = (quality or spec.quality or "prod").strip().lower()
    img_preset = resolve_quality_preset("image", quality=eff_quality)
    vid_preset = resolve_quality_preset("video", quality=eff_quality)
    mus_preset = resolve_quality_preset("music", quality=eff_quality)
    ordered_bible: list[BibleAssetSpec] = order_bible_topologically(spec.bible)

    bible_paths: dict[str, Path] = {}
    bible_generated: list[str] = []
    bible_reused: list[str] = []
    shots_generated: list[str] = []
    shots_reused: list[str] = []
    actions: list[str] = []

    # 1. Biblia visual
    for b in ordered_bible:
        existing = _find_existing_image(project_dir, b.effective_slug)
        should_run = only is None or b.id in only
        if existing is not None and (not force or not should_run):
            bible_paths[b.id] = existing
            bible_reused.append(b.id)
            actions.append(f"REUSE bible:{b.id} ({existing.name})")
            continue
        if not should_run:
            actions.append(f"SKIP bible:{b.id} (fuera de --only)")
            continue
        eff_img_size = img_preset["image_size"] if eff_quality == "draft" else b.size
        if dry_run:
            actions.append(
                f"PLAN bible:{b.id} ({img_preset['model']}, {b.aspect_ratio}, {eff_img_size})"
            )
            bible_paths[b.id] = project_dir / "assets" / "images" / f"{b.effective_slug}.jpg"
            continue

        ref_paths = [
            _resolve_image_ref(r, project_dir=project_dir, bible_paths=bible_paths) for r in b.refs
        ]
        res = generate_genai_image(
            b.prompt,
            reference_images=ref_paths or None,
            model=img_preset["model"],
            aspect_ratio=b.aspect_ratio,
            image_size=eff_img_size,
            project=project_dir,
            slug=b.effective_slug,
        )
        bible_paths[b.id] = res.output_path
        bible_generated.append(b.id)
        actions.append(f"GEN bible:{b.id} -> {res.output_path.name}")

    # 2. Planos de video
    shot_paths: dict[str, Path] = {}
    prev_video_path: Path | None = None
    for sh in spec.shots:
        existing = _find_existing_video(project_dir, sh.effective_slug)
        should_run = only is None or sh.id in only
        if existing is not None and (not force or not should_run):
            shot_paths[sh.id] = existing
            prev_video_path = existing
            shots_reused.append(sh.id)
            actions.append(f"REUSE shot:{sh.id} ({existing.name})")
            continue
        if not should_run:
            actions.append(f"SKIP shot:{sh.id} (fuera de --only)")
            continue

        sh_ar = sh.aspect_ratio or spec.aspect_ratio
        sh_res = (
            vid_preset["resolution"]
            if eff_quality == "draft"
            else (sh.resolution or spec.resolution)
        )
        if dry_run:
            actions.append(
                f"PLAN shot:{sh.id} ({vid_preset['model']}, {sh_ar}, {sh_res}, {sh.duration}s)"
            )
            fake_path = project_dir / "assets" / "videos" / f"{sh.effective_slug}.mp4"
            shot_paths[sh.id] = fake_path
            prev_video_path = fake_path
            continue

        first_frame_path: Path | None = None
        if sh.first_frame == PREV_LAST_FRAME_TOKEN:
            if prev_video_path is None or not prev_video_path.is_file():
                raise FileNotFoundError(
                    f"shot '{sh.id}' requiere 'prev_last_frame', pero el plano anterior no existe en disco."
                )
            extracted = project_dir / "assets" / "images" / f"_last_{prev_video_path.stem}.png"
            first_frame_path = extract_last_frame(prev_video_path, extracted)
        elif sh.first_frame:
            first_frame_path = _resolve_image_ref(
                sh.first_frame, project_dir=project_dir, bible_paths=bible_paths
            )

        last_frame_path: Path | None = (
            _resolve_image_ref(sh.last_frame, project_dir=project_dir, bible_paths=bible_paths)
            if sh.last_frame
            else None
        )
        ref_paths = [
            _resolve_image_ref(r, project_dir=project_dir, bible_paths=bible_paths) for r in sh.refs
        ]
        extend_path = shot_paths.get(sh.extend_from) if sh.extend_from else None

        res = generate_genai_video(
            sh.prompt,
            model=vid_preset["model"],
            aspect_ratio=sh_ar,
            duration=sh.duration,
            resolution=sh_res,
            first_frame=first_frame_path,
            last_frame=last_frame_path,
            reference_images=ref_paths or None,
            extend_video=extend_path,
            task="extend" if extend_path else None,
            hyperframes_ready=True,
            keep_output_audio=sh.keep_audio,
            project=project_dir,
            slug=sh.effective_slug,
        )
        shot_paths[sh.id] = res.output_path
        prev_video_path = res.output_path
        shots_generated.append(sh.id)
        actions.append(f"GEN shot:{sh.id} -> {res.output_path.name}")

    # 3. Música original
    music_generated = False
    music_reused = False
    if spec.music_prompt:
        existing_music = _find_existing_music(project_dir, spec.music_slug)
        should_run_music = only is None or "music" in only or spec.music_slug in only
        if existing_music is not None and (not force or not should_run_music):
            music_reused = True
            actions.append(f"REUSE music:{spec.music_slug} ({existing_music.name})")
        elif should_run_music:
            if dry_run:
                actions.append(f"PLAN music:{spec.music_slug} ({mus_preset['model']})")
            else:
                res_m = generate_genai_music(
                    spec.music_prompt,
                    model=mus_preset["model"],
                    normalize_wav=True,
                    project=project_dir,
                    slug=spec.music_slug,
                )
                music_generated = True
                actions.append(f"GEN music:{spec.music_slug} -> {res_m.output_path.name}")

    # 4. Compilar storyboard.json
    storyboard_path: Path | None = None
    if compile_storyboard and not dry_run:
        storyboard_path = compile_shotlist_to_storyboard(project_dir, spec)
        actions.append(f"COMPILE storyboard -> {storyboard_path.name}")

    return ShotRunSummary(
        dry_run=dry_run,
        bible_generated=tuple(bible_generated),
        bible_reused=tuple(bible_reused),
        shots_generated=tuple(shots_generated),
        shots_reused=tuple(shots_reused),
        music_generated=music_generated,
        music_reused=music_reused,
        storyboard_path=storyboard_path,
        actions=tuple(actions),
    )
