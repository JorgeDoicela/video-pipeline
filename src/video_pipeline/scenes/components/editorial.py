"""Componentes narrativos editoriales y de datos (stat, timeline, comparison, quote, bar, cta, icon)."""

from __future__ import annotations

import html
import json
import math
from typing import Any

from video_pipeline.domain.paths import find_asset_in_cascade, resolve_asset_write_dir
from video_pipeline.scenes.components._common import (
    _ACTIVE_PROJECT_DIR,
)


def _render_stat_callout(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    raw_primary = props.get("primary_text") or props.get("value") or "100%"
    raw_secondary = props.get("secondary_text") or props.get("label") or props.get("note") or ""
    raw_note = props.get("note") if props.get("label") and props.get("note") else ""
    primary = html.escape(str(raw_primary), quote=False)
    secondary = html.escape(str(raw_secondary), quote=False)
    note_txt = html.escape(str(raw_note), quote=False)
    bars = props.get("bars", [])[:4]

    bars_html: list[str] = []
    has_alert_bar = any(bool(b.get("highlight") or b.get("alert")) for b in bars)
    for idx, bar in enumerate(bars):
        lbl = html.escape(str(bar.get("label", f"Item {idx + 1}")), quote=False)
        val = html.escape(str(bar.get("value", "")), quote=False)
        pct = max(5, min(100, int(bar.get("pct", 50))))
        is_alert_bar = bool(bar.get("highlight") or bar.get("alert"))
        if is_alert_bar:
            hl_col = "var(--accent-danger)"
        elif has_alert_bar:
            hl_col = "var(--accent-secondary)"
        else:
            hl_col = "var(--scene-accent, var(--accent-primary))"
        bars_html.append(
            f'<div class="ng-stat-bar-row">'
            f'  <div class="ng-stat-bar-head"><span>{lbl}</span><span class="ng-stat-bar-val">{val}</span></div>'
            f'  <div class="ng-stat-track"><div id="{scene_id}_bar_{idx}" class="ng-stat-fill" style="width: {pct}%; background: {hl_col}; transform-origin: left center;"></div></div>'
            f"</div>"
        )

    bars_block = f'<div class="ng-stat-bars">{"".join(bars_html)}</div>' if bars_html else ""
    sec_block = f'<div class="ng-stat-secondary">{secondary}</div>' if secondary else ""
    note_block = f'<div class="ng-spot-sub">{note_txt}</div>' if note_txt else ""

    markup = f"""
    <div id="{scene_id}_stat" class="ng-stat-wrap">
      <div class="ng-stat-primary">{primary}</div>
      {sec_block}
      {note_block}
      {bars_block}
    </div>"""

    t_in = start + 0.1
    gsap_lines = [
        f'tl.fromTo("#{scene_id}_stat .ng-stat-primary", {{ scale: 0.78, opacity: 0 }}, {{ scale: 1, opacity: 1, duration: 0.4, ease: "back.out(1.7)" }}, {t_in:.3f});',
    ]
    if secondary:
        gsap_lines.append(
            f'tl.fromTo("#{scene_id}_stat .ng-stat-secondary", {{ y: 18, opacity: 0 }}, {{ y: 0, opacity: 1, duration: 0.35, ease: "power2.out" }}, {t_in + 0.16:.3f});'
        )
    if bars_html:
        gsap_lines.append(
            f'tl.fromTo("#{scene_id} .ng-stat-fill", {{ scaleX: 0 }}, {{ scaleX: 1, stagger: 0.1, duration: 0.45, ease: "power3.out" }}, {t_in + 0.25:.3f});'
        )
    return markup, "\n".join(gsap_lines)


def _render_timeline_steps(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """Línea de tiempo secuencial para procesos, historia o pasos ordenados."""
    steps = props.get("steps") or [
        {"tag": "01", "title": "Contexto inicial", "detail": "Punto de partida del análisis"},
        {
            "tag": "02",
            "title": "Punto de inflexión",
            "detail": "Evento o cambio estructural",
            "highlight": True,
        },
        {"tag": "03", "title": "Resultado medible", "detail": "Impacto verificable en el sistema"},
    ]
    rows_html: list[str] = []
    for i, step in enumerate(steps[:4]):
        tag = html.escape(str(step.get("tag", f"0{i + 1}")), quote=False)
        title = html.escape(str(step.get("title", "")), quote=False)
        detail = html.escape(str(step.get("detail", "")), quote=False)
        hl_cls = " ng-tl-highlight" if step.get("highlight") else ""
        rows_html.append(
            f'<div id="{scene_id}_step_{i}" class="ng-tl-item{hl_cls}">'
            f'<div class="ng-tl-marker">{tag}</div>'
            f'<div class="ng-tl-content">'
            f'<div class="ng-tl-title">{title}</div>'
            f'<div class="ng-tl-detail">{detail}</div>'
            f"</div></div>"
        )
    markup = f'<div id="{scene_id}_timeline" class="ng-timeline">{"".join(rows_html)}</div>'
    gsap = "\n".join(
        [
            f'tl.fromTo("#{scene_id} .ng-tl-item", {{ opacity: 0, x: -28 }}, {{ opacity: 1, x: 0, stagger: 0.14, duration: 0.36, ease: "power2.out" }}, {start + 0.12:.3f});',
        ]
    )
    return markup, gsap


def _render_comparison_split(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """Comparativa en dos columnas simétricas (Antes/Después, A vs B, Mito/Realidad)."""
    left = props.get("left") or {
        "title": "Enfoque tradicional",
        "items": ["Proceso manual lento", "Sin trazabilidad", "Propenso a errores"],
    }
    right = props.get("right") or {
        "title": "Enfoque automatizado",
        "items": ["Ejecución determinista", "Auditoría completa", "Cero intervención manual"],
        "highlight": True,
    }

    def _col(col_data: dict[str, Any], side: str) -> str:
        title = html.escape(str(col_data.get("title", "")), quote=False)
        items = col_data.get("items") or []
        cls = " ng-cmp-accent" if col_data.get("highlight") else ""
        lis = "".join(f"<li>{html.escape(str(it), quote=False)}</li>" for it in items[:4])
        return (
            f'<div id="{scene_id}_{side}" class="ng-cmp-col{cls}">'
            f'<div class="ng-cmp-title">{title}</div>'
            f'<ul class="ng-cmp-list">{lis}</ul>'
            f"</div>"
        )

    markup = f'<div id="{scene_id}_compare" class="ng-compare">{_col(left, "left")}{_col(right, "right")}</div>'
    gsap = "\n".join(
        [
            f'tl.fromTo("#{scene_id}_left", {{ opacity: 0, x: -32 }}, {{ opacity: 1, x: 0, duration: 0.36, ease: "power2.out" }}, {start + 0.10:.3f});',
            f'tl.fromTo("#{scene_id}_right", {{ opacity: 0, x: 32 }}, {{ opacity: 1, x: 0, duration: 0.36, ease: "power2.out" }}, {start + 0.28:.3f});',
        ]
    )
    return markup, gsap


def _render_quote_focus(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """Cita, versículo, ley o tesis central con atribución limpia."""
    quote = html.escape(
        str(props.get("quote", "La claridad estructural multiplica la retención del mensaje.")),
        quote=False,
    )
    author = html.escape(str(props.get("author", "Principio de diseño")), quote=False)
    context = html.escape(str(props.get("context", "")), quote=False)
    ctx_html = f'<div class="ng-quote-ctx">{context}</div>' if context else ""
    markup = (
        f'<div id="{scene_id}_quote_card" class="ng-quote-card">'
        f'<div class="ng-quote-mark" data-layout-ignore>&ldquo;</div>'
        f'<blockquote class="ng-quote-text">{quote}</blockquote>'
        f'<div class="ng-quote-author">{author}</div>'
        f"{ctx_html}"
        f"</div>"
    )
    gsap = "\n".join(
        [
            f'tl.fromTo("#{scene_id}_quote_card", {{ opacity: 0, y: 28, scale: 0.96 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.42, ease: "power3.out" }}, {start + 0.10:.3f});',
            f'tl.fromTo("#{scene_id} .ng-quote-author", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.30 }}, {start + 0.45:.3f});',
        ]
    )
    return markup, gsap


def _render_bar_chart(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """Gráfica de barras proporcionales animadas para métricas o comparativas."""
    bars = props.get("bars") or [
        {"label": "Manual", "value": 28, "display": "28%"},
        {"label": "Híbrido", "value": 56, "display": "56%"},
        {"label": "Pipeline", "value": 94, "display": "94%", "highlight": True},
    ]
    max_val = max((float(b.get("value", 1)) for b in bars), default=100.0) or 100.0
    rows_html: list[str] = []
    for i, bar in enumerate(bars[:5]):
        lbl = html.escape(str(bar.get("label", "")), quote=False)
        val = float(bar.get("value", 0))
        pct = max(6.0, min(100.0, (val / max_val) * 100.0))
        disp = html.escape(str(bar.get("display", f"{val:g}")), quote=False)
        hl_cls = " ng-bar-highlight" if bar.get("highlight") else ""
        rows_html.append(
            f'<div class="ng-bar-row{hl_cls}">'
            f'<div class="ng-bar-head"><span>{lbl}</span><span>{disp}</span></div>'
            f'<div class="ng-bar-track"><div id="{scene_id}_bar_{i}" class="ng-bar-fill" style="width: {pct:.1f}%; transform-origin: left center;"></div></div>'
            f"</div>"
        )
    markup = f'<div id="{scene_id}_bars" class="ng-bars">{"".join(rows_html)}</div>'
    gsap = "\n".join(
        [
            f'tl.fromTo("#{scene_id} .ng-bar-row", {{ opacity: 0, y: 16 }}, {{ opacity: 1, y: 0, stagger: 0.1, duration: 0.3, ease: "power2.out" }}, {start + 0.08:.3f});',
            f'tl.fromTo("#{scene_id} .ng-bar-fill", {{ scaleX: 0 }}, {{ scaleX: 1, stagger: 0.12, duration: 0.5, ease: "power3.out" }}, {start + 0.22:.3f});',
        ]
    )
    return markup, gsap


def _render_icon_spotlight(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """Foco visual con icono SVG limpio (sin cápsula) y anillo de progreso radial."""
    label = html.escape(str(props.get("label", "Concepto clave")), quote=False)
    sublabel = html.escape(str(props.get("sublabel", "")), quote=False)
    icon_name = str(props.get("icon", "shield")).strip()
    ring_progress = float(props.get("ring_progress", 0.75))
    ring_progress = max(0.0, min(1.0, ring_progress))

    icon_svg = (
        '<svg class="ng-bare-icon" width="144" height="144" viewBox="0 0 24 24" fill="none" '
        'stroke="var(--scene-accent, var(--accent-primary))" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>'
    )
    active_proj = _ACTIVE_PROJECT_DIR.get()
    local_slug = icon_name.split(":", 1)[-1].split("/", 1)[-1]
    candidate = find_asset_in_cascade("icons", f"{local_slug}.svg", project_dir=active_proj)
    if candidate is None and (":" in icon_name or "/" in icon_name):
        target_icons_dir = resolve_asset_write_dir("icons", project=active_proj)
        try:
            from video_pipeline.integrations.assets import fetch_icon

            candidate = fetch_icon(icon_name, name=local_slug, icons_dir=target_icons_dir)
        except Exception:
            candidate = None
    if candidate is not None and candidate.exists():
        from video_pipeline.integrations.assets import normalize_iconify_svg

        raw_svg = normalize_iconify_svg(candidate.read_text(encoding="utf-8")).strip()
        icon_svg = raw_svg.replace("<svg", '<svg class="ng-bare-icon" width="144" height="144"', 1)

    radius = 156.0
    circumference = 2.0 * math.pi * radius
    target_offset = circumference * (1.0 - ring_progress)
    sub_html = f'<div class="ng-spot-sub">{sublabel}</div>' if sublabel else ""

    markup = (
        f'<div id="{scene_id}_spotlight" class="ng-spotlight">'
        f'  <div class="ng-spot-ring">'
        f'    <div class="ng-spot-glow" data-layout-ignore></div>'
        f'    <svg class="ng-ring-svg" width="420" height="420" viewBox="0 0 420 420">'
        f'      <circle cx="210" cy="210" r="192" fill="none" stroke="var(--border)" stroke-width="1.5" stroke-dasharray="4 10" />'
        f'      <circle cx="210" cy="210" r="{radius:.0f}" fill="none" stroke="var(--border)" stroke-width="3" />'
        f'      <circle id="{scene_id}_ring_arc" cx="210" cy="210" r="{radius:.0f}" fill="none" '
        f'        stroke="var(--scene-accent, var(--accent-primary))" stroke-width="7" stroke-linecap="round" '
        f'        stroke-dasharray="{circumference:.1f}" stroke-dashoffset="{circumference:.1f}" '
        f'        transform="rotate(-90 210 210)" />'
        f'      <line x1="210" y1="8" x2="210" y2="24" stroke="var(--border-strong)" stroke-width="2" />'
        f'      <line x1="210" y1="396" x2="210" y2="412" stroke="var(--border-strong)" stroke-width="2" />'
        f'      <line x1="8" y1="210" x2="24" y2="210" stroke="var(--border-strong)" stroke-width="2" />'
        f'      <line x1="396" y1="210" x2="412" y2="210" stroke="var(--border-strong)" stroke-width="2" />'
        f"    </svg>"
        f'    <div class="ng-spot-icon">{icon_svg}</div>'
        f"  </div>"
        f'  <div class="ng-spot-label">{label}</div>'
        f"  {sub_html}"
        f"</div>"
    )
    gsap = "\n".join(
        [
            f'tl.fromTo("#{scene_id}_spotlight", {{ opacity: 0, scale: 0.92 }}, {{ opacity: 1, scale: 1, duration: 0.38, ease: "power3.out" }}, {start + 0.08:.3f});',
            f'tl.to("#{scene_id}_ring_arc", {{ strokeDashoffset: {target_offset:.1f}, duration: 0.85, ease: "power2.out" }}, {start + 0.18:.3f});',
        ]
    )
    return markup, gsap


def _render_cta_card(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """Cierre interactivo de alto impacto con CTA y mutación de estado seguro a alerta."""
    cta_text = html.escape(str(props.get("cta_text", "COMPARTIR")), quote=False)
    clock = html.escape(str(props.get("clock", "08:20")), quote=False)
    before_label = html.escape(str(props.get("before_label", "SOLO MÍO")), quote=False)
    after_label = html.escape(str(props.get("after_label", "NO ES SOLO TUYO")), quote=False)

    markup = f"""
    <div id="{scene_id}_cta_wrap" class="ng-custom-stage">
      <svg viewBox="0 0 880 760" width="860" height="740">
        <g id="{scene_id}_cta_btn">
          <rect x="245" y="34" width="390" height="96" rx="48" fill="var(--scene-accent, var(--accent-danger))" />
          <text x="440" y="96" text-anchor="middle" fill="#ffffff" font-size="40" font-weight="900">{cta_text}</text>
        </g>
        <rect x="270" y="180" width="340" height="545" rx="42" fill="var(--surface)" stroke="var(--border-strong)" stroke-width="8" />
        <text x="440" y="290" text-anchor="middle" fill="var(--text-primary)" font-size="62" font-weight="900">{clock}</text>
        <g id="{scene_id}_cta_safe">
          <path d="M 405 430 V 405 A 35 35 0 0 1 475 405 V 430" fill="none" stroke="#22c55e" stroke-width="10" stroke-linecap="round" />
          <rect x="390" y="430" width="100" height="82" rx="14" fill="#22c55e" />
          <text x="440" y="575" text-anchor="middle" fill="#86efac" font-size="30" font-weight="800">{before_label}</text>
        </g>
        <g id="{scene_id}_cta_alert" opacity="0">
          <path d="M 335 465 Q 440 390 545 465 Q 440 540 335 465 Z" fill="rgba(255,59,92,0.22)" stroke="var(--accent-danger)" stroke-width="6" />
          <circle cx="440" cy="465" r="32" fill="var(--accent-danger)" />
          <circle cx="440" cy="465" r="13" fill="var(--bg)" />
          <text x="440" y="580" text-anchor="middle" fill="var(--accent-danger)" font-size="30" font-weight="900">{after_label}</text>
        </g>
      </svg>
    </div>"""

    t_btn = round(start + min(0.45, dur * 0.16), 3)
    t_morph = round(start + dur * 0.52, 3)
    gsap = "\n".join(
        [
            f'tl.fromTo("#{scene_id}_cta_btn", {{ opacity: 0, scale: 0.82, svgOrigin: "440 82" }}, {{ opacity: 1, scale: 1, svgOrigin: "440 82", duration: 0.36, ease: "back.out(1.8)" }}, {t_btn:.3f});',
            f'tl.to("#{scene_id}_cta_safe", {{ opacity: 0, duration: 0.24 }}, {t_morph - 0.08:.3f});',
            f'tl.fromTo("#{scene_id}_cta_alert", {{ opacity: 0, scale: 0.82, svgOrigin: "440 465" }}, {{ opacity: 1, scale: 1, svgOrigin: "440 465", duration: 0.38, ease: "back.out(1.8)", immediateRender: false }}, {t_morph:.3f});',
        ]
    )
    return markup, gsap


def _format_counter_value(value: float, decimals: int, thousands_sep: str) -> str:
    """Formatea un valor numérico con decimales fijos y separador de miles determinista."""
    formatted = f"{value:,.{decimals}f}"
    if thousands_sep != ",":
        formatted = formatted.replace(",", thousands_sep)
    return formatted


def _render_counter_hud(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """Contador numérico animado determinista (usable como escena o como overlay HUD sobre 3D/video)."""
    from_val = float(props.get("from_value", 0))
    to_val = float(props.get("to_value", 100))
    prefix = html.escape(str(props.get("prefix", "")), quote=False)
    suffix = html.escape(str(props.get("suffix", "")), quote=False)
    label = html.escape(str(props.get("label", "")), quote=False)
    decimals = max(0, min(4, int(props.get("decimals", 0))))
    thousands_sep = str(props.get("thousands_sep", " "))
    tone = str(props.get("tone", "primary")).strip().lower()
    if tone not in {"primary", "secondary", "warning", "danger"}:
        tone = "primary"

    tone_var_map = {
        "primary": "var(--scene-accent, var(--accent-primary))",
        "secondary": "var(--accent-secondary)",
        "warning": "var(--accent-warning)",
        "danger": "var(--accent-danger)",
    }
    accent_var = tone_var_map[tone]

    initial_str = html.escape(_format_counter_value(from_val, decimals, thousands_sep), quote=False)
    prefix_html = f'<span class="ng-chud-affix">{prefix}</span>' if prefix else ""
    suffix_html = f'<span class="ng-chud-affix">{suffix}</span>' if suffix else ""
    label_html = f'<div class="ng-chud-label">{label}</div>' if label else ""

    markup = (
        f'<div id="{scene_id}_chud" class="ng-chud-card" style="--chud-accent: {accent_var};">'
        f'  <div class="ng-chud-row">'
        f"    {prefix_html}"
        f'    <span id="{scene_id}_chud_num" class="ng-chud-num">{initial_str}</span>'
        f"    {suffix_html}"
        f"  </div>"
        f"  {label_html}"
        f"</div>"
    )

    t_in = round(start + 0.06, 3)
    count_dur = round(max(0.35, min(dur * 0.72, dur - 0.25)), 3)
    sep_js = json.dumps(thousands_sep, ensure_ascii=False)
    imm_opt = ", immediateRender: false" if t_in > 0.01 else ""

    gsap = "\n".join(
        [
            f'tl.fromTo("#{scene_id}_chud", {{ opacity: 0, y: 18, scale: 0.94 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.28, ease: "power3.out"{imm_opt} }}, {t_in:.3f});',
            "(function () {",
            f'  const el = document.getElementById("{scene_id}_chud_num");',
            "  if (!el) return;",
            f"  const sep = {sep_js};",
            f"  const dec = {decimals};",
            "  const fmt = (v) => {",
            "    const fixed = Number(v).toFixed(dec);",
            '    const parts = fixed.split(".");',
            "    parts[0] = parts[0].replace(/\\B(?=(\\d{3})+(?!\\d))/g, sep);",
            '    return parts.join(".");',
            "  };",
            f"  const proxy = {{ v: {from_val!r} }};",
            "  el.textContent = fmt(proxy.v);",
            f'  tl.to(proxy, {{ v: {to_val!r}, duration: {count_dur:.3f}, ease: "power2.out", onUpdate: () => {{ el.textContent = fmt(proxy.v); }} }}, {t_in + 0.08:.3f});',
            "})();",
        ]
    )
    return markup, gsap


def _render_dossier_stamp(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """Expediente documental estilizado con ficha estructurada y sello de tinta animado por impacto."""
    title = html.escape(str(props.get("title", "HOJA DE SERVICIO")), quote=False)
    subtitle = html.escape(str(props.get("subtitle", "")), quote=False)
    raw_fields = props.get("fields") or [
        {"label": "ESTADO", "value": "ACTIVO"},
        {"label": "CLASIFICACIÓN", "value": "OFICIAL"},
    ]
    stamp_text = html.escape(str(props.get("stamp_text", "VERIFICADO")), quote=False)
    stamp_tone = str(props.get("stamp_tone", "danger")).strip().lower()
    if stamp_tone not in {"danger", "warning", "primary", "secondary"}:
        stamp_tone = "danger"
    stamp_delay = float(props.get("stamp_delay", 0.45))
    stamp_delay = max(0.15, min(0.85, stamp_delay))
    notes = html.escape(str(props.get("notes", "")), quote=False)

    tone_var_map = {
        "danger": "var(--accent-danger)",
        "warning": "var(--accent-warning)",
        "primary": "var(--scene-accent, var(--accent-primary))",
        "secondary": "var(--accent-secondary)",
    }
    stamp_color = tone_var_map[stamp_tone]

    field_rows: list[str] = []
    for item in raw_fields[:6]:
        if isinstance(item, dict):
            f_label = html.escape(str(item.get("label", "")), quote=False)
            f_val = html.escape(str(item.get("value", "")), quote=False)
        else:
            f_label = "CAMPO"
            f_val = html.escape(str(item), quote=False)
        field_rows.append(
            f'<div class="ng-dossier-row">'
            f'  <span class="ng-dossier-key">{f_label}</span>'
            f'  <span class="ng-dossier-val">{f_val}</span>'
            f"</div>"
        )

    sub_html = f'<div class="ng-dossier-sub">{subtitle}</div>' if subtitle else ""
    notes_html = f'<div class="ng-dossier-notes">{notes}</div>' if notes else ""

    markup = (
        f'<div id="{scene_id}_dossier" class="ng-dossier-sheet" style="--dossier-stamp-color: {stamp_color};">'
        f'  <div class="ng-dossier-band" data-layout-ignore></div>'
        f'  <div class="ng-dossier-head">'
        f'    <div class="ng-dossier-title">{title}</div>'
        f"    {sub_html}"
        f"  </div>"
        f'  <div class="ng-dossier-fields">{"".join(field_rows)}</div>'
        f"  {notes_html}"
        f'  <div class="ng-dossier-stamp-zone">'
        f'    <div id="{scene_id}_stamp" class="ng-dossier-stamp" style="opacity: 0;">{stamp_text}</div>'
        f"  </div>"
        f"</div>"
    )

    t_in = round(start + 0.08, 3)
    t_stamp = round(start + max(0.35, dur * stamp_delay), 3)
    imm_in = ", immediateRender: false" if t_in > 0.01 else ""

    gsap = "\n".join(
        [
            f'tl.fromTo("#{scene_id}_dossier", {{ opacity: 0, y: 36, scale: 0.94 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.36, ease: "power3.out"{imm_in} }}, {t_in:.3f});',
            f'tl.fromTo("#{scene_id}_stamp", {{ opacity: 0, scale: 2.15, rotation: -18 }}, {{ opacity: 1, scale: 1, rotation: -7, duration: 0.22, ease: "power4.out", immediateRender: false }}, {t_stamp:.3f});',
            f'tl.to("#{scene_id}_dossier", {{ y: 7, duration: 0.07, yoyo: true, repeat: 1, ease: "power2.inOut" }}, {t_stamp + 0.14:.3f});',
        ]
    )
    return markup, gsap


def _render_segmented_bar(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """Desglose porcentual progresivo con barra segmentada animada, cifra protagonista y leyenda."""
    kicker = html.escape(str(props.get("kicker", "")), quote=False)
    highlight_value = html.escape(str(props.get("highlight_value", "")), quote=False)
    highlight_label = html.escape(str(props.get("highlight_label", "")), quote=False)
    raw_segments = props.get("segments")
    if not isinstance(raw_segments, list) or not raw_segments:
        raw_segments = [
            {"label": "Retenidos", "value": 41, "tone": "secondary"},
            {"label": "Perdidos", "value": 120, "tone": "danger"},
            {"label": "Inactivos", "value": 90, "tone": "warning"},
        ]

    tone_var_map = {
        "primary": "var(--accent-primary)",
        "secondary": "var(--accent-secondary)",
        "tertiary": "var(--accent-tertiary)",
        "warning": "var(--accent-warning)",
        "danger": "var(--accent-danger)",
    }

    parsed: list[tuple[str, float, str]] = []
    for item in raw_segments[:6]:
        if not isinstance(item, dict):
            continue
        lbl = html.escape(str(item.get("label", "")), quote=False)
        val = max(0.0, float(item.get("value", 0.0)))
        tone = str(item.get("tone", "primary")).strip().lower()
        color = tone_var_map.get(tone, tone_var_map["primary"])
        parsed.append((lbl, val, color))

    total = sum(v for _, v, _ in parsed) or 1.0
    if not highlight_value and parsed:
        highlight_value = f"{parsed[0][1]:g}"
        highlight_label = highlight_label or parsed[0][0]

    seg_html_parts: list[str] = []
    leg_html_parts: list[str] = []
    gsap_lines: list[str] = []
    t_in = round(start + 0.08, 3)
    imm_in = ", immediateRender: false" if t_in > 0.01 else ""

    for idx, (lbl, val, color) in enumerate(parsed):
        pct = round((val / total) * 100.0, 2)
        seg_id = f"{scene_id}_seg_{idx}"
        seg_html_parts.append(
            f'<div id="{seg_id}" class="ng-segbar-seg" style="width: 0%; background: {color};" data-layout-ignore></div>'
        )
        leg_html_parts.append(
            f'<div class="ng-segbar-leg-item">'
            f'  <span class="ng-segbar-dot" style="background: {color};" data-layout-ignore></span>'
            f'  <span class="ng-segbar-leg-text">{val:g} {lbl}</span>'
            f"</div>"
        )
        t_seg = round(t_in + 0.14 + idx * min(0.24, max(0.08, dur * 0.12)), 3)
        gsap_lines.append(
            f'tl.to("#{seg_id}", {{ width: "{pct:.2f}%", duration: 0.48, ease: "expo.out" }}, {t_seg:.3f});'
        )

    kicker_html = f'<div class="ng-segbar-kicker">{kicker}</div>' if kicker else ""
    hero_html = (
        f'<div class="ng-segbar-hero">'
        f'  <div class="ng-segbar-val">{highlight_value}</div>'
        f'  <div class="ng-segbar-desc">{highlight_label}</div>'
        f"</div>"
        if (highlight_value or highlight_label)
        else ""
    )

    markup = (
        f'<div id="{scene_id}_segbar" class="ng-segbar-wrap">'
        f"  {kicker_html}"
        f"  {hero_html}"
        f'  <div class="ng-segbar-track">{"".join(seg_html_parts)}</div>'
        f'  <div class="ng-segbar-legend">{"".join(leg_html_parts)}</div>'
        f"</div>"
    )

    gsap_lines.insert(
        0,
        f'tl.fromTo("#{scene_id}_segbar", {{ opacity: 0, y: 24 }}, {{ opacity: 1, y: 0, duration: 0.34, ease: "power3.out"{imm_in} }}, {t_in:.3f});',
    )
    return markup, "\n".join(gsap_lines)
