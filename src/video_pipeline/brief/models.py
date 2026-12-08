"""Modelo de dominio, validación y estado del manifiesto híbrido `assets_brief.json`."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from video_pipeline.domain.paths import sanitize_slug

BRIEF_FILENAME = "assets_brief.json"
INBOX_DIRNAME = "inbox"
PROMPTS_FILENAME = "PROMPTS.md"

VALID_ASSET_KINDS: tuple[str, ...] = ("video", "image", "tts", "audio", "music")

DEFAULT_TARGET_SUBDIR: dict[str, str] = {
    "video": "assets/videos",
    "image": "assets/images",
    "tts": "assets/audio",
    "audio": "assets/audio",
    "music": "assets/music",
}

DEFAULT_EXT_BY_KIND: dict[str, str] = {
    "video": ".mp4",
    "image": ".jpg",
    "tts": ".wav",
    "audio": ".wav",
    "music": ".wav",
}

DEFAULT_TOOL_HINT: dict[str, str] = {
    "video": "Google AI Studio / Flow (Veo / Omni)",
    "image": "Gemini Web / Nano Banana",
    "tts": "Google AI Studio Speech",
    "audio": "Audio local / Freesound CC0",
    "music": "Google AI Studio / Lyria",
}

ALLOWED_INBOX_EXTS: dict[str, tuple[str, ...]] = {
    "video": (".mp4", ".mov", ".webm", ".mkv", ".m4v"),
    "image": (".png", ".jpg", ".jpeg", ".webp"),
    "tts": (".wav", ".mp3", ".m4a", ".ogg", ".flac", ".aac"),
    "audio": (".wav", ".mp3", ".m4a", ".ogg", ".flac", ".aac"),
    "music": (".wav", ".mp3", ".m4a", ".ogg", ".flac", ".aac"),
}


def _validate_safe_rel_target(raw_target: str, label: str = "target") -> str:
    """Valida que una ruta destino sea relativa y segura dentro del proyecto (sin traversal)."""
    cleaned = raw_target.strip().replace("\\", "/")
    if not cleaned:
        raise ValueError(f"El campo '{label}' no puede estar vacío.")
    p = Path(cleaned)
    if p.is_absolute() or cleaned.startswith("/") or ".." in p.parts:
        raise ValueError(
            f"Ruta '{label}' inválida (debe ser relativa dentro del proyecto sin '..'): '{raw_target}'."
        )
    return p.as_posix()


def _validate_asset_id(raw_id: str) -> str:
    cleaned = raw_id.strip()
    if not cleaned:
        raise ValueError("El campo 'id' del asset no puede estar vacío.")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", cleaned):
        raise ValueError(f"ID de asset inválido: '{raw_id}'. Usa solo letras, dígitos, '-' o '_'.")
    return cleaned


@dataclass(frozen=True)
class BriefAssetSpec:
    """Especificación declarativa de un asset externo requerido por un proyecto."""

    id: str
    kind: str
    target: str
    prompt: str = ""
    tool_hint: str = ""
    aspect_ratio: str | None = None
    duration: int | float | None = None
    resolution: str | None = None
    size: str | None = None
    strip_audio: bool = True
    voice: str | None = None
    style: str | None = None
    turns_file: str | None = None
    turn_gap: float = 0.35
    width: int | None = None
    height: int | None = None
    notes: str = ""
    references: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "id": self.id,
            "kind": self.kind,
            "target": self.target,
        }
        if self.tool_hint:
            data["tool_hint"] = self.tool_hint
        if self.prompt:
            data["prompt"] = self.prompt
        if self.aspect_ratio is not None:
            data["aspect_ratio"] = self.aspect_ratio
        if self.duration is not None:
            data["duration"] = self.duration
        if self.resolution is not None:
            data["resolution"] = self.resolution
        if self.size is not None:
            data["size"] = self.size
        if self.kind == "video":
            data["strip_audio"] = self.strip_audio
        if self.voice is not None:
            data["voice"] = self.voice
        if self.style is not None:
            data["style"] = self.style
        if self.turns_file is not None:
            data["turns_file"] = self.turns_file
            data["turn_gap"] = self.turn_gap
        if self.width is not None:
            data["width"] = self.width
        if self.height is not None:
            data["height"] = self.height
        if self.notes:
            data["notes"] = self.notes
        if self.references:
            data["references"] = list(self.references)
        return data


@dataclass(frozen=True)
class AssetsBrief:
    """Manifiesto declarativo completo de requerimientos de assets de un proyecto."""

    project: str
    assets: tuple[BriefAssetSpec, ...] = ()
    version: int = 1
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "version": self.version,
            "project": self.project,
            "assets": [item.to_dict() for item in self.assets],
        }
        if self.notes:
            payload["notes"] = self.notes
        return payload


@dataclass(frozen=True)
class AssetStatusEntry:
    """Estado de disponibilidad de un asset dentro del proyecto."""

    index: int
    id: str
    kind: str
    target: str
    status: str  # "READY" | "INBOX" | "PENDING"
    size_bytes: int = 0
    inbox_match: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "id": self.id,
            "kind": self.kind,
            "target": self.target,
            "status": self.status,
            "size_bytes": self.size_bytes,
            "inbox_match": self.inbox_match,
        }


@dataclass(frozen=True)
class BriefStatusReport:
    """Reporte consolidado del estado de todos los assets de un proyecto."""

    project_dir: Path
    brief_path: Path
    entries: tuple[AssetStatusEntry, ...] = field(default_factory=tuple)

    @property
    def total(self) -> int:
        return len(self.entries)

    @property
    def ready_count(self) -> int:
        return sum(1 for e in self.entries if e.status == "READY")

    @property
    def inbox_count(self) -> int:
        return sum(1 for e in self.entries if e.status == "INBOX")

    @property
    def pending_count(self) -> int:
        return sum(1 for e in self.entries if e.status == "PENDING")

    @property
    def all_ready(self) -> bool:
        return self.total > 0 and self.ready_count == self.total

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": True,
            "project": str(self.project_dir),
            "brief": str(self.brief_path),
            "total": self.total,
            "ready": self.ready_count,
            "inbox": self.inbox_count,
            "pending": self.pending_count,
            "all_ready": self.all_ready,
            "entries": [e.to_dict() for e in self.entries],
        }


def resolve_brief_path(project_or_brief: Path | str) -> tuple[Path, Path]:
    """Devuelve `(project_dir, brief_path)` desde un directorio de proyecto o archivo JSON."""
    p = Path(project_or_brief).resolve()
    if p.is_file():
        return p.parent, p
    return p, p / BRIEF_FILENAME


def load_assets_brief(project_or_brief: Path | str) -> AssetsBrief:
    """Carga y valida `assets_brief.json` aplicando reglas estrictas de esquema y seguridad."""
    _, brief_path = resolve_brief_path(project_or_brief)
    if not brief_path.is_file():
        raise FileNotFoundError(
            f"No se encontró '{brief_path}'. Ejecuta primero `video-pipeline brief init <proyecto>`."
        )
    raw = json.loads(brief_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"El manifiesto '{brief_path}' debe ser un objeto JSON.")

    version = int(raw.get("version", 1))
    project = str(raw.get("project") or brief_path.parent.name).strip()
    notes = str(raw.get("notes", "")).strip()

    raw_assets = raw.get("assets")
    if not isinstance(raw_assets, list):
        raise ValueError("El campo 'assets' en assets_brief.json debe ser una lista JSON.")

    seen_ids: set[str] = set()
    seen_targets: set[str] = set()
    parsed: list[BriefAssetSpec] = []

    for idx, item in enumerate(raw_assets, start=1):
        if not isinstance(item, dict):
            raise ValueError(f"Asset #{idx} inválido: debe ser un objeto JSON.")
        asset_id = _validate_asset_id(str(item.get("id", "")))
        if asset_id in seen_ids:
            raise ValueError(f"ID de asset duplicado en assets_brief.json: '{asset_id}'.")
        seen_ids.add(asset_id)

        kind = str(item.get("kind", "")).strip().lower()
        if kind not in VALID_ASSET_KINDS:
            valid_str = ", ".join(VALID_ASSET_KINDS)
            raise ValueError(
                f"Asset '{asset_id}' tiene kind inválido '{kind}'. Válidos: {valid_str}."
            )

        default_target = f"{DEFAULT_TARGET_SUBDIR[kind]}/{asset_id}{DEFAULT_EXT_BY_KIND[kind]}"
        target = _validate_safe_rel_target(str(item.get("target") or default_target), "target")
        if target in seen_targets:
            raise ValueError(f"Ruta destino duplicada en assets_brief.json: '{target}'.")
        seen_targets.add(target)

        prompt = str(item.get("prompt", "")).strip()
        turns_file_raw = item.get("turns_file")
        turns_file = (
            _validate_safe_rel_target(str(turns_file_raw), "turns_file") if turns_file_raw else None
        )
        if not prompt and not turns_file:
            raise ValueError(
                f"Asset '{asset_id}' debe declarar 'prompt' o 'turns_file' (para TTS por turnos)."
            )

        tool_hint = str(item.get("tool_hint") or DEFAULT_TOOL_HINT[kind]).strip()
        refs_raw = item.get("references") or ()
        if not isinstance(refs_raw, (list, tuple)):
            raise ValueError(f"Asset '{asset_id}': 'references' debe ser una lista.")
        refs = tuple(
            _validate_safe_rel_target(str(r), "references") for r in refs_raw if str(r).strip()
        )

        parsed.append(
            BriefAssetSpec(
                id=asset_id,
                kind=kind,
                target=target,
                prompt=prompt,
                tool_hint=tool_hint,
                aspect_ratio=str(item["aspect_ratio"]).strip()
                if item.get("aspect_ratio")
                else None,
                duration=item.get("duration"),
                resolution=str(item["resolution"]).strip() if item.get("resolution") else None,
                size=str(item["size"]).strip() if item.get("size") else None,
                strip_audio=bool(item.get("strip_audio", True)),
                voice=str(item["voice"]).strip() if item.get("voice") else None,
                style=str(item["style"]).strip() if item.get("style") else None,
                turns_file=turns_file,
                turn_gap=float(item.get("turn_gap", 0.35)),
                width=int(item["width"]) if item.get("width") is not None else None,
                height=int(item["height"]) if item.get("height") is not None else None,
                notes=str(item.get("notes", "")).strip(),
                references=refs,
            )
        )

    return AssetsBrief(
        project=project,
        assets=tuple(parsed),
        version=version,
        notes=notes,
    )


def save_assets_brief(brief: AssetsBrief, output_path: Path | str) -> Path:
    """Guarda un AssetsBrief en disco con formato JSON legible."""
    dest = Path(output_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(
        json.dumps(brief.to_dict(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return dest


def init_assets_brief(project_dir: Path | str, *, force: bool = False) -> Path:
    """Inicializa `<proyecto>/assets_brief.json` semilla y la carpeta `<proyecto>/inbox/`."""
    p_dir = Path(project_dir).resolve()
    p_dir.mkdir(parents=True, exist_ok=True)
    (p_dir / INBOX_DIRNAME).mkdir(parents=True, exist_ok=True)

    brief_path = p_dir / BRIEF_FILENAME
    if brief_path.is_file() and not force:
        raise FileExistsError(f"Ya existe '{brief_path}'. Usa --force si deseas sobrescribirlo.")

    slug = sanitize_slug(p_dir.name, label="proyecto")
    seed = AssetsBrief(
        project=slug,
        notes="Manifiesto híbrido de assets: genera gratis en Google AI Studio / Gemini Web hacia inbox/ o usa `brief fulfill` vía API.",
        assets=(
            BriefAssetSpec(
                id="hero_clip",
                kind="video",
                target="assets/videos/hero_clip.mp4",
                tool_hint=DEFAULT_TOOL_HINT["video"],
                prompt="Describe aquí la toma principal en movimiento (sin texto ni UI superpuesta).",
                aspect_ratio="16:9",
                duration=6,
                resolution="720p",
                strip_audio=True,
            ),
            BriefAssetSpec(
                id="bg_music",
                kind="music",
                target="assets/music/bg_music.wav",
                tool_hint=DEFAULT_TOOL_HINT["music"],
                prompt="Música instrumental limpia de fondo, sin voces, tempo moderado.",
            ),
            BriefAssetSpec(
                id="voiceover",
                kind="tts",
                target="assets/audio/voiceover.wav",
                tool_hint=DEFAULT_TOOL_HINT["tts"],
                prompt="Texto de locución principal o declara 'turns_file': 'turns.json'.",
                voice="Orus",
            ),
        ),
    )
    return save_assets_brief(seed, brief_path)


def find_inbox_match_for_spec(
    inbox_dir: Path,
    spec: BriefAssetSpec,
    index_1: int,
) -> Path | None:
    """
    Busca en `<proyecto>/inbox/` un archivo descargado que corresponda a `spec`:
      1. `<id>.<ext>` (ej. `dani_call.mp4`, `bg_music.mp3`)
      2. `<NN>_<id>*.<ext>` o `<NN>.<ext>` (ej. `01_dani_call.mov`, `01.mp4`)
      3. `<target_stem>.<ext>`
    """
    if not inbox_dir.is_dir():
        return None
    allowed_exts = ALLOWED_INBOX_EXTS.get(spec.kind, ())
    files = [
        f
        for f in sorted(inbox_dir.iterdir())
        if f.is_file() and not f.name.startswith(".") and f.suffix.lower() in allowed_exts
    ]
    if not files:
        return None

    id_lower = spec.id.lower()
    target_stem = Path(spec.target).stem.lower()
    num_prefix = f"{index_1:02d}"

    # Prioridad 1: stem exacto igual al id o target_stem
    for f in files:
        stem = f.stem.lower()
        if stem in (id_lower, target_stem):
            return f

    # Prioridad 2: prefijo numerado exacto (01_dani_call, 01-dani_call o 01)
    for f in files:
        stem = f.stem.lower()
        if (
            stem == num_prefix
            or stem.startswith(f"{num_prefix}_{id_lower}")
            or stem.startswith(f"{num_prefix}-{id_lower}")
            or stem.startswith(f"{num_prefix}_")
            and id_lower in stem
        ):
            return f

    # Prioridad 3: prefijo numerado simple (01_cualquier_cosa.mp4) si el archivo empieza por NN_
    for f in files:
        stem = f.stem.lower()
        if stem.startswith(f"{num_prefix}_") or stem.startswith(f"{num_prefix}-"):
            return f

    return None


def evaluate_brief_status(
    project_or_brief: Path | str,
) -> BriefStatusReport:
    """Evalúa qué assets del brief están READY, esperando en INBOX o PENDING."""
    project_dir, brief_path = resolve_brief_path(project_or_brief)
    brief = load_assets_brief(brief_path)
    inbox_dir = project_dir / INBOX_DIRNAME

    entries: list[AssetStatusEntry] = []
    for idx_1, spec in enumerate(brief.assets, start=1):
        target_path = (project_dir / spec.target).resolve()
        if target_path.is_file() and target_path.stat().st_size > 0:
            entries.append(
                AssetStatusEntry(
                    index=idx_1,
                    id=spec.id,
                    kind=spec.kind,
                    target=spec.target,
                    status="READY",
                    size_bytes=target_path.stat().st_size,
                    inbox_match=None,
                )
            )
            continue

        inbox_hit = find_inbox_match_for_spec(inbox_dir, spec, idx_1)
        if inbox_hit is not None:
            entries.append(
                AssetStatusEntry(
                    index=idx_1,
                    id=spec.id,
                    kind=spec.kind,
                    target=spec.target,
                    status="INBOX",
                    size_bytes=inbox_hit.stat().st_size,
                    inbox_match=inbox_hit.name,
                )
            )
        else:
            entries.append(
                AssetStatusEntry(
                    index=idx_1,
                    id=spec.id,
                    kind=spec.kind,
                    target=spec.target,
                    status="PENDING",
                    size_bytes=0,
                    inbox_match=None,
                )
            )

    return BriefStatusReport(
        project_dir=project_dir,
        brief_path=brief_path,
        entries=tuple(entries),
    )
