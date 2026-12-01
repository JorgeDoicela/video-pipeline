"""Descarga de iconos vectoriales Iconify SVG y catálogo de 18 iconos semilla."""

from __future__ import annotations

import urllib.error
import urllib.parse
from pathlib import Path

from video_pipeline.domain.paths import resolve_asset_write_dir
from video_pipeline.domain.runtime import REPO_ROOT as _REPO_ROOT
from video_pipeline.integrations.assets import _http
from video_pipeline.integrations.assets._http import _sanitize_slug

ICONIFY_API_BASE = "https://api.iconify.design"


BASE_ICONS: dict[str, str] = {
    "server": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
  <rect x="2" y="2" width="20" height="8" rx="2" ry="2"/>
  <rect x="2" y="14" width="20" height="8" rx="2" ry="2"/>
  <line x1="6" y1="6" x2="6.01" y2="6"/>
  <line x1="6" y1="18" x2="6.01" y2="18"/>
</svg>""",
    "database": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
  <ellipse cx="12" cy="5" rx="9" ry="3"/>
  <path d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3"/>
  <path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"/>
</svg>""",
    "cloud": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
  <path d="M18 10h-1.26A8 8 0 1 0 9 20h9a5 5 0 0 0 0-10z"/>
</svg>""",
    "docker": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
  <path d="M4 10h2v2H4zM7 10h2v2H7zM10 10h2v2h-2zM7 7h2v2H7zM10 7h2v2h-2zM13 7h2v2h-2z"/>
  <path d="M22 13c-.5-1-1.5-1.5-2.5-1.5-.5 0-1 .2-1.5.5C17 9 14 8 11 8H2c-.5 0-1 .5-1 1 0 4 3 8 9 8 5.5 0 9.5-3 10.5-6.5.5.3 1 .5 1.5.5z"/>
</svg>""",
    "kubernetes": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
  <polygon points="12 2 21 7 21 17 12 22 3 17 3 7 12 2"/>
  <circle cx="12" cy="12" r="3"/>
  <line x1="12" y1="2" x2="12" y2="9"/>
  <line x1="12" y1="15" x2="12" y2="22"/>
  <line x1="21" y1="7" x2="15" y2="10.5"/>
  <line x1="3" y1="17" x2="9" y2="13.5"/>
  <line x1="21" y1="17" x2="15" y2="13.5"/>
  <line x1="3" y1="7" x2="9" y2="10.5"/>
</svg>""",
    "kafka": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
  <circle cx="18" cy="5" r="3"/>
  <circle cx="6" cy="12" r="3"/>
  <circle cx="18" cy="19" r="3"/>
  <line x1="8.59" y1="13.51" x2="15.42" y2="17.49"/>
  <line x1="15.41" y1="6.51" x2="8.59" y2="10.49"/>
</svg>""",
    "redis": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
  <polygon points="12 2 2 7 12 12 22 7 12 2"/>
  <polyline points="2 12 12 17 22 12"/>
  <polyline points="2 17 12 22 22 17"/>
</svg>""",
    "git": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
  <circle cx="18" cy="18" r="3"/>
  <circle cx="6" cy="6" r="3"/>
  <path d="M6 9a9 9 0 0 0 9 9"/>
  <line x1="6" y1="9" x2="6" y2="21"/>
</svg>""",
    "cpu": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
  <rect x="4" y="4" width="16" height="16" rx="2"/>
  <rect x="9" y="9" width="6" height="6"/>
  <line x1="9" y1="1" x2="9" y2="4"/>
  <line x1="15" y1="1" x2="15" y2="4"/>
  <line x1="9" y1="20" x2="9" y2="23"/>
  <line x1="15" y1="20" x2="15" y2="23"/>
  <line x1="20" y1="9" x2="23" y2="9"/>
  <line x1="20" y1="15" x2="23" y2="15"/>
  <line x1="1" y1="9" x2="4" y2="9"/>
  <line x1="1" y1="15" x2="4" y2="15"/>
</svg>""",
    "terminal": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
  <polyline points="4 17 10 11 4 5"/>
  <line x1="12" y1="19" x2="20" y2="19"/>
</svg>""",
    "shield": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
  <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>
</svg>""",
    "lock": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
  <rect x="3" y="11" width="18" height="11" rx="2" ry="2"/>
  <path d="M7 11V7a5 5 0 0 1 10 0v4"/>
</svg>""",
    "eye": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
  <path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z"/>
  <circle cx="12" cy="12" r="3"/>
</svg>""",
    "globe": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
  <circle cx="12" cy="12" r="10"/>
  <line x1="2" y1="12" x2="22" y2="12"/>
  <path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/>
</svg>""",
    "smartphone": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
  <rect x="5" y="2" width="14" height="20" rx="2" ry="2"/>
  <line x1="12" y1="18" x2="12.01" y2="18"/>
</svg>""",
    "alert": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
  <path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/>
  <line x1="12" y1="9" x2="12" y2="13"/>
  <line x1="12" y1="17" x2="12.01" y2="17"/>
</svg>""",
    "key": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
  <circle cx="7.5" cy="15.5" r="5.5"/>
  <path d="m21 2-9.6 9.6"/>
  <path d="m15.5 7.5 3 3L22 7l-3-3"/>
</svg>""",
    "radar": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
  <path d="M19.07 4.93A10 10 0 0 0 6.99 3.34"/>
  <path d="M4 6h.01"/>
  <path d="M2.29 9.62A10 10 0 1 0 21.31 8.35"/>
  <path d="M16.24 7.76A6 6 0 1 0 8.23 16.67"/>
  <path d="M12 18h.01"/>
  <path d="M17.99 11.66A6 6 0 0 1 15.77 16.67"/>
  <circle cx="12" cy="12" r="2"/>
  <path d="m13.41 10.59 5.66-5.66"/>
</svg>""",
}


def ensure_base_icons(icons_dir: Path | None = None, force: bool = False) -> dict[str, Path]:
    """Garantiza que los 18 iconos técnicos vectoriales SVG semilla existan en assets/icons/."""
    target_dir = icons_dir or (_REPO_ROOT / "assets" / "icons")
    target_dir.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}
    for slug, svg_content in BASE_ICONS.items():
        file_path = target_dir / f"{slug}.svg"
        if not file_path.exists() or force:
            file_path.write_text(svg_content.strip() + "\n", encoding="utf-8")
            print(f"[Assets:Icon] Generado icono base: {file_path.name}")
        paths[slug] = file_path
    return paths


def normalize_iconify_svg(raw_svg: str) -> str:
    """
    Limpia y estandariza un SVG de Iconify para cumplir con las restricciones visuales y de seguridad:
      - Elimina nodos ejecutables (<script>, <foreignObject>) y atributos de evento on*.
      - Dimensiones desacopladas (eliminando width/height fijos únicamente en la raíz <svg> y conservando viewBox).
      - Color adaptativo heredado del token de acento o currentColor.
    """
    import xml.etree.ElementTree as ET

    svg = raw_svg.strip()
    if "<svg" not in svg.lower():
        raise ValueError("El contenido descargado no es un documento SVG válido.")
    try:
        ET.register_namespace("", "http://www.w3.org/2000/svg")
        root = ET.fromstring(svg)
    except ET.ParseError as exc:
        raise ValueError(
            f"El documento SVG descargado tiene sintaxis XML inválida: {exc}"
        ) from None

    root_tag = root.tag.rsplit("}", 1)[-1].lower()
    if root_tag != "svg":
        raise ValueError("El elemento raíz del contenido descargado no es <svg>.")

    root.attrib.pop("width", None)
    root.attrib.pop("height", None)

    forbidden_tags = {"script", "foreignobject"}

    def _sanitize_tree(node: ET.Element) -> None:
        for attr_name in list(node.attrib):
            local_attr = attr_name.rsplit("}", 1)[-1].lower()
            if local_attr.startswith("on"):
                del node.attrib[attr_name]
        for child in list(node):
            child_tag = child.tag.rsplit("}", 1)[-1].lower()
            if child_tag in forbidden_tags:
                node.remove(child)
            else:
                _sanitize_tree(child)

    _sanitize_tree(root)
    return ET.tostring(root, encoding="unicode") + "\n"


def fetch_icon(
    spec: str,
    name: str | None = None,
    icons_dir: Path | None = None,
    force: bool = False,
    *,
    project: str | Path | None = None,
    channel: str | None = None,
    workspace_root: str | Path | None = None,
) -> Path:
    """
    Descarga un icono vectorial SVG desde Iconify (Lucide, Tabler, Simple Icons, etc.)
    y lo almacena en el destino aislado (proyecto -> canal -> workspace -> assets/icons/ del motor).
    Formatos aceptados para spec:
      - 'shield-alert' (usa colección 'lucide' por defecto -> lucide:shield-alert)
      - 'lucide:cpu'
      - 'tabler:radar-2'
      - 'simple-icons:wireshark'
    """
    target_dir = icons_dir or resolve_asset_write_dir(
        "icons",
        project=project,
        channel=channel,
        workspace_root=workspace_root,
        base_dir=_REPO_ROOT,
    )
    target_dir.mkdir(parents=True, exist_ok=True)

    raw_spec = spec.strip()
    if ":" in raw_spec:
        prefix, icon_id = raw_spec.split(":", 1)
    elif "/" in raw_spec:
        prefix, icon_id = raw_spec.split("/", 1)
    else:
        prefix, icon_id = "lucide", raw_spec

    prefix = _sanitize_slug(prefix)
    icon_id = _sanitize_slug(icon_id)
    out_slug = _sanitize_slug(name) if name else icon_id
    out_path = target_dir / f"{out_slug}.svg"

    if out_path.exists() and not force:
        return out_path

    if prefix == "lucide" and icon_id in BASE_ICONS and not force:
        out_path.write_text(BASE_ICONS[icon_id].strip() + "\n", encoding="utf-8")
        print(f"[Assets:Icon] Generado desde catálogo base: {out_path.name}")
        return out_path

    url = f"{ICONIFY_API_BASE}/{prefix}/{icon_id}.svg"
    try:
        raw_bytes = _http._http_get_bytes(url)
    except urllib.error.URLError as exc:
        raise RuntimeError(
            f"No se pudo descargar el icono '{prefix}:{icon_id}' desde Iconify ({url}): {exc}"
        ) from exc

    raw_svg = raw_bytes.decode("utf-8", errors="replace")
    if "<svg" not in raw_svg:
        raise ValueError(
            f"El icono '{prefix}:{icon_id}' no existe en el catálogo de Iconify ({url})."
        )

    cleaned = normalize_iconify_svg(raw_svg)
    out_path.write_text(cleaned, encoding="utf-8")
    print(f"[Assets:Icon] Guardado: {out_path.name} ({prefix}:{icon_id})")
    return out_path
