"""Helpers y constantes CLI compartidos entre subcomandos de `cli/commands/`."""

from __future__ import annotations

import argparse

WHISPER_MODELS: tuple[str, ...] = ("tiny", "base", "small", "medium", "large-v3")


def add_target_workspace_arguments(
    parser: argparse.ArgumentParser,
    subdir: str,
    *,
    mode: str = "write",
    include_force: bool = False,
) -> None:
    """Registra los flags estándar de aislamiento de workspace (-p/--project, --channel, --output-dir)."""
    if mode == "read":
        parser.add_argument("-p", "--project", help="Incluir assets de un proyecto específico")
        parser.add_argument(
            "--channel",
            help="Incluir assets de un canal o cliente (<workspace>/<canal>/assets/)",
        )
        parser.add_argument("--output-dir", help="Workspace externo a incluir en la búsqueda")
    else:
        parser.add_argument(
            "-p", "--project", help=f"Proyecto destino (<proyecto>/assets/{subdir}/)"
        )
        parser.add_argument(
            "--channel",
            help=f"Canal o cliente destino (<workspace>/<canal>/assets/{subdir}/)",
        )
        parser.add_argument(
            "--output-dir",
            help=f"Workspace externo destino (<workspace>/assets/{subdir}/)",
        )
    if include_force:
        parser.add_argument("-f", "--force", action="store_true", help="Sobrescribir si ya existe")
