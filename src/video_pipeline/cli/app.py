"""Punto de entrada CLI principal unificado de `video-pipeline`."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from video_pipeline.cli.commands import register_all_commands
from video_pipeline.domain.runtime import ensure_local_venv, ensure_repo_root_on_path


def build_parser() -> argparse.ArgumentParser:
    """Construye el parser raíz registrando todos los subcomandos desde `cli.commands`."""
    parser = argparse.ArgumentParser(
        description="Orquestador Maestro del Pipeline de Video Programático con IA",
    )
    subparsers = parser.add_subparsers(dest="subcommand", help="Comandos disponibles")
    register_all_commands(subparsers)
    return parser


def main(argv: Sequence[str] | None = None) -> None:
    ensure_repo_root_on_path()
    ensure_local_venv()
    parser = build_parser()
    args = parser.parse_args(argv)

    handler = getattr(args, "_handler", None)
    if handler is None:
        parser.print_help()
        sys.exit(0)

    handler(args)


if __name__ == "__main__":
    main()
