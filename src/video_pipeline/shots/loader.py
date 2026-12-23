"""Carga, validación topológica y presets semilla para `shots.json`."""

from __future__ import annotations

import json
import re
from collections import deque
from pathlib import Path
from typing import Any

from video_pipeline.scenes.models import VALID_TRANSITIONS
from video_pipeline.shots.models import (
    PREV_LAST_FRAME_TOKEN,
    VALID_BIBLE_KINDS,
    BibleAssetSpec,
    ShotlistSpec,
    ShotSpec,
)

_ID_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_\-]{0,63}$")
_VALID_ASPECTS = frozenset({"16:9", "9:16"})
_VALID_RESOLUTIONS = frozenset({"360p", "720p", "1080p", "4k"})
_VALID_QUALITIES = frozenset({"draft", "prod"})


def _parse_refs(raw: Any) -> tuple[str, ...]:
    if not raw:
        return ()
    if isinstance(raw, str):
        return (raw.strip(),) if raw.strip() else ()
    if isinstance(raw, list):
        return tuple(str(x).strip() for x in raw if str(x).strip())
    raise ValueError("El campo 'refs' debe ser una lista de IDs o rutas.")


def load_shotlist(path: Path | str) -> ShotlistSpec:
    """Carga un archivo `shots.json` en un `ShotlistSpec` tipado."""
    file_path = Path(path)
    if not file_path.is_file():
        raise FileNotFoundError(f"No se encontró el archivo de shotlist: '{file_path}'.")

    raw = json.loads(file_path.read_text(encoding="utf-8-sig"))
    if not isinstance(raw, dict):
        raise ValueError(f"El archivo '{file_path}' debe ser un objeto JSON.")

    title = str(raw.get("title", "")).strip() or file_path.parent.name
    aspect_ratio = str(raw.get("aspect_ratio", "16:9")).strip()
    resolution = str(raw.get("resolution", "1080p")).strip().lower()
    quality = str(raw.get("quality", "prod")).strip().lower()

    bible_items: list[BibleAssetSpec] = []
    for idx, item in enumerate(raw.get("bible") or [], start=1):
        if not isinstance(item, dict):
            raise ValueError(f"Entrada bible #{idx} inválida: debe ser un objeto JSON.")
        bid = str(item.get("id", "")).strip()
        if not bid:
            raise ValueError(f"Entrada bible #{idx} sin campo 'id'.")
        prompt = str(item.get("prompt", "")).strip()
        if not prompt:
            raise ValueError(f"Entrada bible '{bid}' sin campo 'prompt'.")
        bible_items.append(
            BibleAssetSpec(
                id=bid,
                kind=str(item.get("kind", "character")).strip().lower(),
                prompt=prompt,
                refs=_parse_refs(item.get("refs")),
                aspect_ratio=str(item.get("aspect_ratio", aspect_ratio)).strip(),
                size=str(item.get("size", "2K")).strip(),
                slug=str(item["slug"]).strip() if item.get("slug") else None,
            )
        )

    shot_items: list[ShotSpec] = []
    for idx, item in enumerate(raw.get("shots") or [], start=1):
        if not isinstance(item, dict):
            raise ValueError(f"Plano #{idx} inválido: debe ser un objeto JSON.")
        sid = str(item.get("id", "")).strip()
        if not sid:
            raise ValueError(f"Plano #{idx} sin campo 'id'.")
        prompt = str(item.get("prompt", "")).strip()
        if not prompt:
            raise ValueError(f"Plano '{sid}' sin campo 'prompt'.")
        dur_raw = item.get("duration", 6)
        if isinstance(dur_raw, bool) or not isinstance(dur_raw, int):
            raise ValueError(f"Plano '{sid}': 'duration' debe ser un entero (3..15).")
        clip_start_raw = item.get("clip_start")
        clip_end_raw = item.get("clip_end")
        shot_items.append(
            ShotSpec(
                id=sid,
                prompt=prompt,
                duration=dur_raw,
                refs=_parse_refs(item.get("refs")),
                first_frame=(str(item["first_frame"]).strip() if item.get("first_frame") else None),
                last_frame=(str(item["last_frame"]).strip() if item.get("last_frame") else None),
                extend_from=(str(item["extend_from"]).strip() if item.get("extend_from") else None),
                aspect_ratio=(
                    str(item["aspect_ratio"]).strip() if item.get("aspect_ratio") else None
                ),
                resolution=(
                    str(item["resolution"]).strip().lower() if item.get("resolution") else None
                ),
                keep_audio=bool(item.get("keep_audio", True)),
                transition=str(item.get("transition", "hard_cut")).strip(),
                clip_start=float(clip_start_raw) if clip_start_raw is not None else None,
                clip_end=float(clip_end_raw) if clip_end_raw is not None else None,
                speed=float(item.get("speed", 1.0)),
                audio_volume=float(item.get("audio_volume", 1.0)),
                object_position=(
                    str(item["object_position"]).strip() if item.get("object_position") else None
                ),
                impact_frames=tuple(
                    dict(x) for x in (item.get("impact_frames") or []) if isinstance(x, dict)
                ),
                camera_shakes=tuple(
                    dict(x) for x in (item.get("camera_shakes") or []) if isinstance(x, dict)
                ),
                ken_burns=bool(item.get("ken_burns", False)),
                slug=str(item["slug"]).strip() if item.get("slug") else None,
            )
        )

    postfx_raw = raw.get("postfx")
    postfx: str | dict[str, Any] | None
    if isinstance(postfx_raw, dict):
        postfx = dict(postfx_raw)
    elif isinstance(postfx_raw, str) and postfx_raw.strip():
        postfx = postfx_raw.strip()
    else:
        postfx = None

    return ShotlistSpec(
        title=title,
        aspect_ratio=aspect_ratio,
        resolution=resolution,
        quality=quality,
        music_prompt=str(raw["music_prompt"]).strip() if raw.get("music_prompt") else None,
        music_slug=str(raw.get("music_slug", "soundtrack")).strip() or "soundtrack",
        music_volume=float(raw.get("music_volume", 0.40)),
        clip_audio=bool(raw.get("clip_audio", True)),
        clip_audio_volume=float(raw.get("clip_audio_volume", 1.0)),
        postfx=postfx,
        bible=tuple(bible_items),
        shots=tuple(shot_items),
    )


def order_bible_topologically(bible: tuple[BibleAssetSpec, ...]) -> list[BibleAssetSpec]:
    """Ordena los assets de la biblia respetando sus dependencias `refs` (Kahn's algorithm)."""
    by_id = {b.id: b for b in bible}
    in_degree: dict[str, int] = {b.id: 0 for b in bible}
    dependents: dict[str, list[str]] = {b.id: [] for b in bible}

    for b in bible:
        for ref in b.refs:
            if ref in by_id:
                in_degree[b.id] += 1
                dependents[ref].append(b.id)

    queue: deque[str] = deque(b.id for b in bible if in_degree[b.id] == 0)
    ordered: list[BibleAssetSpec] = []
    while queue:
        cur = queue.popleft()
        ordered.append(by_id[cur])
        for dep in dependents[cur]:
            in_degree[dep] -= 1
            if in_degree[dep] == 0:
                queue.append(dep)

    if len(ordered) != len(bible):
        cycle_nodes = sorted(bid for bid, deg in in_degree.items() if deg > 0)
        raise ValueError(f"Dependencia circular detectada en bible.refs: {', '.join(cycle_nodes)}.")
    return ordered


def validate_shotlist(spec: ShotlistSpec) -> list[str]:
    """Valida el contrato completo de `ShotlistSpec` y devuelve la lista de errores."""
    errors: list[str] = []
    if spec.aspect_ratio not in _VALID_ASPECTS:
        errors.append(
            f"aspect_ratio '{spec.aspect_ratio}' inválido (usa: {', '.join(sorted(_VALID_ASPECTS))})."
        )
    if spec.resolution not in _VALID_RESOLUTIONS:
        errors.append(
            f"resolution '{spec.resolution}' inválida (usa: {', '.join(sorted(_VALID_RESOLUTIONS))})."
        )
    if spec.quality not in _VALID_QUALITIES:
        errors.append(f"quality '{spec.quality}' inválida (usa: draft o prod).")
    if spec.music_volume < 0 or spec.clip_audio_volume < 0:
        errors.append("music_volume y clip_audio_volume deben ser >= 0.")
    if spec.music_slug and not _ID_RE.match(spec.music_slug):
        errors.append(f"music_slug '{spec.music_slug}' inválido (usa letras, dígitos, _ o -).")
    if spec.postfx is not None:
        from video_pipeline.scenes.postfx import parse_postfx_spec, validate_postfx_spec

        parsed_pfx = parse_postfx_spec(spec.postfx)
        if parsed_pfx is None:
            errors.append(f"postfx inválido: {spec.postfx!r}.")
        else:
            for field_name, msg in validate_postfx_spec(parsed_pfx, field_prefix="postfx"):
                errors.append(f"{field_name}: {msg}")
    if not spec.shots:
        errors.append("El shotlist debe declarar al menos un plano en 'shots'.")

    bible_ids: set[str] = set()
    for b in spec.bible:
        if not _ID_RE.match(b.id):
            errors.append(f"bible '{b.id}': ID inválido (usa letras, dígitos, _ o -).")
        if b.id in bible_ids:
            errors.append(f"bible '{b.id}': ID duplicado.")
        bible_ids.add(b.id)
        if b.kind not in VALID_BIBLE_KINDS:
            errors.append(
                f"bible '{b.id}': kind '{b.kind}' inválido (usa: {', '.join(sorted(VALID_BIBLE_KINDS))})."
            )
        if b.slug and not _ID_RE.match(b.slug):
            errors.append(f"bible '{b.id}': slug '{b.slug}' inválido (usa letras, dígitos, _ o -).")
        if b.aspect_ratio and b.aspect_ratio not in _VALID_ASPECTS:
            errors.append(f"bible '{b.id}': aspect_ratio '{b.aspect_ratio}' inválido.")
        if len(b.refs) > 14:
            errors.append(f"bible '{b.id}': máximo 14 referencias en Nano Banana.")

    try:
        order_bible_topologically(spec.bible)
    except ValueError as exc:
        errors.append(str(exc))

    shot_ids: set[str] = set()
    for idx, sh in enumerate(spec.shots):
        if not _ID_RE.match(sh.id):
            errors.append(f"shot '{sh.id}': ID inválido.")
        if sh.id in shot_ids:
            errors.append(f"shot '{sh.id}': ID duplicado.")
        if sh.id in bible_ids:
            errors.append(f"shot '{sh.id}': colisiona con un ID de 'bible'.")

        if sh.duration < 3 or sh.duration > 15:
            errors.append(f"shot '{sh.id}': duration debe estar entre 3 y 15s ({sh.duration}).")
        if sh.last_frame and not sh.first_frame:
            errors.append(f"shot '{sh.id}': 'last_frame' requiere declarar 'first_frame'.")
        if sh.first_frame and sh.last_frame and sh.duration > 10:
            errors.append(
                f"shot '{sh.id}': transiciones first_frame+last_frame admiten máximo 10s."
            )
        if sh.first_frame == PREV_LAST_FRAME_TOKEN and idx == 0:
            errors.append(f"shot '{sh.id}': 'prev_last_frame' no puede usarse en el primer plano.")
        if sh.extend_from:
            if sh.extend_from not in shot_ids:
                errors.append(
                    f"shot '{sh.id}': 'extend_from' ('{sh.extend_from}') debe referenciar un plano anterior."
                )
            if sh.duration > 10:
                errors.append(f"shot '{sh.id}': extensiones admiten máximo 10s por turno.")

        total_imgs = len(sh.refs) + (1 if sh.first_frame else 0) + (1 if sh.last_frame else 0)
        if total_imgs > 6:
            errors.append(
                f"shot '{sh.id}': Omni Flash admite máximo 6 imágenes en total (recibidas {total_imgs})."
            )
        if sh.transition not in VALID_TRANSITIONS:
            errors.append(f"shot '{sh.id}': transición desconocida '{sh.transition}'.")
        if sh.speed < 0.25 or sh.speed > 4.0:
            errors.append(f"shot '{sh.id}': speed debe estar entre 0.25 y 4.0 ({sh.speed}).")
        if sh.clip_start is not None and sh.clip_start < 0:
            errors.append(f"shot '{sh.id}': clip_start debe ser >= 0.")
        if sh.clip_end is not None:
            c_start = sh.clip_start or 0.0
            if sh.clip_end <= c_start:
                errors.append(f"shot '{sh.id}': clip_end debe ser mayor a clip_start.")
        if sh.aspect_ratio and sh.aspect_ratio not in _VALID_ASPECTS:
            errors.append(f"shot '{sh.id}': aspect_ratio '{sh.aspect_ratio}' inválido.")
        if sh.resolution and sh.resolution not in _VALID_RESOLUTIONS:
            errors.append(f"shot '{sh.id}': resolution '{sh.resolution}' inválida.")
        if sh.slug and not _ID_RE.match(sh.slug):
            errors.append(
                f"shot '{sh.id}': slug '{sh.slug}' inválido (usa letras, dígitos, _ o -)."
            )
        if sh.audio_volume < 0:
            errors.append(f"shot '{sh.id}': audio_volume debe ser >= 0 ({sh.audio_volume}).")

        shot_ids.add(sh.id)

    return errors


def build_seed_shotlist(preset: str = "anime_duel", title: str = "Eclipse Duel") -> dict[str, Any]:
    """Construye un manifiesto `shots.json` semilla listo para editar y ejecutar."""
    clean = preset.strip().lower()
    if clean == "cinema_trailer":
        return {
            "title": title,
            "aspect_ratio": "16:9",
            "resolution": "1080p",
            "quality": "prod",
            "music_prompt": "Cinematic dark sci-fi trailer hybrid orchestral score, 130 BPM, deep braams, pulsing synths, intense percussion climax, instrumental only",
            "music_slug": "trailer_score",
            "music_volume": 0.42,
            "clip_audio": True,
            "clip_audio_volume": 1.0,
            "bible": [
                {
                    "id": "ref_hero",
                    "kind": "character",
                    "size": "2K",
                    "prompt": "Cinematic live-action film still, futuristic explorer in weathered obsidian exo-coat with amber visor helmet, dramatic rim lighting, no text",
                },
                {
                    "id": "kf_citadel",
                    "kind": "keyframe",
                    "size": "2K",
                    "refs": ["ref_hero"],
                    "prompt": "Wide anamorphic establishing shot of the explorer from image 1 standing on a basalt cliff overlooking a monolithic orbital citadel under storm clouds, 35mm cinema look, no text",
                },
            ],
            "shots": [
                {
                    "id": "shot_01_arrival",
                    "duration": 6,
                    "first_frame": "kf_citadel",
                    "refs": ["ref_hero"],
                    "transition": "hard_cut",
                    "prompt": "Slow dramatic push-in over the cliff as wind whips the explorer's coat and lightning illuminates the orbital citadel, atmospheric wind and distant thunder SFX, no music, no text",
                },
                {
                    "id": "shot_02_breach",
                    "duration": 6,
                    "first_frame": "prev_last_frame",
                    "refs": ["ref_hero"],
                    "transition": "impact_cut",
                    "camera_shakes": [{"at": 2.4, "intensity": 18, "duration": 0.28}],
                    "prompt": "Fast tracking shot as the explorer leaps off the cliff activating thrusters toward the citadel gates, sonic boom shockwave, crisp sci-fi SFX, no music, no text",
                },
            ],
        }

    return {
        "title": title,
        "aspect_ratio": "16:9",
        "resolution": "1080p",
        "quality": "prod",
        "music_prompt": "High-octane theatrical Japanese anime boss battle orchestral rock soundtrack, 152 BPM, electric guitar riffs, double-kick drums, brass fanfare, instrumental only",
        "music_slug": "battle_theme",
        "music_volume": 0.42,
        "clip_audio": True,
        "clip_audio_volume": 1.0,
        "bible": [
            {
                "id": "ref_hero_a",
                "kind": "character",
                "size": "2K",
                "prompt": "Original 2D Japanese anime character sheet, young martial artist with short spiky black hair, dark cobalt sleeveless vest with silver shoulder guards, crimson sash, charcoal trousers, sunlit sandstone canyon, cel shading, no text",
            },
            {
                "id": "ref_hero_b",
                "kind": "character",
                "size": "2K",
                "prompt": "Original 2D Japanese anime character sheet, rival martial artist with silver ponytail, open cropped ivory jacket with gold trim, turquoise scarf, dark jade trousers, sunlit sandstone canyon, cel shading, no text",
            },
            {
                "id": "kf_standoff",
                "kind": "keyframe",
                "size": "2K",
                "refs": ["ref_hero_a", "ref_hero_b"],
                "prompt": "Cinematic 2D Japanese anime sakuga wide establishing shot in a golden sandstone desert canyon: warrior from image 1 on the left facing warrior from image 2 on the right, wind blowing dust, no text",
            },
        ],
        "shots": [
            {
                "id": "shot_01_clash",
                "duration": 7,
                "first_frame": "kf_standoff",
                "refs": ["ref_hero_a", "ref_hero_b"],
                "transition": "hard_cut",
                "impact_frames": [{"at": 4.2, "style": "bw", "duration": 0.08}],
                "camera_shakes": [{"at": 4.2, "intensity": 20, "duration": 0.26}],
                "prompt": "High-budget 2D Japanese anime sakuga sequence. Quick-cut to boot stomping sand, then both warriors rocket forward and collide dead-center in an explosive fist-to-palm clash with dust shockwave. Combat SFX only, no dialogue, no subtitles, no music, no text.",
            },
            {
                "id": "shot_02_melee",
                "duration": 7,
                "first_frame": "prev_last_frame",
                "refs": ["ref_hero_a", "ref_hero_b"],
                "transition": "impact_cut",
                "camera_shakes": [{"at": 5.5, "intensity": 18, "duration": 0.24}],
                "prompt": "High-budget 2D Japanese anime sakuga hand-to-hand melee in a sandstone canyon. Blistering punches, spinning kicks, smear frames, ending with a heavy kick shattering a sandstone pillar. Punch and rock SFX only, no dialogue, no subtitles, no music, no text.",
            },
        ],
    }
