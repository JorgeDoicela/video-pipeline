"""Modelos de línea de tiempo, resolución de cortes y generación de capas HTML para NLE."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from video_pipeline.scenes import load_storyboard


@dataclass(frozen=True)
class TimelineSegment:
    """Segmento temporal (escena o acto) a exportar como clip independiente."""

    index: int
    slug: str
    label: str
    start: float
    end: float

    @property
    def duration(self) -> float:
        return max(0.0, round(self.end - self.start, 4))


@dataclass(frozen=True)
class ExportedClip:
    """Clip de video exportado en disco y vinculado a un segmento temporal."""

    segment: TimelineSegment
    video_path: Path
    overlay_path: Path | None = None


@dataclass(frozen=True)
class ExportedStem:
    """Pista de audio WAV independiente (stem) exportada en 02_audio_stems/."""

    kind: str  # "voz" | "musica" | "sfx" | "master"
    label: str
    path: Path
    duration: float


@dataclass(frozen=True)
class NleExportResult:
    """Resultado completo de la exportación NLE."""

    export_dir: Path
    fcpxml_path: Path
    manifest_path: Path
    clips: list[ExportedClip]
    stems: list[ExportedStem]
    subtitles: list[Path]
    width: int
    height: int
    fps: int
    total_duration: float


def _sanitize_slug(raw: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_\-]+", "_", raw.strip().lower())
    slug = re.sub(r"_+", "_", slug).strip("_")
    return slug or "escena"


def read_composition_meta(html_path: Path) -> tuple[int, int, float]:
    """Extrae (width, height, duration) desde el nodo raíz data-composition-id de index.html."""
    content = html_path.read_text(encoding="utf-8")
    root_match = re.search(r'<div\b[^>]*\bdata-composition-id="main"[^>]*>', content)
    scope = root_match.group(0) if root_match else content
    w_m = re.search(r'data-width="(\d+)"', scope)
    h_m = re.search(r'data-height="(\d+)"', scope)
    d_m = re.search(r'data-duration="([0-9.]+)"', scope)
    width = int(w_m.group(1)) if w_m else 1920
    height = int(h_m.group(1)) if h_m else 1080
    duration = float(d_m.group(1)) if d_m else 10.0
    return width, height, duration


def parse_cuts_argument(raw_cuts: str | None, total_duration: float) -> list[TimelineSegment]:
    """
    Convierte una lista de marcas temporales (ej. '0,3.7,7.5,11.4') en segmentos contiguos
    hasta total_duration.
    """
    if not raw_cuts or not raw_cuts.strip():
        return []
    points: list[float] = []
    for token in raw_cuts.split(","):
        cleaned = token.strip()
        if not cleaned:
            continue
        val = float(cleaned)
        if val < 0 or val > total_duration + 0.05:
            raise ValueError(
                f"Corte '{val}s' fuera del rango de la composición (0..{total_duration:.2f}s)."
            )
        points.append(min(val, total_duration))

    if not points:
        return []
    points = sorted(set(points))
    if points[0] > 0.02:
        points.insert(0, 0.0)
    if total_duration - points[-1] > 0.05:
        points.append(total_duration)

    segments: list[TimelineSegment] = []
    for idx, (s, e) in enumerate(zip(points, points[1:], strict=False), start=1):
        if e - s < 0.05:
            continue
        segments.append(
            TimelineSegment(
                index=idx,
                slug=f"acto_{idx:02d}",
                label=f"Acto {idx:02d}",
                start=round(s, 3),
                end=round(e, 3),
            )
        )
    return segments


def resolve_timeline_segments(
    project_dir: Path,
    total_duration: float,
    raw_cuts: str | None = None,
) -> list[TimelineSegment]:
    """
    Determina los segmentos de corte del proyecto con precedencia:
      1. --cuts explícitos por CLI
      2. Escenas declaradas en storyboard.json
      3. Segmento único completo (0.0 -> total_duration)
    """
    if raw_cuts:
        segs = parse_cuts_argument(raw_cuts, total_duration)
        if segs:
            return segs

    sb_path = project_dir / "storyboard.json"
    if sb_path.is_file():
        sb = load_storyboard(sb_path)
        if sb.scenes:
            segments: list[TimelineSegment] = []
            for idx, sc in enumerate(sb.scenes, start=1):
                s = max(0.0, min(sc.start, total_duration))
                e = max(s, min(sc.end, total_duration))
                if e - s < 0.05:
                    continue
                label = sc.headline or sc.badge or sc.id
                segments.append(
                    TimelineSegment(
                        index=idx,
                        slug=_sanitize_slug(sc.id),
                        label=label,
                        start=round(s, 3),
                        end=round(e, 3),
                    )
                )
            if segments:
                return segments

    return [
        TimelineSegment(
            index=1,
            slug="escena_completa",
            label="Composición Completa",
            start=0.0,
            end=round(total_duration, 3),
        )
    ]


def build_layer_html(original_html: str, layer: str) -> str:
    """
    Construye una variante HTML no destructiva para renderizar capas separadas:
      - 'bg'      : Solo fondo atmosférico, WebGL 3D y video base (oculta textos/escenas/subtítulos).
      - 'overlay' : Solo tipografía, tarjetas, HUD y subtítulos sobre fondo 100% transparente.
    """
    if layer == "bg":
        inject_css = """
      /* @nle-layer:bg */
      .act, #scenes-stage, #caption-zone, #captions-container, #brand-bar,
      #progress-bar, #timeline-bar, #header, .lower-third, #main-card, #card, .panel {
        visibility: hidden !important;
        opacity: 0 !important;
      }
"""
    elif layer == "overlay":
        inject_css = """
      /* @nle-layer:overlay */
      html, body, #root, #main, [data-composition-id] {
        background: transparent !important;
        background-image: none !important;
      }
      video, #bg-video, #video-layer, .video-bg, #webgl-canvas, #orb-p, #orb-s, .bg-orb,
      #atmo-warm, #atmo-glow, #atmo-vignette, .atmosphere-bg, #atmosphere-rays, #atmosphere-grid {
        visibility: hidden !important;
        opacity: 0 !important;
      }
"""
    else:
        raise ValueError(f"Capa NLE inválida: '{layer}'. Use 'bg' o 'overlay'.")

    if "</style>" in original_html:
        return original_html.replace("</style>", f"{inject_css}    </style>", 1)
    return original_html.replace("</head>", f"  <style>{inject_css}</style>\n  </head>", 1)
