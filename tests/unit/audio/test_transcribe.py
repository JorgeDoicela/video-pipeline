"""Pruebas de reemplazos deterministas de vocabulario técnico en transcripciones."""

import pytest


def test_vocabulary_replacements_in_transcribe():
    from video_pipeline.audio.transcribe import apply_vocabulary_replacements, parse_replacements

    rep = parse_replacements(["lidis=Redis", "kubernets=Kubernetes"])
    sample = {
        "segments": [
            {
                "text": "Escalamos con lidis, y kubernets.",
                "words": [
                    {"word": "Escalamos", "start": 0.0, "end": 0.4},
                    {"word": "con", "start": 0.4, "end": 0.6},
                    {"word": "lidis,", "start": 0.6, "end": 1.0},
                    {"word": "y", "start": 1.0, "end": 1.1},
                    {"word": "kubernets.", "start": 1.1, "end": 1.6},
                ],
            }
        ]
    }
    updated = apply_vocabulary_replacements(sample, rep)
    assert updated["segments"][0]["text"] == "Escalamos con Redis, y Kubernetes."
    assert updated["segments"][0]["words"][2]["word"] == "Redis,"
    assert updated["segments"][0]["words"][4]["word"] == "Kubernetes."


def test_vocabulary_replacements_supports_multi_word_phrases():
    from video_pipeline.audio.transcribe import apply_vocabulary_replacements, parse_replacements

    rep = parse_replacements(["lo sabrás=los abras", "redstar=Red Star"])
    sample = {
        "segments": [
            {
                "text": "Aunque nunca lo sabrás en redstar.",
                "words": [
                    {"word": "Aunque", "start": 0.0, "end": 0.3},
                    {"word": "nunca", "start": 0.3, "end": 0.6},
                    {"word": "lo", "start": 0.6, "end": 0.8},
                    {"word": "sabrás", "start": 0.8, "end": 1.2},
                    {"word": "en", "start": 1.2, "end": 1.3},
                    {"word": "redstar.", "start": 1.3, "end": 1.9},
                ],
            }
        ]
    }
    updated = apply_vocabulary_replacements(sample, rep)
    assert updated["segments"][0]["text"] == "Aunque nunca los abras en Red Star."
    words = [w["word"] for w in updated["segments"][0]["words"]]
    assert words == ["Aunque", "nunca", "los", "abras", "en", "Red", "Star."]
    assert updated["segments"][0]["words"][2]["start"] == pytest.approx(0.6)
    assert updated["segments"][0]["words"][3]["end"] == pytest.approx(1.2)
    assert updated["segments"][0]["words"][5]["start"] == pytest.approx(1.3)
    assert updated["segments"][0]["words"][6]["end"] == pytest.approx(1.9)
