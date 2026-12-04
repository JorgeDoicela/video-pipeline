"""Renderizador de capas HUD declarativas (`overlays`) superpuestas sobre cualquier escena."""

from __future__ import annotations

import html
from typing import Any

from video_pipeline.scenes.components.editorial import _render_counter_hud
from video_pipeline.scenes.models import OverlaySpec

OVERLAY_ALLOWED_PROPS: dict[str, frozenset[str]] = {
    "counter_hud": frozenset(
        {"from_value", "to_value", "prefix", "suffix", "label", "decimals", "thousands_sep", "tone"}
    ),
    "callout_tag": frozenset({"text", "subtext", "tone"}),
    "lower_third": frozenset({"title", "subtitle", "tone"}),
}

_TONE_VARS: dict[str, str] = {
    "primary": "var(--scene-accent, var(--accent-primary))",
    "secondary": "var(--accent-secondary)",
    "warning": "var(--accent-warning)",
    "danger": "var(--accent-danger)",
}


def _render_callout_tag(
    overlay_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    text = html.escape(str(props.get("text", "")), quote=False)
    subtext = html.escape(str(props.get("subtext", "")), quote=False)
    tone = str(props.get("tone", "primary")).strip().lower()
    accent_var = _TONE_VARS.get(tone, _TONE_VARS["primary"])
    sub_html = f'<div class="ng-ov-callout-sub">{subtext}</div>' if subtext else ""

    markup = (
        f'<div id="{overlay_id}_callout" class="ng-ov-callout" style="--ov-accent: {accent_var};">'
        f'  <div class="ng-ov-callout-main">{text}</div>'
        f"  {sub_html}"
        f"</div>"
    )
    imm_opt = ", immediateRender: false" if start > 0.01 else ""
    gsap = (
        f'tl.fromTo("#{overlay_id}_callout", '
        f"{{ opacity: 0, y: 14, scale: 0.96 }}, "
        f'{{ opacity: 1, y: 0, scale: 1, duration: 0.26, ease: "power3.out"{imm_opt} }}, {start:.3f});'
    )
    return markup, gsap


def _render_lower_third(
    overlay_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    title = html.escape(str(props.get("title", "")), quote=False)
    subtitle = html.escape(str(props.get("subtitle", "")), quote=False)
    tone = str(props.get("tone", "primary")).strip().lower()
    accent_var = _TONE_VARS.get(tone, _TONE_VARS["primary"])
    sub_html = f'<div class="ng-ov-lt-sub">{subtitle}</div>' if subtitle else ""

    markup = (
        f'<div id="{overlay_id}_lt" class="ng-ov-lower-third" style="--ov-accent: {accent_var};">'
        f'  <div class="ng-ov-lt-title">{title}</div>'
        f"  {sub_html}"
        f"</div>"
    )
    imm_opt = ", immediateRender: false" if start > 0.01 else ""
    gsap = (
        f'tl.fromTo("#{overlay_id}_lt", '
        f"{{ opacity: 0, x: -24 }}, "
        f'{{ opacity: 1, x: 0, duration: 0.30, ease: "power3.out"{imm_opt} }}, {start:.3f});'
    )
    return markup, gsap


def render_scene_overlays(
    scene_id: str,
    overlays: list[OverlaySpec],
    scene_start: float,
    scene_duration: float,
) -> tuple[str, str]:
    """Compila las capas HUD declarativas de una escena en HTML + GSAP determinista."""
    if not overlays:
        return "", ""

    html_slots: list[str] = []
    gsap_lines: list[str] = []

    for idx, ov in enumerate(overlays, start=1):
        ov_id = f"{scene_id}_ov{idx}"
        ov_start = round(scene_start + max(0.0, ov.start_offset), 3)
        remaining = max(0.2, scene_duration - max(0.0, ov.start_offset))
        ov_dur = round(min(ov.duration, remaining), 3) if ov.duration is not None else remaining

        if ov.type == "counter_hud":
            inner_html, inner_gsap = _render_counter_hud(ov_id, ov.props, ov_start, ov_dur)
        elif ov.type == "callout_tag":
            inner_html, inner_gsap = _render_callout_tag(ov_id, ov.props, ov_start, ov_dur)
        elif ov.type == "lower_third":
            inner_html, inner_gsap = _render_lower_third(ov_id, ov.props, ov_start, ov_dur)
        else:
            continue

        pos_cls = f"pos-{ov.position.replace('_', '-')}"
        init_style = "opacity: 0;" if ov_start > 0.01 else ""
        html_slots.append(
            f'<div id="{ov_id}" class="scene-overlay-slot {pos_cls}" style="{init_style}">'
            f"{inner_html}"
            f"</div>"
        )

        if ov_start > 0.01:
            gsap_lines.append(f'tl.set("#{ov_id}", {{ opacity: 1 }}, {ov_start:.3f});')
        gsap_lines.append(inner_gsap)

        if ov.duration is not None and (ov_start + ov_dur) < (scene_start + scene_duration - 0.1):
            t_out = round(max(ov_start + 0.15, ov_start + ov_dur - 0.18), 3)
            gsap_lines.append(
                f'tl.to("#{ov_id}", {{ opacity: 0, duration: 0.18, ease: "power2.in" }}, {t_out:.3f});'
            )

    if not html_slots:
        return "", ""

    wrapper = f'<div class="scene-overlays">{"".join(html_slots)}</div>'
    return wrapper, "\n".join(gsap_lines)


__all__ = ["OVERLAY_ALLOWED_PROPS", "render_scene_overlays"]
