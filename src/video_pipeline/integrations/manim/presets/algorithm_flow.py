"""Preset Manim `algorithm_flow`: Grafo de nodos con paquete de datos animado recorriendo el flujo paso a paso."""

from __future__ import annotations

DESCRIPTION = "Grafo de nodos con paquete de datos animado recorriendo el flujo paso a paso."

_TEMPLATE = r'''"""Escena Manim generada por video-pipeline (preset: algorithm_flow)."""

from manim import *

from video_pipeline.integrations.manim import apply_pipeline_background, get_pipeline_palette, is_vertical_aspect


class __CLASS_NAME_TOKEN__(Scene):
    def construct(self):
        p = get_pipeline_palette("__DEFAULT_THEME_TOKEN__")
        vertical = is_vertical_aspect()
        apply_pipeline_background(self, p)

        title = Text("Flujo de Datos", font=p["font_sans"], color=p["text_primary"]).scale(
            0.55 if vertical else 0.85
        )
        title.to_edge(UP, buff=0.55)

        labels = ["Entrada", "Proceso", "Salida"]
        colors = [p["accent_primary"], p["accent_secondary"], p["accent_tertiary"]]
        box_w = 3.2 if vertical else 2.8
        box_h = 1.1 if vertical else 1.25
        nodes = VGroup()
        for label, color in zip(labels, colors, strict=True):
            box = RoundedRectangle(
                corner_radius=0.18,
                width=box_w,
                height=box_h,
                stroke_color=color,
                stroke_width=3,
                fill_color=p["surface"],
                fill_opacity=0.95,
            )
            txt = Text(label, font=p["font_sans"], color=p["text_primary"]).scale(0.42)
            nodes.add(VGroup(box, txt))

        if vertical:
            nodes.arrange(DOWN, buff=0.65).shift(DOWN * 0.25)
            arrows = VGroup(
                Arrow(nodes[0].get_bottom(), nodes[1].get_top(), buff=0.1, color=p["accent_primary"]),
                Arrow(nodes[1].get_bottom(), nodes[2].get_top(), buff=0.1, color=p["accent_secondary"]),
            )
        else:
            nodes.arrange(RIGHT, buff=0.9)
            arrows = VGroup(
                Arrow(nodes[0].get_right(), nodes[1].get_left(), buff=0.12, color=p["accent_primary"]),
                Arrow(nodes[1].get_right(), nodes[2].get_left(), buff=0.12, color=p["accent_secondary"]),
            )

        self.play(FadeIn(title, shift=DOWN * 0.2), run_time=0.5)
        self.play(LaggedStart(*[FadeIn(n, shift=UP * 0.25) for n in nodes], lag_ratio=0.25), run_time=1.0)
        self.play(LaggedStart(*[GrowArrow(a) for a in arrows], lag_ratio=0.3), run_time=0.8)
        self.play(Indicate(nodes[1][0], color=p["accent_secondary"]), run_time=0.7)
        self.wait(1.0)
'''


def render_source(class_name: str, default_theme: str) -> str:
    """Genera el código fuente Python de la escena Manim para este preset."""
    return _TEMPLATE.replace("__CLASS_NAME_TOKEN__", class_name).replace(
        "__DEFAULT_THEME_TOKEN__", default_theme
    )
