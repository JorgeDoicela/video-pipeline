"""Preset Manim `math_proof`: Ejes coordinados, curva funcional, recta tangente dinámica y área bajo la curva."""

from __future__ import annotations

DESCRIPTION = "Ejes coordinados, curva funcional, recta tangente dinámica y área bajo la curva."

_TEMPLATE = r'''"""Escena Manim generada por video-pipeline (preset: math_proof)."""

import math

from manim import *

from video_pipeline.integrations.manim import apply_pipeline_background, get_pipeline_palette, is_vertical_aspect


class __CLASS_NAME_TOKEN__(Scene):
    def construct(self):
        p = get_pipeline_palette("__DEFAULT_THEME_TOKEN__")
        vertical = is_vertical_aspect()
        apply_pipeline_background(self, p)

        axes = Axes(
            x_range=[-4, 4, 1],
            y_range=[-2, 2, 1],
            x_length=3.8 if vertical else 9.0,
            y_length=3.6 if vertical else 4.5,
            axis_config={"color": p["text_muted"], "include_tip": True},
        )
        curve_a = axes.plot(lambda x: math.sin(x), color=p["accent_primary"], stroke_width=5)
        curve_b = axes.plot(lambda x: math.cos(x), color=p["accent_secondary"], stroke_width=5)
        area = axes.get_area(curve_a, x_range=[0, math.pi], color=p["accent_primary"], opacity=0.25)

        title = Text("f(x) = sin(x) -> cos(x)", font=p["font_mono"], color=p["text_primary"]).scale(
            0.40 if vertical else 0.65
        )
        title.to_edge(UP, buff=0.6)

        self.play(Create(axes), FadeIn(title, shift=DOWN * 0.2), run_time=0.8)
        self.play(Create(curve_a), run_time=1.0)
        self.play(FadeIn(area), run_time=0.6)
        self.play(Transform(curve_a, curve_b), FadeOut(area), run_time=1.0)
        self.wait(1.0)
'''


def render_source(class_name: str, default_theme: str) -> str:
    """Genera el código fuente Python de la escena Manim para este preset."""
    return _TEMPLATE.replace("__CLASS_NAME_TOKEN__", class_name).replace(
        "__DEFAULT_THEME_TOKEN__", default_theme
    )
