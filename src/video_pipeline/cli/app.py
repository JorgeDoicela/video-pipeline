"""Punto de entrada CLI principal de video_pipeline.

Durante las fases intermedias de migración (Fases 1-5), delega al orquestador
actual en `core.pipeline:main`. En Fase 6 toda la definición de subcomandos
`argparse` se consolida directamente en `video_pipeline.cli`.
"""

from __future__ import annotations

from video_pipeline.domain.runtime import ensure_repo_root_on_path


def main() -> None:
    ensure_repo_root_on_path()
    from core.pipeline import main as legacy_main

    legacy_main()


if __name__ == "__main__":
    main()
