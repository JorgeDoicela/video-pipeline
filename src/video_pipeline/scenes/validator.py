"""Validador estático previo de storyboards (`storyboard.json`).

Detecta errores de componentes, nombres de props (con sugerencias por similitud),
tiempos, acentos, atmósferas y SFX antes de compilar HTML o invocar HyperFrames.
"""

from __future__ import annotations

import difflib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from video_pipeline.audio.sfx import SFX_GENERATORS
from video_pipeline.domain.paths import find_asset_in_cascade
from video_pipeline.scenes.camera import validate_camera_spec
from video_pipeline.scenes.compiler import load_storyboard
from video_pipeline.scenes.components import COMPONENT_REGISTRY
from video_pipeline.scenes.models import (
    ACCENT_TOKEN_MAP,
    VALID_ASPECT_RATIOS,
    VALID_ATMOSPHERES,
    VALID_CAPTION_POSITIONS,
    VALID_OVERLAY_POSITIONS,
    VALID_OVERLAY_TYPES,
    VALID_PRESENTATIONS,
    VALID_TRANSITIONS,
    StoryboardSpec,
)
from video_pipeline.scenes.overlays import OVERLAY_ALLOWED_PROPS
from video_pipeline.scenes.postfx import validate_postfx_spec
from video_pipeline.scenes.schemas import COMPONENT_SCHEMAS


@dataclass(frozen=True)
class ValidationIssue:
    """Hallazgo individual producido al validar un storyboard."""

    level: str  # "error" | "warning"
    scene_id: str | None
    field: str
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "level": self.level,
            "scene_id": self.scene_id,
            "field": self.field,
            "message": self.message,
        }


@dataclass(frozen=True)
class ValidationReport:
    """Resultado estructurado de la validación de un storyboard."""

    errors: tuple[ValidationIssue, ...] = field(default_factory=tuple)
    warnings: tuple[ValidationIssue, ...] = field(default_factory=tuple)

    @property
    def valid(self) -> bool:
        return len(self.errors) == 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "error_count": len(self.errors),
            "warning_count": len(self.warnings),
            "errors": [issue.to_dict() for issue in self.errors],
            "warnings": [issue.to_dict() for issue in self.warnings],
        }


def _known_sfx_names() -> set[str]:
    return set(SFX_GENERATORS.keys()) | {"none", ""}


def _sfx_exists(sfx_name: str, project_dir: Path | None) -> bool:
    clean = sfx_name.strip()
    if clean in _known_sfx_names():
        return True
    p = Path(clean)
    if p.is_file():
        return True
    candidates = (
        (clean,) if clean.endswith((".wav", ".mp3")) else (clean, f"{clean}.wav", f"{clean}.mp3")
    )
    return find_asset_in_cascade("audio", candidates, project_dir=project_dir) is not None


def validate_storyboard(
    spec: StoryboardSpec,
    *,
    project_dir: Path | None = None,
) -> ValidationReport:
    """Valida un `StoryboardSpec` contra los esquemas de los componentes registrados y reglas del motor."""
    errors: list[ValidationIssue] = []
    warnings: list[ValidationIssue] = []

    if spec.duration <= 0:
        errors.append(
            ValidationIssue(
                "error", None, "duration", f"Duración inválida ({spec.duration}); debe ser > 0."
            )
        )

    if spec.aspect_ratio and spec.aspect_ratio not in VALID_ASPECT_RATIOS:
        errors.append(
            ValidationIssue(
                "error",
                None,
                "aspect_ratio",
                f"aspect_ratio inválido '{spec.aspect_ratio}'. Válidos: {sorted(VALID_ASPECT_RATIOS)}.",
            )
        )

    if spec.atmosphere not in VALID_ATMOSPHERES:
        errors.append(
            ValidationIssue(
                "error",
                None,
                "atmosphere",
                f"Atmósfera raíz inválida '{spec.atmosphere}'. Válidas: {sorted(VALID_ATMOSPHERES)}.",
            )
        )

    if spec.caption_position not in VALID_CAPTION_POSITIONS:
        errors.append(
            ValidationIssue(
                "error",
                None,
                "caption_position",
                f"caption_position inválido '{spec.caption_position}'. Válidas: {sorted(VALID_CAPTION_POSITIONS)}.",
            )
        )

    if spec.presentation not in VALID_PRESENTATIONS:
        errors.append(
            ValidationIssue(
                "error",
                None,
                "presentation",
                f"presentation inválido '{spec.presentation}'. Válidas: {sorted(VALID_PRESENTATIONS)}.",
            )
        )

    if spec.audio_src and project_dir is not None:
        raw_audio = Path(spec.audio_src)
        if raw_audio.is_absolute():
            audio_target = raw_audio.resolve()
        elif ".." in raw_audio.parts:
            errors.append(
                ValidationIssue(
                    "error",
                    None,
                    "audio_src",
                    f"Ruta audio_src inválida (path traversal bloqueado): '{spec.audio_src}'.",
                )
            )
            audio_target = None
        else:
            audio_target = (project_dir / raw_audio).resolve()
        if audio_target is not None and not audio_target.is_file():
            errors.append(
                ValidationIssue(
                    "error",
                    None,
                    "audio_src",
                    f"El archivo declarado en audio_src no existe: '{spec.audio_src}'.",
                )
            )

    if spec.camera is not None:
        for field_name, msg in validate_camera_spec(spec.camera, field_prefix="camera"):
            errors.append(ValidationIssue("error", None, field_name, msg))

    if spec.postfx is not None:
        for field_name, msg in validate_postfx_spec(spec.postfx, field_prefix="postfx"):
            errors.append(ValidationIssue("error", None, field_name, msg))

    if not spec.scenes:
        errors.append(
            ValidationIssue("error", None, "scenes", "El storyboard no contiene ninguna escena.")
        )

    seen_ids: set[str] = set()
    for idx, scene in enumerate(spec.scenes):
        sid = scene.id or f"scene_{idx + 1}"

        if not scene.id or not scene.id.strip():
            errors.append(
                ValidationIssue("error", sid, "id", "La escena debe declarar un 'id' no vacío.")
            )
        elif scene.id in seen_ids:
            errors.append(
                ValidationIssue("error", sid, "id", f"ID de escena duplicado '{scene.id}'.")
            )
        else:
            seen_ids.add(scene.id)

        if scene.start < 0:
            errors.append(
                ValidationIssue("error", sid, "start", f"start negativo ({scene.start}).")
            )
        if scene.end <= scene.start:
            errors.append(
                ValidationIssue(
                    "error",
                    sid,
                    "end",
                    f"end ({scene.end}) debe ser estrictamente mayor que start ({scene.start}).",
                )
            )
        if spec.duration > 0 and scene.end > spec.duration + 0.5:
            warnings.append(
                ValidationIssue(
                    "warning",
                    sid,
                    "end",
                    f"end ({scene.end}s) supera la duración raíz del storyboard ({spec.duration}s).",
                )
            )

        if scene.transition not in VALID_TRANSITIONS:
            errors.append(
                ValidationIssue(
                    "error",
                    sid,
                    "transition",
                    f"Transición inválida '{scene.transition}'. Válidas: {sorted(VALID_TRANSITIONS)}.",
                )
            )

        if scene.accent is not None and scene.accent not in ACCENT_TOKEN_MAP:
            errors.append(
                ValidationIssue(
                    "error",
                    sid,
                    "accent",
                    f"Acento inválido '{scene.accent}'. Válidos: {sorted(ACCENT_TOKEN_MAP)}.",
                )
            )

        if scene.theme is not None:
            from video_pipeline.design.catalog.themes import THEMES

            if scene.theme not in THEMES:
                errors.append(
                    ValidationIssue(
                        "error",
                        sid,
                        "theme",
                        f"Tema de escena inválido '{scene.theme}'. Válidos: {sorted(THEMES.keys())}.",
                    )
                )

        if scene.atmosphere is not None and scene.atmosphere not in VALID_ATMOSPHERES:
            errors.append(
                ValidationIssue(
                    "error",
                    sid,
                    "atmosphere",
                    f"Atmósfera inválida '{scene.atmosphere}'. Válidas: {sorted(VALID_ATMOSPHERES)}.",
                )
            )

        if scene.component not in COMPONENT_REGISTRY:
            matches = difflib.get_close_matches(
                scene.component, COMPONENT_REGISTRY.keys(), n=3, cutoff=0.5
            )
            hint = f" ¿Quisiste decir: {', '.join(matches)}?" if matches else ""
            errors.append(
                ValidationIssue(
                    "error",
                    sid,
                    "component",
                    f"Componente desconocido '{scene.component}'.{hint}",
                )
            )
        else:
            schema = COMPONENT_SCHEMAS.get(scene.component)
            if schema is not None:
                allowed = schema.allowed_prop_names
                for prop_name in scene.props:
                    if prop_name not in allowed:
                        matches = difflib.get_close_matches(prop_name, allowed, n=3, cutoff=0.5)
                        hint = f" ¿Quisiste decir: {', '.join(matches)}?" if matches else ""
                        errors.append(
                            ValidationIssue(
                                "error",
                                sid,
                                f"props.{prop_name}",
                                f"Prop desconocido '{prop_name}' para componente '{scene.component}'.{hint}",
                            )
                        )
                for req_prop in sorted(schema.required_prop_names):
                    if req_prop not in scene.props:
                        errors.append(
                            ValidationIssue(
                                "error",
                                sid,
                                f"props.{req_prop}",
                                f"Falta prop requerido '{req_prop}' en componente '{scene.component}'.",
                            )
                        )

        if scene.sfx and not _sfx_exists(scene.sfx, project_dir):
            warnings.append(
                ValidationIssue(
                    "warning",
                    sid,
                    "sfx",
                    f"SFX '{scene.sfx}' no está en el catálogo semilla ni en assets/audio/.",
                )
            )

        for ov_idx, ov in enumerate(scene.overlays):
            ov_field = f"overlays[{ov_idx}]"
            if ov.type not in VALID_OVERLAY_TYPES:
                errors.append(
                    ValidationIssue(
                        "error",
                        sid,
                        f"{ov_field}.type",
                        f"Tipo de overlay inválido '{ov.type}'. Válidos: {sorted(VALID_OVERLAY_TYPES)}.",
                    )
                )
            else:
                allowed_ov = OVERLAY_ALLOWED_PROPS.get(ov.type, frozenset())
                for prop_name in ov.props:
                    if prop_name not in allowed_ov:
                        matches = difflib.get_close_matches(prop_name, allowed_ov, n=3, cutoff=0.5)
                        hint = f" ¿Quisiste decir: {', '.join(matches)}?" if matches else ""
                        errors.append(
                            ValidationIssue(
                                "error",
                                sid,
                                f"{ov_field}.props.{prop_name}",
                                f"Prop desconocido '{prop_name}' para overlay '{ov.type}'.{hint}",
                            )
                        )
            if ov.position not in VALID_OVERLAY_POSITIONS:
                errors.append(
                    ValidationIssue(
                        "error",
                        sid,
                        f"{ov_field}.position",
                        f"Posición de overlay inválida '{ov.position}'. Válidas: {sorted(VALID_OVERLAY_POSITIONS)}.",
                    )
                )
            if ov.start_offset < 0:
                errors.append(
                    ValidationIssue(
                        "error",
                        sid,
                        f"{ov_field}.start_offset",
                        f"start_offset negativo ({ov.start_offset}).",
                    )
                )
            if ov.duration is not None and ov.duration <= 0:
                errors.append(
                    ValidationIssue(
                        "error",
                        sid,
                        f"{ov_field}.duration",
                        f"duration de overlay inválido ({ov.duration}); debe ser > 0.",
                    )
                )

        if scene.camera is not None:
            for field_name, msg in validate_camera_spec(scene.camera, field_prefix="camera"):
                errors.append(ValidationIssue("error", sid, field_name, msg))

    return ValidationReport(errors=tuple(errors), warnings=tuple(warnings))


_KNOWN_ROOT_KEYS = frozenset(
    {
        "title",
        "duration",
        "aspect_ratio",
        "atmosphere",
        "caption_position",
        "presentation",
        "brand",
        "category",
        "audio_src",
        "voice_src",
        "ambient_bed",
        "music",
        "music_volume",
        "clip_audio",
        "clip_audio_volume",
        "camera_motion",
        "film_grain",
        "voice_polish",
        "words_per_group",
        "emphasis_words",
        "camera",
        "postfx",
        "scenes",
    }
)
_KNOWN_SCENE_KEYS = frozenset(
    {
        "id",
        "start",
        "end",
        "cue_word",
        "headline",
        "badge",
        "component",
        "props",
        "transition",
        "sfx",
        "sfx_volume",
        "accent",
        "atmosphere",
        "theme",
        "camera",
        "overlays",
    }
)
_KNOWN_OVERLAY_KEYS = frozenset({"type", "position", "start_offset", "duration", "accent", "props"})


def validate_storyboard_file(
    path: Path,
    *,
    project_dir: Path | None = None,
) -> ValidationReport:
    """Carga un `storyboard.json` y ejecuta la validación estática completa (incluyendo claves desconocidas)."""
    import json

    raw_warnings: list[ValidationIssue] = []
    raw_data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw_data, dict):
        for root_key in raw_data:
            if root_key not in _KNOWN_ROOT_KEYS:
                close = difflib.get_close_matches(root_key, sorted(_KNOWN_ROOT_KEYS), n=1)
                hint = f" ¿Quisiste decir '{close[0]}'?" if close else ""
                raw_warnings.append(
                    ValidationIssue(
                        "warning",
                        None,
                        root_key,
                        f"Clave raíz desconocida '{root_key}' en storyboard.json (será ignorada).{hint}",
                    )
                )
    if isinstance(raw_data, dict) and isinstance(raw_data.get("scenes"), list):
        for idx, raw_scene in enumerate(raw_data["scenes"]):
            if not isinstance(raw_scene, dict):
                continue
            sid = str(raw_scene.get("id") or f"scene_{idx + 1}")
            for key in raw_scene:
                if key not in _KNOWN_SCENE_KEYS:
                    hint = " Usa 'end' en lugar de 'duration'." if key == "duration" else ""
                    raw_warnings.append(
                        ValidationIssue(
                            "warning",
                            sid,
                            key,
                            f"Clave desconocida '{key}' en escena '{sid}' (será ignorada).{hint}",
                        )
                    )
            raw_overlays = raw_scene.get("overlays")
            if isinstance(raw_overlays, list):
                for ov_idx, raw_ov in enumerate(raw_overlays):
                    if not isinstance(raw_ov, dict):
                        continue
                    for ov_key in raw_ov:
                        if ov_key not in _KNOWN_OVERLAY_KEYS:
                            raw_warnings.append(
                                ValidationIssue(
                                    "warning",
                                    sid,
                                    f"overlays[{ov_idx}].{ov_key}",
                                    (
                                        f"Clave desconocida '{ov_key}' en overlay[{ov_idx}]; "
                                        f"¿quisiste anidarla dentro de 'props'?"
                                    ),
                                )
                            )

    spec = load_storyboard(path)
    effective_project = project_dir if project_dir is not None else path.parent
    report = validate_storyboard(spec, project_dir=effective_project)
    if not raw_warnings:
        return report
    return ValidationReport(
        errors=report.errors,
        warnings=tuple([*report.warnings, *raw_warnings]),
    )
