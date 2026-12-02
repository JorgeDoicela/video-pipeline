"""Punto de entrada CLI principal unificado de `video-pipeline`."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from video_pipeline.cli.commands import register_all_commands
from video_pipeline.cli.output import run_with_cli_output
from video_pipeline.domain.runtime import ensure_local_venv, ensure_repo_root_on_path


def build_parser() -> argparse.ArgumentParser:
    """Construye el parser raíz registrando todos los subcomandos desde `cli.commands`."""
    parser = argparse.ArgumentParser(
        description="Orquestador Maestro del Pipeline de Video Programático con IA",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Muestra el traceback completo ante errores en lugar del resumen limpio.",
    )
    parser.add_argument(
        "--json",
        dest="global_json",
        action="store_true",
        help="Captura logs verbosos en <proyecto>/.logs/ y emite un único JSON compacto por stdout.",
    )
    parser.add_argument(
        "--quiet",
        dest="global_quiet",
        action="store_true",
        help="Suprime salida informativa intermedia y muestra solo el resumen o error.",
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

    exit_code = run_with_cli_output(
        handler,
        args,
        json_mode=bool(getattr(args, "global_json", False)),
        quiet_mode=bool(getattr(args, "global_quiet", False)),
        debug=bool(getattr(args, "debug", False)),
    )
    if exit_code != 0:
        sys.exit(exit_code)


if __name__ == "__main__":
    main()
