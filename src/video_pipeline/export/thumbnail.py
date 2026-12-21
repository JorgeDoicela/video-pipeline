"""Generador local de miniaturas/portadas listas para publicar (16:9, 9:16, 1:1)."""

from __future__ import annotations

import json
import tempfile
import textwrap
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

from video_pipeline.design.catalog.themes import THEMES
from video_pipeline.integrations.image.processor import (
    DEFAULT_ONNX_MODEL,
    _parse_hex_rgb,
    extract_video_frame,
    load_image,
    remove_background_onnx,
    save_image,
)

THUMBNAIL_PRESETS: dict[str, tuple[int, int]] = {
    "16:9": (1280, 720),
    "9:16": (1080, 1920),
    "1:1": (1080, 1080),
}


@dataclass(frozen=True)
class ThumbnailResult:
    """Resultado estructurado de la generación de miniatura."""

    output_path: Path
    width: int
    height: int
    aspect_ratio: str
    theme: str
    source_video: Path
    at_seconds: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "output_path": str(self.output_path),
            "width": self.width,
            "height": self.height,
            "aspect_ratio": self.aspect_ratio,
            "theme": self.theme,
            "source_video": str(self.source_video),
            "at_seconds": self.at_seconds,
        }


def _resolve_project_video(project_dir: Path, video_path: str | Path | None) -> Path:
    if video_path is not None:
        cand = Path(video_path)
        if not cand.is_file():
            raise FileNotFoundError(f"Video fuente no encontrado: '{cand}'.")
        return cand
    slug = project_dir.name
    for candidate in (
        project_dir / f"video_{slug}.mp4",
        project_dir / "cut.mp4",
    ):
        if candidate.is_file():
            return candidate
    mp4s = sorted(project_dir.glob("*.mp4"))
    if mp4s:
        return mp4s[0]
    raise FileNotFoundError(
        f"No se encontró ningún MP4 en '{project_dir}'. Renderiza el proyecto o pasa --video."
    )


def _resolve_project_theme_slug(project_dir: Path, explicit_theme: str | None) -> str:
    if explicit_theme:
        if explicit_theme not in THEMES:
            raise ValueError(f"Tema inválido '{explicit_theme}'. Válidos: {sorted(THEMES.keys())}")
        return explicit_theme
    pkg_file = project_dir / "package.json"
    if pkg_file.is_file():
        try:
            meta = json.loads(pkg_file.read_text(encoding="utf-8"))
            v_design = meta.get("videoDesign", {})
            saved = v_design.get("style") or meta.get("videoStyle")
            if isinstance(saved, str) and saved in THEMES:
                return saved
        except (OSError, json.JSONDecodeError):
            pass
    return "editorial_bright"


def _load_bold_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/segoeuib.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    )
    for font_path in candidates:
        p = Path(font_path)
        if p.is_file():
            try:
                return ImageFont.truetype(str(p), size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _build_gradient_scrim(width: int, height: int, rgb: tuple[int, int, int]) -> Image.Image:
    """Crea un velo degradado inferior suave para legibilidad WCAG AA sin cajas ni pastillas."""
    arr = np.zeros((height, width, 4), dtype=np.uint8)
    arr[:, :, 0] = rgb[0]
    arr[:, :, 1] = rgb[1]
    arr[:, :, 2] = rgb[2]
    start_y = int(height * 0.42)
    span = max(1, height - start_y)
    ramp = np.linspace(0.0, 218.0, span, dtype=np.float32) ** 1.0
    ramp = np.clip(ramp, 0, 225).astype(np.uint8)
    arr[start_y:, :, 3] = ramp[:, np.newaxis]
    return Image.fromarray(arr, mode="RGBA")


def generate_thumbnail(
    project_dir: Path | str,
    *,
    video_path: Path | str | None = None,
    output_path: Path | str | None = None,
    at_seconds: float = 0.5,
    title: str = "",
    kicker: str = "",
    aspect_ratio: str = "16:9",
    theme_slug: str | None = None,
    cutout: bool = False,
    model_name: str = DEFAULT_ONNX_MODEL,
) -> ThumbnailResult:
    """
    Genera una miniatura limpia (sin pastillas ni líneas subrayadas) en 16:9, 9:16 o 1:1
    a partir de un fotograma del proyecto o video explícito, usando la paleta del tema activo.
    """
    if aspect_ratio not in THUMBNAIL_PRESETS:
        raise ValueError(
            f"aspect_ratio '{aspect_ratio}' inválido. Válidos: {sorted(THUMBNAIL_PRESETS.keys())}"
        )
    if at_seconds < 0:
        raise ValueError(f"at_seconds debe ser >= 0 (recibido: {at_seconds}).")

    p_dir = Path(project_dir)
    src_video = _resolve_project_video(p_dir, video_path)
    resolved_theme = _resolve_project_theme_slug(p_dir, theme_slug)
    theme = THEMES[resolved_theme]
    out_w, out_h = THUMBNAIL_PRESETS[aspect_ratio]

    aspect_tag = aspect_ratio.replace(":", "_")
    dest = Path(output_path) if output_path else (p_dir / f"thumbnail_{aspect_tag}.png")

    with tempfile.TemporaryDirectory(prefix="vp_thumb_") as tmp_dir:
        raw_frame = Path(tmp_dir) / "frame.png"
        extract_video_frame(src_video, raw_frame, at_seconds=at_seconds)
        frame_img = load_image(raw_frame).convert("RGBA")

        if cutout:
            bg_rgb = _parse_hex_rgb(theme.bg)
            canvas = Image.new("RGBA", (out_w, out_h), (*bg_rgb, 255))
            subj = remove_background_onnx(frame_img, model_name=model_name)
            subj_fit = ImageOps.contain(
                subj, (out_w, int(out_h * 0.88)), method=Image.Resampling.LANCZOS
            )
            ox = (out_w - subj_fit.width) // 2
            oy = out_h - subj_fit.height
            canvas.alpha_composite(subj_fit, (ox, oy))
        else:
            canvas = ImageOps.fit(frame_img, (out_w, out_h), method=Image.Resampling.LANCZOS)

        if title or kicker:
            scrim_rgb = (
                (14, 14, 18)
                if theme.color_scheme == "dark" or not cutout
                else _parse_hex_rgb(theme.bg)
            )
            scrim = _build_gradient_scrim(out_w, out_h, scrim_rgb)
            canvas = Image.alpha_composite(canvas, scrim)

            draw = ImageDraw.Draw(canvas)
            is_dark_scrim = sum(scrim_rgb) < 380
            title_rgb = (248, 250, 252) if is_dark_scrim else _parse_hex_rgb(theme.text_primary)
            raw_accent = _parse_hex_rgb(theme.accent_primary)
            # Evitar kicker oscuro ilegible sobre scrim oscuro cuando el tema base es claro
            if is_dark_scrim and theme.color_scheme == "light":
                accent_rgb = (255, 138, 76)
            else:
                accent_rgb = raw_accent
            shadow_rgb = (0, 0, 0, 180) if is_dark_scrim else (255, 255, 255, 190)

            pad_x = int(out_w * 0.065)
            pad_bottom = int(out_h * 0.075)
            title_size = int(out_w * (0.078 if aspect_ratio == "9:16" else 0.068))
            kicker_size = max(24, int(title_size * 0.42))
            title_font = _load_bold_font(title_size)
            kicker_font = _load_bold_font(kicker_size)

            wrap_chars = 16 if aspect_ratio == "9:16" else 22
            wrapped_lines = (
                textwrap.wrap(title.strip().upper(), width=wrap_chars)[:3] if title.strip() else []
            )
            line_h = int(title_size * 1.12)
            total_title_h = len(wrapped_lines) * line_h
            kicker_h = int(kicker_size * 1.45) if kicker.strip() else 0

            cursor_y = out_h - pad_bottom - total_title_h - kicker_h
            if kicker.strip():
                k_text = kicker.strip().upper()
                draw.text((pad_x + 2, cursor_y + 2), k_text, font=kicker_font, fill=shadow_rgb)
                draw.text((pad_x, cursor_y), k_text, font=kicker_font, fill=(*accent_rgb, 255))
                cursor_y += kicker_h

            for line in wrapped_lines:
                draw.text((pad_x + 3, cursor_y + 4), line, font=title_font, fill=shadow_rgb)
                draw.text((pad_x, cursor_y), line, font=title_font, fill=(*title_rgb, 255))
                cursor_y += line_h

        save_image(
            canvas.convert("RGB") if dest.suffix.lower() in {".jpg", ".jpeg"} else canvas, dest
        )

    return ThumbnailResult(
        output_path=dest,
        width=out_w,
        height=out_h,
        aspect_ratio=aspect_ratio,
        theme=resolved_theme,
        source_video=src_video,
        at_seconds=at_seconds,
    )
