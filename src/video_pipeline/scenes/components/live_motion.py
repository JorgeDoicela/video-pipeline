"""Componentes Live Motion deterministas (`code_ide_live` y `kinetic_typo`)."""

from __future__ import annotations

import html
import json
from typing import Any


def _render_code_ide_live(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """
    Editor IDE vivo en perspectiva 3D con tipeo carácter por carácter, syntax highlighting
    en tiempo real, popup IntelliSense anclado al caret, diagnósticos inline y seguimiento
    de cámara con motion blur direccional determinista.
    """
    filename = html.escape(str(props.get("filename", "main.ts")), quote=False)
    secondary_tab = html.escape(str(props.get("secondary_tab", "styles.css")), quote=False)
    breadcrumb = html.escape(str(props.get("breadcrumb", f"src  >  {filename}")), quote=False)
    theme = str(props.get("theme", "neon_dark")).strip().lower()
    if theme not in {"neon_dark", "midnight", "editorial_light"}:
        theme = "neon_dark"

    initial_lines = props.get("initial_lines")
    if not isinstance(initial_lines, list):
        initial_lines = ["// Pipeline determinista"]

    steps = props.get("steps")
    if not isinstance(steps, list) or not steps:
        steps = [
            {
                "at": 0.25,
                "duration": max(0.8, min(1.8, dur * 0.45)),
                "line": 2,
                "text": 'const engine = "video-pipeline";',
            },
            {
                "at": max(1.1, dur * 0.48),
                "duration": max(0.8, min(1.8, dur * 0.42)),
                "line": 3,
                "text": "engine.render({ fps: 60, deterministic: true });",
                "suggest": {
                    "prefix": "ren",
                    "completion": "render",
                    "items": ["render", "preview", "check"],
                    "selected": 0,
                },
            },
        ]

    tab2_html = (
        f'<div class="ide-tab ide-tab-inactive" data-layout-ignore>{secondary_tab}</div>'
        if secondary_tab
        else ""
    )

    markup = (
        f'<div id="{scene_id}_ide_stage" class="vp-ide-stage vp-ide-theme-{theme}">'
        f'  <div class="vp-ide-window">'
        f'    <div class="ide-titlebar" data-layout-ignore>'
        f'      <div class="ide-dots"><span class="ide-d-r"></span><span class="ide-d-y"></span><span class="ide-d-g"></span></div>'
        f'      <div class="ide-tabs">'
        f'        <div class="ide-tab ide-tab-active">{filename}</div>'
        f"        {tab2_html}"
        f"      </div>"
        f"    </div>"
        f'    <div class="ide-breadcrumb" data-layout-ignore>{breadcrumb}</div>'
        f'    <div class="ide-viewport" data-layout-allow-overlap>'
        f'      <div id="{scene_id}_ide_lines" class="ide-lines" data-layout-allow-overlap></div>'
        f'      <div id="{scene_id}_ide_popup" class="ide-popup" style="display:none;" data-layout-ignore></div>'
        f"    </div>"
        f"  </div>"
        f"</div>"
    )

    cfg = {
        "start": round(start, 4),
        "duration": round(dur, 4),
        "initial_lines": [str(x) for x in initial_lines],
        "steps": steps,
        "follow_camera": bool(props.get("follow_camera", True)),
        "tilt_x": float(props.get("tilt_x", 6.0)),
        "tilt_y": float(props.get("tilt_y", -13.0)),
        "tilt_z": float(props.get("tilt_z", -1.8)),
        "zoom": float(props.get("zoom", 1.08)),
        "line_height": int(props.get("line_height", 62)),
        "motion_blur": bool(props.get("motion_blur", True)),
        "motion_blur_strength": float(props.get("motion_blur_strength", 1.25)),
        "filter_id": f"vp-motion-blur-{scene_id}",
    }
    cfg_json = json.dumps(cfg, ensure_ascii=False).replace("</", "<\\/")
    sid_json = json.dumps(scene_id, ensure_ascii=False)
    gsap = f"if (window.__vpIde) {{\n  window.__vpIde.bindIde(tl, {sid_json}, {cfg_json});\n}}"
    return markup, gsap


def _render_kinetic_typo(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """
    Tipografía cinética de alto impacto sincronizada por timestamps (`items`).
    Cumple estética limpia: cero pastillas, cero cajas ni líneas en títulos.
    """
    raw_items = props.get("items")
    if not isinstance(raw_items, list) or not raw_items:
        raw_items = [
            {"text": "DISEÑO", "at": 0.0, "accent": False},
            {"text": "DETERMINISTA", "at": round(dur * 0.35, 3), "accent": True},
        ]

    align = str(props.get("align", "center")).strip().lower()
    if align not in {"left", "center", "right"}:
        align = "center"

    lines_html: list[str] = []
    gsap_lines: list[str] = []
    n = len(raw_items)
    for idx, item in enumerate(raw_items[:8]):
        if isinstance(item, str):
            item = {"text": item}
        txt = html.escape(str(item.get("text", "")), quote=False)
        is_acc = bool(item.get("accent", False))
        scale_val = float(item.get("scale", 1.0))
        rel_at = float(item.get("at", (idx / max(1, n)) * max(0.2, dur * 0.75)))
        t_in = round(start + max(0.0, rel_at), 3)
        item_id = f"{scene_id}_kt_{idx}"
        acc_cls = " kt-accent" if is_acc else ""
        size_style = f"font-size: {round(76 * scale_val):.0f}px;" if scale_val != 1.0 else ""
        lines_html.append(
            f'<div id="{item_id}" class="vp-kt-line{acc_cls}" style="opacity:0;{size_style}">{txt}</div>'
        )
        imm = ", immediateRender: false" if t_in > 0.01 else ""
        gsap_lines.append(
            f'tl.fromTo("#{item_id}", {{ opacity: 0, y: 42, scale: 0.92 }}, '
            f'{{ opacity: 1, y: 0, scale: 1, duration: 0.34, ease: "power4.out"{imm} }}, {t_in:.3f});'
        )

    markup = (
        f'<div id="{scene_id}_kt" class="vp-kt-stage vp-kt-{align}">{"".join(lines_html)}</div>'
    )
    return markup, "\n".join(gsap_lines)
