"""Preset Manim `vector_field`: Plano cartesiano con suma vectorial, paralelogramo y descomposición geométrica."""

from __future__ import annotations

DESCRIPTION = "Plano cartesiano con suma vectorial, paralelogramo y descomposición geométrica."

_TEMPLATE = r'''"""Escena Manim generada por video-pipeline (preset: vector_field)."""

from manim import *

from video_pipeline.integrations.manim import apply_pipeline_background, get_pipeline_palette, is_vertical_aspect


class __CLASS_NAME_TOKEN__(Scene):
    def construct(self):
        p = get_pipeline_palette("__DEFAULT_THEME_TOKEN__")
        vertical = is_vertical_aspect()
        apply_pipeline_background(self, p)

        plane = NumberPlane(
            x_range=[-3, 3, 1] if vertical else [-5, 5, 1],
            y_range=[-3, 3, 1],
            x_length=3.9 if vertical else 10.0,
            y_length=4.5 if vertical else 6.0,
            background_line_style={"stroke_color": p["cable_idle"], "stroke_opacity": 0.45},
            axis_config={"stroke_color": p["text_muted"]},
        )
        v1 = Arrow(plane.c2p(0, 0), plane.c2p(1.5, 1.0), buff=0, color=p["accent_primary"], stroke_width=5)
        v2 = Arrow(plane.c2p(1.5, 1.0), plane.c2p(2.5, 2.2), buff=0, color=p["accent_secondary"], stroke_width=5)
        v_sum = Arrow(plane.c2p(0, 0), plane.c2p(2.5, 2.2), buff=0, color=p["accent_warning"], stroke_width=5)

        label = Text("Suma Vectorial", font=p["font_sans"], color=p["text_primary"]).scale(
            0.52 if vertical else 0.75
        )
        label.to_edge(UP, buff=0.5)

        self.play(Create(plane), FadeIn(label), run_time=0.8)
        self.play(GrowArrow(v1), run_time=0.6)
        self.play(GrowArrow(v2), run_time=0.6)
        self.play(GrowArrow(v_sum), run_time=0.8)
        self.wait(1.2)
'''


def render_source(class_name: str, default_theme: str) -> str:
    """Genera el código fuente Python de la escena Manim para este preset."""
    return _TEMPLATE.replace("__CLASS_NAME_TOKEN__", class_name).replace(
        "__DEFAULT_THEME_TOKEN__", default_theme
    )
