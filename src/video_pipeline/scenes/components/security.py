"""Componentes de arquitectura, redes y ciberseguridad (network, connector, radar, xray, alert, hex, padlock)."""

from __future__ import annotations

import html
import math
import re
from typing import Any

from video_pipeline.domain.paths import find_asset_in_cascade
from video_pipeline.scenes.components._common import (
    _ACTIVE_PROJECT_DIR,
)


def _render_network_graph(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    nodes = props.get("nodes", [])
    if not nodes:
        nodes = [
            {"id": "1", "label": "Nodo 1", "x": 160, "y": 130, "alert": False},
            {"id": "2", "label": "Nodo 2", "x": 450, "y": 240, "alert": False},
            {"id": "3", "label": "Nodo 3", "x": 720, "y": 130, "alert": False},
            {"id": "4", "label": "Origen", "x": 650, "y": 460, "alert": True},
            {"id": "5", "label": "Objetivo", "x": 240, "y": 480, "alert": True},
        ]
    edges = props.get("edges", [])
    if not edges and len(nodes) >= 2:
        edges = [
            {"from": nodes[i]["id"], "to": nodes[i + 1]["id"], "alert": i >= len(nodes) - 2}
            for i in range(len(nodes) - 1)
        ]

    node_map = {str(n["id"]): n for n in nodes}
    svg_edges: list[str] = []
    gsap_edges: list[str] = []

    for e_idx, edge in enumerate(edges):
        src = node_map.get(str(edge.get("from")))
        dst = node_map.get(str(edge.get("to")))
        if not src or not dst:
            continue
        x1, y1 = float(src.get("x", 150)), float(src.get("y", 150))
        x2, y2 = float(dst.get("x", 650)), float(dst.get("y", 450))
        raw_len = max(10.0, math.hypot(x2 - x1, y2 - y1))
        pad = 46.0 if raw_len > 110.0 else 0.0
        ux, uy = (x2 - x1) / raw_len, (y2 - y1) / raw_len
        sx, sy = x1 + ux * pad, y1 + uy * pad
        ex, ey = x2 - ux * pad, y2 - uy * pad
        length = max(10.0, math.hypot(ex - sx, ey - sy))
        is_alert = bool(edge.get("alert", False))
        stroke_col = "var(--accent-danger)" if is_alert else "var(--border-strong)"
        stroke_w = "4" if is_alert else "2.5"
        dash_attr = "" if is_alert else 'stroke-dasharray="8 8"'
        edge_id = f"{scene_id}_edge_{e_idx}"

        if is_alert:
            svg_edges.append(
                f'<line id="{edge_id}" x1="{sx:.1f}" y1="{sy:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" '
                f'stroke="{stroke_col}" stroke-width="{stroke_w}" stroke-linecap="round" '
                f'stroke-dasharray="{length:.1f}" stroke-dashoffset="{length:.1f}" />'
            )
            t_edge = start + 0.35 + e_idx * 0.22
            gsap_edges.append(
                f'tl.to("#{edge_id}", {{ strokeDashoffset: 0, duration: 0.45, ease: "power2.out" }}, {t_edge:.3f});'
            )
        else:
            svg_edges.append(
                f'<line id="{edge_id}" x1="{sx:.1f}" y1="{sy:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" '
                f'stroke="{stroke_col}" stroke-width="{stroke_w}" stroke-linecap="round" {dash_attr} opacity="0" />'
            )
            t_edge = start + 0.2 + e_idx * 0.14
            gsap_edges.append(
                f'tl.to("#{edge_id}", {{ opacity: 0.85, duration: 0.3 }}, {t_edge:.3f});'
            )

    downward_nodes: set[str] = set()
    for edge in edges:
        src = node_map.get(str(edge.get("from")))
        dst = node_map.get(str(edge.get("to")))
        if not src or not dst:
            continue
        x1, y1 = float(src.get("x", 150)), float(src.get("y", 150))
        x2, y2 = float(dst.get("x", 650)), float(dst.get("y", 450))
        dx, dy = abs(x2 - x1), y2 - y1
        if dy > 60 and dy >= dx * 0.7:
            downward_nodes.add(str(src["id"]))
        elif dy < -60 and abs(dy) >= dx * 0.7:
            downward_nodes.add(str(dst["id"]))

    svg_nodes: list[str] = []
    for n_idx, node in enumerate(nodes):
        nx, ny = float(node.get("x", 440)), float(node.get("y", 300))
        nlbl = html.escape(str(node.get("label", "")), quote=False)
        is_alert = bool(node.get("alert", False))
        fill_col = (
            "var(--accent-danger)" if is_alert else "var(--scene-accent, var(--accent-primary))"
        )
        soft_col = "rgba(251, 113, 133, 0.16)" if is_alert else "var(--accent-primary-soft)"
        pulse_ring = (
            '<circle cx="0" cy="0" r="52" fill="none" stroke="var(--accent-danger)" '
            'stroke-width="1.5" stroke-dasharray="6 8" opacity="0.55" />'
            if is_alert
            else ""
        )
        label_y = -62 if str(node.get("id", "")) in downward_nodes else 78
        n_gid = f"{scene_id}_node_{n_idx}"
        svg_nodes.append(
            f'<g id="{n_gid}" transform="translate({nx}, {ny})" opacity="0">'
            f"  {pulse_ring}"
            f'  <circle cx="0" cy="0" r="40" fill="var(--node-fill, var(--surface))" stroke="{fill_col}" stroke-width="2.5" />'
            f'  <circle cx="0" cy="0" r="24" fill="{soft_col}" />'
            f'  <circle cx="0" cy="0" r="10" fill="{fill_col}" />'
            f'  <circle cx="0" cy="0" r="4" fill="#ffffff" />'
            f'  <text x="0" y="{label_y}" text-anchor="middle" fill="var(--text-primary)" font-size="28" font-weight="600">{nlbl}</text>'
            f"</g>"
        )

    center_label = html.escape(str(props.get("center_label", "")), quote=False)
    center_svg = (
        f'<text x="440" y="635" text-anchor="middle" fill="var(--accent-danger)" font-size="32" font-weight="900">{center_label}</text>'
        if center_label
        else ""
    )

    markup = f"""
    <div id="{scene_id}_graph_wrap" class="ng-graph-wrap">
      <svg class="ng-graph-svg" viewBox="0 0 880 680" width="880" height="680">
        {"".join(svg_edges)}
        {"".join(svg_nodes)}
        {center_svg}
      </svg>
    </div>"""

    t_in = start + 0.1
    gsap_lines = [
        f'tl.to("#{scene_id} g[id^=\\"{scene_id}_node_\\"]", {{ opacity: 1, stagger: 0.1, duration: 0.35, ease: "power2.out" }}, {t_in:.3f});',
        *gsap_edges,
    ]
    return markup, "\n".join(gsap_lines)


def _render_connector_flow(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    left_label = html.escape(str(props.get("left_label", "HOST 2.0")), quote=False)
    right_label = html.escape(str(props.get("right_label", "DISPOSITIVO")), quote=False)
    status_text = html.escape(str(props.get("status_text", "CONEXIÓN ACTIVA")), quote=False)

    markup = f"""
    <div id="{scene_id}_flow" class="ng-flow-wrap">
      <div class="ng-flow-host">
        <div class="ng-flow-vents" data-layout-ignore>
          <span></span><span></span><span></span><span></span>
        </div>
        <div class="ng-flow-port" data-layout-ignore></div>
        <div class="ng-flow-label">{left_label}</div>
      </div>
      <div id="{scene_id}_plug" class="ng-flow-device">
        <div class="ng-flow-tip" data-layout-ignore></div>
        <div class="ng-flow-body">
          <div class="ng-flow-dev-title">{right_label}</div>
          <div id="{scene_id}_status" class="ng-flow-status">{status_text}</div>
        </div>
      </div>
    </div>"""

    t_in = start + 0.12
    t_connect = min(start + max(0.45, dur * 0.35), start + dur - 0.3)
    gsap_js = "\n".join(
        [
            f'tl.fromTo("#{scene_id}_flow .ng-flow-host", {{ x: -40, opacity: 0 }}, {{ x: 0, opacity: 1, duration: 0.35, ease: "power2.out" }}, {t_in:.3f});',
            f'tl.fromTo("#{scene_id}_plug", {{ x: 140, opacity: 0 }}, {{ x: 0, opacity: 1, duration: 0.45, ease: "power3.out" }}, {t_connect:.3f});',
            f'tl.fromTo("#{scene_id}_status", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.25 }}, {t_connect + 0.35:.3f});',
        ]
    )
    return markup, gsap_js


def _render_radar_map(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """Radar táctico y mapa vectorial con barrido angular, presets geográficos en assets/maps/ y ruta animada."""
    region_title = html.escape(str(props.get("region", "ZONA DE ANÁLISIS")), quote=False)
    targets = props.get("targets") or [
        {"label": "ORIGEN", "sublabel": "NODO CENTRAL", "x": 380, "y": 290, "alert": True},
        {"label": "SEÚL · RELAY", "sublabel": "ENLACE EXTERNO", "x": 510, "y": 470, "alert": False},
    ]
    map_preset = str(props.get("map_preset", "")).strip().lower()
    show_route = bool(props.get("route", False))

    zone_svg = (
        f'<polygon id="{scene_id}_zone" points="350,170 470,150 510,250 465,370 370,395 310,295" '
        f'fill="var(--accent-primary-soft)" stroke="var(--scene-accent, var(--accent-danger))" stroke-width="4" opacity="0" />'
    )
    if map_preset:
        custom_map_file = find_asset_in_cascade(
            "maps", f"{map_preset}.svg", project_dir=_ACTIVE_PROJECT_DIR.get()
        )
        if custom_map_file is not None and custom_map_file.exists():
            raw_map = custom_map_file.read_text(encoding="utf-8")
            inner_match = re.search(
                r"<svg[^>]*>(.*)</svg>", raw_map, flags=re.DOTALL | re.IGNORECASE
            )
            if inner_match:
                zone_svg = f'<g id="{scene_id}_zone" opacity="0">{inner_match.group(1)}</g>'

    route_svg = ""
    route_gsap = ""
    if show_route and len(targets) >= 2:
        x1, y1 = float(targets[0].get("x", 380)), float(targets[0].get("y", 290))
        x2, y2 = float(targets[1].get("x", 510)), float(targets[1].get("y", 470))
        cx = min(x1, x2) - 130
        cy = (y1 + y2) / 2.0 + 35
        route_len = round(math.hypot(x2 - x1, y2 - y1) * 1.65, 1)
        route_svg = (
            f'<path id="{scene_id}_route" d="M {x1} {y1} Q {cx} {cy} {x2} {y2}" '
            f'fill="none" stroke="var(--accent-warning)" stroke-width="5" stroke-linecap="round" '
            f'stroke-dasharray="{route_len}" stroke-dashoffset="{route_len}" />'
        )
        route_gsap = (
            f'tl.to("#{scene_id}_route", {{ strokeDashoffset: 0, duration: {min(1.4, max(0.5, dur * 0.42)):.3f}, '
            f'ease: "power2.inOut" }}, {start + 0.45:.3f});'
        )

    targets_svg: list[str] = []
    for idx, tgt in enumerate(targets[:4]):
        tx = float(tgt.get("x", 420))
        ty = float(tgt.get("y", 340))
        lbl = html.escape(str(tgt.get("label", f"OBJ-{idx + 1}")), quote=False)
        sub = html.escape(str(tgt.get("sublabel", "")), quote=False)
        is_alert = bool(tgt.get("alert", idx == 0))
        col = "var(--accent-danger)" if is_alert else "var(--accent-secondary)"
        tid = f"{scene_id}_tgt_{idx}"
        sub_svg = (
            f'<text x="34" y="28" fill="var(--text-muted)" font-size="28" font-weight="600">{sub}</text>'
            if sub
            else ""
        )
        targets_svg.append(
            f'<g id="{tid}" transform="translate({tx}, {ty})" opacity="0">'
            f'  <circle cx="0" cy="0" r="24" fill="none" stroke="{col}" stroke-width="2.5" opacity="0.65" />'
            f'  <circle cx="0" cy="0" r="9" fill="{col}" />'
            f'  <text x="34" y="-2" fill="var(--text-primary)" font-size="28" font-weight="800">{lbl}</text>'
            f"  {sub_svg}"
            f"</g>"
        )

    markup = f"""
    <div id="{scene_id}_radar" class="ng-radar-wrap">
      <svg class="ng-radar-svg" viewBox="0 0 880 680" width="880" height="680">
        <circle cx="440" cy="340" r="280" fill="none" stroke="var(--divider)" stroke-width="2" />
        <circle cx="440" cy="340" r="190" fill="none" stroke="var(--divider)" stroke-width="2" stroke-dasharray="8 12" />
        <circle cx="440" cy="340" r="100" fill="none" stroke="var(--divider)" stroke-width="2" />
        <line x1="140" y1="340" x2="740" y2="340" stroke="var(--divider)" stroke-width="1.5" />
        <line x1="440" y1="40" x2="440" y2="640" stroke="var(--divider)" stroke-width="1.5" />
        {zone_svg}
        <g id="{scene_id}_sweep" data-layout-ignore>
          <circle cx="440" cy="340" r="280" fill="none" stroke="none" />
          <path d="M 440 340 L 680 200 A 280 280 0 0 1 720 340 Z" fill="var(--accent-primary-soft)" opacity="0.55" />
          <line x1="440" y1="340" x2="720" y2="340" stroke="var(--scene-accent, var(--accent-primary))" stroke-width="3" />
        </g>
        {route_svg}
        {"".join(targets_svg)}
        <text x="440" y="648" text-anchor="middle" fill="var(--text-secondary)" font-size="28" font-weight="800">{region_title}</text>
      </svg>
    </div>"""

    t_in = start + 0.08
    gsap_lines = [
        f'tl.fromTo("#{scene_id}_zone", {{ opacity: 0, scale: 0.88, svgOrigin: "440 340" }}, {{ opacity: 1, scale: 1, svgOrigin: "440 340", duration: 0.4, ease: "power2.out" }}, {t_in:.3f});',
        f'tl.fromTo("#{scene_id}_sweep", {{ rotation: 0, svgOrigin: "440 340" }}, {{ rotation: 360, svgOrigin: "440 340", duration: {max(0.8, dur - 0.15):.3f}, ease: "none" }}, {start:.3f});',
        f'tl.to("#{scene_id} g[id^=\\"{scene_id}_tgt_\\"]", {{ opacity: 1, stagger: 0.18, duration: 0.32, ease: "power2.out" }}, {t_in + 0.18:.3f});',
    ]
    if route_gsap:
        gsap_lines.append(route_gsap)
    return markup, "\n".join(gsap_lines)


def _render_xray_scanner(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """Inspección HUD con barrido láser horizontal y tarjetas de hallazgos laterales."""
    subject = html.escape(str(props.get("subject", "AUDITORÍA DE SISTEMA")), quote=False)
    callouts = props.get("callouts") or [
        {"title": "CAPTURAS", "detail": "Cada 5 min", "side": "left"},
        {"title": "TECLADO", "detail": "Monitoreado", "side": "right"},
    ]
    footer_tag = html.escape(str(props.get("footer_tag", "INSPECCIÓN PROFUNDA")), quote=False)

    cards_html: list[str] = []
    for idx, c in enumerate(callouts[:4]):
        c_title = html.escape(str(c.get("title", "")), quote=False)
        c_detail = html.escape(str(c.get("detail", "")), quote=False)
        side = "right" if str(c.get("side", "")).lower() == "right" or idx % 2 == 1 else "left"
        cards_html.append(
            f'<div id="{scene_id}_call_{idx}" class="ng-xray-callout ng-xray-{side}">'
            f'  <div class="ng-xray-call-title">{c_title}</div>'
            f'  <div class="ng-xray-call-detail">{c_detail}</div>'
            f"</div>"
        )

    mini_cells = "".join('<div class="ng-xray-cell"></div>' for _ in range(12))
    markup = f"""
    <div id="{scene_id}_xray" class="ng-xray-stage">
      <div class="ng-xray-core">
        <span class="ret-c ret-tl" data-layout-ignore></span>
        <span class="ret-c ret-tr" data-layout-ignore></span>
        <span class="ret-c ret-bl" data-layout-ignore></span>
        <span class="ret-c ret-br" data-layout-ignore></span>
        <div class="ng-xray-subject">{subject}</div>
        <div class="ng-xray-matrix" data-layout-ignore>{mini_cells}</div>
        <div id="{scene_id}_laser" class="ng-xray-laser" data-layout-ignore></div>
        <div class="ng-xray-footer">{footer_tag}</div>
      </div>
      <div class="ng-xray-callouts">
        {"".join(cards_html)}
      </div>
    </div>"""

    t_in = start + 0.08
    gsap = "\n".join(
        [
            f'tl.fromTo("#{scene_id}_xray .ng-xray-core", {{ opacity: 0, scale: 0.92 }}, {{ opacity: 1, scale: 1, duration: 0.35, ease: "power3.out" }}, {t_in:.3f});',
            f'tl.fromTo("#{scene_id}_laser", {{ y: 0, opacity: 0.95 }}, {{ y: 380, duration: {max(0.6, dur * 0.65):.3f}, repeat: 1, yoyo: true, ease: "power1.inOut" }}, {t_in + 0.05:.3f});',
            f'tl.fromTo("#{scene_id} .ng-xray-callout", {{ opacity: 0, y: 20 }}, {{ opacity: 1, y: 0, stagger: 0.14, duration: 0.32, ease: "power2.out" }}, {t_in + 0.22:.3f});',
        ]
    )
    return markup, gsap


def _render_system_alert(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """Ventana modal de alerta del sistema con efecto máquina de escribir determinista."""
    title = html.escape(str(props.get("title", "AVISO DEL SISTEMA")), quote=False)
    message = str(
        props.get("message", "Esta operación está restringida por política de seguridad.")
    )
    subtext = html.escape(str(props.get("subtext", "")), quote=False)

    words = [w for w in message.split() if w]
    spans_html = " ".join(
        f'<span id="{scene_id}_tw_{i}" class="ng-tw-word" style="opacity: 0;">{html.escape(w, quote=False)}</span>'
        for i, w in enumerate(words[:18])
    )
    sub_block = f'<div class="ng-alert-sub">{subtext}</div>' if subtext else ""

    markup = f"""
    <div id="{scene_id}_modal" class="ng-alert-modal">
      <div class="ng-alert-head">
        <svg class="ng-bare-icon" width="38" height="38" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">
          <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/>
          <line x1="12" y1="9" x2="12" y2="13"/>
          <line x1="12" y1="17" x2="12.01" y2="17"/>
        </svg>
        <span>{title}</span>
      </div>
      <div class="ng-alert-body">
        <div class="ng-alert-msg">{spans_html}<span class="ng-tw-cursor" data-layout-ignore>|</span></div>
        {sub_block}
      </div>
    </div>"""

    t_in = start + 0.08
    step = min(0.11, max(0.04, (dur - 0.5) / max(1, len(words))))
    gsap = "\n".join(
        [
            f'tl.fromTo("#{scene_id}_modal", {{ opacity: 0, scale: 0.90, y: 24 }}, {{ opacity: 1, scale: 1, y: 0, duration: 0.34, ease: "back.out(1.6)" }}, {t_in:.3f});',
            f'tl.to("#{scene_id} .ng-tw-word", {{ opacity: 1, stagger: {step:.3f}, duration: 0.06, ease: "none" }}, {t_in + 0.22:.3f});',
        ]
    )
    return markup, gsap


def _render_hex_inspector(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """Inspector de volcado hexadecimal con fila resaltada y etiqueta de módulo descubierto."""
    target_addr = html.escape(str(props.get("target_addr", "0040A1D0")), quote=False)
    tag = html.escape(str(props.get("tag", "opprc")), quote=False)
    finding = html.escape(str(props.get("finding", f"MÓDULO OCULTO: {tag}")), quote=False)

    default_rows = [
        ("0040A1A0", "2E 2A 3B 12 28 95 42 0C D5 66", False),
        ("0040A1B0", "5F 8C B1 0F 24 DD 2A E8 72 B8", False),
        ("0040A1C0", "DA F6 CC 12 4F FE 95 D9 04 AD", True),
        (target_addr, "EA B9 8A 5E 10 1B 2E AF 0B 19", True),
        ("0040A1E0", "93 9C 07 D7 19 D9 13 3C B5 00", True),
        ("0040A1F0", "06 A2 87 7D C2 3B DD A0 07 75", False),
        ("0040A200", "E2 2D 1B B7 80 26 F6 9B 27 7B", False),
    ]
    rows_html: list[str] = []
    for addr, hex_bytes, is_hl in default_rows:
        hl_cls = " ng-hex-row-active" if is_hl else ""
        tag_html = f'<span class="ng-hex-tag">&larr; {tag}</span>' if addr == target_addr else ""
        rows_html.append(
            f'<div class="ng-hex-row{hl_cls}">'
            f'  <span class="ng-hex-addr">{addr}</span>'
            f'  <span class="ng-hex-bytes">{hex_bytes}</span>'
            f"  {tag_html}"
            f"</div>"
        )

    markup = f"""
    <div id="{scene_id}_hex" class="ng-hex-card">
      <div class="ng-hex-stream">
        {"".join(rows_html)}
      </div>
      <div id="{scene_id}_finding" class="ng-hex-finding">{finding}</div>
    </div>"""

    t_in = start + 0.08
    t_find = min(start + max(0.45, dur * 0.35), start + dur - 0.25)
    gsap = "\n".join(
        [
            f'tl.fromTo("#{scene_id} .ng-hex-row", {{ opacity: 0, x: -18 }}, {{ opacity: 1, x: 0, stagger: 0.05, duration: 0.24, ease: "power2.out" }}, {t_in:.3f});',
            f'tl.fromTo("#{scene_id}_finding", {{ opacity: 0, scale: 0.90, y: 16 }}, {{ opacity: 1, scale: 1, y: 0, duration: 0.32, ease: "back.out(1.8)" }}, {t_find:.3f});',
        ]
    )
    return markup, gsap


def _render_padlock_denied(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """Candado vectorial de seguridad con sello de bloqueo / acceso denegado."""
    stamp = html.escape(str(props.get("stamp", "ACCESO DENEGADO")), quote=False)
    detail = html.escape(str(props.get("detail", "ARCHIVO PROTEGIDO POR EL SISTEMA")), quote=False)

    markup = f"""
    <div id="{scene_id}_lock" class="ng-lock-wrap">
      <svg class="ng-bare-icon" width="240" height="240" viewBox="0 0 120 120">
        <line x1="8" y1="20" x2="112" y2="104" stroke="var(--text-muted)" stroke-width="5" stroke-dasharray="10 6" opacity="0.6" />
        <line x1="112" y1="20" x2="8" y2="104" stroke="var(--text-muted)" stroke-width="5" stroke-dasharray="10 6" opacity="0.6" />
        <path d="M 38 54 V 38 A 22 22 0 0 1 82 38 V 54" fill="none" stroke="var(--text-primary)" stroke-width="7" stroke-linecap="round" />
        <rect x="28" y="54" width="64" height="50" rx="10" fill="var(--surface)" stroke="var(--scene-accent, var(--accent-danger))" stroke-width="6" />
        <circle cx="60" cy="76" r="7" fill="var(--scene-accent, var(--accent-danger))" />
      </svg>
      <div id="{scene_id}_stamp" class="ng-lock-stamp">{stamp}</div>
      <div class="ng-spot-sub">{detail}</div>
    </div>"""

    t_in = start + 0.08
    t_stamp = min(start + max(0.24, dur * 0.16), start + dur - 0.25)
    gsap = "\n".join(
        [
            f'tl.fromTo("#{scene_id}_lock", {{ opacity: 0, scale: 0.90 }}, {{ opacity: 1, scale: 1, duration: 0.34, ease: "power3.out" }}, {t_in:.3f});',
            f'tl.fromTo("#{scene_id}_stamp", {{ opacity: 0, scale: 1.45, rotation: -6 }}, {{ opacity: 1, scale: 1, rotation: -4, duration: 0.28, ease: "back.out(2.2)" }}, {t_stamp:.3f});',
        ]
    )
    return markup, gsap
