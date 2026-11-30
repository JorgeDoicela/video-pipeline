"""Descarga de mapas Natural Earth GeoJSON CC0 y compilador a SVG radar."""

from __future__ import annotations

import json
import urllib.error
from pathlib import Path
from typing import Any

from video_pipeline.domain.paths import resolve_asset_write_dir
from video_pipeline.domain.runtime import REPO_ROOT as _REPO_ROOT
from video_pipeline.integrations.assets import _http
from video_pipeline.integrations.assets._http import _sanitize_slug

NATURAL_EARTH_110M_URL = (
    "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/"
    "master/geojson/ne_110m_admin_0_countries.geojson"
)


def _extract_polygons(geometry: dict[str, Any]) -> list[list[list[tuple[float, float]]]]:
    """Convierte geometrías GeoJSON Polygon o MultiPolygon en listas de anillos [(lon, lat), ...]."""
    g_type = geometry.get("type")
    coords = geometry.get("coordinates", [])
    polygons: list[list[list[tuple[float, float]]]] = []
    if g_type == "Polygon":
        poly = [[(float(pt[0]), float(pt[1])) for pt in ring] for ring in coords if len(ring) >= 3]
        if poly:
            polygons.append(poly)
    elif g_type == "MultiPolygon":
        for raw_poly in coords:
            poly = [
                [(float(pt[0]), float(pt[1])) for pt in ring] for ring in raw_poly if len(ring) >= 3
            ]
            if poly:
                polygons.append(poly)
    return polygons


def _match_feature(feature: dict[str, Any], query: str) -> bool:
    props = feature.get("properties") or {}
    q = query.strip().lower()
    candidates = [
        str(props.get("ISO_A3", "")),
        str(props.get("ISO_A2", "")),
        str(props.get("ADM0_A3", "")),
        str(props.get("NAME", "")),
        str(props.get("NAME_LONG", "")),
        str(props.get("ADMIN", "")),
        str(props.get("SOVEREIGNT", "")),
        str(props.get("CONTINENT", "")),
        str(props.get("REGION_UN", "")),
        str(props.get("SUBREGION", "")),
    ]
    for cand in candidates:
        c_low = cand.strip().lower()
        if c_low and (c_low == q or (len(q) >= 4 and q in c_low)):
            return True
    return False


def compile_geojson_to_radar_svg(
    geojson_data: dict[str, Any],
    primary_queries: list[str],
    context_queries: list[str] | None = None,
    view_width: int = 880,
    view_height: int = 680,
    padding: int = 85,
) -> str:
    """
    Proyecta polígonos reales GeoJSON (Natural Earth CC0) al sistema de coordenadas
    viewBox="0 0 880 680" de radar_map aplicando los tokens CSS del sistema.
    """
    features = geojson_data.get("features") or []
    primary_polys: list[list[list[tuple[float, float]]]] = []
    context_polys: list[list[list[tuple[float, float]]]] = []

    ctx_list = [q.strip() for q in (context_queries or []) if q.strip()]
    pri_list = [q.strip() for q in primary_queries if q.strip()]

    for feat in features:
        geom = feat.get("geometry") or {}
        if any(_match_feature(feat, q) for q in pri_list):
            primary_polys.extend(_extract_polygons(geom))
        elif ctx_list and any(_match_feature(feat, q) for q in ctx_list):
            context_polys.extend(_extract_polygons(geom))

    if not primary_polys:
        raise ValueError(
            f"No se encontraron fronteras geográficas en GeoJSON para: {', '.join(pri_list)}"
        )

    all_polys = primary_polys + context_polys
    all_points = [pt for poly in all_polys for ring in poly for pt in ring]
    min_lon = min(pt[0] for pt in all_points)
    max_lon = max(pt[0] for pt in all_points)
    min_lat = min(pt[1] for pt in all_points)
    max_lat = max(pt[1] for pt in all_points)

    lon_span = max(0.01, max_lon - min_lon)
    lat_span = max(0.01, max_lat - min_lat)
    avail_w = view_width - 2 * padding
    avail_h = view_height - 2 * padding
    scale = min(avail_w / lon_span, avail_h / lat_span)

    proj_w = lon_span * scale
    proj_h = lat_span * scale
    offset_x = (view_width - proj_w) / 2.0
    offset_y = (view_height - proj_h) / 2.0

    def _project(lon: float, lat: float) -> tuple[float, float]:
        x = offset_x + (lon - min_lon) * scale
        y = offset_y + (max_lat - lat) * scale
        return round(x, 1), round(y, 1)

    def _polys_to_path_d(polys: list[list[list[tuple[float, float]]]]) -> str:
        commands: list[str] = []
        for poly in polys:
            for ring in poly:
                pts = [_project(lon, lat) for lon, lat in ring]
                # Simplificación por distancia mínima en píxeles para SVG limpio
                filtered: list[tuple[float, float]] = []
                for pt in pts:
                    if (
                        not filtered
                        or (abs(pt[0] - filtered[-1][0]) + abs(pt[1] - filtered[-1][1])) >= 2.0
                    ):
                        filtered.append(pt)
                if len(filtered) < 3:
                    filtered = pts[:3]
                seg = " L ".join(f"{x} {y}" for x, y in filtered)
                commands.append(f"M {seg} Z")
        return " ".join(commands)

    svg_lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {view_width} {view_height}">'
    ]
    if context_polys:
        ctx_d = _polys_to_path_d(context_polys)
        if ctx_d:
            svg_lines.append(
                f'  <path d="{ctx_d}" fill="rgba(148,163,184,0.14)" stroke="var(--border-strong)" '
                f'stroke-width="2.5" stroke-linejoin="round" />'
            )

    pri_d = _polys_to_path_d(primary_polys)
    svg_lines.append(
        f'  <path d="{pri_d}" fill="var(--accent-primary-soft)" '
        f'stroke="var(--scene-accent, var(--accent-danger))" stroke-width="4" stroke-linejoin="round" />'
    )
    svg_lines.append("</svg>\n")
    return "\n".join(svg_lines)


def fetch_map(
    country_queries: str | list[str],
    name: str | None = None,
    context_queries: str | list[str] | None = None,
    maps_dir: Path | None = None,
    geojson_source: Path | str | None = None,
    force: bool = False,
    *,
    project: str | Path | None = None,
    channel: str | None = None,
    workspace_root: str | Path | None = None,
) -> Path:
    """
    Compila un mapa vectorial SVG en el destino aislado (proyecto -> canal -> workspace -> assets/maps/)
    a partir de fronteras reales de Natural Earth (CC0 Dominio Público).
    """
    target_dir = maps_dir or resolve_asset_write_dir(
        "maps",
        project=project,
        channel=channel,
        workspace_root=workspace_root,
        base_dir=_REPO_ROOT,
    )
    target_dir.mkdir(parents=True, exist_ok=True)

    if isinstance(country_queries, str):
        pri_list = [q.strip() for q in country_queries.split(",") if q.strip()]
    else:
        pri_list = [str(q).strip() for q in country_queries if str(q).strip()]

    if not pri_list:
        raise ValueError(
            "Debes especificar al menos un país o código ISO (ej. 'PRK' o 'North Korea')."
        )

    if isinstance(context_queries, str):
        ctx_list = [q.strip() for q in context_queries.split(",") if q.strip()]
    elif context_queries:
        ctx_list = [str(q).strip() for q in context_queries if str(q).strip()]
    else:
        ctx_list = []

    out_slug = _sanitize_slug(name if name else pri_list[0])
    out_path = target_dir / f"{out_slug}.svg"
    if out_path.exists() and not force:
        return out_path

    if geojson_source and Path(str(geojson_source)).exists():
        raw_json = Path(str(geojson_source)).read_text(encoding="utf-8")
    else:
        url = str(geojson_source) if geojson_source else NATURAL_EARTH_110M_URL
        try:
            raw_json = _http._http_get_bytes(url, timeout=20.0).decode("utf-8")
        except urllib.error.URLError as exc:
            raise RuntimeError(
                f"No se pudo descargar el dataset GeoJSON de Natural Earth ({url}): {exc}"
            ) from exc

    geojson_data = json.loads(raw_json)
    svg_content = compile_geojson_to_radar_svg(
        geojson_data=geojson_data,
        primary_queries=pri_list,
        context_queries=ctx_list,
    )
    out_path.write_text(svg_content, encoding="utf-8")
    print(f"[Assets:Map] Generado mapa vectorial real: {out_path.name} ({', '.join(pri_list)})")
    return out_path
