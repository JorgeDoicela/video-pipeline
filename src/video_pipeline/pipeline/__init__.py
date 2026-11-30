"""Orquestación de producción y scaffolding de proyectos."""

from __future__ import annotations

from video_pipeline.pipeline.orchestrator import (
    AUDIO_EXTENSIONS,
    produce_pipeline,
    resolve_pnpm,
    run_command,
)
from video_pipeline.pipeline.scaffold import (
    AVAILABLE_TEMPLATES,
    create_project,
    sanitize_project_name,
    update_composition_duration,
)

__all__ = [
    "AUDIO_EXTENSIONS",
    "AVAILABLE_TEMPLATES",
    "create_project",
    "produce_pipeline",
    "resolve_pnpm",
    "run_command",
    "sanitize_project_name",
    "update_composition_duration",
]
