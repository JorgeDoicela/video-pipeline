"""Utilidades transversales de inicialización de entorno, resolución dinámica de rutas y normalización.

La detección de la raíz del repositorio es 100% dinámica: no depende del nombre de la carpeta
del proyecto ni de rutas absolutas de la máquina/SO.
"""

from __future__ import annotations

import os
import re
import shutil
import sys
import unicodedata
from pathlib import Path

ROOT_ENV_VAR = "VIDEO_PIPELINE_ROOT"
_REPO_MARKERS = ("templates", "assets", "profiles")


def find_repo_root(start: Path | None = None) -> Path:
    """
    Resuelve dinámicamente el directorio raíz del repositorio del motor:
      1. Variable de entorno VIDEO_PIPELINE_ROOT (si está definida y existe).
      2. Búsqueda ascendente desde `start` (o este archivo) hasta encontrar `pyproject.toml`
         acompañado de al menos una carpeta estructural del motor (`templates/`, `assets/`, `profiles/`).
      3. Búsqueda ascendente desde el directorio de trabajo actual (CWD) hasta `pyproject.toml`.
      4. Fallback seguro al CWD resuelto.
    """
    env_root = os.environ.get(ROOT_ENV_VAR, "").strip()
    if env_root:
        candidate = Path(env_root).expanduser().resolve()
        if candidate.is_dir():
            return candidate

    anchor = (start or Path(__file__)).resolve()
    search_origin = anchor if anchor.is_dir() else anchor.parent
    for parent in (search_origin, *search_origin.parents):
        if (parent / "pyproject.toml").is_file() and any(
            (parent / marker).is_dir() for marker in _REPO_MARKERS
        ):
            return parent

    cwd = Path.cwd().resolve()
    for parent in (cwd, *cwd.parents):
        if (parent / "pyproject.toml").is_file() and any(
            (parent / marker).is_dir() for marker in _REPO_MARKERS
        ):
            return parent

    return cwd


REPO_ROOT = find_repo_root()


def load_dotenv_if_present(dotenv_path: Path | None = None) -> bool:
    """
    Carga variables desde .env en la raíz del repositorio usando os.environ.setdefault(),
    de modo que las variables ya definidas en el entorno del SO o CI siempre tienen prioridad.
    No requiere dependencias externas.
    """
    target = dotenv_path or (REPO_ROOT / ".env")
    if not target.is_file():
        return False
    try:
        lines = target.read_text(encoding="utf-8").splitlines()
    except OSError:
        return False
    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if not key:
            continue
        if len(val) >= 2 and val[0] == val[-1] and val[0] in {"'", '"'}:
            val = val[1:-1]
        if val:
            os.environ.setdefault(key, val)
    return True


def ensure_repo_root_on_path() -> None:
    """Garantiza que la raíz del repositorio y src/ estén en sys.path y carga .env."""
    for path in (REPO_ROOT / "src", REPO_ROOT):
        if path.is_dir():
            path_str = str(path)
            if path_str not in sys.path:
                sys.path.insert(0, path_str)
    load_dotenv_if_present()


def ensure_local_venv() -> None:
    """Re-ejecuta el proceso actual con el Python del .venv local si existe y no está activo."""
    venv_dir = REPO_ROOT / ".venv"
    venv_py = venv_dir / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if venv_py.exists() and Path(sys.prefix).resolve() != venv_dir.resolve():
        if os.name == "nt":
            import subprocess

            proc = subprocess.run(
                [str(venv_py), "-m", "video_pipeline.cli.app", *sys.argv[1:]],
                check=False,
            )
            raise SystemExit(proc.returncode)
        os.execv(
            str(venv_py),
            [str(venv_py), "-m", "video_pipeline.cli.app", *sys.argv[1:]],
        )


def normalize_token(text: str) -> str:
    """Normaliza un token alfanumérico en minúsculas sin acentos ni signos de puntuación."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    ascii_only = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]", "", ascii_only)


def _safe_child_path(base: Path, relative_ref: str | Path) -> Path | None:
    """Resuelve base / relative_ref garantizando que permanezca dentro de base (sin path traversal)."""
    ref = Path(relative_ref)
    if ref.is_absolute():
        return None
    base_resolved = base.resolve()
    candidate = (base_resolved / ref).resolve()
    if not candidate.is_relative_to(base_resolved):
        return None
    return candidate


def resolve_project_dir(project_or_path: str | Path, base_dir: Path | None = None) -> Path:
    """
    Resuelve un identificador de proyecto ('mi-video', 'canal/mi-video' o ruta a directorio/index.html)
    al directorio del proyecto correspondiente, consultando:
      1. Ruta directa en disco
      2. projects/<target> dentro del repositorio
      3. <VIDEO_PIPELINE_WORKSPACE>/<target> si la variable de entorno está configurada
    """
    root = base_dir or REPO_ROOT
    target = Path(project_or_path)
    if not target.exists():
        candidate = _safe_child_path(root / "projects", project_or_path)
        if candidate is not None and candidate.exists():
            target = candidate
        else:
            env_ws = os.environ.get("VIDEO_PIPELINE_WORKSPACE")
            if env_ws:
                ws_root = Path(env_ws).expanduser()
                if not ws_root.is_absolute():
                    ws_root = (root / ws_root).resolve()
                ws_candidate = _safe_child_path(ws_root, project_or_path)
                if ws_candidate is not None and ws_candidate.exists():
                    target = ws_candidate
    return target.parent if target.is_file() else target


_QUIET_CAPTURE_ACTIVE = False


def is_quiet_capture_active() -> bool:
    """Indica si el CLI está capturando salida de subprocesos (modo --json o --quiet)."""
    return _QUIET_CAPTURE_ACTIVE


def resolve_ffmpeg() -> str:
    """Resuelve el binario `ffmpeg` en PATH con mensaje de diagnóstico claro si falta."""
    resolved = shutil.which("ffmpeg")
    if not resolved:
        raise FileNotFoundError(
            "No se encontró 'ffmpeg' en PATH. Instala FFmpeg "
            "(Linux: 'sudo apt install ffmpeg', macOS: 'brew install ffmpeg', "
            "Windows: 'winget install Gyan.FFmpeg')."
        )
    return resolved


def resolve_gsap_vendor(
    filename: str = "gsap.min.js",
    repo_root: Path | None = None,
) -> Path | None:
    """
    Localiza un bundle distribuido de GSAP (`gsap.min.js`, `MotionPathPlugin.min.js`, etc.)
    dentro de `node_modules/` de forma agnóstica a npm/pnpm y sistema operativo.
    """
    if Path(filename).name != filename or not filename.endswith(".js"):
        raise ValueError(f"Nombre de archivo vendor GSAP inválido: '{filename}'.")
    root = (repo_root or REPO_ROOT).resolve()
    nm = root / "node_modules"
    if not nm.is_dir():
        return None

    direct = nm / "gsap" / "dist" / filename
    if direct.is_file():
        return direct

    glob_patterns = (
        f"hyperframes/dist/vendor/npm/gsap*/dist/{filename}",
        f".pnpm/hyperframes@*/node_modules/hyperframes/dist/vendor/npm/gsap*/dist/{filename}",
        f".pnpm/gsap@*/node_modules/gsap/dist/{filename}",
    )
    for pattern in glob_patterns:
        for match in sorted(nm.glob(pattern)):
            if match.is_file():
                return match
    return None


def set_quiet_capture_active(active: bool) -> bool:
    """Actualiza el modo de captura silenciosa de subprocesos y retorna el valor previo."""
    global _QUIET_CAPTURE_ACTIVE
    previous = _QUIET_CAPTURE_ACTIVE
    _QUIET_CAPTURE_ACTIVE = bool(active)
    return previous
