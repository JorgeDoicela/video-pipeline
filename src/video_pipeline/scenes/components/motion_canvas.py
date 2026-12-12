"""Componentes de motion graphics avanzados, Canvas 2D y SVG draw (conveyor, canvas_fx, infinite_canvas, svg_draw, custom)."""

from __future__ import annotations

import html
import json
from typing import Any


def _render_conveyor_factory(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """Línea de producción animada con prensa estampadora y dispositivos en cinta."""
    caption = html.escape(str(props.get("caption", "PREINSTALADO DE FÁBRICA")), quote=False)
    device_tag = html.escape(str(props.get("device_tag", "08:00")), quote=False)

    markup = f"""
    <div id="{scene_id}_factory" class="ng-custom-stage">
      <svg viewBox="0 0 880 700" width="860" height="680">
        <rect x="424" y="10" width="32" height="175" fill="var(--text-muted)" />
        <g id="{scene_id}_press">
          <rect x="340" y="168" width="200" height="122" rx="16" fill="var(--surface)" stroke="var(--accent-warning)" stroke-width="5" />
          <polygon points="440,190 452,224 488,226 460,248 470,280 440,260 410,280 420,248 392,226 428,224"
            fill="var(--accent-danger)" stroke="var(--accent-warning)" stroke-width="3" />
        </g>
        <g id="{scene_id}_belt">
          <rect x="105" y="330" width="170" height="245" rx="24" fill="var(--surface)" stroke="var(--border-strong)" stroke-width="5" />
          <path d="M 140 452 Q 190 412 240 452 Q 190 492 140 452 Z" fill="none" stroke="var(--accent-danger)" stroke-width="4" />
          <circle cx="190" cy="452" r="13" fill="var(--accent-danger)" />
          <rect x="355" y="330" width="170" height="245" rx="24" fill="var(--surface)" stroke="var(--scene-accent, var(--accent-danger))" stroke-width="5" />
          <path d="M 390 452 Q 440 412 490 452 Q 440 492 390 452 Z" fill="none" stroke="var(--accent-danger)" stroke-width="4" />
          <circle cx="440" cy="452" r="13" fill="var(--accent-danger)" />
          <rect x="605" y="330" width="170" height="245" rx="24" fill="var(--surface)" stroke="var(--border-strong)" stroke-width="5" />
          <text x="690" y="395" text-anchor="middle" fill="var(--text-primary)" font-size="30" font-weight="800">{device_tag}</text>
        </g>
        <rect x="40" y="580" width="800" height="40" rx="20" fill="var(--surface-elevated)" stroke="var(--border-strong)" stroke-width="4" />
        <text x="440" y="672" text-anchor="middle" fill="var(--accent-warning)" font-size="32" font-weight="900">{caption}</text>
      </svg>
    </div>"""

    gsap = "\n".join(
        [
            f'tl.fromTo("#{scene_id}_belt", {{ x: -110, opacity: 0 }}, {{ x: 0, opacity: 1, duration: 0.52, ease: "power2.out" }}, {start + 0.06:.3f});',
            f'tl.to("#{scene_id}_press", {{ y: 42, duration: 0.24, yoyo: true, repeat: 1, ease: "power3.inOut" }}, {start + min(0.55, dur * 0.35):.3f});',
        ]
    )
    return markup, gsap


def _render_canvas_fx(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """
    Primitiva Canvas 2D 100% determinista sincronizada con GSAP.
    Soporta efectos procedurales ('particles', 'matrix', 'radar_waves', 'noise_field')
    y capas declarativas `layers` ejecutadas por `window.__vpFx` (`pipeline-fx.js`).
    """
    effect = str(props.get("effect", "particles")).strip().lower()
    if effect not in {"particles", "matrix", "radar_waves", "noise_field"}:
        effect = "particles"
    title = html.escape(str(props.get("title", "")), quote=False)
    subtitle = html.escape(str(props.get("subtitle", "")), quote=False)
    accent_raw = str(props.get("color", "#38bdf8")).strip() or "#38bdf8"
    accent_js = json.dumps(accent_raw, ensure_ascii=False).replace("</", "<\\/")

    title_html = f'<div class="ng-canvas-title">{title}</div>' if title else ""
    sub_html = f'<div class="ng-spot-sub">{subtitle}</div>' if subtitle else ""

    markup = f"""
    <div id="{scene_id}_canvas_wrap" class="ng-canvas-wrap">
      <canvas id="{scene_id}_canvas" class="ng-canvas-el" width="840" height="620" data-layout-ignore></canvas>
      {title_html}
      {sub_html}
    </div>"""

    raw_layers = props.get("layers")
    if isinstance(raw_layers, list) and raw_layers:
        fx_cfg = {
            "start": round(start, 4),
            "duration": round(dur, 4),
            "layers": raw_layers,
        }
        fx_json = json.dumps(fx_cfg, ensure_ascii=False).replace("</", "<\\/")
        gsap = (
            f"if (window.__vpFx) {{\n"
            f'  window.__vpFx.bindCanvas(tl, "#{scene_id}_canvas", {fx_json});\n'
            f"}}"
        )
        return markup, gsap

    # Coreografía determinista conducida por proxy numérico en el timeline de GSAP
    gsap = (
        f"(function() {{\n"
        f'  const cvs = document.getElementById("{scene_id}_canvas");\n'
        f"  if (!cvs) return;\n"
        f'  const ctx = cvs.getContext("2d");\n'
        f"  const W = cvs.width, H = cvs.height;\n"
        f'  const mode = "{effect}";\n'
        f"  const col = {accent_js};\n"
        f"  const proxy = {{ p: 0 }};\n"
        f"  const draw = (p) => {{\n"
        f"    ctx.clearRect(0, 0, W, H);\n"
        f'    if (mode === "radar_waves") {{\n'
        f"      for (let k = 0; k < 5; k++) {{\n"
        f"        const r = ((p * 260 + k * 64) % 290) + 18;\n"
        f"        ctx.beginPath();\n"
        f"        ctx.arc(W / 2, H / 2, r, 0, Math.PI * 2);\n"
        f"        ctx.strokeStyle = col;\n"
        f"        ctx.globalAlpha = Math.max(0.05, 1 - r / 310);\n"
        f"        ctx.lineWidth = 3;\n"
        f"        ctx.stroke();\n"
        f"      }}\n"
        f'    }} else if (mode === "matrix") {{\n'
        f'      ctx.font = "700 22px monospace";\n'
        f"      ctx.fillStyle = col;\n"
        f"      for (let c = 0; c < 24; c++) {{\n"
        f"        const x = 24 + c * 34;\n"
        f"        const base = ((c * 97) % 100) / 100;\n"
        f"        const headY = ((p * 1.4 + base) % 1.0) * H;\n"
        f"        for (let r = 0; r < 10; r++) {{\n"
        f"          const y = headY - r * 26;\n"
        f"          if (y < 0 || y > H) continue;\n"
        f"          ctx.globalAlpha = Math.max(0.08, 1 - r * 0.1);\n"
        f'          ctx.fillText(((c + r) % 2 === 0) ? "1" : "0", x, y);\n'
        f"        }}\n"
        f"      }}\n"
        f'    }} else if (mode === "noise_field") {{\n'
        f"      ctx.strokeStyle = col;\n"
        f"      ctx.lineWidth = 2.5;\n"
        f"      for (let row = 0; row < 12; row++) {{\n"
        f"        ctx.beginPath();\n"
        f"        ctx.globalAlpha = 0.25 + (row / 20);\n"
        f"        for (let x = 20; x <= W - 20; x += 20) {{\n"
        f"          const y = 70 + row * 42 + Math.sin(x * 0.018 + p * Math.PI * 4 + row * 0.6) * 18;\n"
        f"          if (x === 20) ctx.moveTo(x, y); else ctx.lineTo(x, y);\n"
        f"        }}\n"
        f"        ctx.stroke();\n"
        f"      }}\n"
        f"    }} else {{\n"
        f"      for (let i = 0; i < 42; i++) {{\n"
        f"        const angle = (i * 2.39996) + p * Math.PI * 1.5;\n"
        f"        const dist = 40 + ((i * 19 + p * 180) % 260);\n"
        f"        const x = W / 2 + Math.cos(angle) * dist * 1.3;\n"
        f"        const y = H / 2 + Math.sin(angle) * dist * 0.85;\n"
        f"        ctx.beginPath();\n"
        f"        ctx.arc(x, y, 4 + (i % 4), 0, Math.PI * 2);\n"
        f"        ctx.fillStyle = col;\n"
        f"        ctx.globalAlpha = 0.25 + 0.65 * Math.sin(p * Math.PI + i);\n"
        f"        ctx.fill();\n"
        f"      }}\n"
        f"    }}\n"
        f"    ctx.globalAlpha = 1;\n"
        f"  }};\n"
        f"  draw(0);\n"
        f'  tl.to(proxy, {{ p: 1, duration: {dur:.3f}, ease: "none", onUpdate: () => draw(proxy.p) }}, {start:.3f});\n'
        f"}})();"
    )
    return markup, gsap


def _render_infinite_canvas(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """
    Cámara virtual 2D sobre un lienzo continuo (infinite canvas / mapa conceptual).
    Posiciona nodos/diagramas en un mundo 2D amplio, los enlaza con curvas Bezier SVG animadas
    (stroke-dashoffset + punta luminosa MotionPathPlugin opcional) y desplaza la cámara
    suavemente con GSAP (x, y, scale), con opción de zoom-out panorámico final.
    """
    world_w = int(props.get("world_width", 2400))
    world_h = int(props.get("world_height", 3200))
    vp_w = int(props.get("viewport_width", 920))
    vp_h = int(props.get("viewport_height", 1040))
    zoom_out_end = bool(props.get("zoom_out_end", True))
    show_connectors = bool(props.get("show_connectors", True))
    writing_head = bool(props.get("writing_head", True))

    raw_nodes = props.get("nodes") or [
        {
            "tag": "01 · Fundamento",
            "title": "Premisa Inicial",
            "detail": "Punto de partida del recorrido conceptual.",
            "x": 620,
            "y": 540,
            "scale": 1.0,
        },
        {
            "tag": "02 · Desarrollo",
            "title": "Conexión Central",
            "detail": "La cámara viaja siguiendo el hilo lógico sin cortes bruscos.",
            "x": 1680,
            "y": 1340,
            "scale": 1.0,
            "highlight": True,
        },
        {
            "tag": "03 · Síntesis",
            "title": "Conclusión Integrada",
            "detail": "Al final el zoom panorámico revela el mapa completo.",
            "x": 860,
            "y": 2240,
            "scale": 1.0,
        },
    ]

    nodes: list[dict[str, Any]] = []
    n_count = max(1, len(raw_nodes))
    for i, item in enumerate(raw_nodes):
        default_x = 640 if i % 2 == 0 else max(720, world_w - 720)
        default_y = (
            int(480 + i * ((world_h - 960) / max(1, n_count - 1))) if n_count > 1 else world_h // 2
        )
        nodes.append(
            {
                "id": f"{scene_id}_node_{i}",
                "tag": str(item.get("tag", "")).strip(),
                "title": str(item.get("title", f"Nodo {i + 1}")).strip(),
                "detail": str(item.get("detail") or item.get("subtitle") or "").strip(),
                "items": [str(x) for x in (item.get("items") or [])],
                "x": float(item.get("x", default_x)),
                "y": float(item.get("y", default_y)),
                "scale": float(item.get("scale", 1.0)),
                "at": item.get("at"),
                "highlight": bool(item.get("highlight", False)),
            }
        )

    # Generar curvas Bezier conectoras entre nodos consecutivos
    connector_paths: list[str] = []
    connector_ids: list[str] = []
    if show_connectors and len(nodes) > 1:
        for i in range(len(nodes) - 1):
            a, b = nodes[i], nodes[i + 1]
            cid = f"{scene_id}_conn_{i}"
            connector_ids.append(cid)
            mid_y = (a["y"] + b["y"]) / 2.0
            d_str = f"M {a['x']:.1f} {a['y']:.1f} C {a['x']:.1f} {mid_y:.1f}, {b['x']:.1f} {mid_y:.1f}, {b['x']:.1f} {b['y']:.1f}"
            connector_paths.append(
                f'<path id="{cid}" class="ng-ic-connector" d="{d_str}" '
                f'fill="none" stroke="var(--scene-accent, var(--accent-primary))" '
                f'stroke-width="4" stroke-linecap="round" opacity="0.85" />'
            )

    head_svg = (
        f'<g id="{scene_id}_ic_head" opacity="0" data-layout-ignore>'
        f'  <circle cx="0" cy="0" r="22" fill="var(--scene-accent, var(--accent-primary))" opacity="0.26" />'
        f'  <circle cx="0" cy="0" r="8" fill="var(--scene-accent, var(--accent-primary))" />'
        f"</g>"
        if writing_head and connector_ids
        else ""
    )

    node_cards_html: list[str] = []
    for nd in nodes:
        hl_cls = " ng-ic-card-hl" if nd["highlight"] else ""
        tag_html = (
            f'<div class="ng-ic-tag" data-layout-ignore>{html.escape(nd["tag"], quote=False)}</div>'
            if nd["tag"]
            else ""
        )
        detail_html = (
            f'<p class="ng-ic-detail">{html.escape(nd["detail"], quote=False)}</p>'
            if nd["detail"]
            else ""
        )
        items_html = ""
        if nd["items"]:
            li_str = "".join(f"<li>{html.escape(it, quote=False)}</li>" for it in nd["items"][:5])
            items_html = f'<ul class="ng-ic-list">{li_str}</ul>'

        node_cards_html.append(
            f'<article id="{nd["id"]}" class="ng-ic-card{hl_cls}" '
            f'style="left: {nd["x"]:.1f}px; top: {nd["y"]:.1f}px; opacity: 0;">'
            f"  {tag_html}"
            f'  <h3 class="ng-ic-title">{html.escape(nd["title"], quote=False)}</h3>'
            f"  {detail_html}{items_html}"
            f"</article>"
        )

    markup = f"""
    <div id="{scene_id}_ic_viewport" class="ng-ic-viewport" style="width: {vp_w}px; height: {vp_h}px;">
      <div id="{scene_id}_ic_world" class="ng-ic-world" style="width: {world_w}px; height: {world_h}px;">
        <svg class="ng-ic-svg" viewBox="0 0 {world_w} {world_h}" width="{world_w}" height="{world_h}" data-layout-ignore>
          {"".join(connector_paths)}
          {head_svg}
        </svg>
        {"".join(node_cards_html)}
      </div>
    </div>"""

    # Calcular encuadre de cámara (world transformOrigin 0 0 -> x = vp_w/2 - node_x*scale)
    def _cam_xy(nx: float, ny: float, sc: float) -> tuple[float, float]:
        return round(vp_w / 2.0 - nx * sc, 2), round(vp_h / 2.0 - ny * sc, 2)

    reserve_zoom = min(1.8, dur * 0.22) if (zoom_out_end and n_count > 1 and dur >= 3.0) else 0.0
    active_dur = max(0.6, dur - reserve_zoom)
    slot = active_dur / n_count

    gsap_lines: list[str] = [
        f'(() => {{\n  const world = document.getElementById("{scene_id}_ic_world");\n  if (!world) return;',
        '  if (typeof MotionPathPlugin !== "undefined") { gsap.registerPlugin(MotionPathPlugin); }',
    ]

    # Inicializar stroke-dashoffset en conectores con su longitud real
    if connector_ids:
        cid_json = json.dumps(connector_ids)
        gsap_lines.append(
            f"  for (const cid of {cid_json}) {{\n"
            "    const p = document.getElementById(cid);\n"
            "    if (p && p.getTotalLength) {\n"
            "      const len = p.getTotalLength();\n"
            "      p.style.strokeDasharray = String(len);\n"
            "      p.style.strokeDashoffset = String(len);\n"
            "    }\n"
            "  }"
        )

    first = nodes[0]
    fx, fy = _cam_xy(first["x"], first["y"], first["scale"])
    gsap_lines.append(
        f'  tl.set(world, {{ x: {fx}, y: {fy}, scale: {first["scale"]:.3f}, transformOrigin: "0 0" }}, {start:.3f});'
    )
    gsap_lines.append(
        f'  tl.fromTo("#{first["id"]}", {{ opacity: 0, scale: 0.92 }}, {{ opacity: 1, scale: 1, duration: 0.42, ease: "power2.out" }}, {start + 0.05:.3f});'
    )

    for i in range(1, n_count):
        nd = nodes[i]
        rel_t = float(nd["at"]) if nd["at"] is not None else round(i * slot, 3)
        t_move = round(start + min(max(0.25, rel_t), max(0.3, active_dur - 0.3)), 3)
        move_dur = round(min(0.95, max(0.38, slot * 0.36)), 3)
        cx, cy = _cam_xy(nd["x"], nd["y"], nd["scale"])

        if show_connectors and i - 1 < len(connector_ids):
            cid = connector_ids[i - 1]
            gsap_lines.append(
                f'  tl.to("#{cid}", {{ strokeDashoffset: 0, duration: {move_dur:.3f}, ease: "power2.inOut" }}, {t_move:.3f});'
            )
            if writing_head:
                gsap_lines.append(
                    f'  if (typeof MotionPathPlugin !== "undefined") {{\n'
                    f'    tl.set("#{scene_id}_ic_head", {{ opacity: 1 }}, {t_move:.3f});\n'
                    f'    tl.to("#{scene_id}_ic_head", {{ motionPath: {{ path: "#{cid}", align: "#{cid}", alignOrigin: [0.5, 0.5] }}, duration: {move_dur:.3f}, ease: "power2.inOut" }}, {t_move:.3f});\n'
                    f'    tl.to("#{scene_id}_ic_head", {{ opacity: 0, duration: 0.16 }}, {t_move + move_dur:.3f});\n'
                    f"  }}"
                )

        gsap_lines.append(
            f'  tl.to(world, {{ x: {cx}, y: {cy}, scale: {nd["scale"]:.3f}, duration: {move_dur:.3f}, ease: "power2.inOut" }}, {t_move:.3f});'
        )
        gsap_lines.append(
            f'  tl.fromTo("#{nd["id"]}", {{ opacity: 0, scale: 0.92 }}, {{ opacity: 1, scale: 1, duration: 0.38, ease: "power2.out" }}, {t_move + move_dur * 0.55:.3f});'
        )

    if reserve_zoom > 0:
        pad = 360.0
        min_x = min(nd["x"] for nd in nodes) - pad
        max_x = max(nd["x"] for nd in nodes) + pad
        min_y = min(nd["y"] for nd in nodes) - pad
        max_y = max(nd["y"] for nd in nodes) + pad
        span_x = max(1.0, max_x - min_x)
        span_y = max(1.0, max_y - min_y)
        fit_scale = round(min(vp_w / span_x, vp_h / span_y, 0.85), 3)
        mid_x = (min_x + max_x) / 2.0
        mid_y = (min_y + max_y) / 2.0
        zx, zy = _cam_xy(mid_x, mid_y, fit_scale)
        t_zoom = round(start + active_dur, 3)
        z_dur = round(max(0.55, reserve_zoom * 0.65), 3)
        gsap_lines.append(
            f'  tl.to(world, {{ x: {zx}, y: {zy}, scale: {fit_scale:.3f}, duration: {z_dur:.3f}, ease: "power3.inOut" }}, {t_zoom:.3f});'
        )

    gsap_lines.append("})();")
    return markup, "\n".join(gsap_lines)


def _render_svg_draw(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """
    Dibuja trazos SVG vectoriales progresivos (flechas, gráficas, diagramas, tachados, curvas)
    sincronizados con timestamps relativos mediante stroke-dashoffset y punta luminosa opcional
    conducida por MotionPathPlugin de GSAP.
    """
    view_box = html.escape(str(props.get("view_box", "0 0 880 680")), quote=True)
    title = html.escape(str(props.get("title", "")), quote=False)
    subtitle = html.escape(str(props.get("subtitle", "")), quote=False)
    writing_head = bool(props.get("writing_head", True))

    raw_paths = props.get("paths") or [
        {
            "d": "M 90 540 C 240 490, 320 340, 460 320 S 660 210, 790 120",
            "color": "var(--scene-accent, var(--accent-primary))",
            "stroke_width": 6,
            "at": 0.15,
            "duration": min(1.4, max(0.5, dur * 0.45)),
        },
        {
            "d": "M 90 560 L 790 560",
            "color": "var(--border-strong)",
            "stroke_width": 3,
            "at": 0.05,
            "duration": 0.5,
        },
    ]

    raw_labels = props.get("labels") or []
    strike = props.get("strike_through")

    svg_elems: list[str] = []
    path_specs: list[dict[str, Any]] = []
    n_paths = max(1, len(raw_paths))
    auto_step = max(0.35, (dur * 0.72) / n_paths)

    for idx, p_item in enumerate(raw_paths):
        pid = f"{scene_id}_path_{idx}"
        d_val = html.escape(str(p_item.get("d", "")), quote=True)
        color = html.escape(
            str(p_item.get("color", "var(--scene-accent, var(--accent-primary))")), quote=True
        )
        sw = float(p_item.get("stroke_width", 5))
        dashed = bool(p_item.get("dashed", False))
        p_at = (
            float(p_item["at"]) if p_item.get("at") is not None else round(0.1 + idx * auto_step, 3)
        )
        p_dur = float(p_item.get("duration", min(1.0, max(0.35, auto_step * 0.8))))
        svg_elems.append(
            f'<path id="{pid}" class="ng-draw-path" d="{d_val}" fill="none" '
            f'stroke="{color}" stroke-width="{sw:.1f}" stroke-linecap="round" stroke-linejoin="round" />'
        )
        path_specs.append(
            {
                "id": pid,
                "at": round(start + min(p_at, max(0.05, dur - 0.25)), 3),
                "duration": round(max(0.15, min(p_dur, max(0.2, dur - p_at))), 3),
                "dashed": dashed,
            }
        )
        if p_item.get("label"):
            lx = float(p_item.get("label_x", 440))
            ly = float(p_item.get("label_y", 90 + idx * 54))
            lid = f"{scene_id}_plbl_{idx}"
            lbl_txt = html.escape(str(p_item["label"]), quote=False)
            svg_elems.append(
                f'<text id="{lid}" x="{lx:.1f}" y="{ly:.1f}" fill="var(--text-primary)" '
                f'font-size="30" font-weight="700" text-anchor="middle" opacity="0">{lbl_txt}</text>'
            )
            path_specs[-1]["label_id"] = lid

    label_specs: list[dict[str, Any]] = []
    for idx, l_item in enumerate(raw_labels):
        lid = f"{scene_id}_lbl_{idx}"
        lx = float(l_item.get("x", 440))
        ly = float(l_item.get("y", 120 + idx * 60))
        lsize = int(l_item.get("size", 32))
        lcolor = html.escape(str(l_item.get("color", "var(--text-primary)")), quote=True)
        ltxt = html.escape(str(l_item.get("text", "")), quote=False)
        lat = float(l_item.get("at", 0.15 + idx * 0.25))
        svg_elems.append(
            f'<text id="{lid}" x="{lx:.1f}" y="{ly:.1f}" fill="{lcolor}" '
            f'font-size="{lsize}" font-weight="700" text-anchor="middle" opacity="0">{ltxt}</text>'
        )
        label_specs.append({"id": lid, "at": round(start + min(lat, max(0.05, dur - 0.2)), 3)})

    strike_spec: dict[str, Any] | None = None
    if isinstance(strike, dict) and strike.get("text"):
        sx = float(strike.get("x", 440))
        sy = float(strike.get("y", 220))
        stxt = html.escape(str(strike["text"]), quote=False)
        sat = round(start + float(strike.get("at", min(0.8, dur * 0.35))), 3)
        half_w = max(120.0, len(str(strike["text"])) * 10.5)
        sid_txt = f"{scene_id}_strike_txt"
        sid_line = f"{scene_id}_strike_line"
        svg_elems.append(
            f'<text id="{sid_txt}" x="{sx:.1f}" y="{sy:.1f}" fill="var(--text-muted)" '
            f'font-size="36" font-weight="700" text-anchor="middle" opacity="0">{stxt}</text>'
        )
        svg_elems.append(
            f'<path id="{sid_line}" d="M {sx - half_w:.1f} {sy - 10:.1f} L {sx + half_w:.1f} {sy - 10:.1f}" '
            f'fill="none" stroke="var(--accent-danger)" stroke-width="5" stroke-linecap="round" />'
        )
        strike_spec = {"txt": sid_txt, "line": sid_line, "at": sat}

    head_svg = (
        f'<g id="{scene_id}_draw_head" opacity="0" data-layout-ignore>'
        f'  <circle cx="0" cy="0" r="18" fill="var(--scene-accent, var(--accent-primary))" opacity="0.28" />'
        f'  <circle cx="0" cy="0" r="6.5" fill="var(--scene-accent, var(--accent-primary))" />'
        f"</g>"
        if writing_head
        else ""
    )

    title_html = f'<div class="ng-draw-title">{title}</div>' if title else ""
    sub_html = f'<div class="ng-spot-sub">{subtitle}</div>' if subtitle else ""

    aria_label = html.escape(
        str(props.get("title", "")).strip() or "Diagrama vectorial", quote=True
    )
    markup = f"""
    <div id="{scene_id}_draw_wrap" class="ng-draw-wrap">
      {title_html}
      <svg id="{scene_id}_draw_svg" class="ng-draw-svg" viewBox="{view_box}" role="img" aria-label="{aria_label}">
        {"".join(svg_elems)}
        {head_svg}
      </svg>
      {sub_html}
    </div>"""

    gsap_lines: list[str] = [
        "(() => {",
        '  if (typeof MotionPathPlugin !== "undefined") { gsap.registerPlugin(MotionPathPlugin); }',
    ]
    for ps in path_specs:
        pid = ps["id"]
        gsap_lines.append(
            f"  (() => {{\n"
            f'    const el = document.getElementById("{pid}");\n'
            f"    if (!el || !el.getTotalLength) return;\n"
            f"    const len = el.getTotalLength();\n"
            f'    el.style.strokeDasharray = "{"10 10" if ps["dashed"] else ""}" || String(len);\n'
            f"    el.style.strokeDashoffset = String(len);\n"
            f'    tl.to(el, {{ strokeDashoffset: 0, duration: {ps["duration"]:.3f}, ease: "power2.inOut" }}, {ps["at"]:.3f});\n'
            f"  }})();"
        )
        if writing_head:
            gsap_lines.append(
                f'  if (typeof MotionPathPlugin !== "undefined") {{\n'
                f'    tl.set("#{scene_id}_draw_head", {{ opacity: 1 }}, {ps["at"]:.3f});\n'
                f'    tl.to("#{scene_id}_draw_head", {{ motionPath: {{ path: "#{pid}", align: "#{pid}", alignOrigin: [0.5, 0.5] }}, duration: {ps["duration"]:.3f}, ease: "power2.inOut" }}, {ps["at"]:.3f});\n'
                f'    tl.to("#{scene_id}_draw_head", {{ opacity: 0, duration: 0.14 }}, {ps["at"] + ps["duration"]:.3f});\n'
                f"  }}"
            )
        if ps.get("label_id"):
            gsap_lines.append(
                f'  tl.to("#{ps["label_id"]}", {{ opacity: 1, duration: 0.3, ease: "power2.out" }}, {ps["at"] + ps["duration"] * 0.5:.3f});'
            )

    for ls in label_specs:
        gsap_lines.append(
            f'  tl.fromTo("#{ls["id"]}", {{ opacity: 0, y: 10 }}, {{ opacity: 1, y: 0, duration: 0.3, ease: "power2.out" }}, {ls["at"]:.3f});'
        )

    if strike_spec:
        gsap_lines.append(
            f'  tl.to("#{strike_spec["txt"]}", {{ opacity: 1, duration: 0.25 }}, {max(start, strike_spec["at"] - 0.35):.3f});\n'
            f"  (() => {{\n"
            f'    const sl = document.getElementById("{strike_spec["line"]}");\n'
            f"    if (!sl || !sl.getTotalLength) return;\n"
            f"    const len = sl.getTotalLength();\n"
            f"    sl.style.strokeDasharray = String(len);\n"
            f"    sl.style.strokeDashoffset = String(len);\n"
            f'    tl.to(sl, {{ strokeDashoffset: 0, duration: 0.38, ease: "power2.out" }}, {strike_spec["at"]:.3f});\n'
            f"  }})();"
        )

    gsap_lines.append("})();")
    return markup, "\n".join(gsap_lines)


def _render_custom_scene(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """
    Escena abierta para inyectar cualquier composición SVG/HTML y coreografía GSAP a medida
    sin tocar el código del núcleo. Permite reemplazar el marcador {scene_id} y {start}.
    """
    raw_html = str(
        props.get(
            "html",
            '<div class="ng-spot-label">ESCENA PERSONALIZADA</div>',
        )
    )
    raw_gsap = str(props.get("gsap", ""))
    rendered_html = raw_html.replace("{scene_id}", scene_id)
    rendered_gsap = raw_gsap.replace("{scene_id}", scene_id).replace("{start}", f"{start:.3f}")
    if not rendered_gsap.strip():
        rendered_gsap = (
            f'tl.fromTo("#{scene_id}_custom", {{ opacity: 0, y: 20 }}, '
            f'{{ opacity: 1, y: 0, duration: 0.35, ease: "power2.out" }}, {start + 0.08:.3f});'
        )
    return (
        f'<div id="{scene_id}_custom" class="ng-custom-stage">{rendered_html}</div>',
        rendered_gsap,
    )
