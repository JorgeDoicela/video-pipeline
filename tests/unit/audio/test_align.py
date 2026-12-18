"""Pruebas unitarias para la alineación determinista de transcripciones contra guion (--script)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from video_pipeline.audio.align import align_transcript_to_script, load_script_text


def test_load_script_text_supports_txt_and_turns_json(tmp_path: Path):
    txt_file = tmp_path / "guion.txt"
    txt_file.write_text("Hola,\n  ¿cómo   estás?\n", encoding="utf-8")
    assert load_script_text(txt_file) == "Hola, ¿cómo estás?"

    turns_file = tmp_path / "turns.json"
    turns_file.write_text(
        json.dumps(
            [
                {"speaker": "Cliente", "text": "Oye, ¿dónde comemos hoy?"},
                {"speaker": "Narrador", "text": "¡En Asadero La Granjita!"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    assert load_script_text(turns_file) == "Oye, ¿dónde comemos hoy? ¡En Asadero La Granjita!"

    obj_file = tmp_path / "obj.json"
    obj_file.write_text(json.dumps({"text": "Ven tal como eres."}), encoding="utf-8")
    assert load_script_text(obj_file) == "Ven tal como eres."

    with pytest.raises(FileNotFoundError):
        load_script_text(tmp_path / "inexistente.txt")


def test_align_transcript_fixes_prices_accents_and_merged_tokens():
    sample = {
        "segments": [
            {
                "id": 1,
                "start": 0.0,
                "end": 3.4,
                "text": "Oye,donde comemos en Guamani?",
                "words": [
                    {"word": "Oye", "start": 0.0, "end": 0.25, "probability": 0.8},
                    {"word": ",donde", "start": 0.25, "end": 0.8, "probability": 0.7},
                    {"word": "comemos", "start": 0.8, "end": 1.3, "probability": 0.9},
                    {"word": "en", "start": 1.3, "end": 1.5, "probability": 0.95},
                    {"word": "Guamani?", "start": 1.5, "end": 2.1, "probability": 0.85},
                ],
            },
            {
                "id": 2,
                "start": 2.2,
                "end": 5.5,
                "text": "Medio a 750 o cuarto desde 13,75,obicitanos.",
                "words": [
                    {"word": "Medio", "start": 2.2, "end": 2.5, "probability": 0.9},
                    {"word": "a", "start": 2.5, "end": 2.7, "probability": 0.95},
                    {"word": "750", "start": 2.7, "end": 3.1, "probability": 0.8},
                    {"word": "o", "start": 3.1, "end": 3.3, "probability": 0.9},
                    {"word": "cuarto", "start": 3.3, "end": 3.7, "probability": 0.9},
                    {"word": "desde", "start": 3.7, "end": 4.0, "probability": 0.9},
                    {"word": "13", "start": 4.0, "end": 4.3, "probability": 0.5},
                    {"word": ",75", "start": 4.3, "end": 4.7, "probability": 0.7},
                    {"word": ",obicitanos.", "start": 4.7, "end": 5.5, "probability": 0.5},
                ],
            },
        ]
    }
    script = "Oye, ¿dónde comemos en Guamaní? Medio a $7.50 o cuarto desde $3.75, o visítanos."

    aligned = align_transcript_to_script(sample, script)
    all_words = [w for seg in aligned["segments"] for w in seg["words"]]
    tokens = [w["word"] for w in all_words]

    assert tokens == [
        "Oye,",
        "¿dónde",
        "comemos",
        "en",
        "Guamaní?",
        "Medio",
        "a",
        "$7.50",
        "o",
        "cuarto",
        "desde",
        "$3.75,",
        "o",
        "visítanos.",
    ]

    # Verificar monotonicidad temporal estricta
    prev_end = 0.0
    for w in all_words:
        assert w["start"] >= prev_end
        assert w["end"] >= w["start"]
        prev_end = w["end"]

    # Verificar que "$3.75," absorbió el intervalo completo de "13" + ",75" (4.0 -> 4.7)
    price_375 = next(w for w in all_words if w["word"] == "$3.75,")
    assert price_375["start"] == pytest.approx(4.0)
    assert price_375["end"] == pytest.approx(4.7)

    # Verificar que ",obicitanos." (4.7 -> 5.5) se dividió en "o" + "visítanos."
    assert all_words[-2]["word"] == "o"
    assert all_words[-1]["word"] == "visítanos."
    assert all_words[-2]["start"] == pytest.approx(4.7)
    assert all_words[-1]["end"] == pytest.approx(5.5)
    assert (
        all_words[-1]["end"] - all_words[-1]["start"]
        > all_words[-2]["end"] - all_words[-2]["start"]
    )


def test_align_transcript_handles_split_merged_words_and_preserves_segments():
    sample = {
        "segments": [
            {
                "id": 1,
                "start": 0.0,
                "end": 2.4,
                "text": "Te esperamos este domingo,vental como eres.",
                "words": [
                    {"word": "Te", "start": 0.0, "end": 0.2, "probability": 0.9},
                    {"word": "esperamos", "start": 0.2, "end": 0.7, "probability": 0.95},
                    {"word": "este", "start": 0.7, "end": 0.9, "probability": 0.9},
                    {"word": "domingo", "start": 0.9, "end": 1.3, "probability": 0.95},
                    {"word": ",vental", "start": 1.3, "end": 1.8, "probability": 0.5},
                    {"word": "como", "start": 1.8, "end": 2.1, "probability": 0.9},
                    {"word": "eres.", "start": 2.1, "end": 2.4, "probability": 0.95},
                ],
            }
        ]
    }
    aligned = align_transcript_to_script(sample, "Te esperamos este domingo. Ven tal como eres.")
    assert len(aligned["segments"]) == 1
    assert aligned["segments"][0]["text"] == "Te esperamos este domingo. Ven tal como eres."
    words = [w["word"] for w in aligned["segments"][0]["words"]]
    assert words == ["Te", "esperamos", "este", "domingo.", "Ven", "tal", "como", "eres."]


def test_align_transcript_distributes_leading_insert_from_zero():
    """Si Whisper omite el bloque inicial (t_first > 0), las palabras previas del guion se distribuyen en [0.0, t_first]."""
    sample = {
        "segments": [
            {
                "id": 1,
                "start": 6.0,
                "end": 8.0,
                "text": "final del video",
                "words": [
                    {"word": "final", "start": 6.0, "end": 6.6, "probability": 0.9},
                    {"word": "del", "start": 6.6, "end": 7.0, "probability": 0.9},
                    {"word": "video", "start": 7.0, "end": 8.0, "probability": 0.95},
                ],
            }
        ]
    }
    aligned = align_transcript_to_script(sample, "Hola mundo, este es el final del video")
    words = [w for seg in aligned["segments"] for w in seg["words"]]
    assert words[0]["word"] == "Hola"
    assert words[0]["start"] == pytest.approx(0.0)
    assert words[0]["end"] > 0.0
    # Ninguna palabra inicial debe quedar colapsada a duración 0 en t=6.0
    for w in words[:5]:
        assert w["end"] > w["start"]
    assert words[5]["word"] == "final"
    assert words[5]["start"] == pytest.approx(6.0)
