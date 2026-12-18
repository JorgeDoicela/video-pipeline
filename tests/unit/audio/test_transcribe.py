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


def test_transcribe_with_script_does_not_inject_script_as_initial_prompt(tmp_path, monkeypatch):
    import sys
    import types

    from video_pipeline.audio.transcribe import transcribe

    audio_file = tmp_path / "voice.wav"
    audio_file.write_bytes(b"RIFF0000WAVE")
    script_file = tmp_path / "guion.txt"
    script_file.write_text("Hola mundo desde el guion oficial.", encoding="utf-8")
    out_file = tmp_path / "transcript.json"

    captured_kwargs: dict[str, object] = {}

    class _FakeWord:
        def __init__(self, word: str, start: float, end: float):
            self.word = word
            self.start = start
            self.end = end
            self.probability = 0.95

    class _FakeSegment:
        def __init__(self):
            self.id = 1
            self.start = 0.0
            self.end = 1.5
            self.text = "Hola mundo desde el guion oficial"
            self.words = [
                _FakeWord("Hola", 0.0, 0.3),
                _FakeWord("mundo", 0.3, 0.6),
                _FakeWord("desde", 0.6, 0.8),
                _FakeWord("el", 0.8, 0.9),
                _FakeWord("guion", 0.9, 1.2),
                _FakeWord("oficial", 1.2, 1.5),
            ]

    class _FakeInfo:
        language = "es"
        language_probability = 0.99
        duration = 1.5

    class _FakeWhisperModel:
        def __init__(self, *args, **kwargs):
            pass

        def transcribe(self, path, **kwargs):
            captured_kwargs.update(kwargs)
            return [_FakeSegment()], _FakeInfo()

    fake_mod = types.ModuleType("faster_whisper")
    fake_mod.WhisperModel = _FakeWhisperModel  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "faster_whisper", fake_mod)

    transcribe(str(audio_file), str(out_file), script_path=script_file)
    assert "initial_prompt" not in captured_kwargs
    assert out_file.is_file()
