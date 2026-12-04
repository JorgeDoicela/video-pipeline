"""Resolución de rutas de workspaces, canales, proyectos y cascada jerárquica de assets."""

from __future__ import annotations

import json
import os
import re
import unicodedata
from datetime import date
from pathlib import Path

from video_pipeline.domain.runtime import REPO_ROOT, resolve_project_dir

WORKSPACE_ENV_VAR = "VIDEO_PIPELINE_WORKSPACE"
VALID_ASSET_KINDS = frozenset(
    {"icons", "maps", "images", "audio", "music", "models", "videos", "manim", "blender"}
)
_WINDOWS_RESERVED_NAMES = frozenset(
    {
        "con",
        "prn",
        "aux",
        "nul",
        *(f"com{i}" for i in range(1, 10)),
        *(f"lpt{i}" for i in range(1, 10)),
    }
)


def _validate_asset_kind(kind: str) -> str:
    clean = kind.strip().lower()
    if clean not in VALID_ASSET_KINDS:
        valid = ", ".join(sorted(VALID_ASSET_KINDS))
        raise ValueError(f"Tipo de asset inválido '{kind}'. Permitidos: {valid}.")
    return clean


def sanitize_slug(
    raw: str,
    label: str = "identificador",
    *,
    sep: str = "-",
    max_length: int | None = None,
    fallback: str | None = None,
) -> str:
    """Convierte un nombre arbitrario en un slug seguro para directorios y archivos (incl. Windows)."""
    decomposed = unicodedata.normalize("NFKD", raw.strip().lower())
    ascii_raw = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    slug = re.sub(r"[^a-zA-Z0-9_\-]+", sep, ascii_raw)
    slug = re.sub(rf"{re.escape(sep)}+", sep, slug).strip(sep)
    if max_length is not None and max_length > 0:
        slug = slug[:max_length].strip(sep)
    if not slug:
        if fallback is not None:
            return fallback
        raise ValueError(f"El {label} '{raw}' no contiene caracteres alfanuméricos válidos.")
    if slug in _WINDOWS_RESERVED_NAMES:
        slug = f"_{slug}"
    return slug


def sanitize_channel_path(raw_channel: str | None) -> Path | None:
    """
    Valida y normaliza una ruta relativa de canal/cliente (ej. 'tech', 'clientes/acme').
    Impide rutas absolutas y path traversal ('..').
    """
    if not raw_channel or not raw_channel.strip():
        return None
    normalized = raw_channel.strip().replace("\\", "/")
    if normalized.startswith("/") or re.match(r"^[a-zA-Z]:", normalized):
        raise ValueError(
            f"El canal '{raw_channel}' debe ser una ruta relativa (ej. 'tech' o 'clientes/acme')."
        )
    segments: list[str] = []
    for part in normalized.split("/"):
        cleaned = part.strip()
        if not cleaned or cleaned == ".":
            continue
        if cleaned == "..":
            raise ValueError(
                f"El canal '{raw_channel}' no puede contener '..' (path traversal bloqueado)."
            )
        segments.append(sanitize_slug(cleaned, label="segmento de canal"))
    if not segments:
        return None
    return Path(*segments)


def format_project_slug(name: str, dated: bool = False, ref_date: date | None = None) -> str:
    """Normaliza el slug del proyecto y opcionalmente antepone prefijo YYYY-MM-DD_."""
    slug = sanitize_slug(name, label="nombre del proyecto")
    if not dated:
        return slug
    if re.match(r"^\d{4}-\d{2}-\d{2}[-_]", slug):
        return slug
    today = ref_date or date.today()
    return f"{today.isoformat()}_{slug}"


def get_configured_workspace_root(base_dir: Path | None = None) -> Path | None:
    """
    Devuelve la ruta del workspace externo configurado vía VIDEO_PIPELINE_WORKSPACE,
    o None si el motor está operando en modo local dentro del repositorio.
    """
    raw = os.environ.get(WORKSPACE_ENV_VAR, "").strip()
    if not raw:
        return None
    root_base = base_dir or REPO_ROOT
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = (root_base / path).resolve()
    return path


def resolve_workspace_root(
    output_dir: str | Path | None = None,
    profile_output_root: str | None = None,
    base_dir: Path | None = None,
) -> Path:
    """
    Resuelve el directorio raíz donde se almacenan los proyectos:
      1. --output-dir explícito en CLI
      2. output_root definido en el perfil de canal
      3. Variable de entorno VIDEO_PIPELINE_WORKSPACE
      4. Directorio projects/ local del repositorio (defecto retrocompatible)
    """
    root_base = base_dir or REPO_ROOT
    candidate = output_dir or profile_output_root or os.environ.get(WORKSPACE_ENV_VAR)
    if candidate:
        path = Path(candidate).expanduser()
        if not path.is_absolute():
            path = (root_base / path).resolve()
        return path
    return root_base / "projects"


def infer_workspace_root_from_project(project_dir: Path, channel: str | None = None) -> Path:
    """
    Infiere el directorio raíz del workspace al que pertenece un proyecto existente
    a partir de su ruta y su canal declarado (ej. '<ws>/clientes/acme/<slug>' -> '<ws>').
    Verifica que la jerarquía padre coincida con los segmentos del canal antes de ascender.
    """
    resolved = project_dir.resolve()
    channel_rel = sanitize_channel_path(channel)
    if not channel_rel:
        return resolved.parent
    depth = len(channel_rel.parts)
    parent = resolved.parent
    if len(parent.parts) >= depth and tuple(parent.parts[-depth:]) == channel_rel.parts:
        for _ in range(depth):
            parent = parent.parent
        return parent
    return resolved.parent


def infer_project_ancestors(
    project_dir: Path,
    base_dir: Path | None = None,
) -> tuple[list[Path], Path | None]:
    """
    Infiere la cadena completa de directorios ancestros de canal/negocio (de más específico a
    más general) y el workspace_root para un proyecto dado.
    Nunca devuelve <REPO_ROOT>/projects como workspace de assets compartidos.
    """
    root_base = (base_dir or REPO_ROOT).resolve()
    local_projects_dir = (root_base / "projects").resolve()
    resolved_proj = project_dir.resolve()

    channel_str = ""
    pkg_file = resolved_proj / "package.json"
    if pkg_file.is_file():
        try:
            pkg_meta = json.loads(pkg_file.read_text(encoding="utf-8"))
            if isinstance(pkg_meta, dict):
                v_proj = pkg_meta.get("videoProject")
                if isinstance(v_proj, dict):
                    channel_str = str(v_proj.get("channel") or "").strip()
        except (OSError, json.JSONDecodeError):
            channel_str = ""

    ancestors: list[Path] = []
    workspace_root: Path | None = None

    if channel_str:
        channel_rel = sanitize_channel_path(channel_str)
        depth = len(channel_rel.parts) if channel_rel else 0
        inferred_ws = infer_workspace_root_from_project(resolved_proj, channel_str)
        cursor = resolved_proj.parent
        for _ in range(depth):
            ancestors.append(cursor)
            cursor = cursor.parent
        if inferred_ws.resolve() != local_projects_dir:
            workspace_root = inferred_ws
    else:
        env_ws = get_configured_workspace_root(base_dir=root_base)
        if env_ws is not None:
            env_ws_resolved = env_ws.resolve()
            try:
                rel = resolved_proj.relative_to(env_ws_resolved)
                workspace_root = env_ws_resolved
                cursor = resolved_proj.parent
                for _ in range(max(0, len(rel.parts) - 1)):
                    ancestors.append(cursor)
                    cursor = cursor.parent
            except ValueError:
                pass

    return ancestors, workspace_root


def infer_project_context(
    project_dir: Path,
    base_dir: Path | None = None,
) -> tuple[Path | None, Path | None]:
    """Devuelve (channel_dir_inmediato, workspace_root) para un proyecto dado."""
    ancestors, workspace_root = infer_project_ancestors(project_dir, base_dir=base_dir)
    return (ancestors[0] if ancestors else None), workspace_root


def _dedupe_paths(paths: list[Path]) -> list[Path]:
    seen: set[Path] = set()
    unique: list[Path] = []
    for p in paths:
        rp = p.resolve()
        if rp not in seen:
            seen.add(rp)
            unique.append(p)
    return unique


def resolve_asset_search_dirs(
    kind: str,
    *,
    project_dir: Path | None = None,
    channel: str | None = None,
    workspace_root: str | Path | None = None,
    base_dir: Path | None = None,
) -> list[Path]:
    """
    Devuelve la cascada ordenada de directorios de lectura para un tipo de asset
    ('icons', 'maps', 'images', 'audio', 'music', 'models', 'videos', 'manim'):
      1. <project_dir>/assets/<kind>
      2. <ancestros_de_canal>/assets/<kind> (del sub-canal más específico al negocio raíz)
      3. <workspace_root>/assets/<kind> (explícito, inferido o VIDEO_PIPELINE_WORKSPACE)
      4. <REPO_ROOT>/assets/<kind> (librería semilla del motor)
    """
    kind = _validate_asset_kind(kind)
    root_base = base_dir or REPO_ROOT
    candidates: list[Path] = []

    if project_dir is not None:
        proj_path = Path(project_dir)
        candidates.append(proj_path / "assets" / kind)
        ancestors, inferred_ws = infer_project_ancestors(proj_path, base_dir=root_base)
        for anc in ancestors:
            candidates.append(anc / "assets" / kind)
        if inferred_ws is not None:
            candidates.append(inferred_ws / "assets" / kind)

    channel_rel = sanitize_channel_path(channel)
    if channel_rel is not None:
        ch_ws_root = resolve_workspace_root(output_dir=workspace_root, base_dir=root_base)
        cursor = ch_ws_root / channel_rel
        for _ in range(len(channel_rel.parts)):
            candidates.append(cursor / "assets" / kind)
            cursor = cursor.parent

    if workspace_root is not None:
        ws_path = Path(workspace_root).expanduser()
        if not ws_path.is_absolute():
            ws_path = (root_base / ws_path).resolve()
        candidates.append(ws_path / "assets" / kind)
    else:
        env_ws = get_configured_workspace_root(base_dir=root_base)
        if env_ws is not None:
            candidates.append(env_ws / "assets" / kind)

    if kind == "manim":
        candidates.append(root_base / "examples" / "manim")
    else:
        candidates.append(root_base / "assets" / kind)
    return _dedupe_paths(candidates)


def find_asset_in_cascade(
    kind: str,
    filenames: str | tuple[str, ...],
    *,
    project_dir: Path | None = None,
    channel: str | None = None,
    workspace_root: str | Path | None = None,
    base_dir: Path | None = None,
) -> Path | None:
    """Busca el primer archivo existente en la cascada de assets (proyecto -> canal -> workspace -> repo)."""
    kind = _validate_asset_kind(kind)
    names = (filenames,) if isinstance(filenames, str) else filenames
    safe_names: list[str] = []
    for raw_name in names:
        p = Path(raw_name)
        if p.is_absolute() or ".." in p.parts or len(p.parts) != 1:
            continue
        safe_names.append(p.name)
    if not safe_names:
        return None
    for directory in resolve_asset_search_dirs(
        kind,
        project_dir=project_dir,
        channel=channel,
        workspace_root=workspace_root,
        base_dir=base_dir,
    ):
        dir_resolved = directory.resolve()
        for name in safe_names:
            candidate = (dir_resolved / name).resolve()
            if candidate.is_relative_to(dir_resolved) and candidate.is_file():
                return candidate
    return None


def resolve_asset_write_dir(
    kind: str,
    *,
    project: str | Path | None = None,
    channel: str | None = None,
    workspace_root: str | Path | None = None,
    base_dir: Path | None = None,
) -> Path:
    """
    Resuelve el directorio de escritura aislado para un asset:
      1. Si se especifica --project -> <proyecto>/assets/<kind>
      2. Si se especifica --channel -> <workspace_o_projects>/<canal>/assets/<kind>
      3. Si se especifica --output-dir / workspace_root -> <workspace>/assets/<kind>
      4. Si VIDEO_PIPELINE_WORKSPACE está configurado -> <workspace>/assets/<kind>
      5. Fallback local -> <REPO_ROOT>/assets/<kind>
    """
    kind = _validate_asset_kind(kind)
    root_base = base_dir or REPO_ROOT
    if project is not None:
        return resolve_project_dir(project, base_dir=root_base) / "assets" / kind
    channel_rel = sanitize_channel_path(channel)
    if channel_rel is not None:
        ws_root = resolve_workspace_root(output_dir=workspace_root, base_dir=root_base)
        return ws_root / channel_rel / "assets" / kind
    if workspace_root is not None:
        ws_path = Path(workspace_root).expanduser()
        if not ws_path.is_absolute():
            ws_path = (root_base / ws_path).resolve()
        return ws_path / "assets" / kind
    env_ws = get_configured_workspace_root(base_dir=root_base)
    if env_ws is not None:
        return env_ws / "assets" / kind
    if kind == "manim":
        return root_base / "examples" / "manim"
    return root_base / "assets" / kind


def resolve_profile_search_dirs(
    *,
    profiles_dir: Path | None = None,
    workspace_root: str | Path | None = None,
    base_dir: Path | None = None,
) -> list[Path]:
    """
    Devuelve los directorios de búsqueda de perfiles en orden de prioridad:
      1. profiles_dir explícito (si se suministra)
      2. <workspace_root>/profiles (explícito o VIDEO_PIPELINE_WORKSPACE)
      3. <REPO_ROOT>/profiles (catálogo semilla del motor)
    """
    if profiles_dir is not None:
        return [profiles_dir]
    root_base = base_dir or REPO_ROOT
    dirs: list[Path] = []
    if workspace_root is not None:
        ws_path = Path(workspace_root).expanduser()
        if not ws_path.is_absolute():
            ws_path = (root_base / ws_path).resolve()
        dirs.append(ws_path / "profiles")
    else:
        env_ws = get_configured_workspace_root(base_dir=root_base)
        if env_ws is not None:
            dirs.append(env_ws / "profiles")
    dirs.append(root_base / "profiles")
    return _dedupe_paths(dirs)


def resolve_profile_write_dir(
    *,
    profiles_dir: Path | None = None,
    workspace_root: str | Path | None = None,
    global_repo: bool = False,
    base_dir: Path | None = None,
) -> Path:
    """
    Resuelve dónde guardar un nuevo perfil de canal/cliente:
      1. profiles_dir explícito
      2. <REPO_ROOT>/profiles si global_repo=True
      3. <workspace_root>/profiles si workspace_root explícito o VIDEO_PIPELINE_WORKSPACE activo
      4. <REPO_ROOT>/profiles (fallback cuando no hay workspace externo)
    """
    if profiles_dir is not None:
        return profiles_dir
    root_base = base_dir or REPO_ROOT
    if global_repo:
        return root_base / "profiles"
    if workspace_root is not None:
        ws_path = Path(workspace_root).expanduser()
        if not ws_path.is_absolute():
            ws_path = (root_base / ws_path).resolve()
        return ws_path / "profiles"
    env_ws = get_configured_workspace_root(base_dir=root_base)
    if env_ws is not None:
        return env_ws / "profiles"
    return root_base / "profiles"
