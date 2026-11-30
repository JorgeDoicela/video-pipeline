"""Generador heurístico automático de storyboards a partir de transcripciones."""

from __future__ import annotations

import re
from typing import Any

from video_pipeline.scenes.models import VALID_ATMOSPHERES


def _select_component_for_text(text: str, index: int) -> tuple[str, dict[str, Any], str]:
    """Selecciona inteligentemente el componente e instancia sus props según el contenido semántico."""
    low = text.lower()
    words = text.split()
    headline = " ".join(words[:5]) + ("..." if len(words) > 5 else "")
    num_match = re.search(r"\b(\d+(?:[.,]\d+)?(?:\s*%|\s*ms|\s*s|\s*gb|\s*mb|\s*tb)?)\b", low)

    if any(k in low for k in ("alerta", "aviso", "prohib", "bloque", "censur", "peligro")):
        return (
            "system_alert",
            {"title": "AVISO DEL SISTEMA", "message": text[:110], "subtext": headline.upper()},
            "beep",
        )
    if any(k in low for k in ("memoria", "hex", "binario", "oculto", "kernel", "bajo nivel")):
        return (
            "hex_inspector",
            {"target_addr": "0040A1D0", "tag": "core", "finding": headline.upper()},
            "glitch",
        )
    if any(k in low for k in ("mapa", "país", "corea", "región", "global", "frontera", "radar")):
        return (
            "radar_map",
            {"region": headline.upper()},
            "scan",
        )
    if any(k in low for k in ("teléfono", "móvil", "celular", "app", "captura", "pantalla")):
        return (
            "phone_mockup",
            {"mode": "app_grid", "alert_text": headline.upper()},
            "sub_hit",
        )
    if any(k in low for k in ("sistema operativo", "escritorio", "monitor", "windows", "linux")):
        return (
            "desktop_monitor",
            {"os_name": headline.upper(), "subtitle": text[:70]},
            "whoosh",
        )
    if any(k in low for k in ("red", "nodo", "servidor", "tráfico", "ruta", "topología")):
        return (
            "network_graph",
            {"center_label": headline.upper()},
            "whoosh",
        )
    if any(k in low for k in ("código", "comando", "script", "función", "producción", "terminal")):
        return (
            "code_spotlight",
            {
                "language": "shell",
                "lines": [f"$ {w}" for w in text.split(",")[:4]],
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

    cycle = [
        (
            "icon_spotlight",
            {"icon": "cpu", "label": headline, "sublabel": text[:90], "ring_progress": 0.82},
            "whoosh",
        ),
        (
            "xray_scanner",
            {"subject": headline.upper(), "footer_tag": "ANÁLISIS ACTIVO"},
            "scan",
        ),
        (
            "quote_focus",
            {"quote": text[:140], "author": f"Punto {index + 1:02d}"},
            "chime",
        ),
        (
            "timeline_steps",
            {
                "steps": [
                    {"tag": "01", "title": headline, "detail": text[:65], "highlight": True},
                ]
            },
            "pop",
        ),
        (
            "comparison_split",
            {
                "left": {"title": "Antes", "items": [headline]},
                "right": {"title": "Ahora", "items": [text[:60]], "highlight": True},
            },
            "whoosh",
        ),
    ]
    return cycle[index % len(cycle)]


def build_storyboard_from_transcript(
    transcript: dict[str, Any],
    title: str = "Explainer",
    aspect_ratio: str = "9:16",
    atmosphere: str = "sunburst",
) -> dict[str, Any]:
    """
    Genera automáticamente una estructura storyboard.json editable a partir de
    segmentos reales de Whisper, seleccionando componentes según el contenido semántico.
    """
    segments = transcript.get("segments", [])
    total_dur = float(transcript.get("duration", 0.0))
    if not segments:
        dur = total_dur if total_dur > 0 else 5.0
        return {
            "title": title,
            "duration": round(dur, 2),
            "aspect_ratio": aspect_ratio,
            "atmosphere": atmosphere if atmosphere in VALID_ATMOSPHERES else "sunburst",
            "scenes": [
                {
                    "id": "scene_1",
                    "start": 0.0,
                    "end": round(dur, 2),
                    "badge": "01 · Idea Central",
                    "headline": title,
                    "component": "quote_focus",
                    "transition": "snap",
                    "sfx": "sub_hit",
                    "props": {"quote": title, "author": "Narración"},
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
    trans_cycle = ["snap", "zoom_in", "slide_up"]
    accent_cycle = ["primary", "danger", "secondary", "warning", "tertiary"]

    for i, chunk in enumerate(chunks):
        c_start = round(float(chunk["start"]), 3)
        c_end = round(float(chunks[i + 1]["start"]) if i + 1 < len(chunks) else final_dur, 3)
        if c_end <= c_start:
            c_end = round(c_start + 1.0, 3)
        full_text = " ".join(chunk["texts"]).strip()
        words = full_text.split()
        headline = " ".join(words[:5]) + ("..." if len(words) > 5 else "")
        comp, props, sfx_name = _select_component_for_text(full_text, i)

        scenes.append(
            {
                "id": f"scene_{i + 1}",
                "start": c_start,
                "end": c_end,
                "badge": f"{i + 1:02d} · Escena",
                "headline": headline,
                "component": comp,
                "transition": trans_cycle[i % len(trans_cycle)],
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
        "atmosphere": atmosphere if atmosphere in VALID_ATMOSPHERES else "sunburst",
        "scenes": scenes,
    }
