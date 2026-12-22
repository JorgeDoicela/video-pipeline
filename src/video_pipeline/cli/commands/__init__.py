"""Registro declarativo de subcomandos CLI de `video-pipeline`."""

from __future__ import annotations

import argparse
from collections.abc import Callable

from video_pipeline.cli.commands import (
    artcraft,
    assets,
    blender,
    brief,
    catalog,
    design,
    export_nle,
    genai,
    image,
    manim,
    media,
    preview,
    produce,
    project,
    shots,
    storyboard,
    workspace,
)

CommandRegistrar = Callable[[argparse._SubParsersAction], None]

COMMAND_REGISTRARS: tuple[CommandRegistrar, ...] = (
    produce.register,
    media.register,
    project.register,
    design.register,
    storyboard.register,
    shots.register,
    catalog.register,
    preview.register,
    assets.register,
    brief.register,
    blender.register,
    artcraft.register,
    image.register,
    manim.register,
    genai.register,
    export_nle.register,
    workspace.register,
)


def register_all_commands(subparsers: argparse._SubParsersAction) -> None:
    """Registra todos los subcomandos del ecosistema en el parser raíz."""
    for register_fn in COMMAND_REGISTRARS:
        register_fn(subparsers)


__all__ = ["COMMAND_REGISTRARS", "register_all_commands"]
