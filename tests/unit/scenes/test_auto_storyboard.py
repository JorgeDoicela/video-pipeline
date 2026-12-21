"""Pruebas de alineación por cue_word y generación automática de storyboard desde transcript."""

import json
from pathlib import Path

import pytest

from video_pipeline.scenes import (
    SceneSpec,
    StoryboardSpec,
    align_storyboard_to_transcript,
    build_storyboard_from_transcript,
    load_storyboard,
)


def _sample_storyboard_dict() -> dict:
    return {
        "title": "Demo Explainer",
        "duration": 10.0,
        "aspect_ratio": "9:16",
        "atmosphere": "sunburst",
        "scenes": [
            {
                "id": "s1",
                "start": 0.0,
                "end": 3.5,
                "badge": "01 · ALERTA",
                "headline": "Sin acceso al servidor",
                "component": "phone_mockup",
                "transition": "snap",
                "sfx": "sub_hit",
                "sfx_volume": 0.4,
                "props": {"app": "SSH", "status": "BLOQUEADO", "detail": "Puerto 22 cerrado"},
            },
            {
                "id": "s2",
                "start": 3.5,
                "end": 7.0,
                "headline": "Mapa de red",
                "component": "network_graph",
                "transition": "zoom_in",
                "sfx": "whoosh",
                "props": {
                    "nodes": [
                        {"id": "gw", "label": "Gateway", "x": 200, "y": 200, "alert": False},
                        {"id": "db", "label": "DB", "x": 650, "y": 420, "alert": True},
                    ]
                },
            },
            {
                "id": "s3",
                "start": 7.0,
                "end": 10.0,
                "headline": "Impacto medido",
                "component": "stat_callout",
                "transition": "slide_up",
                "sfx": "pop",
                "props": {"value": "99.9%", "label": "Disponibilidad", "note": "Cero caidas"},
            },
        ],
    }


def test_align_storyboard_to_transcript_resolves_cue_words():
    sb = StoryboardSpec(
        title="Cue Test",
        duration=8.0,
        voice_polish=True,
        scenes=[
            SceneSpec(
                id="s1",
                start=0.0,
                end=4.0,
                headline="Intro",
                component="quote_focus",
            ),
            SceneSpec(
                id="s2",
                start=4.0,
                end=8.0,
                headline="Datos",
                component="bar_chart",
                cue_word="Métrica",
            ),
        ],
    )
    transcript = {
        "segments": [
            {
                "words": [
                    {"word": "Hoy", "start": 0.1},
                    {"word": "vemos", "start": 0.6},
                    {"word": "la", "start": 1.1},
                    {"word": "metrica!", "start": 2.75},
                    {"word": "final", "start": 3.5},
                ]
            }
        ]
    }
    aligned = align_storyboard_to_transcript(sb, transcript, total_duration=9.5)
    assert aligned.scenes[0].end == pytest.approx(2.75)
    assert aligned.scenes[1].start == pytest.approx(2.75)
    assert aligned.scenes[1].end == pytest.approx(9.5)
    assert aligned.duration == pytest.approx(9.5)
    assert aligned.voice_polish is True


def test_build_storyboard_from_transcript_generates_valid_spec(tmp_path: Path):
    transcript = {
        "duration": 10.5,
        "segments": [
            {"start": 0.0, "end": 3.5, "text": "Primer concepto clave del video"},
            {"start": 3.6, "end": 7.0, "text": "Segundo punto con datos reales"},
            {"start": 7.1, "end": 10.5, "text": "Conclusión práctica y cierre"},
        ],
    }
    raw_spec = build_storyboard_from_transcript(
        transcript, title="Mi Video", aspect_ratio="16:9", atmosphere="grid"
    )
    spec_path = tmp_path / "storyboard.json"
    spec_path.write_text(json.dumps(raw_spec), encoding="utf-8")

    sb = load_storyboard(spec_path)
    assert sb.title == "Mi Video"
    assert sb.aspect_ratio == "16:9"
    assert sb.atmosphere == "grid"
    assert sb.presentation == "full_bleed"
    assert sb.film_grain is True
    assert sb.voice_polish is True
    assert sb.words_per_group == 4
    assert len(sb.scenes) == 3


def test_auto_storyboard_routes_modern_agency_components_without_redundant_headlines():
    transcript = {
        "duration": 14.0,
        "segments": [
            {
                "start": 0.0,
                "end": 3.5,
                "text": "Imaginate escalar cientos de anuncios todos los días",
            },
            {"start": 3.5, "end": 7.0, "text": "Solo escribe un prompt de inteligencia artificial"},
            {"start": 7.0, "end": 10.5, "text": "Con gráficos 3D deterministas en tiempo real"},
            {"start": 10.5, "end": 14.0, "text": "Cambia por completo tu ritmo de producción"},
        ],
    }
    raw_spec = build_storyboard_from_transcript(transcript, title="Agency Auto")
    assert raw_spec["presentation"] == "full_bleed"
    comps = [s["component"] for s in raw_spec["scenes"]]
    assert comps[0] == "mosaic_tunnel"
    assert comps[1] == "chat_prompt"
    assert comps[2] == "scene_3d"
    assert raw_spec["scenes"][2]["props"]["preset"] == "rubik_burst"
    # Los componentes visuales autotitulados no duplican headline arriba
    assert raw_spec["scenes"][0]["headline"] == ""
    assert raw_spec["scenes"][1]["headline"] == ""
    assert raw_spec["scenes"][2]["headline"] == ""
