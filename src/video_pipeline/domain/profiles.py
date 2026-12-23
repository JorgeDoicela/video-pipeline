"""Gestión de perfiles declarativos de canal/cliente (`profiles/*.json`)."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from video_pipeline.audio.color import COLOR_PRESETS
from video_pipeline.design.catalog import (
    CAPTION_STYLES,
    DEFAULT_DESIGN,
    DESIGN_SYSTEMS,
    LAYOUT_VARIANTS,
    MOTION_PROFILES,
    THEMES,
)
from video_pipeline.design.renderer import parse_set_overrides
from video_pipeline.domain.paths import (
    resolve_profile_search_dirs,
    resolve_profile_write_dir,
    sanitize_channel_path,
    sanitize_slug,
)
from video_pipeline.domain.runtime import REPO_ROOT
from video_pipeline.scenes.postfx import POSTFX_PRESETS

PROFILES_DIR = REPO_ROOT / "profiles"
AVAILABLE_TEMPLATES: dict[str, str] = {
    "explainer_scenes_9_16": "Formato vertical 9:16 (1080x1920) multi-escena estilo Vox/Explainer con SVG animados, UI mockups y SFX",
    "explainer_scenes_16_9": "Formato horizontal 16:9 (1920x1080) multi-escena faceless para ensayos, tutoriales y explicativos",
    "short_quote_9_16": "Formato vertical 9:16 (1080x1920) para citas, versículos, reflexiones y narrativa breve",
    "short_tech_9_16": "Formato vertical 9:16 (1080x1920) para tips técnicos y código en TikTok/Reels/Shorts",
    "talking_head_9_16": "Video vertical 9:16 (1080x1920) con presentador y subtítulos en zona segura",
    "editorial_16_9": "Formato horizontal 16:9 (1920x1080) para narrativa histórica, bíblica, ensayos y puntos clave",
    "talking_head_16_9": "Video horizontal 16:9 (1920x1080) con presentador, lower-third animado y subtítulos cinéticos",
    "cinema_full_bleed_16_9": "Formato horizontal 16:9 (1920x1080) full-bleed con capa Three.js WebGL determinista, 3 actos continuos y CTA SVG simétrico",
    "cinema_full_bleed_9_16": "Formato vertical 9:16 (1080x1920) full-bleed con capa Three.js WebGL determinista, 3 actos continuos y CTA SVG simétrico",
    "one_take_16_9": "Formato horizontal 16:9 (1920x1080) de cámara continua One-Take 2D/2.5D con runtime pipeline-camera.js y manifiesto audio_mix.json",
    "one_take_9_16": "Formato vertical 9:16 (1080x1920) de cámara continua One-Take 2D/2.5D con runtime pipeline-camera.js y manifiesto audio_mix.json",
}
VALID_TEMPLATES: tuple[str, ...] = tuple(AVAILABLE_TEMPLATES.keys())
VALID_PROFILE_POSTFX: tuple[str, ...] = tuple(POSTFX_PRESETS.keys())
VALID_PROFILE_COLOR_GRADES: tuple[str, ...] = tuple(sorted(COLOR_PRESETS.keys()))
_DRIVE_PREFIX_RE = re.compile(r"^[a-zA-Z]:")


def _is_unsafe_relative_lut(raw_str: str, raw_norm: str, path_obj: Path) -> bool:
    """Detecta path traversal y rutas ancladas/drive-relative (ej. `/x`, `\\x`, `D:x`) en Windows/POSIX."""
    if path_obj.is_absolute():
        return False
    norm_path = Path(raw_norm)
    return (
        ".." in norm_path.parts
        or raw_norm.startswith("/")
        or raw_str.startswith(("/", "\\"))
        or bool(_DRIVE_PREFIX_RE.match(raw_norm))
        or bool(norm_path.anchor)
    )


@dataclass(frozen=True)
class ChannelProfile:
    """Especificación inmutable y reutilizable de identidad audiovisual para un canal o cliente."""

    slug: str
    name: str
    description: str = ""
    channel: str = ""
    template: str = "explainer_scenes_9_16"
    design: str = DEFAULT_DESIGN
    style: str | None = None
    layout: str | None = None
    motion: str | None = None
    caption_style: str | None = None
    overrides: dict[str, str] = field(default_factory=dict)
    brand: str = ""
    category: str = ""
    music: str | None = None
    music_volume: float = 0.14
    ambient_bed: bool = False
    voice_polish: bool = False
    words_per_group: int | None = None
    whisper_model: str = "base"
    language: str = "es"
    whisper_prompt: str | None = None
    whisper_hotwords: str | None = None
    replacements: dict[str, str] = field(default_factory=dict)
    output_root: str | None = None
    postfx: str | None = None
    color_grade: str | None = None
    lut: str | None = None


def _validate_profile_payload(data: dict[str, Any], fallback_slug: str) -> ChannelProfile:
    """Valida el esquema y los tokens declarados en un archivo JSON de perfil de canal."""
    slug = sanitize_slug(str(data.get("slug") or fallback_slug), label="slug de perfil")
    name = str(data.get("name") or slug).strip()
    template = str(data.get("template") or "explainer_scenes_9_16").strip()
    if template not in VALID_TEMPLATES:
        raise ValueError(
            f"Perfil '{slug}': plantilla '{template}' inválida. "
            f"Opciones: {', '.join(VALID_TEMPLATES)}."
        )
    design = str(data.get("design") or DEFAULT_DESIGN).strip()
    if design not in DESIGN_SYSTEMS:
        raise ValueError(
            f"Perfil '{slug}': diseño '{design}' inválido. Opciones: {', '.join(DESIGN_SYSTEMS)}."
        )

    style = data.get("style")
    if style is not None and style not in THEMES:
        raise ValueError(
            f"Perfil '{slug}': tema '{style}' inválido. Opciones: {', '.join(THEMES)}."
        )

    layout = data.get("layout")
    if layout is not None and layout not in LAYOUT_VARIANTS:
        raise ValueError(
            f"Perfil '{slug}': layout '{layout}' inválido. Opciones: {', '.join(LAYOUT_VARIANTS)}."
        )

    motion = data.get("motion")
    if motion is not None and motion not in MOTION_PROFILES:
        raise ValueError(
            f"Perfil '{slug}': motion '{motion}' inválido. Opciones: {', '.join(MOTION_PROFILES)}."
        )

    caption_style = data.get("caption_style")
    if caption_style is not None and caption_style not in CAPTION_STYLES:
        raise ValueError(
            f"Perfil '{slug}': caption_style '{caption_style}' inválido. "
            f"Opciones: {', '.join(CAPTION_STYLES)}."
        )

    raw_overrides = data.get("overrides") or {}
    if not isinstance(raw_overrides, dict):
        raise ValueError(f"Perfil '{slug}': 'overrides' debe ser un objeto JSON clave-valor.")
    validated_overrides = parse_set_overrides([f"{k}={v}" for k, v in raw_overrides.items()])

    raw_replacements = data.get("replacements") or {}
    if not isinstance(raw_replacements, dict):
        raise ValueError(f"Perfil '{slug}': 'replacements' debe ser un objeto JSON clave-valor.")
    replacements = {
        str(k).strip(): str(v).strip()
        for k, v in raw_replacements.items()
        if str(k).strip() and str(v).strip()
    }

    channel_raw = str(data.get("channel") or "").strip()
    channel_path = sanitize_channel_path(channel_raw)
    channel_str = channel_path.as_posix() if channel_path else ""

    wpg = data.get("words_per_group")
    if wpg is not None:
        wpg = int(wpg)
        if wpg <= 0:
            raise ValueError(f"Perfil '{slug}': 'words_per_group' debe ser mayor a 0.")

    postfx_raw = data.get("postfx")
    postfx_val: str | None = None
    if postfx_raw is not None and str(postfx_raw).strip():
        postfx_val = str(postfx_raw).strip().lower()
        if postfx_val not in VALID_PROFILE_POSTFX:
            raise ValueError(
                f"Perfil '{slug}': postfx '{postfx_val}' inválido. "
                f"Opciones: {', '.join(VALID_PROFILE_POSTFX)}."
            )

    color_grade_raw = data.get("color_grade")
    color_grade_val: str | None = None
    if color_grade_raw is not None and str(color_grade_raw).strip():
        color_grade_val = str(color_grade_raw).strip().lower()
        if color_grade_val not in VALID_PROFILE_COLOR_GRADES:
            raise ValueError(
                f"Perfil '{slug}': color_grade '{color_grade_val}' inválido. "
                f"Opciones: {', '.join(VALID_PROFILE_COLOR_GRADES)}."
            )

    lut_raw = data.get("lut")
    lut_val: str | None = None
    if lut_raw is not None and str(lut_raw).strip():
        lut_val = str(lut_raw).strip()
        lut_norm = lut_val.replace("\\", "/")
        lut_path_obj = Path(lut_val)
        if lut_path_obj.suffix.lower() != ".cube":
            raise ValueError(f"Perfil '{slug}': lut '{lut_val}' debe tener extensión '.cube'.")
        if _is_unsafe_relative_lut(lut_val, lut_norm, lut_path_obj):
            raise ValueError(
                f"Perfil '{slug}': ruta de lut inválida (path traversal bloqueado): '{lut_val}'."
            )

    return ChannelProfile(
        slug=slug,
        name=name,
        description=str(data.get("description") or "").strip(),
        channel=channel_str,
        template=str(data.get("template") or "explainer_scenes_9_16").strip(),
        design=design,
        style=str(style) if style is not None else None,
        layout=str(layout) if layout is not None else None,
        motion=str(motion) if motion is not None else None,
        caption_style=str(caption_style) if caption_style is not None else None,
        overrides=validated_overrides,
        brand=str(data.get("brand") or "").strip(),
        category=str(data.get("category") or "").strip(),
        music=str(data["music"]).strip() if data.get("music") else None,
        music_volume=float(data.get("music_volume", 0.14)),
        ambient_bed=bool(data.get("ambient_bed", False)),
        voice_polish=bool(data.get("voice_polish", False)),
        words_per_group=wpg,
        whisper_model=str(data.get("whisper_model") or "base").strip(),
        language=str(data.get("language") or "es").strip(),
        whisper_prompt=str(data["whisper_prompt"]).strip() if data.get("whisper_prompt") else None,
        whisper_hotwords=(
            str(data["whisper_hotwords"]).strip() if data.get("whisper_hotwords") else None
        ),
        replacements=replacements,
        output_root=str(data["output_root"]).strip() if data.get("output_root") else None,
        postfx=postfx_val,
        color_grade=color_grade_val,
        lut=lut_val,
    )


def resolve_profile_lut_path(
    lut_ref: str | Path,
    *,
    workspace_root: str | Path | None = None,
) -> Path:
    """
    Resuelve la ruta de un LUT `.cube` declarado en un perfil de canal.
    Prioridad: ruta absoluta -> `<workspace>/<lut>` -> `<workspace>/assets/luts/<lut>`
    -> `<repo>/<lut>` -> `<repo>/assets/luts/<lut>`.
    """
    raw_str = str(lut_ref).strip()
    raw_norm = raw_str.replace("\\", "/")
    raw_path = Path(raw_str).expanduser()
    if raw_path.suffix.lower() != ".cube":
        raise ValueError(f"Ruta de LUT '{lut_ref}' debe tener extensión '.cube'.")
    if raw_path.is_absolute():
        return raw_path.resolve()
    if _is_unsafe_relative_lut(raw_str, raw_norm, raw_path):
        raise ValueError(f"Ruta de LUT inválida (path traversal bloqueado): '{lut_ref}'.")

    rel_path = Path(raw_norm)
    candidate_pairs: list[tuple[Path, Path]] = []
    ws: Path | None = None
    if workspace_root is not None:
        ws = Path(workspace_root).expanduser().resolve()
        candidate_pairs.append((ws, ws / rel_path))
        candidate_pairs.append((ws / "assets" / "luts", ws / "assets" / "luts" / rel_path))
    repo_resolved = REPO_ROOT.resolve()
    candidate_pairs.append((repo_resolved, repo_resolved / rel_path))
    candidate_pairs.append(
        (repo_resolved / "assets" / "luts", repo_resolved / "assets" / "luts" / rel_path)
    )

    for base_dir, cand in candidate_pairs:
        cand_resolved = cand.resolve()
        if cand_resolved.is_relative_to(base_dir.resolve()) and cand_resolved.is_file():
            return cand_resolved
    if ws is not None:
        return (
            (ws / rel_path).resolve()
            if len(rel_path.parts) > 1
            else (ws / "assets" / "luts" / rel_path).resolve()
        )
    return (
        (repo_resolved / rel_path).resolve()
        if len(rel_path.parts) > 1
        else (repo_resolved / "assets" / "luts" / rel_path).resolve()
    )


def resolve_profile_path(
    profile_ref: str | Path,
    profiles_dir: Path | None = None,
    workspace_root: str | Path | None = None,
) -> Path:
    """
    Resuelve un slug de perfil ('tech_short', 'cliente_acme') o ruta directa a archivo .json.
    Busca primero en <workspace>/profiles/ (si hay workspace externo activo) y luego en profiles/ del motor.
    """
    ref_path = Path(profile_ref)
    if ref_path.is_file():
        return ref_path

    slug = str(profile_ref).removesuffix(".json")
    search_dirs = resolve_profile_search_dirs(
        profiles_dir=profiles_dir, workspace_root=workspace_root
    )
    available: list[str] = []
    for base in search_dirs:
        base_resolved = base.resolve()
        candidate = (base_resolved / f"{slug}.json").resolve()
        if candidate.is_relative_to(base_resolved) and candidate.is_file():
            return candidate
        if base.exists():
            for p in sorted(base.glob("*.json")):
                if p.stem not in available:
                    available.append(p.stem)

    hint = f" Disponibles: {', '.join(available)}." if available else ""
    raise FileNotFoundError(f"No se encontró el perfil de canal '{profile_ref}'.{hint}")


def load_profile(
    profile_ref: str | Path,
    profiles_dir: Path | None = None,
    workspace_root: str | Path | None = None,
) -> ChannelProfile:
    """Carga y valida un perfil de canal desde el workspace activo, profiles/<slug>.json o ruta directa."""
    path = resolve_profile_path(
        profile_ref, profiles_dir=profiles_dir, workspace_root=workspace_root
    )
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"JSON inválido en perfil '{path}': {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"El perfil '{path}' debe contener un objeto JSON en la raíz.")
    return _validate_profile_payload(data, fallback_slug=path.stem)


def list_profiles(
    profiles_dir: Path | None = None,
    workspace_root: str | Path | None = None,
) -> list[ChannelProfile]:
    """
    Devuelve todos los perfiles válidos disponibles en la cascada
    (<workspace>/profiles/ con prioridad sobre profiles/ semilla del motor), sin duplicados por slug.
    """
    search_dirs = resolve_profile_search_dirs(
        profiles_dir=profiles_dir, workspace_root=workspace_root
    )
    seen_slugs: set[str] = set()
    result: list[ChannelProfile] = []
    for base in search_dirs:
        if not base.exists():
            continue
        for p in sorted(base.glob("*.json")):
            prof = load_profile(p, profiles_dir=base)
            if prof.slug not in seen_slugs:
                seen_slugs.add(prof.slug)
                result.append(prof)
    return result


def save_profile(
    profile: ChannelProfile,
    profiles_dir: Path | None = None,
    force: bool = False,
    *,
    workspace_root: str | Path | None = None,
    global_repo: bool = False,
) -> Path:
    """
    Persiste un perfil de canal validado en <workspace>/profiles/<slug>.json cuando hay
    workspace externo activo (o en profiles/<slug>.json del repo solo si no hay workspace
    externo o se especifica global_repo=True).
    """
    validated = _validate_profile_payload(asdict(profile), fallback_slug=profile.slug)
    payload = asdict(validated)
    base = resolve_profile_write_dir(
        profiles_dir=profiles_dir,
        workspace_root=workspace_root,
        global_repo=global_repo,
    )
    base.mkdir(parents=True, exist_ok=True)
    base_resolved = base.resolve()
    target = (base_resolved / f"{validated.slug}.json").resolve()
    if not target.is_relative_to(base_resolved):
        raise ValueError(f"Slug de perfil inválido '{validated.slug}' (path traversal bloqueado).")
    if target.exists() and not force:
        raise FileExistsError(
            f"El perfil '{validated.slug}' ya existe en {target}. Usa --force para sobrescribir."
        )
    target.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return target


def print_profiles_table(profiles: list[ChannelProfile], as_json: bool = False) -> None:
    if as_json:
        print(json.dumps([asdict(p) for p in profiles], indent=2, ensure_ascii=False))
        return
    if not profiles:
        print(
            "No hay perfiles registrados en profiles/. Crea uno con 'video_pipeline profiles init'."
        )
        return
    print("\n=== PERFILES DE CANAL / CLIENTE (profiles/) ===")
    for p in profiles:
        ch = p.channel or "(raíz)"
        print(f"  * {p.slug:<20} : {p.name}")
        print(
            f"    Canal: {ch} | Plantilla: {p.template} | Diseño: {p.design}"
            + (f" / {p.style}" if p.style else "")
            + (f" | Música: {p.music}" if p.music else "")
            + (f" | PostFX: {p.postfx}" if p.postfx else "")
            + (f" | Color: {p.color_grade}" if p.color_grade else "")
            + (f" | LUT: {p.lut}" if p.lut else "")
        )
        if p.description:
            print(f"    Descripción: {p.description}")
    print()
