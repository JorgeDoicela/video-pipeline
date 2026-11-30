"""Procesador local de imágenes (rembg ONNX IS-Net, color key, crop, trim y cutout)."""

from __future__ import annotations

from video_pipeline.integrations.image.processor import (
    ASPECT_PRESETS,
    ISNET_INPUT_SIZE,
    ISNET_MODEL_FILENAME,
    ISNET_MODEL_URL,
    USER_AGENT,
    _parse_crop_box,
    _parse_hex_rgb,
    apply_cutout_outline_and_shadow,
    crop_and_resize_image,
    ensure_onnx_rembg_model,
    load_image,
    process_image_pipeline,
    remove_background_color_key,
    remove_background_onnx,
    save_image,
    trim_transparent_or_solid_borders,
)

__all__ = [
    "ASPECT_PRESETS",
    "ISNET_INPUT_SIZE",
    "ISNET_MODEL_FILENAME",
    "ISNET_MODEL_URL",
    "USER_AGENT",
    "_parse_crop_box",
    "_parse_hex_rgb",
    "apply_cutout_outline_and_shadow",
    "crop_and_resize_image",
    "ensure_onnx_rembg_model",
    "load_image",
    "process_image_pipeline",
    "remove_background_color_key",
    "remove_background_onnx",
    "save_image",
    "trim_transparent_or_solid_borders",
]
