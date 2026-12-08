"""Conmutación selectiva a Google Gemini API (`brief fulfill`) únicamente para assets PENDING."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from video_pipeline.brief.models import (
    BriefAssetSpec,
    load_assets_brief,
    resolve_brief_path,
)
from video_pipeline.integrations import genai as _genai

GENAI_SUPPORTED_KINDS: frozenset[str] = frozenset({"video", "image", "tts", "music"})


@dataclass(frozen=True)
class FulfillAssetRecord:
    """Resultado por asset durante `brief fulfill`."""

    id: str
    kind: str
    target: str
    action: str  # "generated" | "would_generate" | "skipped_ready" | "skipped_filtered" | "skipped_unsupported"
    detail: str = ""

    def to_dict(self) -> dict[str, str]:
        return {
            "id": self.id,
            "kind": self.kind,
            "target": self.target,
            "action": self.action,
            "detail": self.detail,
        }


@dataclass(frozen=True)
class BriefFulfillReport:
    """Reporte estructurado de resolución selectiva vía API."""

    project_dir: Path
    brief_path: Path
    quality: str
    dry_run: bool
    records: tuple[FulfillAssetRecord, ...] = ()

    @property
    def generated_count(self) -> int:
        return sum(1 for r in self.records if r.action in {"generated", "would_generate"})

    @property
    def skipped_count(self) -> int:
        return sum(1 for r in self.records if r.action.startswith("skipped_"))

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": True,
            "project": str(self.project_dir),
            "brief": str(self.brief_path),
            "quality": self.quality,
            "dry_run": self.dry_run,
            "generated_count": self.generated_count,
            "skipped_count": self.skipped_count,
            "records": [r.to_dict() for r in self.records],
        }


def _resolve_reference_paths(project_dir: Path, spec: BriefAssetSpec) -> list[str] | None:
    if not spec.references:
        return None
    resolved: list[str] = []
    for ref in spec.references:
        cand = (project_dir / ref).resolve()
        if not cand.is_file():
            raise FileNotFoundError(
                f"Asset '{spec.id}': archivo de referencia inexistente '{ref}'."
            )
        resolved.append(str(cand))
    return resolved


def _dispatch_genai_generation(
    project_dir: Path,
    spec: BriefAssetSpec,
    target_path: Path,
    *,
    quality: str,
    force: bool,
) -> str:
    """Invoca el conector `integrations/genai/` para un asset concreto y devuelve el modelo usado."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    refs = _resolve_reference_paths(project_dir, spec)

    if spec.kind == "image":
        preset = _genai.resolve_quality_preset(
            "image",
            quality=quality,
            image_size=spec.size,
        )
        mime_type = "image/jpeg" if target_path.suffix.lower() in {".jpg", ".jpeg"} else None
        _genai.generate_genai_image(
            spec.prompt,
            reference_images=refs,
            model=preset["model"],
            aspect_ratio=spec.aspect_ratio,
            image_size=preset["image_size"],
            mime_type=mime_type,
            output_path=target_path,
        )
        return str(preset["model"])

    if spec.kind == "video":
        preset = _genai.resolve_quality_preset(
            "video",
            quality=quality,
            resolution=spec.resolution,
        )
        _genai.generate_genai_video(
            spec.prompt,
            model=preset["model"],
            aspect_ratio=spec.aspect_ratio or "16:9",
            duration=int(round(float(spec.duration))) if spec.duration is not None else None,
            resolution=preset["resolution"],
            reference_images=refs,
            hyperframes_ready=True,
            keep_output_audio=not spec.strip_audio,
            output_path=target_path,
        )
        return str(preset["model"])

    if spec.kind == "tts":
        preset = _genai.resolve_quality_preset("tts", quality=quality)
        turns_path = (project_dir / spec.turns_file).resolve() if spec.turns_file else None
        _genai.generate_genai_tts(
            spec.prompt or None,
            turns_file=turns_path,
            voice=spec.voice or "Kore",
            style=spec.style,
            model=preset["model"],
            normalize_wav=True,
            per_turn=turns_path is not None,
            turn_gap=spec.turn_gap,
            force_regenerate=force,
            output_path=target_path,
        )
        return str(preset["model"])

    if spec.kind == "music":
        preset = _genai.resolve_quality_preset("music", quality="prod")
        _genai.generate_genai_music(
            spec.prompt,
            reference_images=refs,
            model=preset["model"],
            normalize_wav=True,
            output_path=target_path,
        )
        return str(preset["model"])

    raise ValueError(f"Tipo de asset no soportado por GenAI: '{spec.kind}'.")


def fulfill_brief_with_api(
    project_or_brief: Path | str,
    *,
    only_ids: set[str] | list[str] | tuple[str, ...] | None = None,
    kinds: set[str] | list[str] | tuple[str, ...] | None = None,
    quality: str = "prod",
    dry_run: bool = False,
    force: bool = False,
) -> BriefFulfillReport:
    """
    Genera vía Google Gemini API únicamente los assets PENDING del manifiesto `assets_brief.json`,
    omitiendo automáticamente todos los que ya fueron ingeridos manualmente desde `inbox/`.
    """
    project_dir, brief_path = resolve_brief_path(project_or_brief)
    brief = load_assets_brief(brief_path)

    only_set = {item.strip() for item in (only_ids or ()) if item.strip()}
    kind_set = {item.strip().lower() for item in (kinds or ()) if item.strip()}

    if only_set:
        known_ids = {s.id for s in brief.assets}
        unknown = sorted(only_set - known_ids)
        if unknown:
            raise ValueError(f"ID(s) no declarados en '{brief_path.name}': {', '.join(unknown)}.")

    records: list[FulfillAssetRecord] = []
    for spec in brief.assets:
        if only_set and spec.id not in only_set:
            records.append(
                FulfillAssetRecord(
                    id=spec.id,
                    kind=spec.kind,
                    target=spec.target,
                    action="skipped_filtered",
                    detail="omitido por --only",
                )
            )
            continue

        if kind_set and spec.kind not in kind_set:
            records.append(
                FulfillAssetRecord(
                    id=spec.id,
                    kind=spec.kind,
                    target=spec.target,
                    action="skipped_filtered",
                    detail="omitido por --kind",
                )
            )
            continue

        if spec.kind not in GENAI_SUPPORTED_KINDS:
            records.append(
                FulfillAssetRecord(
                    id=spec.id,
                    kind=spec.kind,
                    target=spec.target,
                    action="skipped_unsupported",
                    detail="tipo local sin generador GenAI",
                )
            )
            continue

        target_path = (project_dir / spec.target).resolve()
        if target_path.is_file() and target_path.stat().st_size > 0 and not force:
            records.append(
                FulfillAssetRecord(
                    id=spec.id,
                    kind=spec.kind,
                    target=spec.target,
                    action="skipped_ready",
                    detail="ya existe en assets/ (usa --force para regenerar)",
                )
            )
            continue

        if spec.kind == "tts" and spec.turns_file:
            turns_path = (project_dir / spec.turns_file).resolve()
            if not turns_path.is_file():
                raise FileNotFoundError(
                    f"Asset '{spec.id}': no se encontró turns_file '{spec.turns_file}'."
                )

        if dry_run:
            preset = _genai.resolve_quality_preset(
                spec.kind,
                quality="prod" if spec.kind == "music" else quality,
                image_size=spec.size if spec.kind == "image" else None,
                resolution=spec.resolution if spec.kind == "video" else None,
            )
            records.append(
                FulfillAssetRecord(
                    id=spec.id,
                    kind=spec.kind,
                    target=spec.target,
                    action="would_generate",
                    detail=f"model={preset['model']}",
                )
            )
            continue

        used_model = _dispatch_genai_generation(
            project_dir,
            spec,
            target_path,
            quality=quality,
            force=force,
        )
        records.append(
            FulfillAssetRecord(
                id=spec.id,
                kind=spec.kind,
                target=spec.target,
                action="generated",
                detail=f"model={used_model}",
            )
        )

    return BriefFulfillReport(
        project_dir=project_dir,
        brief_path=brief_path,
        quality=quality,
        dry_run=dry_run,
        records=tuple(records),
    )
