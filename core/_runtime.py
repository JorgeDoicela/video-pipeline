"""Fachada de transición hacia `video_pipeline.domain.runtime` (Fase 1-5)."""

from __future__ import annotations

import sys
from pathlib import Path

_SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if _SRC_DIR.is_dir() and str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from video_pipeline.domain.runtime import (  # noqa: E402, F401
    REPO_ROOT,
    ROOT_ENV_VAR,
    ensure_local_venv,
    ensure_repo_root_on_path,
    find_repo_root,
    load_dotenv_if_present,
    normalize_token,
    resolve_project_dir,
)
