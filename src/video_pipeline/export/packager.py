"""Orquestador de exportación NLE: clips por escena, capas alfa, stems y timeline.fcpxml."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from video_pipeline.audio import mix as _audio_mix
from video_pipeline.domain.runtime import REPO_ROOT, resolve_project_dir
from video_pipeline.export.fcpxml import _compute_segment_frames, build_fcpxml
from video_pipeline.export.segments import (
    ExportedClip,
    NleExportResult,
    build_layer_html,
    read_composition_meta,
    resolve_timeline_segments,
)
from video_pipeline.export.stems import _cut_video_segment, _export_audio_stems


def _resolve_pnpm_bin() -> str:
    pnpm_bin = shutil.which("pnpm")
    if not pnpm_bin:
        raise FileNotFoundError("No se encontró 'pnpm' en PATH para invocar HyperFrames.")
    return pnpm_bin


def export_nle_package(
    project: str | Path,
    *,
    output_dir: str | Path | None = None,
    cuts: str | None = None,
    split_layers: bool = False,
    alpha_format: str = "mov",
    fps: int = 30,
    rerender: bool = False,
) -> NleExportResult:
    """
    Exporta un proyecto completo como paquete NLE editable (clips por escena, capas alfa
    opcionales, stems de audio WAV, subtítulos SRT/VTT y timeline.fcpxml).
    """
    if alpha_format not in {"mov", "webm"}:
        raise ValueError(
            f"Formato alfa '{alpha_format}' inválido. Use 'mov' (ProRes 4444) o 'webm'."
        )
    if fps <= 0:
        raise ValueError(f"FPS inválido: {fps}. Debe ser un entero positivo.")

    project_dir = resolve_project_dir(project)
    html_path = project_dir / "index.html"
    if not html_path.is_file():
        raise FileNotFoundError(f"No se encontró index.html en '{project_dir}'.")

    width, height, total_duration = read_composition_meta(html_path)
    segments = resolve_timeline_segments(project_dir, total_duration, raw_cuts=cuts)
    ffmpeg_bin = _audio_mix.resolve_ffmpeg()

    export_dir = Path(output_dir).resolve() if output_dir else (project_dir / "export_nle")
    clips_dir = export_dir / "01_video_clips"
    stems_dir = export_dir / "02_audio_stems"
    subs_dir = export_dir / "03_subtitulos"
    for stale_dir in (clips_dir, stems_dir, subs_dir):
        if stale_dir.exists():
            shutil.rmtree(stale_dir)
    clips_dir.mkdir(parents=True, exist_ok=True)
    stems_dir.mkdir(parents=True, exist_ok=True)

    # 1. Obtener o renderizar videos fuente (compuesto único o capas bg + overlay alfa)
    master_bg_video: Path
    master_overlay_video: Path | None = None
    exported_clips: list[ExportedClip] = []
    tmp_bg_html: Path | None = None
    tmp_ov_html: Path | None = None

    try:
        if split_layers:
            pnpm_bin = _resolve_pnpm_bin()
            orig_html = html_path.read_text(encoding="utf-8")
            tmp_bg_html = project_dir / "_nle_bg.html"
            tmp_ov_html = project_dir / "_nle_overlay.html"
            master_bg_video = export_dir / "_master_bg.mp4"
            master_overlay_video = export_dir / f"_master_overlay.{alpha_format}"
            tmp_bg_html.write_text(build_layer_html(orig_html, "bg"), encoding="utf-8")
            tmp_ov_html.write_text(build_layer_html(orig_html, "overlay"), encoding="utf-8")
            print("[NLE] Renderizando capa 1/2: Fondo y 3D limpio...")
            subprocess.run(
                [
                    pnpm_bin,
                    "exec",
                    "hyperframes",
                    "render",
                    str(project_dir.resolve()),
                    "-c",
                    tmp_bg_html.name,
                    "-f",
                    str(fps),
                    "-o",
                    str(master_bg_video.resolve()),
                ],
                check=True,
                cwd=str(REPO_ROOT),
            )
            print(
                f"[NLE] Renderizando capa 2/2: Overlay tipografía/HUD con canal alfa ({alpha_format})..."
            )
            subprocess.run(
                [
                    pnpm_bin,
                    "exec",
                    "hyperframes",
                    "render",
                    str(project_dir.resolve()),
                    "-c",
                    tmp_ov_html.name,
                    "--format",
                    alpha_format,
                    "-f",
                    str(fps),
                    "-o",
                    str(master_overlay_video.resolve()),
                ],
                check=True,
                cwd=str(REPO_ROOT),
            )
        else:
            default_mp4 = project_dir / f"video_{project_dir.name}.mp4"
            if rerender or not default_mp4.is_file():
                pnpm_bin = _resolve_pnpm_bin()
                print(f"[NLE] Renderizando video base -> {default_mp4.name}...")
                subprocess.run(
                    [
                        pnpm_bin,
                        "exec",
                        "hyperframes",
                        "render",
                        str(project_dir.resolve()),
                        "-f",
                        str(fps),
                        "-o",
                        str(default_mp4.resolve()),
                    ],
                    check=True,
                    cwd=str(REPO_ROOT),
                )
            master_bg_video = default_mp4

        # 2. Segmentar clips de video por escena/acto (sin audio incrustado)
        for seg in segments:
            s_fr, dur_fr = _compute_segment_frames(seg, fps)
            suffix = "_bg" if split_layers else ""
            clip_out = clips_dir / f"{seg.index:02d}_{seg.slug}{suffix}.mp4"
            _cut_video_segment(
                ffmpeg_bin, master_bg_video, clip_out, s_fr, dur_fr, fps, alpha=False
            )
            ov_out: Path | None = None
            if split_layers and master_overlay_video is not None:
                ov_out = clips_dir / f"{seg.index:02d}_{seg.slug}_overlay.{alpha_format}"
                _cut_video_segment(
                    ffmpeg_bin, master_overlay_video, ov_out, s_fr, dur_fr, fps, alpha=True
                )
            exported_clips.append(
                ExportedClip(segment=seg, video_path=clip_out, overlay_path=ov_out)
            )
    finally:
        # Limpiar siempre HTMLs y masters temporales en modo split_layers, incluso si falla capa 2 o FFmpeg
        for tmp_html in (tmp_bg_html, tmp_ov_html):
            if tmp_html is not None and tmp_html.exists():
                tmp_html.unlink()
        if split_layers:
            for tmp_master in (
                export_dir / "_master_bg.mp4",
                export_dir / f"_master_overlay.{alpha_format}",
            ):
                if tmp_master.exists():
                    tmp_master.unlink()

    # 3. Exportar stems de audio WAV independientes
    stems = _export_audio_stems(project_dir, stems_dir, total_duration, ffmpeg_bin)

    # 4. Copiar subtítulos SRT/VTT si existen
    subtitles: list[Path] = []
    for sub_name in ("subtitles.srt", "subtitles.vtt"):
        src_sub = project_dir / sub_name
        if src_sub.is_file():
            subs_dir.mkdir(parents=True, exist_ok=True)
            dst_sub = subs_dir / sub_name
            shutil.copy2(src_sub, dst_sub)
            subtitles.append(dst_sub)

    # 5. Generar timeline.fcpxml y manifest.json
    fcpxml_content = build_fcpxml(
        project_name=project_dir.name,
        width=width,
        height=height,
        fps=fps,
        total_duration=total_duration,
        clips=exported_clips,
        stems=stems,
    )
    fcpxml_path = export_dir / "timeline.fcpxml"
    fcpxml_path.write_text(fcpxml_content, encoding="utf-8")

    manifest_data: dict[str, Any] = {
        "project": project_dir.name,
        "resolution": f"{width}x{height}",
        "fps": fps,
        "duration": total_duration,
        "split_layers": split_layers,
        "fcpxml": fcpxml_path.name,
        "clips": [
            {
                "index": c.segment.index,
                "label": c.segment.label,
                "start": c.segment.start,
                "end": c.segment.end,
                "video": str(c.video_path.relative_to(export_dir).as_posix()),
                "overlay": (
                    str(c.overlay_path.relative_to(export_dir).as_posix())
                    if c.overlay_path
                    else None
                ),
            }
            for c in exported_clips
        ],
        "audio_stems": [
            {
                "kind": s.kind,
                "label": s.label,
                "file": str(s.path.relative_to(export_dir).as_posix()),
                "duration": s.duration,
            }
            for s in stems
        ],
        "subtitles": [str(p.relative_to(export_dir).as_posix()) for p in subtitles],
    }
    manifest_path = export_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest_data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print(
        f"[NLE] Paquete editable exportado ({len(exported_clips)} clip(s), "
        f"{len(stems)} stem(s) audio) -> {export_dir}"
    )
    print(
        f"[NLE] Importar en DaVinci Resolve / Premiere: File -> Import -> Timeline -> {fcpxml_path}"
    )

    return NleExportResult(
        export_dir=export_dir,
        fcpxml_path=fcpxml_path,
        manifest_path=manifest_path,
        clips=exported_clips,
        stems=stems,
        subtitles=subtitles,
        width=width,
        height=height,
        fps=fps,
        total_duration=total_duration,
    )
