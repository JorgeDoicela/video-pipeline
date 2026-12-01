"""Catálogo modular de 7 presets profesionales y 5 escenas semilla de Manim."""

from __future__ import annotations

from collections.abc import Callable

from video_pipeline.integrations.manim.presets import (
    algorithm_flow,
    fourier_epicycles,
    math_proof,
    matrix_transform,
    neural_network,
    sorting_algorithm,
    vector_field,
)

PresetBuilder = Callable[[str, str], str]

_PRESET_MODULES = (
    ("math_proof", math_proof),
    ("algorithm_flow", algorithm_flow),
    ("vector_field", vector_field),
    ("fourier_epicycles", fourier_epicycles),
    ("neural_network", neural_network),
    ("matrix_transform", matrix_transform),
    ("sorting_algorithm", sorting_algorithm),
)

MANIM_PRESETS: dict[str, str] = {slug: mod.DESCRIPTION for slug, mod in _PRESET_MODULES}

_PRESET_BUILDERS: dict[str, PresetBuilder] = {
    slug: mod.render_source for slug, mod in _PRESET_MODULES
}

SEED_MANIM_SCENES: dict[str, tuple[str, str]] = {
    "demo_sine_wave": ("math_proof", "dark_violet"),
    "fourier_series": ("fourier_epicycles", "dark_violet"),
    "neural_forward": ("neural_network", "dark_violet"),
    "matrix_transform": ("matrix_transform", "paper_warm"),
    "sorting_bars": ("sorting_algorithm", "clean_light"),
}


def _preset_source(preset: str, class_name: str, default_theme: str) -> str:
    builder = _PRESET_BUILDERS.get(preset)
    if builder is None:
        valid = ", ".join(sorted(_PRESET_BUILDERS))
        raise ValueError(f"Preset de Manim desconocido: '{preset}'. Opciones válidas: {valid}.")
    return builder(class_name, default_theme)


__all__ = ["MANIM_PRESETS", "SEED_MANIM_SCENES", "_preset_source"]
