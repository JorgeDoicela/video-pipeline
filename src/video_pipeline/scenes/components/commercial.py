"""Componentes comerciales y de dirección de arte agencia (split_compare, mosaic_tunnel, chat_prompt, retro_hero)."""

from __future__ import annotations

import html
import json
import re
from typing import Any


def _normalize_media_rel(raw_val: str, folder: str, *, default_name: str = "") -> str:
    clean = raw_val.strip() or default_name
    if not clean:
        return ""
    if clean.startswith("../../assets/"):
        return clean.removeprefix("../../")
    if clean != "cut.mp4" and "/" not in clean and "\\" not in clean:
        return f"assets/{folder}/{clean}"
    return clean


def _render_split_compare(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """
    Pantalla dividida comparativa (Antes/Después, Crudo vs Editado) con dos <video>
    sincronizados o un video superior + tarjeta editorial inferior, encabezados tipográficos
    puros sin cápsulas y soporte vertical (9:16) u horizontal (16:9).
    """
    direction = str(props.get("direction", "vertical")).strip().lower()
    if direction not in {"vertical", "horizontal"}:
        direction = "vertical"

    top_label = html.escape(str(props.get("top_label", "VIDEO CRUDO")).strip(), quote=False)
    bottom_label = html.escape(str(props.get("bottom_label", "EDITADO")).strip(), quote=False)
    top_src = _normalize_media_rel(
        str(props.get("top_src", "cut.mp4")), "videos", default_name="cut.mp4"
    )
    bottom_src_raw = str(props.get("bottom_src", "")).strip()
    bottom_src = _normalize_media_rel(bottom_src_raw, "videos") if bottom_src_raw else ""
    bottom_title = html.escape(str(props.get("bottom_title", "")).strip(), quote=False)
    bottom_subtitle = html.escape(str(props.get("bottom_subtitle", "")).strip(), quote=False)
    muted_attr = " muted" if bool(props.get("muted", True)) else ""

    top_video = (
        f'<video id="{scene_id}_sc_top_vid" class="ng-sp-video" '
        f'src="{html.escape(top_src, quote=True)}" data-start="{start:.2f}" '
        f'data-duration="{dur:.2f}"{muted_attr} playsinline></video>'
    )

    if bottom_src:
        bottom_inner = (
            f'<video id="{scene_id}_sc_bot_vid" class="ng-sp-video" '
            f'src="{html.escape(bottom_src, quote=True)}" data-start="{start:.2f}" '
            f'data-duration="{dur:.2f}" muted playsinline></video>'
        )
    else:
        bt_html = f'<div class="ng-sp-card-title">{bottom_title or "COMPOSICIÓN EDITADA"}</div>'
        bs_html = f'<div class="ng-sp-card-sub">{bottom_subtitle}</div>' if bottom_subtitle else ""
        bottom_inner = f'<div class="ng-sp-card-body">{bt_html}{bs_html}</div>'

    markup = f"""
    <div id="{scene_id}_sp_wrap" class="ng-sp-wrap ng-sp-dir-{direction}">
      <div id="{scene_id}_sp_a" class="ng-sp-slot">
        <div class="ng-sp-label" data-layout-ignore>{top_label}</div>
        <div class="ng-sp-frame">{top_video}</div>
      </div>
      <div id="{scene_id}_sp_b" class="ng-sp-slot">
        <div class="ng-sp-label ng-sp-label-accent" data-layout-ignore>{bottom_label}</div>
        <div class="ng-sp-frame ng-sp-frame-accent">{bottom_inner}</div>
      </div>
    </div>"""

    t_in = start + 0.06
    gsap_lines = [
        f'tl.fromTo("#{scene_id}_sp_a", {{ opacity: 0, y: 26 }}, {{ opacity: 1, y: 0, duration: 0.36, ease: "power2.out", immediateRender: false }}, {t_in:.3f});',
        f'tl.fromTo("#{scene_id}_sp_b", {{ opacity: 0, y: 32, scale: 0.96 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.42, ease: "back.out(1.3)", immediateRender: false }}, {t_in + 0.14:.3f});',
    ]
    return markup, "\n".join(gsap_lines)


def _render_mosaic_tunnel(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """
    Patrón visual de escala comercial: rieles laterales de tarjetas geométricas vibrantes en
    movimiento opuesto que enmarcan tipografía cinética central (kicker, headline, highlight 3D,
    subtext y fila de días opcional).
    """
    kicker = html.escape(str(props.get("kicker", "IMAGINATE")).strip(), quote=False)
    highlight = html.escape(str(props.get("highlight", "CIENTOS")).strip(), quote=False)
    subtext = html.escape(
        str(props.get("subtext", "DE ANUNCIOS TODOS LOS DÍAS")).strip(), quote=False
    )

    raw_days = props.get("days")
    days: list[str] = (
        [html.escape(str(d).strip(), quote=False) for d in raw_days[:7] if str(d).strip()]
        if isinstance(raw_days, list)
        else []
    )

    default_palette = ["#e53935", "#149b86", "#f5b71b", "#f05a1a", "#2563eb", "#6d1b34", "#ec4899"]
    raw_colors = props.get("colors")
    palette = (
        [str(c).strip() for c in raw_colors if re.fullmatch(r"#[0-9a-fA-F]{3,8}", str(c).strip())]
        if isinstance(raw_colors, list)
        else []
    ) or default_palette

    def _build_rail_cards(offset: int) -> str:
        cards: list[str] = []
        for idx in range(7):
            col = palette[(idx + offset) % len(palette)]
            if idx % 3 == 0:
                shape = '<svg width="36" height="36" viewBox="0 0 40 40" aria-hidden="true"><circle cx="20" cy="20" r="12" fill="#ffffff"/></svg>'
            elif idx % 3 == 1:
                shape = '<svg width="36" height="36" viewBox="0 0 40 40" aria-hidden="true"><polygon points="20,6 34,32 6,32" fill="#ffffff"/></svg>'
            else:
                shape = '<svg width="36" height="36" viewBox="0 0 40 40" aria-hidden="true"><circle cx="20" cy="20" r="11" fill="none" stroke="#ffffff" stroke-width="5"/></svg>'
            cards.append(
                f'<div class="ng-mt-card" data-layout-ignore>'
                f'<div class="ng-mt-art" style="background:{col};">{shape}</div>'
                f'<div class="ng-mt-bar"></div>'
                f"</div>"
            )
        return "".join(cards)

    days_html = ""
    if days:
        dots = "".join(
            f'<div id="{scene_id}_mt_day_{i}" class="ng-mt-day" data-layout-ignore>{d}</div>'
            for i, d in enumerate(days)
        )
        days_html = (
            f'<div id="{scene_id}_mt_days" class="ng-mt-days" style="opacity:0;">{dots}</div>'
        )

    is_opening = start <= 0.01
    init_op = "" if is_opening else ' style="opacity:0;"'
    kicker_html = (
        f'<div id="{scene_id}_mt_kicker" class="ng-mt-kicker"{init_op}>{kicker}</div>'
        if kicker
        else ""
    )
    sub_html = (
        f'<div id="{scene_id}_mt_sub" class="ng-mt-sub"{init_op}>{subtext}</div>' if subtext else ""
    )

    markup = f"""
    <div id="{scene_id}_mt_wrap" class="ng-mt-wrap">
      <div id="{scene_id}_mt_left" class="ng-mt-rail ng-mt-rail-left"{init_op} data-layout-allow-overflow>{_build_rail_cards(0)}</div>
      <div id="{scene_id}_mt_right" class="ng-mt-rail ng-mt-rail-right"{init_op} data-layout-allow-overflow>{_build_rail_cards(3)}</div>
      <div class="ng-mt-center">
        {kicker_html}
        <div id="{scene_id}_mt_hl" class="ng-mt-hl"{init_op}>{highlight}</div>
        {sub_html}
        {days_html}
      </div>
    </div>"""

    t_in = 0.0 if is_opening else start + 0.06
    scroll_dur = max(0.8, dur - 0.12)
    gsap_lines = [
        (
            f'tl.fromTo("#{scene_id}_mt_left", {{ x: -24 }}, {{ x: 0, duration: 0.40, ease: "power3.out" }}, {t_in:.3f});'
            if is_opening
            else f'tl.fromTo("#{scene_id}_mt_left", {{ x: -90, opacity: 0 }}, {{ x: 0, opacity: 1, duration: 0.42, ease: "power3.out", immediateRender: false }}, {t_in:.3f});'
        ),
        (
            f'tl.fromTo("#{scene_id}_mt_right", {{ x: 24 }}, {{ x: 0, duration: 0.40, ease: "power3.out" }}, {t_in:.3f});'
            if is_opening
            else f'tl.fromTo("#{scene_id}_mt_right", {{ x: 90, opacity: 0 }}, {{ x: 0, opacity: 1, duration: 0.42, ease: "power3.out", immediateRender: false }}, {t_in:.3f});'
        ),
        f'tl.to("#{scene_id}_mt_left", {{ y: -150, duration: {scroll_dur:.3f}, ease: "none" }}, {t_in:.3f});',
        f'tl.to("#{scene_id}_mt_right", {{ y: 150, duration: {scroll_dur:.3f}, ease: "none" }}, {t_in:.3f});',
    ]
    if kicker and not is_opening:
        gsap_lines.append(
            f'tl.fromTo("#{scene_id}_mt_kicker", {{ opacity: 0, y: 18 }}, {{ opacity: 1, y: 0, duration: 0.30, ease: "power2.out", immediateRender: false }}, {t_in + 0.10:.3f});'
        )
    if is_opening:
        gsap_lines.append(
            f'tl.fromTo("#{scene_id}_mt_hl", {{ scale: 0.92 }}, {{ scale: 1, duration: 0.40, ease: "back.out(1.4)" }}, 0.000);'
        )
    else:
        gsap_lines.append(
            f'tl.fromTo("#{scene_id}_mt_hl", {{ opacity: 0, scale: 0.76, y: 24 }}, {{ opacity: 1, scale: 1, y: 0, duration: 0.44, ease: "back.out(1.6)", immediateRender: false }}, {t_in + 0.22:.3f});'
        )
    if subtext and not is_opening:
        gsap_lines.append(
            f'tl.fromTo("#{scene_id}_mt_sub", {{ opacity: 0, y: 18 }}, {{ opacity: 1, y: 0, duration: 0.34, ease: "power2.out", immediateRender: false }}, {t_in + 0.40:.3f});'
        )
    if days:
        gsap_lines.append(
            f'tl.fromTo("#{scene_id}_mt_days", {{ opacity: 0, y: 16 }}, {{ opacity: 1, y: 0, duration: 0.30, ease: "power2.out", immediateRender: false }}, {t_in + 0.56:.3f});'
        )
        step_d = min(0.14, max(0.06, (dur - 0.9) / max(1, len(days))))
        for idx in range(len(days)):
            gsap_lines.append(
                f'tl.to("#{scene_id}_mt_day_{idx}", {{ backgroundColor: "var(--scene-accent, var(--accent-primary))", color: "#ffffff", scale: 1.12, duration: 0.16, ease: "back.out(2)" }}, {t_in + 0.64 + idx * step_d:.3f});'
            )

    return markup, "\n".join(gsap_lines)


def _render_chat_prompt(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """
    Interfaz de chat IA determinista con saludo, tarjetas de adjuntos (miniatura o icono de
    video/documento), escritura carácter a carácter vía proxy GSAP y pie con selector de modelo.
    """
    greeting = html.escape(str(props.get("greeting", "Buenas noches")).strip(), quote=False)
    prompt_raw = str(props.get("prompt", "Genera este reel con estilo editorial moderno.")).strip()
    model_label = html.escape(str(props.get("model_label", "AI Studio")).strip(), quote=False)
    theme = str(props.get("theme", "dark")).strip().lower()
    if theme not in {"dark", "light"}:
        theme = "dark"

    raw_att = props.get("attachments")
    att_items = raw_att[:3] if isinstance(raw_att, list) else []
    att_html_parts: list[str] = []
    for item in att_items:
        if not isinstance(item, dict):
            continue
        name = html.escape(str(item.get("name", "archivo.mp4")).strip(), quote=False)
        thumb_raw = str(item.get("thumb", "")).strip()
        if thumb_raw:
            thumb_rel = _normalize_media_rel(thumb_raw, "images")
            preview = f'<img src="{html.escape(thumb_rel, quote=True)}" alt="{name}" />'
        else:
            preview = (
                '<svg width="38" height="38" viewBox="0 0 24 24" fill="#ffffff" aria-hidden="true">'
                '<polygon points="8,5 19,12 8,19"></polygon></svg>'
            )
        att_html_parts.append(
            f'<div class="ng-cp-att" data-layout-ignore>'
            f'<div class="ng-cp-att-box">{preview}</div>'
            f'<div class="ng-cp-att-name">{name}</div>'
            f"</div>"
        )
    att_block = f'<div class="ng-cp-atts">{"".join(att_html_parts)}</div>' if att_html_parts else ""

    markup = f"""
    <div id="{scene_id}_cp_wrap" class="ng-cp-wrap ng-cp-theme-{theme}">
      <div id="{scene_id}_cp_greet" class="ng-cp-greet" style="opacity:0;">{greeting}</div>
      <div id="{scene_id}_cp_box" class="ng-cp-box" style="opacity:0;">
        {att_block}
        <div id="{scene_id}_cp_text" class="ng-cp-text"></div>
        <div class="ng-cp-footer" data-layout-ignore>
          <span class="ng-cp-plus">+</span>
          <div class="ng-cp-right">
            <span>{model_label}</span>
            <div class="ng-cp-send">↑</div>
          </div>
        </div>
      </div>
    </div>"""

    t_in = start + 0.06
    type_dur = max(0.55, min(dur - 0.45, 2.2))
    prompt_json = json.dumps(prompt_raw, ensure_ascii=False).replace("</", "<\\/")
    gsap_lines = [
        f'tl.fromTo("#{scene_id}_cp_greet", {{ opacity: 0, y: 18 }}, {{ opacity: 1, y: 0, duration: 0.30, ease: "power2.out", immediateRender: false }}, {t_in:.3f});',
        f'tl.fromTo("#{scene_id}_cp_box", {{ opacity: 0, y: 28, scale: 0.96 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.38, ease: "power3.out", immediateRender: false }}, {t_in + 0.10:.3f});',
        (
            f"(() => {{\n"
            f"  const full = {prompt_json};\n"
            f'  const el = document.getElementById("{scene_id}_cp_text");\n'
            f"  const proxy = {{ n: 0 }};\n"
            f'  tl.to(proxy, {{ n: full.length, duration: {type_dur:.3f}, ease: "none", onUpdate: () => {{ if (el) el.textContent = full.slice(0, Math.round(proxy.n)); }} }}, {t_in + 0.24:.3f});\n'
            f"}})();"
        ),
    ]
    return markup, "\n".join(gsap_lines)


def _render_retro_hero(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """
    Escena hero editorial de agencia: tipografía 3D extruida (kicker, title, highlight, subtext),
    cutout/mascota opcional (image_src) y arcoíris retro SVG animado desde la base (show_rainbow).
    """
    kicker = html.escape(str(props.get("kicker", "")).strip(), quote=False)
    title = html.escape(str(props.get("title", "AUTOMATIZACIÓN")).strip(), quote=False)
    highlight = html.escape(str(props.get("highlight", "DE CONTENIDO")).strip(), quote=False)
    subtext = html.escape(str(props.get("subtext", "")).strip(), quote=False)
    show_rainbow = bool(props.get("show_rainbow", True))
    img_raw = str(props.get("image_src", "")).strip()
    img_rel = _normalize_media_rel(img_raw, "images") if img_raw else ""

    is_opening = start <= 0.01
    init_op = "" if is_opening else ' style="opacity:0;"'
    img_html = (
        f'<img id="{scene_id}_rh_img" class="ng-rh-img" src="{html.escape(img_rel, quote=True)}" '
        f'alt="{title}"{init_op} data-layout-ignore />'
        if img_rel
        else ""
    )
    kicker_html = (
        f'<div id="{scene_id}_rh_kicker" class="ng-rh-kicker"{init_op} data-layout-ignore>{kicker}</div>'
        if kicker
        else ""
    )
    title_html = (
        f'<div id="{scene_id}_rh_title" class="ng-rh-title"{init_op}>{title}</div>' if title else ""
    )
    hl_html = (
        f'<div id="{scene_id}_rh_hl" class="ng-rh-hl"{init_op}>{highlight}</div>'
        if highlight
        else ""
    )
    sub_html = (
        f'<div id="{scene_id}_rh_sub" class="ng-rh-sub"{init_op}>{subtext}</div>' if subtext else ""
    )

    rainbow_svg = ""
    if show_rainbow:
        rainbow_svg = (
            f'<svg id="{scene_id}_rh_rainbow" class="ng-rh-rainbow" viewBox="0 0 960 320" '
            f'aria-hidden="true" data-layout-ignore>'
            f'<path d="M 60 320 A 420 420 0 0 1 900 320" fill="none" stroke="#f05a1a" stroke-width="46" />'
            f'<path d="M 108 320 A 372 372 0 0 1 852 320" fill="none" stroke="#f5b71b" stroke-width="46" />'
            f'<path d="M 156 320 A 324 324 0 0 1 804 320" fill="none" stroke="#149b86" stroke-width="46" />'
            f'<path d="M 204 320 A 276 276 0 0 1 756 320" fill="none" stroke="#161618" stroke-width="46" />'
            f"</svg>"
        )

    markup = f"""
    <div id="{scene_id}_rh_wrap" class="ng-rh-wrap">
      <div class="ng-rh-copy">
        {img_html}
        {kicker_html}
        {title_html}
        {hl_html}
        {sub_html}
      </div>
      {rainbow_svg}
    </div>"""

    t_in = 0.0 if is_opening else start + 0.06
    gsap_lines: list[str] = []
    if show_rainbow:
        gsap_lines.append(
            f'tl.fromTo("#{scene_id}_rh_rainbow", {{ y: {60 if is_opening else 220}, scale: 0.92 }}, {{ y: 0, scale: 1, duration: 0.58, ease: "back.out(1.2)"{"" if is_opening else ", immediateRender: false"} }}, {t_in:.3f});'
        )
    if img_rel and not is_opening:
        gsap_lines.append(
            f'tl.fromTo("#{scene_id}_rh_img", {{ opacity: 0, y: -36, scale: 0.82 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.46, ease: "back.out(1.6)", immediateRender: false }}, {t_in + 0.08:.3f});'
        )
    if kicker and not is_opening:
        gsap_lines.append(
            f'tl.fromTo("#{scene_id}_rh_kicker", {{ opacity: 0, y: 16 }}, {{ opacity: 1, y: 0, duration: 0.30, ease: "power2.out", immediateRender: false }}, {t_in + 0.14:.3f});'
        )
    if title and not is_opening:
        gsap_lines.append(
            f'tl.fromTo("#{scene_id}_rh_title", {{ opacity: 0, y: 24 }}, {{ opacity: 1, y: 0, duration: 0.38, ease: "power3.out", immediateRender: false }}, {t_in + 0.22:.3f});'
        )
    if highlight:
        if is_opening:
            gsap_lines.append(
                f'tl.fromTo("#{scene_id}_rh_hl", {{ scale: 0.92 }}, {{ scale: 1, duration: 0.42, ease: "back.out(1.4)" }}, 0.000);'
            )
        else:
            gsap_lines.append(
                f'tl.fromTo("#{scene_id}_rh_hl", {{ opacity: 0, scale: 0.78, y: 26 }}, {{ opacity: 1, scale: 1, y: 0, duration: 0.46, ease: "back.out(1.6)", immediateRender: false }}, {t_in + 0.34:.3f});'
            )
    if subtext and not is_opening:
        gsap_lines.append(
            f'tl.fromTo("#{scene_id}_rh_sub", {{ opacity: 0, y: 18 }}, {{ opacity: 1, y: 0, duration: 0.34, ease: "power2.out", immediateRender: false }}, {t_in + 0.48:.3f});'
        )

    return markup, "\n".join(gsap_lines)
