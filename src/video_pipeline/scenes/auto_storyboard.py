"""Generador heurístico automático de storyboards modernos full-bleed a partir de transcripciones."""

from __future__ import annotations

import re
from typing import Any

from video_pipeline.scenes.models import VALID_ATMOSPHERES

_SELF_TITLED_COMPONENTS: frozenset[str] = frozenset(
    {
        "retro_hero",
        "kinetic_typo",
        "mosaic_tunnel",
        "chat_prompt",
        "scene_3d",
        "stat_callout",
        "push_notifications",
        "segmented_bar",
    }
)


def _split_hero_lines(text: str) -> tuple[str, str]:
    words = [w.strip(".,;:¡!¿?") for w in text.split() if w.strip(".,;:¡!¿?")]
    if len(words) <= 2:
        return (" ".join(words).upper() or "IMPACTO", "DIRECTO")
    mid = max(1, min(3, len(words) // 2))
    return (" ".join(words[:mid]).upper(), " ".join(words[mid : mid + 3]).upper())


def _build_kinetic_items(text: str) -> list[dict[str, Any]]:
    words = [w for w in text.split() if w.strip()]
    if len(words) <= 3:
        return [{"text": text.upper(), "at": 0.12, "accent": True, "scale": 1.2}]
    mid = max(1, len(words) // 2)
    return [
        {"text": " ".join(words[:mid]).upper(), "at": 0.10, "scale": 0.92},
        {"text": " ".join(words[mid : mid + 4]).upper(), "at": 0.65, "accent": True, "scale": 1.24},
    ]


def _select_component_for_text(text: str, index: int) -> tuple[str, dict[str, Any], str]:
    """Selecciona un componente visual moderno e instancia sus props según la intención semántica."""
    low = text.lower()
    words = text.split()
    headline = " ".join(words[:5]) + ("..." if len(words) > 5 else "")
    num_match = re.search(r"\b(\d+(?:[.,]\d+)?(?:\s*%|\s*ms|\s*s|\s*gb|\s*mb|\s*tb)?)\b", low)

    if any(
        k in low for k in ("cientos", "decenas", "escala", "anuncio", "diario", "todos los días")
    ):
        title_a, title_b = _split_hero_lines(text)
        return (
            "mosaic_tunnel",
            {
                "kicker": "IMAGINATE",
                "highlight": title_a[:18],
                "subtext": title_b[:34],
                "days": ["L", "M", "M", "J", "V", "S", "D"],
            },
            "pop",
        )
    if any(k in low for k in ("prompt", "chat", "escrib", "automatiz", "ia ", "inteligencia")):
        return (
            "chat_prompt",
            {
                "greeting": "Flujo automatizado",
                "prompt": text[:115],
                "model_label": "Video Pipeline",
                "theme": "dark",
            },
            "keyclick",
        )
    if any(k in low for k in ("3d", "tres d", "motion", "cubo", "gráfico", "render")):
        return (
            "scene_3d",
            {
                "preset": "rubik_burst",
                "render_style": "solid",
                "dot_grid": True,
                "camera_orbit": True,
                "title": headline.upper(),
            },
            "whoosh",
        )
    if any(k in low for k in ("notificaci", "mensaje", "cliente", "aviso móvil")):
        return (
            "push_notifications",
            {
                "clock_time": "10:24",
                "date_label": "Hoy",
                "notifications": [
                    {"app": "VP", "title": headline, "body": text[:72], "tone": "primary"}
                ],
            },
            "chime",
        )
    if any(k in low for k in ("porcentaje", "distribución", "reparto", "proporción")):
        return (
            "segmented_bar",
            {
                "kicker": "DESGLOSE",
                "highlight_value": num_match.group(1).upper() if num_match else "100%",
                "highlight_label": headline,
                "segments": [
                    {"label": "Activo", "value": 68, "tone": "primary"},
                    {"label": "Crecimiento", "value": 32, "tone": "secondary"},
                ],
            },
            "pop",
        )
    if any(k in low for k in ("alerta", "prohib", "bloque", "censur", "peligro")):
        return (
            "system_alert",
            {"title": "AVISO DEL SISTEMA", "message": text[:110], "subtext": headline.upper()},
            "beep",
        )
    if any(k in low for k in ("mapa", "país", "corea", "región", "global", "frontera", "radar")):
        return (
            "radar_map",
            {"region": headline.upper()},
            "scan",
        )
    if any(k in low for k in ("código", "comando", "script", "función", "terminal")):
        return (
            "code_spotlight",
            {
                "language": "shell",
                "lines": [f"$ {w.strip()}" for w in text.split(",")[:4] if w.strip()],
                "highlight_line": 0,
            },
            "click",
        )
    if num_match:
        val_str = num_match.group(1).strip().upper()
        return (
            "stat_callout",
            {"primary_text": val_str, "secondary_text": headline, "note": text[:80]},
            "sub_hit",
        )

    title_a, title_b = _split_hero_lines(text)
    cycle: list[tuple[str, dict[str, Any], str]] = [
        (
            "retro_hero",
            {
                "kicker": "IDEA CLAVE",
                "title": title_a,
                "highlight": title_b,
                "show_rainbow": True,
            },
            "pop",
        ),
        (
            "kinetic_typo",
            {
                "align": "center",
                "items": _build_kinetic_items(text),
            },
            "whoosh",
        ),
        (
            "mosaic_tunnel",
            {
                "kicker": "A ESCALA",
                "highlight": title_a[:16],
                "subtext": title_b[:34],
            },
            "pop",
        ),
        (
            "scene_3d",
            {
                "preset": "rubik_burst",
                "render_style": "solid",
                "dot_grid": True,
                "camera_orbit": True,
                "title": title_a,
            },
            "whoosh",
        ),
        (
            "comparison_split",
            {
                "left": {"title": "Antes", "items": [headline]},
                "right": {"title": "Ahora", "items": [text[:60]], "highlight": True},
            },
            "chime",
        ),
    ]
    return cycle[index % len(cycle)]


def build_storyboard_from_transcript(
    transcript: dict[str, Any],
    title: str = "Explainer",
    aspect_ratio: str = "9:16",
    atmosphere: str = "clean",
) -> dict[str, Any]:
    """
    Genera automáticamente una estructura storyboard.json moderna en modo `full_bleed` a partir
    de segmentos reales de Whisper, priorizando componentes de alto impacto visual sin marcos
    de diapositiva ni encabezados redundantes.
    """
    segments = transcript.get("segments", [])
    total_dur = float(transcript.get("duration", 0.0))
    safe_atmos = atmosphere if atmosphere in VALID_ATMOSPHERES else "clean"

    if not segments:
        dur = total_dur if total_dur > 0 else 5.0
        title_a, title_b = _split_hero_lines(title)
        return {
            "title": title,
            "duration": round(dur, 2),
            "aspect_ratio": aspect_ratio,
            "atmosphere": safe_atmos,
            "presentation": "full_bleed",
            "film_grain": True,
            "voice_polish": True,
            "words_per_group": 4,
            "scenes": [
                {
                    "id": "scene_1",
                    "start": 0.0,
                    "end": round(dur, 2),
                    "headline": "",
                    "component": "retro_hero",
                    "transition": "snap",
                    "sfx": "sub_hit",
                    "props": {
                        "kicker": "DESTACADO",
                        "title": title_a,
                        "highlight": title_b,
                        "show_rainbow": True,
                    },
                }
            ],
        }

    chunks: list[dict[str, Any]] = []
    for seg in segments:
        s_start = float(seg.get("start", 0.0))
        s_end = float(seg.get("end", s_start + 2.0))
        s_text = str(seg.get("text", "")).strip()
        if not s_text:
            continue
        if not chunks or (chunks[-1]["end"] - chunks[-1]["start"] >= 3.0 and len(chunks) < 10):
            chunks.append({"start": s_start, "end": s_end, "texts": [s_text]})
        else:
            chunks[-1]["end"] = s_end
            chunks[-1]["texts"].append(s_text)

    if not chunks:
        chunks = [{"start": 0.0, "end": total_dur or 5.0, "texts": [title]}]

    chunks[0]["start"] = 0.0
    final_dur = max(total_dur, float(chunks[-1]["end"]))
    chunks[-1]["end"] = final_dur

    scenes: list[dict[str, Any]] = []
    trans_cycle = ["iris_wipe", "zoom_through", "slide_up", "whip_left", "flash_cut"]
    accent_cycle = ["primary", "secondary", "warning", "primary", "tertiary"]

    for i, chunk in enumerate(chunks):
        c_start = round(float(chunk["start"]), 3)
        c_end = round(float(chunks[i + 1]["start"]) if i + 1 < len(chunks) else final_dur, 3)
        if c_end <= c_start:
            c_end = round(c_start + 1.0, 3)
        full_text = " ".join(chunk["texts"]).strip()
        words = full_text.split()
        headline = " ".join(words[:5]) + ("..." if len(words) > 5 else "")
        comp, props, sfx_name = _select_component_for_text(full_text, i)
        scene_headline = "" if comp in _SELF_TITLED_COMPONENTS else headline

        scenes.append(
            {
                "id": f"scene_{i + 1}",
                "start": c_start,
                "end": c_end,
                "headline": scene_headline,
                "component": comp,
                "transition": "snap" if i == 0 else trans_cycle[(i - 1) % len(trans_cycle)],
                "sfx": sfx_name,
                "sfx_volume": 0.35,
                "accent": accent_cycle[i % len(accent_cycle)],
                "props": props,
            }
        )

    return {
        "title": title,
        "duration": round(final_dur, 3),
        "aspect_ratio": aspect_ratio,
        "atmosphere": safe_atmos,
        "presentation": "full_bleed",
        "film_grain": True,
        "voice_polish": True,
        "words_per_group": 4,
        "scenes": scenes,
    }
