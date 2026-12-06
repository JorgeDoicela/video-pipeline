"""Capa declarativa de óptica y post-procesado determinista (DoF, bloom, grano, viñeta, aberración)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class PostFxSpec:
    """Contrato de post-procesado óptico componible y determinista para composiciones HyperFrames."""

    preset: str = "none"
    bloom: float = 0.0
    bloom_radius: float = 14.0
    dof: float = 0.0
    dof_focus_y: float = 0.52
    dof_band: float = 0.36
    vignette: float = 0.0
    grain: float = 0.0
    chromatic_aberration: float = 0.0

    @property
    def is_active(self) -> bool:
        return any(
            v > 0.001
            for v in (
                self.bloom,
                self.dof,
                self.vignette,
                self.grain,
                self.chromatic_aberration,
            )
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "preset": self.preset,
            "bloom": round(self.bloom, 3),
            "bloom_radius": round(self.bloom_radius, 2),
            "dof": round(self.dof, 3),
            "dof_focus_y": round(self.dof_focus_y, 3),
            "dof_band": round(self.dof_band, 3),
            "vignette": round(self.vignette, 3),
            "grain": round(self.grain, 3),
            "chromatic_aberration": round(self.chromatic_aberration, 3),
        }


POSTFX_PRESETS: dict[str, PostFxSpec] = {
    "none": PostFxSpec(preset="none"),
    "cinematic_dark": PostFxSpec(
        preset="cinematic_dark",
        bloom=0.22,
        bloom_radius=14.0,
        dof=0.32,
        dof_focus_y=0.50,
        dof_band=0.38,
        vignette=0.45,
        grain=0.14,
        chromatic_aberration=0.0,
    ),
    "studio_code": PostFxSpec(
        preset="studio_code",
        bloom=0.34,
        bloom_radius=16.0,
        dof=0.42,
        dof_focus_y=0.52,
        dof_band=0.36,
        vignette=0.52,
        grain=0.10,
        chromatic_aberration=0.6,
    ),
    "editorial_film": PostFxSpec(
        preset="editorial_film",
        bloom=0.08,
        bloom_radius=10.0,
        dof=0.16,
        dof_focus_y=0.50,
        dof_band=0.46,
        vignette=0.28,
        grain=0.18,
        chromatic_aberration=0.0,
    ),
    "neon_glow": PostFxSpec(
        preset="neon_glow",
        bloom=0.48,
        bloom_radius=20.0,
        dof=0.30,
        dof_focus_y=0.50,
        dof_band=0.36,
        vignette=0.48,
        grain=0.12,
        chromatic_aberration=1.2,
    ),
}

VALID_POSTFX_PRESETS = set(POSTFX_PRESETS.keys())


def parse_postfx_spec(raw: Any) -> PostFxSpec | None:
    """Parsea un preset string o un objeto JSON `postfx` a `PostFxSpec`."""
    if raw is None or raw is False:
        return None
    if isinstance(raw, str):
        key = raw.strip().lower()
        if not key or key == "none":
            return POSTFX_PRESETS["none"]
        if key in POSTFX_PRESETS:
            return POSTFX_PRESETS[key]
        return PostFxSpec(preset=key)
    if not isinstance(raw, dict):
        return None

    preset_name = str(raw.get("preset", "none")).strip().lower() or "none"
    base = POSTFX_PRESETS.get(preset_name, PostFxSpec(preset=preset_name))
    return PostFxSpec(
        preset=preset_name,
        bloom=float(raw.get("bloom", base.bloom)),
        bloom_radius=float(raw.get("bloom_radius", base.bloom_radius)),
        dof=float(raw.get("dof", base.dof)),
        dof_focus_y=float(raw.get("dof_focus_y", base.dof_focus_y)),
        dof_band=float(raw.get("dof_band", base.dof_band)),
        vignette=float(raw.get("vignette", base.vignette)),
        grain=float(raw.get("grain", base.grain)),
        chromatic_aberration=float(raw.get("chromatic_aberration", base.chromatic_aberration)),
    )


def validate_postfx_spec(
    spec: PostFxSpec,
    *,
    field_prefix: str = "postfx",
) -> list[tuple[str, str]]:
    """Valida preset y rangos ópticos de un `PostFxSpec`."""
    issues: list[tuple[str, str]] = []
    if spec.preset not in VALID_POSTFX_PRESETS:
        issues.append(
            (
                f"{field_prefix}.preset",
                f"Preset postfx inválido '{spec.preset}'. Válidos: {sorted(VALID_POSTFX_PRESETS)}.",
            )
        )
    for name, val, lo, hi in (
        ("bloom", spec.bloom, 0.0, 1.0),
        ("bloom_radius", spec.bloom_radius, 0.0, 64.0),
        ("dof", spec.dof, 0.0, 1.0),
        ("dof_focus_y", spec.dof_focus_y, 0.0, 1.0),
        ("dof_band", spec.dof_band, 0.05, 1.0),
        ("vignette", spec.vignette, 0.0, 1.0),
        ("grain", spec.grain, 0.0, 1.0),
        ("chromatic_aberration", spec.chromatic_aberration, 0.0, 4.0),
    ):
        if val < lo or val > hi:
            issues.append(
                (
                    f"{field_prefix}.{name}",
                    f"{name} fuera de rango ({val}); esperado entre {lo} y {hi}.",
                )
            )
    return issues


def render_postfx_markup(spec: PostFxSpec) -> str:
    """Genera las capas HTML/SVG deterministas de post-procesado óptico (pointer-events: none)."""
    if not spec.is_active:
        return ""

    parts: list[str] = []

    if spec.grain > 0.001:
        parts.append(
            '<svg id="vp-postfx-svg-defs" width="0" height="0" '
            'style="position:absolute;width:0;height:0;overflow:hidden;pointer-events:none;" '
            'aria-hidden="true" data-layout-ignore>'
            "<defs>"
            '<filter id="vp-film-grain-filter">'
            '<feTurbulence type="fractalNoise" baseFrequency="0.82" numOctaves="2" seed="7" stitchTiles="stitch" />'
            '<feColorMatrix type="saturate" values="0" />'
            "</filter>"
            "</defs>"
            "</svg>"
        )

    layers: list[str] = []

    if spec.dof > 0.001:
        blur_px = round(spec.dof * 7.5, 2)
        fy = round(spec.dof_focus_y * 100.0, 1)
        half_band = round(spec.dof_band * 50.0, 1)
        top_clear = max(0.0, fy - half_band)
        bot_clear = min(100.0, fy + half_band)
        top_blur = max(0.0, top_clear - 18.0)
        bot_blur = min(100.0, bot_clear + 18.0)
        mask_grad = (
            f"linear-gradient(180deg, "
            f"rgba(0,0,0,0.92) 0%, rgba(0,0,0,0.55) {top_blur:.1f}%, "
            f"rgba(0,0,0,0) {top_clear:.1f}%, rgba(0,0,0,0) {bot_clear:.1f}%, "
            f"rgba(0,0,0,0.55) {bot_blur:.1f}%, rgba(0,0,0,0.92) 100%)"
        )
        layers.append(
            f'<div class="vp-postfx-dof" style="backdrop-filter: blur({blur_px}px); '
            f"-webkit-backdrop-filter: blur({blur_px}px); "
            f'mask-image: {mask_grad}; -webkit-mask-image: {mask_grad};" data-layout-ignore></div>'
        )

    if spec.bloom > 0.001:
        b_alpha = round(min(0.42, spec.bloom * 0.45), 3)
        layers.append(
            f'<div class="vp-postfx-bloom" style="opacity: {b_alpha};" data-layout-ignore></div>'
        )

    if spec.chromatic_aberration > 0.001:
        ca_alpha = round(min(0.28, spec.chromatic_aberration * 0.14), 3)
        layers.append(
            f'<div class="vp-postfx-ca" style="opacity: {ca_alpha};" data-layout-ignore></div>'
        )

    if spec.vignette > 0.001:
        v_alpha = round(min(0.88, spec.vignette * 0.85), 3)
        layers.append(
            f'<div class="vp-postfx-vignette" style="background: radial-gradient('
            f"ellipse 74% 70% at 50% 48%, transparent 46%, rgba(0, 0, 0, {v_alpha}) 100%"
            f');" data-layout-ignore></div>'
        )

    if spec.grain > 0.001:
        g_alpha = round(min(0.26, spec.grain * 0.24), 3)
        layers.append(
            f'<div class="vp-postfx-grain" style="opacity: {g_alpha}; '
            f'filter: url(#vp-film-grain-filter);" data-layout-ignore></div>'
        )

    style_vars = (
        f"--vp-bloom-strength: {spec.bloom:.3f}; --vp-bloom-radius: {spec.bloom_radius:.1f}px;"
    )
    parts.append(
        f'<div id="vp-postfx-overlay" class="vp-postfx-layer" style="{style_vars}" data-layout-ignore>'
        f"{''.join(layers)}"
        f"</div>"
    )
    return "\n".join(parts)
