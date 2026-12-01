"""Escena Manim generada por video-pipeline (preset: math_proof)."""

import math

from manim import *

from video_pipeline.integrations.manim import (
    apply_pipeline_background,
    build_scene_header,
    get_pipeline_palette,
    is_vertical_aspect,
)


class DemoSineWaveScene(Scene):
    def construct(self):
        p = get_pipeline_palette("dark_violet")
        vertical = is_vertical_aspect()
        apply_pipeline_background(self, p)

        header = build_scene_header(
            "FUNCIONES TRIGONOMÉTRICAS",
            "f(x) = sin(x) -> cos(x)",
            p,
            vertical=vertical,
        )

        axes = Axes(
            x_range=[-4, 4, 1],
            y_range=[-2, 2, 1],
            x_length=3.8 if vertical else 9.0,
            y_length=3.6 if vertical else 4.5,
            axis_config={"color": p["text_muted"], "include_tip": True},
        )
        axes.shift(DOWN * (0.45 if vertical else 0.55))
        curve_a = axes.plot(lambda x: math.sin(x), color=p["accent_primary"], stroke_width=5)
        curve_b = axes.plot(lambda x: math.cos(x), color=p["accent_secondary"], stroke_width=5)
        area = axes.get_area(curve_a, x_range=[0, math.pi], color=p["accent_primary"], opacity=0.25)

        self.play(FadeIn(header, shift=DOWN * 0.2), Create(axes), run_time=0.8)
        self.play(Create(curve_a), run_time=1.0)
        self.play(FadeIn(area), run_time=0.6)
        self.play(Transform(curve_a, curve_b), FadeOut(area), run_time=1.0)
        self.wait(1.0)
