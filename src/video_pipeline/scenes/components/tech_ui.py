"""Componentes de interfaz técnica y dispositivos (phone, terminal, code, desktop, keyboard, files, toggle)."""

from __future__ import annotations

import html
import math
from typing import Any


def _render_phone_mockup(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    mode = str(props.get("mode", "list")).lower()
    raw_title = props.get("app_title") or props.get("app") or "Archivos"
    app_title = html.escape(str(raw_title), quote=False)

    if mode == "app_grid":
        clock_start = html.escape(str(props.get("clock_start", "08:00")), quote=False)
        clock_end = html.escape(str(props.get("clock_end", "08:20")), quote=False)
        alert_text = html.escape(
            str(props.get("alert_text", "PRÓXIMA CAPTURA 00:02")),
            quote=False,
        )
        palette = [
            "var(--accent-danger)",
            "var(--accent-primary)",
            "var(--accent-secondary)",
            "var(--accent-warning)",
            "var(--accent-tertiary)",
            "var(--accent-warning)",
            "var(--accent-secondary)",
            "var(--accent-primary)",
            "var(--accent-primary)",
            "var(--accent-danger)",
            "var(--text-muted)",
            "var(--accent-warning)",
            "var(--accent-danger)",
            "var(--accent-primary)",
            "var(--accent-secondary)",
            "var(--accent-warning)",
        ]
        cells_html = "".join(
            f'<div class="ng-app-tile" style="border-color: {col};">'
            f'<span class="ng-app-glyph" style="border-color: {col};"></span></div>'
            for col in palette
        )
        circumference = 2.0 * math.pi * 390.0
        capture_flash = bool(props.get("capture_flash", False))
        capture_count = int(props.get("capture_count", 5))
        flash_html = (
            f'<div id="{scene_id}_flash" class="ng-phone-flash" data-layout-ignore></div>'
            if capture_flash
            else ""
        )
        counter_html = (
            f'<div id="{scene_id}_cap_badge" class="ng-capture-counter" data-layout-ignore>'
            f'  <svg class="ng-bare-icon" width="38" height="38" viewBox="0 0 24 24" fill="none" '
            f'    stroke="var(--scene-accent, var(--accent-danger))" stroke-width="2.2">'
            f'    <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/>'
            f"  </svg>"
            f"  <span>{capture_count}</span>"
            f"</div>"
            if capture_flash
            else ""
        )
        markup = (
            f'<div id="{scene_id}_phone_hud" class="ng-phone-hud-wrap">'
            f'  <div id="{scene_id}_alert_tag" class="ng-hud-floating-tag">{alert_text}</div>'
            f'  <svg class="ng-phone-hud-ring" viewBox="0 0 860 860" width="820" height="820" data-layout-ignore>'
            f'    <circle cx="430" cy="430" r="390" fill="none" stroke="var(--divider)" stroke-width="3" stroke-dasharray="6 18" />'
            f'    <circle id="{scene_id}_hud_arc" cx="430" cy="430" r="390" fill="none" '
            f'      stroke="var(--scene-accent, var(--accent-danger))" stroke-width="6" stroke-linecap="round" '
            f'      stroke-dasharray="{circumference:.1f}" stroke-dashoffset="{circumference * 0.65:.1f}" '
            f'      transform="rotate(-90 430 430)" />'
            f"  </svg>"
            f'  <div id="{scene_id}_phone" class="ng-phone-frame ng-phone-grid-mode">'
            f"    {flash_html}"
            f'    <div class="ng-phone-statusbar" data-layout-ignore>'
            f"      <span>{clock_start}</span>"
            f'      <span class="ng-phone-island"></span>'
            f"      <span>5G · 98%</span>"
            f"    </div>"
            f'    <div id="{scene_id}_clock" class="ng-phone-big-clock">{clock_end}</div>'
            f'    <div class="ng-app-grid" data-layout-ignore>{cells_html}</div>'
            f'    <div class="ng-phone-dock" data-layout-ignore></div>'
            f"  </div>"
            f"  {counter_html}"
            f"</div>"
        )
        t_in = start + 0.10
        gsap_lines = [
            f'tl.fromTo("#{scene_id}_phone", {{ y: 50, opacity: 0, scale: 0.92 }}, {{ y: 0, opacity: 1, scale: 1, duration: 0.42, ease: "power3.out" }}, {t_in:.3f});',
            f'tl.fromTo("#{scene_id}_alert_tag", {{ opacity: 0, y: -16 }}, {{ opacity: 1, y: 0, duration: 0.30, ease: "power2.out" }}, {t_in + 0.12:.3f});',
            f'tl.fromTo("#{scene_id} .ng-app-tile", {{ scale: 0.6, opacity: 0 }}, {{ scale: 1, opacity: 1, stagger: 0.02, duration: 0.24, ease: "back.out(1.7)" }}, {t_in + 0.16:.3f});',
            f'tl.to("#{scene_id}_hud_arc", {{ strokeDashoffset: 0, rotation: 90, transformOrigin: "50% 50%", duration: {max(0.6, dur - 0.3):.3f}, ease: "power1.inOut" }}, {t_in:.3f});',
        ]
        if capture_flash and dur >= 1.4:
            t_fl1 = round(start + dur * 0.42, 3)
            t_fl2 = round(start + dur * 0.72, 3)
            gsap_lines.extend(
                [
                    f'tl.fromTo("#{scene_id}_flash", {{ opacity: 0.85 }}, {{ opacity: 0, duration: 0.28, ease: "power2.out", immediateRender: false }}, {t_fl1:.3f});',
                    f'tl.fromTo("#{scene_id}_flash", {{ opacity: 0.85 }}, {{ opacity: 0, duration: 0.28, ease: "power2.out", immediateRender: false }}, {t_fl2:.3f});',
                    f'tl.fromTo("#{scene_id}_cap_badge", {{ opacity: 0, scale: 0.7, y: 18 }}, {{ opacity: 1, scale: 1, y: 0, duration: 0.32, ease: "back.out(1.8)", immediateRender: false }}, {t_fl1 + 0.06:.3f});',
                ]
            )
        return markup, "\n".join(gsap_lines)

    items = props.get("items", [])[:4]
    if not items:
        if props.get("status") or props.get("detail"):
            items = [
                {
                    "label": str(props.get("status", "ACTIVO")),
                    "sublabel": str(props.get("detail", "Monitoreo en curso")),
                    "highlight": True,
                },
                {"label": "Registros", "sublabel": "Trazabilidad activa", "highlight": False},
            ]
        else:
            items = [
                {"label": "Documentos", "sublabel": "24 archivos", "highlight": False},
                {"label": "Capturas", "sublabel": "Acceso restringido", "highlight": True},
            ]

    rows_html: list[str] = []
    highlight_idx = 0
    for idx, item in enumerate(items):
        is_hl = bool(item.get("highlight", False))
        if is_hl:
            highlight_idx = idx
        lbl = html.escape(str(item.get("label", f"Elemento {idx + 1}")), quote=False)
        sub = html.escape(str(item.get("sublabel", "")), quote=False)
        hl_class = " phone-row-alert" if is_hl else ""
        icon_color = (
            "var(--accent-danger)" if is_hl else "var(--scene-accent, var(--accent-primary))"
        )
        rows_html.append(
            f'<div id="{scene_id}_row_{idx}" class="ng-phone-row{hl_class}">'
            f'  <svg class="ng-bare-icon" width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="{icon_color}" stroke-width="2">'
            f'    <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/>'
            f"  </svg>"
            f'  <div class="ng-phone-meta">'
            f'    <div class="ng-phone-lbl">{lbl}</div>'
            f'    <div class="ng-phone-sub">{sub}</div>'
            f"  </div>"
            f"</div>"
        )

    show_cursor = bool(props.get("show_cursor", False))
    cursor_html = (
        f'<svg id="{scene_id}_cursor" class="ng-phone-cursor" width="54" height="54" viewBox="0 0 24 24" '
        f'fill="var(--text-primary)" stroke="var(--bg)" stroke-width="1.6" data-layout-ignore>'
        f'<path d="M5 3l14 9-6.5 1.8L9 20.5 5 3z"/></svg>'
        if show_cursor
        else ""
    )

    markup = f"""
    <div id="{scene_id}_phone" class="ng-phone-frame">
      <div class="ng-phone-statusbar" data-layout-ignore>
        <span>08:20</span>
        <span>5G · 94%</span>
      </div>
      <div class="ng-phone-app-title">{app_title}</div>
      <div class="ng-phone-list">
        {"".join(rows_html)}
      </div>
      <div id="{scene_id}_reticle" class="ng-focus-reticle" data-layout-ignore>
        <span class="ret-c ret-tl"></span>
        <span class="ret-c ret-tr"></span>
        <span class="ret-c ret-bl"></span>
        <span class="ret-c ret-br"></span>
      </div>
      {cursor_html}
    </div>"""

    t_in = start + 0.12
    t_focus = min(start + max(0.55, dur * 0.32), start + dur - 0.35)
    reticle_y = 148 + highlight_idx * 126
    gsap_lines = [
        f'tl.fromTo("#{scene_id}_phone", {{ y: 60, opacity: 0, scale: 0.94 }}, {{ y: 0, opacity: 1, scale: 1, duration: 0.45, ease: "power3.out" }}, {t_in:.3f});',
        f'tl.fromTo("#{scene_id} .ng-phone-row", {{ x: -24, opacity: 0 }}, {{ x: 0, opacity: 1, stagger: 0.08, duration: 0.32, ease: "power2.out" }}, {t_in + 0.14:.3f});',
        f'tl.set("#{scene_id}_reticle", {{ top: {reticle_y} }}, {t_focus - 0.02:.3f});',
        f'tl.fromTo("#{scene_id}_reticle", {{ opacity: 0, scale: 1.25 }}, {{ opacity: 1, scale: 1, duration: 0.32, ease: "back.out(2.0)" }}, {t_focus:.3f});',
    ]
    if show_cursor:
        cursor_y = reticle_y + 42
        gsap_lines.extend(
            [
                f'tl.fromTo("#{scene_id}_cursor", {{ opacity: 0, x: 180, y: {cursor_y + 110} }}, {{ opacity: 1, x: 40, y: {cursor_y}, duration: 0.42, ease: "power3.out" }}, {t_focus + 0.06:.3f});',
                f'tl.to("#{scene_id}_cursor", {{ scale: 0.82, duration: 0.10, yoyo: true, repeat: 1, ease: "power2.inOut" }}, {t_focus + 0.50:.3f});',
            ]
        )
    return markup, "\n".join(gsap_lines)


def _render_terminal_grid(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    screens = props.get("screens", [])[:6]
    if not screens:
        screens = [
            {
                "id": f"PC-0{i}",
                "lines": ["> arranque", "> kernel ok", "> estado: activo"],
                "status": "glitch" if i == 6 else "ok",
            }
            for i in range(1, 7)
        ]

    cards: list[str] = []
    glitch_ids: list[str] = []
    for idx, scr in enumerate(screens):
        sid = html.escape(str(scr.get("id", f"PC-0{idx + 1}")), quote=False)
        status = str(scr.get("status", "ok")).lower()
        lines = scr.get("lines", ["> ok"])[:3]
        lines_html = "".join(
            f'<div class="ng-term-line">{html.escape(str(ln), quote=False)}</div>' for ln in lines
        )
        card_id = f"{scene_id}_term_{idx}"
        alert_cls = " ng-term-alert" if status in {"alert", "glitch"} else ""
        if status in {"alert", "glitch"}:
            glitch_ids.append(card_id)
        cards.append(
            f'<div id="{card_id}" class="ng-term-card{alert_cls}">'
            f'  <div class="ng-term-body">{lines_html}</div>'
            f'  <div class="ng-term-foot"><span>{sid}</span><span class="ng-term-led"></span></div>'
            f"</div>"
        )

    markup = f'<div id="{scene_id}_grid" class="ng-term-grid">{"".join(cards)}</div>'
    t_in = start + 0.1
    t_glitch = min(start + max(0.6, dur * 0.45), start + dur - 0.3)
    gsap_lines = [
        f'tl.fromTo("#{scene_id} .ng-term-card", {{ opacity: 0, y: 24, scale: 0.94 }}, {{ opacity: 1, y: 0, scale: 1, stagger: 0.07, duration: 0.3, ease: "power2.out" }}, {t_in:.3f});',
    ]
    for gid in glitch_ids:
        gsap_lines.append(
            f'tl.to("#{gid}", {{ x: -8, duration: 0.05, repeat: 5, yoyo: true, ease: "none" }}, {t_glitch:.3f});'
        )
    return markup, "\n".join(gsap_lines)


def _render_code_spotlight(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """Bloque de código, comando o fórmula con línea destacada."""
    lang = html.escape(str(props.get("language", "bash")), quote=False)
    filename = html.escape(str(props.get("filename", "")), quote=False)
    lines = props.get("lines") or [
        "$ pipeline produce -i voz.wav -p demo",
        "  transcribing with faster-whisper...",
        "  mixing 6 SFX events -> audio_mix.wav",
        "  rendered: video_demo.mp4 (100%)",
    ]
    hl_idx = int(props.get("highlight_line", len(lines) - 1))
    lines_html: list[str] = []
    for i, line in enumerate(lines[:8]):
        cls = " ng-code-line-active" if i == hl_idx else ""
        lines_html.append(
            f'<div id="{scene_id}_line_{i}" class="ng-code-line{cls}">'
            f'<span class="ng-code-num">{i + 1}</span>'
            f"<code>{html.escape(str(line), quote=False)}</code>"
            f"</div>"
        )
    file_html = f'<span class="ng-code-file">{filename}</span>' if filename else ""
    markup = (
        f'<div id="{scene_id}_code" class="ng-code-card">'
        f'<div class="ng-code-header"><span class="ng-code-lang">{lang}</span>{file_html}</div>'
        f'<div class="ng-code-body">{"".join(lines_html)}</div>'
        f"</div>"
    )
    gsap = "\n".join(
        [
            f'tl.fromTo("#{scene_id}_code", {{ opacity: 0, y: 24 }}, {{ opacity: 1, y: 0, duration: 0.36, ease: "power2.out" }}, {start + 0.08:.3f});',
            f'tl.fromTo("#{scene_id} .ng-code-line", {{ opacity: 0, x: -16 }}, {{ opacity: 1, x: 0, stagger: 0.08, duration: 0.28, ease: "power2.out" }}, {start + 0.18:.3f});',
        ]
    )
    return markup, gsap


def _render_desktop_monitor(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """Mockup de monitor panorámico de sistema operativo con barra de tareas y emblema central."""
    os_name = html.escape(str(props.get("os_name", "RED STAR OS")), quote=False)
    subtitle = html.escape(str(props.get("subtitle", "SISTEMA OPERATIVO AUDITADO")), quote=False)

    markup = f"""
    <div id="{scene_id}_desktop" class="ng-monitor-wrap">
      <div class="ng-monitor-screen">
        <div class="ng-monitor-icons" data-layout-ignore>
          <span></span><span></span><span></span><span></span>
        </div>
        <div id="{scene_id}_emblem" class="ng-monitor-center">
          <svg class="ng-bare-icon" width="140" height="140" viewBox="0 0 100 100">
            <polygon points="50,6 63,36 95,39 70,60 78,92 50,74 22,92 30,60 5,39 37,36"
              fill="var(--accent-primary-soft)" stroke="var(--scene-accent, var(--accent-danger))" stroke-width="4" stroke-linejoin="round" />
          </svg>
          <div class="ng-monitor-title">{os_name}</div>
          <div class="ng-monitor-sub">{subtitle}</div>
        </div>
        <div class="ng-monitor-taskbar" data-layout-ignore>
          <span class="ng-task-dot"></span>
          <span class="ng-task-slot"></span>
          <span class="ng-task-slot"></span>
        </div>
      </div>
      <div class="ng-monitor-neck" data-layout-ignore></div>
      <div class="ng-monitor-base" data-layout-ignore></div>
    </div>"""

    t_in = start + 0.08
    gsap = "\n".join(
        [
            f'tl.fromTo("#{scene_id}_desktop", {{ opacity: 0, y: 36, scale: 0.94 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.40, ease: "power3.out" }}, {t_in:.3f});',
            f'tl.fromTo("#{scene_id}_emblem", {{ scale: 0.82, opacity: 0 }}, {{ scale: 1, opacity: 1, duration: 0.45, ease: "back.out(1.7)" }}, {t_in + 0.16:.3f});',
        ]
    )
    return markup, gsap


def _render_keyboard_type(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """Teclado interactivo + caja de escritura con teclas iluminadas y sugerencias."""
    typed_text = html.escape(str(props.get("typed_text", "corea del norte")), quote=False)
    active_keys = {str(k).upper() for k in props.get("active_keys", ["C", "O", "R", "E", "A"])}
    suggestions = props.get("suggestions") or ["oppa", "camarada", "sistema"]

    rows = [
        ["Q", "W", "E", "R", "T", "Y", "U", "I", "O", "P"],
        ["A", "S", "D", "F", "G", "H", "J", "K", "L", "Ñ"],
        ["Z", "X", "C", "V", "B", "N", "M"],
    ]
    kb_rows_html: list[str] = []
    for r in rows:
        keys_html = "".join(
            f'<span class="ng-kb-key{" ng-kb-key-active" if k in active_keys else ""}">{k}</span>'
            for k in r
        )
        kb_rows_html.append(f'<div class="ng-kb-row" data-layout-ignore>{keys_html}</div>')

    sug_html = "".join(
        f'<span class="ng-kb-sug{" ng-kb-sug-hl" if i == 1 else ""}">{html.escape(str(s), quote=False)}</span>'
        for i, s in enumerate(suggestions[:3])
    )

    markup = f"""
    <div id="{scene_id}_kb" class="ng-kb-wrap">
      <div class="ng-kb-input">
        <span id="{scene_id}_kb_txt">{typed_text}</span><span class="ng-tw-cursor" data-layout-ignore>|</span>
      </div>
      <div class="ng-kb-sug-bar">{sug_html}</div>
      <div class="ng-kb-board">
        {"".join(kb_rows_html)}
        <div class="ng-kb-space" data-layout-ignore></div>
      </div>
    </div>"""

    t_in = start + 0.08
    gsap = "\n".join(
        [
            f'tl.fromTo("#{scene_id}_kb", {{ opacity: 0, y: 36 }}, {{ opacity: 1, y: 0, duration: 0.36, ease: "power3.out" }}, {t_in:.3f});',
            f'tl.fromTo("#{scene_id} .ng-kb-key-active", {{ scale: 0.82 }}, {{ scale: 1.08, stagger: 0.07, duration: 0.18, yoyo: true, repeat: 1, ease: "power2.out" }}, {t_in + 0.18:.3f});',
        ]
    )
    return markup, gsap


def _render_file_cards(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """Tarjetas de archivos marcados con código de serie / huella criptográfica."""
    serial_code = html.escape(str(props.get("serial_code", "I2 · 278D · C274")), quote=False)
    caption = html.escape(str(props.get("caption", "TRAZABILIDAD DE ARCHIVOS ACTIVA")), quote=False)
    files = props.get("files") or ["FOTO.JPG", "VIDEO.AVI", "DOC.DOCX"]

    cards_html = "".join(
        f'<div class="ng-fcard">'
        f'  <div class="ng-fcard-name">{html.escape(str(f), quote=False)}</div>'
        f'  <div class="ng-fcard-hash" data-layout-ignore>ID: 4F7A-91C2</div>'
        f"</div>"
        for f in files[:3]
    )

    markup = f"""
    <div id="{scene_id}_files" class="ng-fcards-wrap">
      <div id="{scene_id}_serial" class="ng-fcards-serial">{serial_code}</div>
      <div class="ng-fcards-grid">{cards_html}</div>
      <div class="ng-spot-sub">{caption}</div>
    </div>"""

    t_in = start + 0.08
    gsap = "\n".join(
        [
            f'tl.fromTo("#{scene_id}_serial", {{ opacity: 0, y: -18 }}, {{ opacity: 1, y: 0, duration: 0.30, ease: "power2.out" }}, {t_in:.3f});',
            f'tl.fromTo("#{scene_id} .ng-fcard", {{ opacity: 0, y: 26, scale: 0.92 }}, {{ opacity: 1, y: 0, scale: 1, stagger: 0.12, duration: 0.34, ease: "back.out(1.6)" }}, {t_in + 0.14:.3f});',
        ]
    )
    return markup, gsap


def _render_toggle_alert(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """Panel de sistema con switch interactivo, detección de integridad y apagón CRT determinista."""
    label = html.escape(str(props.get("label", "PROTECCIÓN DEL SISTEMA")), quote=False)
    state_on = html.escape(str(props.get("state_on", "ACTIVO")), quote=False)
    state_off = html.escape(str(props.get("state_off", "DESACTIVADO")), quote=False)
    alert_title = html.escape(str(props.get("alert_title", "CAMBIO DETECTADO")), quote=False)
    alert_detail = html.escape(str(props.get("alert_detail", "INTEGRIDAD ALTERADA")), quote=False)
    crt_reboot = bool(props.get("crt_reboot", True))

    markup = f"""
    <div id="{scene_id}_toggle_wrap" class="ng-custom-stage">
      <svg viewBox="0 0 880 680" width="860" height="660">
        <rect x="80" y="90" width="720" height="440" rx="28" fill="var(--surface)" stroke="var(--border-strong)" stroke-width="8" />
        <rect x="405" y="530" width="70" height="72" fill="var(--border-strong)" />
        <rect x="310" y="598" width="260" height="20" rx="10" fill="var(--border-strong)" />
        <g id="{scene_id}_tg_ui">
          <text x="440" y="210" text-anchor="middle" fill="var(--text-primary)" font-size="42" font-weight="900">{label}</text>
          <rect id="{scene_id}_tg_track" x="330" y="255" width="220" height="110" rx="55" fill="#22c55e" />
          <circle id="{scene_id}_tg_knob" cx="495" cy="310" r="44" fill="#ffffff" />
          <text id="{scene_id}_tg_on" x="440" y="425" text-anchor="middle" fill="var(--text-muted)" font-size="30" font-weight="800">{state_on}</text>
          <text id="{scene_id}_tg_off" x="440" y="425" text-anchor="middle" fill="var(--accent-danger)" font-size="30" font-weight="800" opacity="0">{state_off}</text>
        </g>
        <g id="{scene_id}_tg_warn" opacity="0">
          <rect x="190" y="195" width="500" height="100" rx="16" fill="var(--accent-danger)" />
          <text x="440" y="260" text-anchor="middle" fill="#ffffff" font-size="40" font-weight="900">{alert_title}</text>
          <text x="440" y="365" text-anchor="middle" fill="var(--text-secondary)" font-size="30" font-weight="800">{alert_detail}</text>
        </g>
        <rect id="{scene_id}_tg_crt" x="130" y="306" width="620" height="8" rx="4" fill="#ffffff" opacity="0" />
      </svg>
    </div>"""

    t_flip = round(start + dur * 0.22, 3)
    t_warn = round(start + dur * 0.48, 3)
    t_crt = round(start + dur * 0.78, 3)
    gsap_lines = [
        f'tl.to("#{scene_id}_tg_knob", {{ attr: {{ cx: 385 }}, duration: 0.34, ease: "power2.inOut" }}, {t_flip:.3f});',
        f'tl.to("#{scene_id}_tg_track", {{ attr: {{ fill: "#334155" }}, duration: 0.34 }}, {t_flip:.3f});',
        f'tl.to("#{scene_id}_tg_on", {{ opacity: 0, duration: 0.14 }}, {t_flip + 0.08:.3f});',
        f'tl.to("#{scene_id}_tg_off", {{ opacity: 1, duration: 0.18 }}, {t_flip + 0.14:.3f});',
        f'tl.to("#{scene_id}_tg_ui", {{ opacity: 0, duration: 0.18 }}, {t_warn - 0.06:.3f});',
        f'tl.fromTo("#{scene_id}_tg_warn", {{ opacity: 0, scale: 0.9, svgOrigin: "440 280" }}, {{ opacity: 1, scale: 1, svgOrigin: "440 280", duration: 0.28, ease: "back.out(1.8)", immediateRender: false }}, {t_warn:.3f});',
    ]
    if crt_reboot:
        gsap_lines.extend(
            [
                f'tl.to("#{scene_id}_tg_warn", {{ opacity: 0, duration: 0.14 }}, {t_crt - 0.05:.3f});',
                f'tl.fromTo("#{scene_id}_tg_crt", {{ opacity: 0, scaleX: 1, svgOrigin: "440 310" }}, {{ opacity: 1, duration: 0.12, immediateRender: false }}, {t_crt:.3f});',
                f'tl.to("#{scene_id}_tg_crt", {{ scaleX: 0.02, opacity: 0, svgOrigin: "440 310", duration: 0.38, ease: "power3.in" }}, {t_crt + 0.20:.3f});',
            ]
        )
    return markup, "\n".join(gsap_lines)


def _render_push_notifications(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """Pantalla de bloqueo móvil con notificaciones push apiladas animadas en cascada."""
    clock_time = html.escape(str(props.get("clock_time", "10:24")), quote=False)
    date_label = html.escape(str(props.get("date_label", "Jueves, 12 de diciembre")), quote=False)
    raw_items = props.get("notifications")
    if not isinstance(raw_items, list) or not raw_items:
        raw_items = [
            {
                "app": "T",
                "title": "Recordatorio activo",
                "body": "Tu próxima visita suma doble sello hoy.",
                "tone": "primary",
            }
        ]

    tone_var_map = {
        "primary": "var(--accent-primary)",
        "secondary": "var(--accent-secondary)",
        "warning": "var(--accent-warning)",
        "danger": "var(--accent-danger)",
    }

    toast_html_parts: list[str] = []
    gsap_lines: list[str] = []
    t_in = round(start + 0.08, 3)
    imm_in = ", immediateRender: false" if t_in > 0.01 else ""

    for idx, item in enumerate(raw_items[:4]):
        if not isinstance(item, dict):
            continue
        app_mark = html.escape(str(item.get("app", "A"))[:2], quote=False)
        n_title = html.escape(str(item.get("title", "Notificación")), quote=False)
        n_body = html.escape(str(item.get("body", "")), quote=False)
        tone = str(item.get("tone", "primary")).strip().lower()
        badge_bg = tone_var_map.get(tone, tone_var_map["primary"])
        tid = f"{scene_id}_push_{idx}"
        toast_html_parts.append(
            f'<div id="{tid}" class="ng-push-toast" style="opacity: 0;">'
            f'  <div class="ng-push-icon" style="background: {badge_bg};" data-layout-ignore>{app_mark}</div>'
            f'  <div class="ng-push-copy">'
            f'    <div class="ng-push-title">{n_title}</div>'
            f'    <div class="ng-push-body">{n_body}</div>'
            f"  </div>"
            f"</div>"
        )
        t_toast = round(
            t_in + 0.22 + idx * min(0.55, max(0.18, (dur - 0.35) / max(1, len(raw_items)))), 3
        )
        gsap_lines.append(
            f'tl.fromTo("#{tid}", {{ opacity: 0, y: -26, scale: 0.92 }}, '
            f'{{ opacity: 1, y: 0, scale: 1, duration: 0.34, ease: "back.out(1.5)", immediateRender: false }}, {t_toast:.3f});'
        )

    markup = (
        f'<div id="{scene_id}_push_wrap" class="ng-push-wrap">'
        f'  <div class="ng-push-phone" data-layout-ignore>'
        f'    <div class="ng-push-screen">'
        f'      <div class="ng-push-clock">{clock_time}</div>'
        f'      <div class="ng-push-date">{date_label}</div>'
        f"    </div>"
        f"  </div>"
        f'  <div class="ng-push-stack">{"".join(toast_html_parts)}</div>'
        f"</div>"
    )
    gsap_lines.insert(
        0,
        f'tl.fromTo("#{scene_id}_push_wrap", {{ opacity: 0, y: 32 }}, {{ opacity: 1, y: 0, duration: 0.38, ease: "power3.out"{imm_in} }}, {t_in:.3f});',
    )
    return markup, "\n".join(gsap_lines)
