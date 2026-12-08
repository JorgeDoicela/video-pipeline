"""Ingesta y normalización determinista desde `<proyecto>/inbox/` hacia `<proyecto>/assets/`."""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from video_pipeline.brief.exporter import render_prompts_markdown
from video_pipeline.brief.models import (
    INBOX_DIRNAME,
    PROMPTS_FILENAME,
    BriefAssetSpec,
    evaluate_brief_status,
    find_inbox_match_for_spec,
    load_assets_brief,
    resolve_brief_path,
)
from video_pipeline.domain.runtime import resolve_ffmpeg
from video_pipeline.integrations.assets.video_prep import prepare_video_for_hyperframes
from video_pipeline.integrations.image.processor import ASPECT_PRESETS, process_image_pipeline

PROCESSED_SUBDIR = ".processed"


@dataclass(frozen=True)
class IngestedAssetRecord:
    """Registro de procesamiento de un asset durante `brief ingest`."""

    id: str
    kind: str
    source: str
    target: str
    action: str  # "ingested" | "would_ingest" | "skipped_ready"

    def to_dict(self) -> dict[str, str]:
        return {
            "id": self.id,
            "kind": self.kind,
            "source": self.source,
            "target": self.target,
            "action": self.action,
        }


@dataclass(frozen=True)
class BriefIngestReport:
    """Resultado estructurado de la ingesta desde `inbox/`."""

    project_dir: Path
    brief_path: Path
    ingested: tuple[IngestedAssetRecord, ...] = ()
    skipped: tuple[IngestedAssetRecord, ...] = ()
    unmatched: tuple[str, ...] = ()
    pending: tuple[str, ...] = ()
    dry_run: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": True,
            "project": str(self.project_dir),
            "brief": str(self.brief_path),
            "dry_run": self.dry_run,
            "ingested_count": len(self.ingested),
            "skipped_count": len(self.skipped),
            "unmatched_count": len(self.unmatched),
            "pending_count": len(self.pending),
            "ingested": [r.to_dict() for r in self.ingested],
            "skipped": [r.to_dict() for r in self.skipped],
            "unmatched": list(self.unmatched),
            "pending": list(self.pending),
        }


def normalize_audio_to_wav(src: Path, dst: Path) -> Path:
    """Convierte cualquier audio (.mp3, .m4a, .ogg, .wav, .flac) a WAV PCM 48kHz 16-bit estéreo."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg_bin = resolve_ffmpeg()
    cmd = [
        ffmpeg_bin,
        "-y",
        "-i",
        str(src),
        "-ar",
        "48000",
        "-ac",
        "2",
        "-c:a",
        "pcm_s16le",
        str(dst),
    ]
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    except subprocess.CalledProcessError as exc:
        err_tail = (exc.stderr or b"").decode("utf-8", errors="replace").strip().splitlines()[-6:]
        detail = "\n".join(err_tail) if err_tail else str(exc)
        raise RuntimeError(
            f"Error de FFmpeg normalizando audio '{src.name}' -> '{dst.name}':\n{detail}"
        ) from exc
    return dst


def _normalize_single_asset(spec: BriefAssetSpec, src_file: Path, target_path: Path) -> Path:
    """Aplica la normalización técnica específica del tipo de asset para HyperFrames."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    if spec.kind == "video":
        return prepare_video_for_hyperframes(
            src_file,
            target_path,
            fps=30,
            gop=30,
            strip_audio=spec.strip_audio,
        )
    if spec.kind in {"tts", "audio", "music"}:
        return normalize_audio_to_wav(src_file, target_path)
    if spec.kind == "image":
        aspect = spec.aspect_ratio if spec.aspect_ratio in ASPECT_PRESETS else None
        return process_image_pipeline(
            src_file,
            target_path,
            aspect=aspect,
            width=spec.width,
            height=spec.height,
        )
    raise ValueError(f"Tipo de asset no soportado para ingesta: '{spec.kind}'.")


def _archive_processed_file(src_file: Path, inbox_dir: Path) -> Path:
    processed_dir = inbox_dir / PROCESSED_SUBDIR
    processed_dir.mkdir(parents=True, exist_ok=True)
    dest = processed_dir / src_file.name
    if dest.exists():
        dest.unlink()
    shutil.move(str(src_file), str(dest))
    return dest


def ingest_brief_inbox(
    project_or_brief: Path | str,
    *,
    dry_run: bool = False,
    overwrite: bool = False,
    keep_inbox: bool = False,
) -> BriefIngestReport:
    """
    Escanea `<proyecto>/inbox/`, empareja cada archivo con `assets_brief.json`,
    normaliza al contrato de HyperFrames y archiva los originales en `inbox/.processed/`.
    """
    project_dir, brief_path = resolve_brief_path(project_or_brief)
    brief = load_assets_brief(brief_path)
    inbox_dir = project_dir / INBOX_DIRNAME
    inbox_dir.mkdir(parents=True, exist_ok=True)

    ingested: list[IngestedAssetRecord] = []
    skipped: list[IngestedAssetRecord] = []
    pending: list[str] = []
    consumed_sources: set[Path] = set()

    for idx_1, spec in enumerate(brief.assets, start=1):
        target_path = (project_dir / spec.target).resolve()
        already_ready = target_path.is_file() and target_path.stat().st_size > 0
        if already_ready and not overwrite:
            skipped.append(
                IngestedAssetRecord(
                    id=spec.id,
                    kind=spec.kind,
                    source="",
                    target=spec.target,
                    action="skipped_ready",
                )
            )
            continue

        src_file = find_inbox_match_for_spec(inbox_dir, spec, idx_1)
        if src_file is None:
            pending.append(spec.id)
            continue

        consumed_sources.add(src_file.resolve())
        if dry_run:
            ingested.append(
                IngestedAssetRecord(
                    id=spec.id,
                    kind=spec.kind,
                    source=src_file.name,
                    target=spec.target,
                    action="would_ingest",
                )
            )
            continue

        _normalize_single_asset(spec, src_file, target_path)
        if not keep_inbox:
            _archive_processed_file(src_file, inbox_dir)
        ingested.append(
            IngestedAssetRecord(
                id=spec.id,
                kind=spec.kind,
                source=src_file.name,
                target=spec.target,
                action="ingested",
            )
        )

    unmatched: list[str] = []
    for candidate in sorted(inbox_dir.iterdir()):
        if not candidate.is_file() or candidate.name.startswith("."):
            continue
        if candidate.resolve() not in consumed_sources:
            unmatched.append(candidate.name)

    # Sincronizar PROMPTS.md si ya existe para reflejar los nuevos checkboxes [x] READY
    prompts_file = project_dir / PROMPTS_FILENAME
    if not dry_run and ingested and prompts_file.is_file():
        updated_status = evaluate_brief_status(brief_path)
        prompts_file.write_text(render_prompts_markdown(brief, updated_status), encoding="utf-8")

    return BriefIngestReport(
        project_dir=project_dir,
        brief_path=brief_path,
        ingested=tuple(ingested),
        skipped=tuple(skipped),
        unmatched=tuple(unmatched),
        pending=tuple(pending),
        dry_run=dry_run,
    )
