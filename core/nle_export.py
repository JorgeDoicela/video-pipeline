#!/usr/bin/env python3
"""Fachada de transición hacia `video_pipeline.export` (Fase 5)."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
for _candidate in (_ROOT / "src", _ROOT):
    if _candidate.is_dir() and str(_candidate) not in sys.path:
        sys.path.insert(0, str(_candidate))

from video_pipeline.domain.runtime import ensure_local_venv, ensure_repo_root_on_path  # noqa: E402
from video_pipeline.export import (  # noqa: E402, F401
    ExportedClip,
    ExportedStem,
    NleExportResult,
    TimelineSegment,
    _cut_video_segment,
    _export_audio_stems,
    _has_audio_stream,
    _resolve_pnpm_bin,
    _run_ffmpeg,
    build_fcpxml,
    build_layer_html,
    export_nle_package,
    parse_cuts_argument,
    read_composition_meta,
    resolve_timeline_segments,
)

ensure_repo_root_on_path()


def register_nle_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("project", help="Nombre o ruta del proyecto a exportar")
    parser.add_argument(
        "-o", "--output", help="Directorio destino (defecto: <proyecto>/export_nle)"
    )
    parser.add_argument(
        "--cuts",
        help="Marcas de corte manuales en segundos separadas por coma (ej. 0,3.7,7.5,11.4)",
    )
    parser.add_argument(
        "--split-layers",
        action="store_true",
        help="Renderizar por separado fondo/3D (.mp4) y overlay tipografía/HUD con canal alfa",
    )
    parser.add_argument(
        "--alpha-format",
        default="mov",
        choices=["mov", "webm"],
        help="Formato de la capa transparente con --split-layers (mov=ProRes 4444, webm=VP9 alfa)",
    )
    parser.add_argument("--fps", type=int, default=30, help="Frame rate del timeline (defecto: 30)")
    parser.add_argument(
        "--rerender",
        action="store_true",
        help="Forzar re-renderizado del MP4 base aunque ya exista en el proyecto",
    )


def main() -> None:
    ensure_local_venv()
    parser = argparse.ArgumentParser(
        description="Exportar paquete NLE editable (clips por escena, capas alfa, stems WAV y FCPXML)"
    )
    register_nle_arguments(parser)
    args = parser.parse_args()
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


if __name__ == "__main__":
    main()
