"""Compilador de storyboards: carga, alineación con transcripción, generación HTML/GSAP e inyección."""

from __future__ import annotations

import html
import json
import re
from dataclasses import replace
from pathlib import Path
from typing import Any

from video_pipeline.audio.mix import ClipAudioSegment, SfxEvent, has_audio_stream
from video_pipeline.design.renderer import upsert_marked_css_block
from video_pipeline.domain.runtime import normalize_token
from video_pipeline.scenes.asset_sync import (
    _ensure_runtime_scripts,
    _sync_gsap_core_if_available,
    _sync_local_3d_assets,
    _sync_local_image_assets,
    _sync_local_video_assets,
    _sync_motion_path_plugin,
    _sync_pipeline_js_runtimes,
)
from video_pipeline.scenes.camera import (
    build_camera_svg_defs,
    compile_camera_gsap,
    parse_camera_spec,
)
from video_pipeline.scenes.components import COMPONENT_REGISTRY
from video_pipeline.scenes.components._common import (
    _ACTIVE_PROJECT_DIR,
    _resolve_accent_css,
    _safe_id,
)
from video_pipeline.scenes.css import build_scenes_css
from video_pipeline.scenes.events import resolve_storyboard_events
from video_pipeline.scenes.models import (
    ASPECT_DIMENSIONS,
    VALID_ATMOSPHERES,
    VALID_CAPTION_POSITIONS,
    VALID_OVERLAY_POSITIONS,
    VALID_PRESENTATIONS,
    VALID_TRANSITIONS,
    OverlaySpec,
    SceneSpec,
    StoryboardSpec,
)
from video_pipeline.scenes.overlays import render_scene_overlays
from video_pipeline.scenes.postfx import parse_postfx_spec, render_postfx_markup


def load_storyboard(path: Path) -> StoryboardSpec:
    """Carga y valida estrictamente un archivo storyboard.json."""
    if not path.exists():
        raise FileNotFoundError(f"No se encontró el storyboard: {path}")

    raw = json.loads(path.read_text(encoding="utf-8-sig"))
    raw_scenes = raw.get("scenes", [])
    if not raw_scenes:
        raise ValueError("El storyboard debe contener al menos una escena en 'scenes'.")

    scenes: list[SceneSpec] = []
    max_end = 0.0
    seen_ids: set[str] = set()
    for idx, item in enumerate(raw_scenes, start=1):
        comp = str(item.get("component", "")).strip()
        if comp not in COMPONENT_REGISTRY:
            valid = ", ".join(sorted(COMPONENT_REGISTRY.keys()))
            raise ValueError(f"Componente desconocido '{comp}' en escena {idx}. Válidos: {valid}")

        start = float(item.get("start", 0.0))
        end = float(item.get("end", start + 3.0))
        if end <= start:
            raise ValueError(f"La escena {idx} tiene end ({end}) <= start ({start}).")
        max_end = max(max_end, end)

        transition = str(item.get("transition", "snap"))
        if transition not in VALID_TRANSITIONS:
            transition = "snap"

        sc_atmos = item.get("atmosphere")
        if sc_atmos and str(sc_atmos) not in VALID_ATMOSPHERES:
            sc_atmos = None

        scene_id = _safe_id(str(item.get("id", f"scene_{idx}")))
        if scene_id in seen_ids:
            raise ValueError(
                f"ID de escena duplicado '{scene_id}' en la escena {idx} de '{path.name}'."
            )
        seen_ids.add(scene_id)

        raw_overlays = item.get("overlays") or []
        overlays: list[OverlaySpec] = []
        for ov_item in raw_overlays:
            if not isinstance(ov_item, dict):
                continue
            ov_type = str(ov_item.get("type", "")).strip()
            ov_pos = str(ov_item.get("position", "center")).strip()
            if ov_pos not in VALID_OVERLAY_POSITIONS:
                ov_pos = "center"
            ov_dur_raw = ov_item.get("duration")
            overlays.append(
                OverlaySpec(
                    type=ov_type,
                    props=dict(ov_item.get("props", {})),
                    start_offset=float(ov_item.get("start_offset", 0.0)),
                    duration=float(ov_dur_raw) if ov_dur_raw is not None else None,
                    position=ov_pos,
                )
            )

        scenes.append(
            SceneSpec(
                id=scene_id,
                start=start,
                end=end,
                headline=str(item.get("headline", "")),
                component=comp,
                props=dict(item.get("props", {})),
                badge=item.get("badge"),
                transition=transition,
                sfx=str(item.get("sfx", "whoosh")),
                sfx_volume=float(item.get("sfx_volume", 0.35)),
                cue_word=str(item["cue_word"]).strip() if item.get("cue_word") else None,
                accent=str(item["accent"]).strip() if item.get("accent") else None,
                atmosphere=str(sc_atmos) if sc_atmos else None,
                theme=str(item["theme"]).strip() if item.get("theme") else None,
                overlays=overlays,
                camera=parse_camera_spec(item.get("camera")),
            )
        )

    duration = float(raw.get("duration", max_end))
    if duration < max_end:
        duration = max_end

    atmosphere = str(raw.get("atmosphere", "sunburst"))
    if atmosphere not in VALID_ATMOSPHERES:
        atmosphere = "sunburst"

    caption_position = str(raw.get("caption_position", "bottom"))
    if caption_position not in VALID_CAPTION_POSITIONS:
        caption_position = "bottom"

    presentation = str(raw.get("presentation", "full_bleed")).strip()
    if presentation not in VALID_PRESENTATIONS:
        presentation = "full_bleed"

    raw_wpg = raw.get("words_per_group")
    words_per_group = int(raw_wpg) if raw_wpg is not None else None
    raw_emph = raw.get("emphasis_words") or []
    emphasis_words = [str(w).strip() for w in raw_emph if str(w).strip()]

    raw_aspect = raw.get("aspect_ratio")
    aspect_explicit = raw_aspect is not None and bool(str(raw_aspect).strip())
    aspect_ratio = str(raw_aspect).strip() if aspect_explicit else "9:16"

    raw_audio_src = raw.get("audio_src") or raw.get("voice_src")
    audio_src = str(raw_audio_src).strip() if raw_audio_src else None

    return StoryboardSpec(
        title=str(raw.get("title", "Storyboard")),
        duration=duration,
        aspect_ratio=aspect_ratio,
        aspect_ratio_explicit=aspect_explicit,
        atmosphere=atmosphere,
        caption_position=caption_position,
        presentation=presentation,
        brand=str(raw["brand"]).strip() if raw.get("brand") else None,
        category=str(raw["category"]).strip() if raw.get("category") else None,
        audio_src=audio_src,
        ambient_bed=bool(raw.get("ambient_bed", False)),
        music=str(raw["music"]).strip() if raw.get("music") else None,
        music_volume=(float(raw["music_volume"]) if raw.get("music_volume") is not None else None),
        clip_audio=bool(raw.get("clip_audio", False)),
        clip_audio_volume=float(raw.get("clip_audio_volume", 1.0)),
        camera_motion=bool(raw.get("camera_motion", True)),
        film_grain=bool(raw.get("film_grain", False)),
        voice_polish=bool(raw.get("voice_polish", False)),
        words_per_group=words_per_group,
        emphasis_words=emphasis_words,
        camera=parse_camera_spec(raw.get("camera")),
        postfx=parse_postfx_spec(raw.get("postfx")),
        scenes=scenes,
    )


def align_storyboard_to_transcript(
    storyboard: StoryboardSpec,
    transcript: dict[str, Any],
    total_duration: float | None = None,
) -> StoryboardSpec:
    """
    Sincroniza los tiempos de inicio de escenas que definen 'cue_word' contra
    las marcas de tiempo palabra por palabra de Whisper y ajusta la duración total.
    """
    words: list[tuple[str, float]] = []
    for seg in transcript.get("segments", []):
        for w in seg.get("words", []):
            norm = normalize_token(str(w.get("word", "")))
            if norm:
                words.append((norm, float(w.get("start", 0.0))))

    adjusted: list[SceneSpec] = [replace(s) for s in storyboard.scenes]
    aligned_indices: set[int] = set()

    last_t = 0.0
    for idx, scene in enumerate(adjusted):
        if scene.cue_word:
            target = normalize_token(scene.cue_word)
            min_t = 0.0 if idx == 0 else adjusted[idx - 1].start + 0.4
            matched_t = next((t for tok, t in words if tok == target and t >= min_t), None)
            if matched_t is not None:
                matched_t = round(matched_t, 3)
                if idx > 0:
                    prev = adjusted[idx - 1]
                    adjusted[idx - 1] = replace(prev, end=max(prev.start + 0.3, matched_t))
                new_end = max(matched_t + 0.5, scene.end)
                adjusted[idx] = replace(scene, start=matched_t, end=new_end)
                aligned_indices.add(idx)
                last_t = matched_t
                continue
        last_t = max(last_t, scene.start)

    for idx in range(len(adjusted) - 1):
        if idx in aligned_indices:
            nxt_start = adjusted[idx + 1].start
            if nxt_start > adjusted[idx].start + 0.3:
                adjusted[idx] = replace(adjusted[idx], end=round(nxt_start, 3))

    transcript_dur = float(transcript.get("duration") or 0.0)
    final_dur = (
        float(total_duration)
        if total_duration and total_duration > 0
        else max(storyboard.duration, transcript_dur, adjusted[-1].end)
    )
    if adjusted:
        last_scene = adjusted[-1]
        if final_dur > last_scene.start + 0.2:
            adjusted[-1] = replace(last_scene, end=round(final_dur, 3))

    return replace(
        storyboard,
        duration=round(final_dur, 3),
        emphasis_words=list(storyboard.emphasis_words),
        scenes=adjusted,
    )


def extract_sfx_events(
    storyboard: StoryboardSpec, include_sub_events: bool = False
) -> list[SfxEvent]:
    """
    Extrae los eventos de SFX sincronizados con el inicio de cada escena.
    Si una escena declara sfx='none' o sfx_volume <= 0, suprime tanto el evento
    primario como cualquier sub-evento interno.
    Si include_sub_events=True, añade también efectos secundarios intra-escena
    (bloqueo de retícula, barrido de escáner, escritura de alerta, etc.).
    """
    events: list[SfxEvent] = []
    secondary_sfx_map = {
        "phone_mockup": ("shutter", 0.35),
        "terminal_grid": ("glitch", 0.45),
        "connector_flow": ("click", 0.38),
        "radar_map": ("scan", 0.32),
        "xray_scanner": ("scan", 0.30),
        "system_alert": ("alarm", 0.28),
        "hex_inspector": ("glitch", 0.36),
        "keyboard_type": ("keyclick", 0.25),
        "toggle_alert": ("powerdown", 0.65),
        "conveyor_factory": ("boom", 0.35),
        "cta_card": ("riser", 0.45),
        "dossier_stamp": ("boom", 0.45),
    }
    for scene in storyboard.scenes:
        sfx_name = (scene.sfx or "").strip().lower()
        if not sfx_name or sfx_name == "none" or scene.sfx_volume <= 0:
            continue
        events.append(SfxEvent(sfx=scene.sfx, time_sec=scene.start, volume=scene.sfx_volume))
        if include_sub_events and scene.duration >= 1.8 and scene.component in secondary_sfx_map:
            sub_sfx, rel_offset = secondary_sfx_map[scene.component]
            sub_t = round(min(scene.start + scene.duration * rel_offset, scene.end - 0.3), 3)
            events.append(
                SfxEvent(sfx=sub_sfx, time_sec=sub_t, volume=round(scene.sfx_volume * 0.65, 2))
            )
    return events


def build_storyboard_html_and_gsap(
    storyboard: StoryboardSpec,
    project_dir: Path | None = None,
) -> tuple[str, str]:
    """Genera el marcado HTML de todas las escenas y el timeline maestro GSAP determinista."""
    token = _ACTIVE_PROJECT_DIR.set(project_dir)
    try:
        return _build_storyboard_html_and_gsap_impl(storyboard)
    finally:
        _ACTIVE_PROJECT_DIR.reset(token)


def _build_storyboard_html_and_gsap_impl(storyboard: StoryboardSpec) -> tuple[str, str]:
    html_parts: list[str] = ["<!-- @scenes:start -->"]
    blur_filter_ids: list[str] = []
    if storyboard.camera is not None:
        blur_filter_ids.append("vp-motion-blur-stage")
    for sc in storyboard.scenes:
        if sc.camera is not None or sc.component == "code_ide_live":
            blur_filter_ids.append(f"vp-motion-blur-{sc.id}")
    uses_camera_rig = bool(blur_filter_ids)
    if uses_camera_rig:
        html_parts.append(build_camera_svg_defs(blur_filter_ids))

    if storyboard.brand or storyboard.category:
        b_txt = html.escape(storyboard.brand or "", quote=False)
        c_txt = html.escape(storyboard.category or "", quote=False)
        html_parts.append(
            f'<div id="brand-bar" data-layout-ignore>'
            f'<span class="brand-id">{b_txt}</span>'
            f'<span class="brand-category">{c_txt}</span>'
            f"</div>"
        )
    html_parts.append('<div id="scenes-stage">')

    gsap_parts: list[str] = [
        "// @scenes-gsap:start",
        f'tl.fromTo("#progress-bar", {{ scaleX: 0 }}, {{ scaleX: 1, duration: {storyboard.duration:.3f}, ease: "none" }}, 0);',
    ]

    if storyboard.atmosphere == "sunburst" or any(
        s.atmosphere == "sunburst" for s in storyboard.scenes
    ):
        gsap_parts.append(
            f'if (document.getElementById("atmosphere-rays")) {{ tl.to("#atmosphere-rays", {{ rotation: 36, duration: {storyboard.duration:.3f}, ease: "none" }}, 0); }}'
        )

    if storyboard.camera is not None:
        gsap_parts.append(
            compile_camera_gsap(
                "#scenes-stage",
                storyboard.camera,
                base_start=0.0,
                total_duration=storyboard.duration,
                filter_id="vp-motion-blur-stage",
            )
        )
    elif storyboard.camera_motion and storyboard.duration >= 1.5 and not uses_camera_rig:
        half_d = round(storyboard.duration / 2.0, 3)
        gsap_parts.append(
            f'tl.fromTo("#scenes-stage", {{ scale: 1.0 }}, {{ scale: 1.028, duration: {half_d:.3f}, yoyo: true, repeat: 1, ease: "sine.inOut", transformOrigin: "50% 50%" }}, 0);'
        )

    for idx, scene in enumerate(storyboard.scenes):
        renderer = COMPONENT_REGISTRY[scene.component]
        comp_html, comp_gsap = renderer(scene.id, scene.props, scene.start, scene.duration)
        overlays_html, overlays_gsap = render_scene_overlays(
            scene.id, scene.overlays, scene.start, scene.duration
        )

        badge_html = (
            f'<div class="hook-badge" data-layout-ignore>{html.escape(scene.badge, quote=False)}</div>'
            if scene.badge
            else ""
        )
        headline_html = (
            f'<h2 class="scene-headline">{html.escape(scene.headline, quote=False)}</h2>'
            if scene.headline
            else ""
        )
        header_block = (
            f'<div class="scene-header">{badge_html}{headline_html}</div>'
            if (badge_html or headline_html)
            else ""
        )

        accent_css = _resolve_accent_css(scene.accent)
        style_extra = f" --scene-accent: {accent_css};" if accent_css else ""
        theme_attr = ""
        scene_bg_html = ""
        if scene.theme:
            from video_pipeline.design.catalog.themes import THEMES

            sc_theme = THEMES.get(scene.theme)
            if sc_theme is not None:
                theme_attr = f' data-scene-theme="{html.escape(sc_theme.slug, quote=True)}"'
                style_extra += (
                    f" --bg: {sc_theme.bg};"
                    f" --bg-gradient: {sc_theme.bg_gradient};"
                    f" --surface: {sc_theme.surface};"
                    f" --surface-elevated: {sc_theme.surface_elevated};"
                    f" --border: {sc_theme.border};"
                    f" --border-strong: {sc_theme.border_strong};"
                    f" --shadow: {sc_theme.shadow};"
                    f" --text-primary: {sc_theme.text_primary};"
                    f" --text-secondary: {sc_theme.text_secondary};"
                    f" --text-muted: {sc_theme.text_muted};"
                    f" --accent-primary: {sc_theme.accent_primary};"
                    f" --accent-secondary: {sc_theme.accent_secondary};"
                    f" --accent-tertiary: {sc_theme.accent_tertiary};"
                    f" --accent-warning: {sc_theme.accent_warning};"
                    f" --accent-danger: {sc_theme.accent_danger};"
                    f" color: {sc_theme.text_primary};"
                )
                scene_bg_html = (
                    f'<div class="scene-bg" aria-hidden="true" data-layout-ignore '
                    f'style="background: {sc_theme.bg_gradient}, {sc_theme.bg};"></div>'
                )
        is_opening_scene = idx == 0 and scene.start <= 0.01
        initial_style = (
            f"opacity: 1; display: flex;{style_extra}"
            if is_opening_scene
            else f"opacity: 0; display: none;{style_extra}"
        )

        overlays_block = f"  {overlays_html}" if overlays_html else ""
        html_parts.append(
            f'<section id="{scene.id}" class="scene-node"{theme_attr} style="{initial_style}">'
            f"{scene_bg_html}"
            f"  {header_block}"
            f'  <div class="scene-body">{comp_html}</div>'
            f"{overlays_block}"
            f"</section>"
        )

        if is_opening_scene:
            if scene.transition == "slide_up":
                entry_from = "{ y: 18 }"
                entry_to = '{ y: 0, duration: 0.35, ease: "power3.out" }'
            else:
                entry_from = "{ scale: 0.96 }"
                entry_to = '{ scale: 1, duration: 0.38, ease: "power3.out" }'
        elif scene.transition == "zoom_in":
            entry_from = "{ opacity: 0, scale: 0.90 }"
            entry_to = '{ opacity: 1, scale: 1, duration: 0.28, ease: "power3.out" }'
        elif scene.transition == "slide_up":
            entry_from = "{ opacity: 0, y: 40 }"
            entry_to = '{ opacity: 1, y: 0, duration: 0.28, ease: "power3.out" }'
        elif scene.transition == "whip_left":
            entry_from = "{ opacity: 0, x: 260, scale: 1.03 }"
            entry_to = '{ opacity: 1, x: 0, scale: 1, duration: 0.30, ease: "power4.out" }'
        elif scene.transition == "whip_right":
            entry_from = "{ opacity: 0, x: -260, scale: 1.03 }"
            entry_to = '{ opacity: 1, x: 0, scale: 1, duration: 0.30, ease: "power4.out" }'
        elif scene.transition == "whip_up":
            entry_from = "{ opacity: 0, y: 220, scale: 1.03 }"
            entry_to = '{ opacity: 1, y: 0, scale: 1, duration: 0.30, ease: "power4.out" }'
        elif scene.transition == "zoom_through":
            entry_from = "{ opacity: 0, scale: 1.24 }"
            entry_to = '{ opacity: 1, scale: 1, duration: 0.34, ease: "power3.out" }'
        elif scene.transition == "clip_reveal":
            entry_from = '{ opacity: 1, clipPath: "inset(0% 100% 0% 0%)" }'
            entry_to = '{ opacity: 1, clipPath: "inset(0% 0% 0% 0%)", duration: 0.36, ease: "power3.inOut" }'
        elif scene.transition == "iris_wipe":
            entry_from = '{ opacity: 1, clipPath: "circle(0% at 50% 50%)" }'
            entry_to = '{ opacity: 1, clipPath: "circle(150% at 50% 50%)", duration: 0.48, ease: "expo.inOut" }'
        elif scene.transition == "flash_cut":
            entry_from = '{ opacity: 0, filter: "brightness(2.8)" }'
            entry_to = '{ opacity: 1, filter: "brightness(1)", duration: 0.24, ease: "power2.out" }'
        elif scene.transition == "hard_cut":
            entry_from = None
            entry_to = None
        elif scene.transition == "impact_cut":
            entry_from = (
                '{ opacity: 1, scale: 1.06, filter: "grayscale(1) contrast(3.0) brightness(2.2)" }'
            )
            entry_to = (
                '{ opacity: 1, scale: 1, filter: "none", duration: 0.14, ease: "power3.out" }'
            )
        else:
            entry_from = "{ opacity: 0 }"
            entry_to = '{ opacity: 1, duration: 0.18, ease: "power2.out" }'

        if entry_to is not None and not is_opening_scene and "immediateRender" not in entry_to:
            entry_to = entry_to[:-1].rstrip() + ", immediateRender: false }"

        if scene.atmosphere:
            show_rays = "block" if scene.atmosphere == "sunburst" else "none"
            show_grid = "block" if scene.atmosphere == "grid" else "none"
            gsap_parts.append(
                f'if (document.getElementById("atmosphere-rays")) {{ tl.set("#atmosphere-rays", {{ display: "{show_rays}" }}, {scene.start:.3f}); }}'
            )
            gsap_parts.append(
                f'if (document.getElementById("atmosphere-grid")) {{ tl.set("#atmosphere-grid", {{ display: "{show_grid}" }}, {scene.start:.3f}); }}'
            )

        if scene.transition == "hard_cut" and not is_opening_scene:
            gsap_parts.append(
                f'tl.set("#{scene.id}", {{ display: "flex", opacity: 1 }}, {scene.start:.3f});'
            )
        else:
            gsap_parts.append(f'tl.set("#{scene.id}", {{ display: "flex" }}, {scene.start:.3f});')
            if entry_from is not None and entry_to is not None:
                gsap_parts.append(
                    f'tl.fromTo("#{scene.id}", {entry_from}, {entry_to}, {scene.start:.3f});'
                )
        gsap_parts.append(comp_gsap)
        if scene.camera is not None:
            gsap_parts.append(
                compile_camera_gsap(
                    f"#{scene.id} .scene-body",
                    scene.camera,
                    base_start=scene.start,
                    total_duration=scene.duration,
                    filter_id=f"vp-motion-blur-{scene.id}",
                )
            )
        if overlays_gsap:
            gsap_parts.append(overlays_gsap)

        if idx < len(storyboard.scenes) - 1:
            next_trans = storyboard.scenes[idx + 1].transition
            if next_trans in {"hard_cut", "impact_cut"}:
                gsap_parts.append(
                    f'tl.set("#{scene.id}", {{ display: "none", opacity: 0 }}, {scene.end:.3f});'
                )
            else:
                t_out = max(scene.start + 0.25, scene.end - 0.18)
                gsap_parts.append(
                    f'tl.to("#{scene.id}", {{ opacity: 0, duration: 0.16, ease: "power2.in" }}, {t_out:.3f});'
                )
                gsap_parts.append(f'tl.set("#{scene.id}", {{ display: "none" }}, {scene.end:.3f});')

    html_parts.append("</div>")
    if storyboard.postfx is not None and storyboard.postfx.is_active:
        html_parts.append(render_postfx_markup(storyboard.postfx))
    html_parts.append("<!-- @scenes:end -->")
    gsap_parts.append("// @scenes-gsap:end")
    return "\n".join(html_parts), "\n".join(gsap_parts)


def _set_root_attr(content: str, attr: str, value: str) -> str:
    """Actualiza o añade un atributo data-* exclusivamente en la etiqueta raíz data-composition-id='main'."""

    def _repl(match: re.Match[str]) -> str:
        tag = match.group(0)
        attr_pat = rf'\b{re.escape(attr)}="[^"]*"'
        if re.search(attr_pat, tag):
            return re.sub(attr_pat, f'{attr}="{value}"', tag, count=1)
        return tag[:-1] + f' {attr}="{value}">'

    return re.sub(r'<div\b[^>]*\bdata-composition-id="main"[^>]*>', _repl, content, count=1)


def export_scene_subcompositions(project_dir: Path, storyboard: StoryboardSpec) -> list[Path]:
    """
    Exporta cada escena del storyboard como una sub-composición HyperFrames independiente
    en `<project_dir>/compositions/<scene_id>.html` con timeline relativo desde `t=0.00s`.
    """
    comp_dir = project_dir / "compositions"
    comp_dir.mkdir(parents=True, exist_ok=True)
    target_w, target_h = ASPECT_DIMENSIONS.get(storyboard.aspect_ratio, (1080, 1920))

    written: list[Path] = []
    for scene in storyboard.scenes:
        rel_scene = replace(scene, start=0.0, end=scene.duration)
        sub_sb = replace(
            storyboard,
            duration=scene.duration,
            brand=None,
            category=None,
            scenes=[rel_scene],
        )
        sc_html, sc_gsap = build_storyboard_html_and_gsap(sub_sb, project_dir=project_dir)
        sub_doc = (
            "<!DOCTYPE html>\n"
            '<html lang="es">\n'
            "  <head>\n"
            '    <meta charset="UTF-8" />\n'
            f'    <meta name="viewport" content="width={target_w}, height={target_h}" />\n'
            '    <link rel="stylesheet" href="../styles/design.css" />\n'
            '    <link rel="stylesheet" href="../styles/scenes.css" />\n'
            '    <script src="../assets/vendor/gsap.min.js"></script>\n'
            "  </head>\n"
            "  <body>\n"
            f'    <div id="root" data-composition-id="{scene.id}" data-start="0" '
            f'data-duration="{scene.duration:.2f}" data-width="{target_w}" data-height="{target_h}" '
            f'data-presentation="{storyboard.presentation}">\n'
            f"      {sc_html}\n"
            "    </div>\n"
            "    <script>\n"
            "      const tl = gsap.timeline({ paused: true });\n"
            f"      window.__timelines = window.__timelines || {{}};\n"
            f'      window.__timelines["{scene.id}"] = tl;\n'
            f"      {sc_gsap}\n"
            "      tl.seek(0);\n"
            "    </script>\n"
            "  </body>\n"
            "</html>\n"
        )
        out_file = comp_dir / f"{scene.id}.html"
        out_file.write_text(sub_doc, encoding="utf-8")
        written.append(out_file)
    return written


def _materialize_video_clip_segments(
    project_dir: Path,
    storyboard: StoryboardSpec,
) -> StoryboardSpec:
    """
    Pre-recorta y/o re-temporiza subclips deterministas para escenas `video_clip` que declaran
    `sync_to_scene`, `clip_start`, `clip_end` o `speed != 1.0`.
    """
    import hashlib
    import subprocess

    from video_pipeline.audio.silence import _resolve_media_bin

    def _scene_needs_cut(sc: SceneSpec) -> bool:
        if sc.component != "video_clip":
            return False
        sync_flag = bool(sc.props.get("sync_to_scene", False))
        c_start = float(sc.props.get("clip_start") or 0.0)
        c_end = sc.props.get("clip_end")
        spd = float(sc.props.get("speed") or 1.0)
        return sync_flag or c_start > 0.01 or c_end is not None or abs(spd - 1.0) > 0.01

    if not any(_scene_needs_cut(sc) for sc in storyboard.scenes):
        return storyboard

    ffmpeg_bin = _resolve_media_bin("ffmpeg")
    seg_dir = project_dir / "assets" / "videos"
    seg_dir.mkdir(parents=True, exist_ok=True)
    updated_scenes: list[SceneSpec] = []

    for sc in storyboard.scenes:
        if not _scene_needs_cut(sc):
            updated_scenes.append(sc)
            continue

        sync_flag = bool(sc.props.get("sync_to_scene", False))
        explicit_start = sc.props.get("clip_start")
        explicit_end = sc.props.get("clip_end")
        speed = max(0.25, min(4.0, float(sc.props.get("speed") or 1.0)))

        seg_start = (
            float(explicit_start)
            if explicit_start is not None
            else (float(sc.start) if sync_flag else 0.0)
        )
        if explicit_end is None and abs(speed - 1.0) <= 0.01 and seg_start <= 0.01:
            updated_scenes.append(sc)
            continue

        raw_src = str(sc.props.get("src", "cut.mp4")).strip() or "cut.mp4"
        if raw_src.startswith("../../assets/"):
            raw_src = raw_src.removeprefix("../../")
        elif raw_src != "cut.mp4" and "/" not in raw_src and "\\" not in raw_src:
            raw_src = f"assets/videos/{raw_src}"
        src_path = (project_dir / raw_src).resolve()
        if not src_path.is_file():
            updated_scenes.append(sc)
            continue

        if explicit_end is not None:
            src_dur = max(0.15, float(explicit_end) - seg_start)
            out_dur = max(0.2, src_dur / speed)
        else:
            out_dur = max(0.25, float(sc.duration) + 0.15)
            src_dur = out_dur * speed

        sig = hashlib.sha256(
            f"{src_path.name}:{src_path.stat().st_mtime_ns}:{seg_start:.3f}:{src_dur:.3f}:{speed:.3f}".encode()
        ).hexdigest()[:10]
        out_name = f"_seg_{sc.id}_{sig}.mp4"
        out_path = seg_dir / out_name
        if not out_path.is_file():
            cmd = [
                ffmpeg_bin,
                "-hide_banner",
                "-y",
                "-ss",
                f"{seg_start:.3f}",
                "-i",
                str(src_path),
                "-t",
                f"{src_dur:.3f}",
            ]
            if abs(speed - 1.0) > 0.01:
                cmd.extend(["-vf", f"setpts=PTS/{speed:.4f},fps=30"])
            cmd.extend(
                [
                    "-c:v",
                    "libx264",
                    "-g",
                    "30",
                    "-pix_fmt",
                    "yuv420p",
                    "-preset",
                    "fast",
                    "-crf",
                    "18",
                    "-an",
                    str(out_path),
                ]
            )
            res = subprocess.run(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            if res.returncode != 0:
                raise subprocess.CalledProcessError(res.returncode, cmd, stderr=res.stderr)

        new_props = dict(sc.props)
        new_props["src"] = f"assets/videos/{out_name}"
        updated_scenes.append(replace(sc, props=new_props))

    return replace(storyboard, scenes=tuple(updated_scenes))


def inject_storyboard_into_html(
    html_path: Path,
    storyboard: StoryboardSpec,
    *,
    split_compositions: bool = False,
) -> None:
    """Inyecta de forma idempotente CSS de componentes, escenas HTML y coreografía GSAP en index.html."""
    if not html_path.exists():
        raise FileNotFoundError(f"No se encontró el archivo HTML: {html_path}")

    storyboard = resolve_storyboard_events(storyboard, project_dir=html_path.parent)
    _sync_local_image_assets(html_path.parent, storyboard)
    _sync_local_3d_assets(html_path.parent, storyboard)
    _sync_local_video_assets(html_path.parent, storyboard)
    storyboard = _materialize_video_clip_segments(html_path.parent, storyboard)
    used_components = {s.component for s in storyboard.scenes} | {
        ov.type for s in storyboard.scenes for ov in s.overlays if ov.type in COMPONENT_REGISTRY
    }
    _sync_motion_path_plugin(html_path.parent, used_components)
    _sync_gsap_core_if_available(html_path.parent)
    extra_vendor_scripts = _sync_pipeline_js_runtimes(html_path.parent, storyboard)
    if split_compositions:
        export_scene_subcompositions(html_path.parent, storyboard)
        slot_lines = ["<!-- @scenes:start -->", '<div id="scenes-stage">']
        for sc in storyboard.scenes:
            slot_lines.append(
                f'  <div id="slot_{sc.id}" class="scene-slot" '
                f'data-composition-id="{sc.id}" '
                f'data-composition-src="./compositions/{sc.id}.html" '
                f'data-start="{sc.start:.2f}" data-duration="{sc.duration:.2f}"></div>'
            )
        slot_lines.extend(["</div>", "<!-- @scenes:end -->"])
        scenes_html = "\n".join(slot_lines)
        scenes_gsap = (
            "// @scenes-gsap:start\n"
            'if (document.getElementById("progress-bar")) {\n'
            f'  tl.fromTo("#progress-bar", {{ scaleX: 0 }}, {{ scaleX: 1, duration: {storyboard.duration:.3f}, ease: "none" }}, 0);\n'
            "}\n"
            "// @scenes-gsap:end"
        )
    else:
        scenes_html, scenes_gsap = build_storyboard_html_and_gsap(
            storyboard, project_dir=html_path.parent
        )
    scenes_css = build_scenes_css(used_components=used_components)
    content = html_path.read_text(encoding="utf-8")

    # 0. Runtime scripts (MotionPathPlugin / Cámara / IDE / Three.js importmap) y CSS de componentes (tree-shaking)
    from video_pipeline.design.renderer import resolve_external_css_target

    content = _ensure_runtime_scripts(
        content, used_components, extra_vendor_scripts=extra_vendor_scripts
    )
    external_scenes_css = resolve_external_css_target(content, html_path, "scenes")
    if external_scenes_css is not None:
        external_scenes_css.parent.mkdir(parents=True, exist_ok=True)
        existing_css = (
            external_scenes_css.read_text(encoding="utf-8") if external_scenes_css.exists() else ""
        )
        updated_css = upsert_marked_css_block(existing_css, "scenes-css", scenes_css)
        external_scenes_css.write_text(updated_css, encoding="utf-8")
    else:
        content = upsert_marked_css_block(content, "scenes-css", scenes_css)

    # 1. Reemplazo idempotente del bloque HTML de escenas
    html_pattern = r"<!-- @scenes:start -->.*?<!-- @scenes:end -->"
    if re.search(html_pattern, content, flags=re.DOTALL):
        content = re.sub(html_pattern, lambda _: scenes_html, content, count=1, flags=re.DOTALL)
    else:
        raise ValueError(
            "El archivo HTML no contiene los marcadores <!-- @scenes:start/end --> compatibles con multi-escena."
        )

    # 2. Reemplazo idempotente del bloque GSAP de escenas
    gsap_pattern = r"// @scenes-gsap:start.*?// @scenes-gsap:end"
    if re.search(gsap_pattern, content, flags=re.DOTALL):
        content = re.sub(gsap_pattern, lambda _: scenes_gsap, content, count=1, flags=re.DOTALL)
    else:
        raise ValueError(
            "El archivo HTML no contiene los marcadores // @scenes-gsap:start/end compatibles con multi-escena."
        )

    # 3. Limpiar subtítulos placeholder de fábrica si no existen subtítulos reales sincronizados
    captions_pattern = r"(<!-- @captions:start -->)(.*?)(<!-- @captions:end -->)"
    cap_match = re.search(captions_pattern, content, flags=re.DOTALL)
    has_real_captions = False
    if cap_match:
        cap_inner = cap_match.group(2)
        is_factory_placeholder = (
            "Narración" in cap_inner and "multi-escena" in cap_inner and "sincronizada" in cap_inner
        ) or ("Narrativa" in cap_inner and "multi-escena" in cap_inner and "16:9" in cap_inner)
        if is_factory_placeholder:
            empty_cap = (
                '\n        <div id="captions-container" class="caption-bar"></div>\n        '
            )
            content = re.sub(
                captions_pattern,
                lambda m: f"{m.group(1)}{empty_cap}{m.group(3)}",
                content,
                count=1,
                flags=re.DOTALL,
            )
            has_real_captions = False
        else:
            has_real_captions = "<span" in cap_inner

    # 4. Actualizar data-duration, data-aspect/dimensiones, data-atmosphere, data-caption-pos, data-presentation, data-has-captions y data-film-grain en #root
    content = _set_root_attr(content, "data-duration", f"{storyboard.duration:.2f}")
    if storyboard.aspect_ratio_explicit and storyboard.aspect_ratio in ASPECT_DIMENSIONS:
        target_w, target_h = ASPECT_DIMENSIONS[storyboard.aspect_ratio]
        content = _set_root_attr(content, "data-width", str(target_w))
        content = _set_root_attr(content, "data-height", str(target_h))
        content = _set_root_attr(content, "data-aspect", storyboard.aspect_ratio)
        content = re.sub(
            r'<meta\s+name="viewport"\s+content="[^"]*"\s*/?>',
            f'<meta name="viewport" content="width={target_w}, height={target_h}" />',
            content,
            count=1,
        )
    content = _set_root_attr(content, "data-atmosphere", storyboard.atmosphere)
    content = _set_root_attr(content, "data-caption-pos", storyboard.caption_position)
    content = _set_root_attr(content, "data-presentation", storyboard.presentation)
    content = _set_root_attr(content, "data-has-captions", "true" if has_real_captions else "false")
    content = _set_root_attr(
        content, "data-film-grain", "true" if storyboard.film_grain else "false"
    )

    html_path.write_text(content, encoding="utf-8")


def snap_storyboard_to_beats(
    storyboard: StoryboardSpec,
    beats: list[float] | tuple[float, ...],
    *,
    max_shift: float = 0.35,
    min_scene_duration: float = 0.6,
) -> StoryboardSpec:
    """
    Ajusta los cortes internos entre escenas contiguas al beat musical más cercano dentro de
    `±max_shift` segundos. Respeta las escenas que ya declaran `cue_word`, mantiene la primera
    escena en su `start` original y conserva la duración total del storyboard intacta.
    """
    if len(storyboard.scenes) < 2 or not beats or max_shift <= 0:
        return storyboard

    sorted_beats = sorted(float(b) for b in beats if b >= 0.0)
    if not sorted_beats:
        return storyboard

    updated = list(storyboard.scenes)
    for idx in range(1, len(updated)):
        prev_sc = updated[idx - 1]
        cur_sc = updated[idx]
        if cur_sc.cue_word:
            continue
        # Solo ajustar fronteras contiguas
        if abs(prev_sc.end - cur_sc.start) > 0.05:
            continue

        boundary = cur_sc.start
        nearest = min(sorted_beats, key=lambda b: abs(b - boundary))
        if abs(nearest - boundary) > max_shift:
            continue
        if (nearest - prev_sc.start) < min_scene_duration:
            continue
        if (cur_sc.end - nearest) < min_scene_duration:
            continue

        snapped = round(nearest, 3)
        updated[idx - 1] = replace(prev_sc, end=snapped)
        updated[idx] = replace(cur_sc, start=snapped)

    return replace(storyboard, scenes=updated)


def extract_scene_color_schemes(storyboard: StoryboardSpec) -> list[tuple[float, float, str]]:
    """Devuelve rangos `(start, end, 'dark'|'light')` para escenas que declaran `theme` propio."""
    from video_pipeline.design.catalog.themes import THEMES

    schemes: list[tuple[float, float, str]] = []
    for scene in storyboard.scenes:
        if scene.theme and scene.theme in THEMES:
            schemes.append((scene.start, scene.end, THEMES[scene.theme].color_scheme))
    return schemes


def extract_video_clip_audio_segments(
    project_dir: Path,
    storyboard: StoryboardSpec,
) -> list[ClipAudioSegment]:
    """
    Extrae los segmentos de audio nativos de las escenas `video_clip` del storyboard
    que posean pista de audio real, respetando `clip_start`, `speed`, `duration` y `audio_volume`.
    """
    from video_pipeline.domain.paths import find_asset_in_cascade

    segments: list[ClipAudioSegment] = []
    base_vol = max(0.0, float(storyboard.clip_audio_volume))
    for sc in storyboard.scenes:
        if sc.component != "video_clip":
            continue
        clip_vol = float(sc.props.get("audio_volume", 1.0)) * base_vol
        if clip_vol <= 0.0:
            continue
        raw_src = str(sc.props.get("src", "cut.mp4")).strip() or "cut.mp4"
        if raw_src.startswith("../../assets/"):
            raw_src = raw_src.removeprefix("../../")
        elif raw_src != "cut.mp4" and "/" not in raw_src and "\\" not in raw_src:
            raw_src = f"assets/videos/{raw_src}"
        candidate = (project_dir / raw_src).resolve()
        if not candidate.is_file():
            found = find_asset_in_cascade("videos", Path(raw_src).name, project_dir=project_dir)
            if found is None or not found.is_file():
                continue
            candidate = found
        if not has_audio_stream(candidate):
            continue
        sync_flag = bool(sc.props.get("sync_to_scene", False))
        explicit_start = sc.props.get("clip_start")
        seg_start = (
            float(explicit_start)
            if explicit_start is not None
            else (float(sc.start) if sync_flag else 0.0)
        )
        speed = max(0.25, min(4.0, float(sc.props.get("speed") or 1.0)))
        segments.append(
            ClipAudioSegment(
                src=candidate,
                timeline_start=float(sc.start),
                duration=float(sc.duration),
                clip_start=max(0.0, seg_start),
                speed=speed,
                volume=clip_vol,
            )
        )
    return segments


def attach_audio_track_to_html(html_path: Path, audio_filename: str, duration: float) -> None:
    """Inserta o actualiza la etiqueta <audio> determinista de HyperFrames dentro de #root."""
    if not html_path.exists():
        raise FileNotFoundError(f"No se encontró el archivo HTML: {html_path}")

    content = html_path.read_text(encoding="utf-8")
    audio_tag = (
        f'<audio id="master-audio" src="{html.escape(audio_filename, quote=True)}" '
        f'data-start="0" data-duration="{duration:.2f}" data-track-index="0" data-volume="1"></audio>'
    )
    pattern = r'<audio id="master-audio"[^>]*></audio>'
    if re.search(pattern, content):
        content = re.sub(pattern, lambda _: audio_tag, content, count=1)
    elif re.search(r'<div[^>]*data-composition-id="main"[^>]*>', content):
        content = re.sub(
            r'(<div[^>]*data-composition-id="main"[^>]*>)',
            lambda m: f"{m.group(1)}\n      {audio_tag}",
            content,
            count=1,
        )
    elif re.search(r'<div id="root"[^>]*>', content):
        content = re.sub(
            r'(<div id="root"[^>]*>)',
            lambda m: f"{m.group(1)}\n      {audio_tag}",
            content,
            count=1,
        )
    else:
        raise ValueError(
            "El archivo HTML no contiene un contenedor raíz con data-composition-id='main' ni id='root'."
        )
    html_path.write_text(content, encoding="utf-8")
