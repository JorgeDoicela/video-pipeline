"""Pruebas unitarias de dispatch CLI, frontera global de errores y flag --debug."""

from __future__ import annotations

import pytest

from video_pipeline.cli import app


def test_cli_debug_propagates_exceptions_from_style_and_profiles(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(app, "ensure_local_venv", lambda: None)

    with pytest.raises(FileNotFoundError):
        app.main(["--debug", "style", "proyecto-inexistente-xyz", "-d", "editorial"])

    with pytest.raises(FileNotFoundError):
        app.main(["--debug", "profiles", "show", "perfil-inexistente-xyz"])

    with pytest.raises(FileNotFoundError):
        app.main(["--debug", "export-nle", "proyecto-inexistente-xyz"])


def test_cli_check_and_render_reject_missing_project(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(app, "ensure_local_venv", lambda: None)

    with pytest.raises(SystemExit) as exc_info:
        app.main(["check", "proyecto-fantasma-123"])
    assert exc_info.value.code == 1
    assert "no existe" in capsys.readouterr().err.lower()

    with pytest.raises(SystemExit) as exc_info_r:
        app.main(["render", "proyecto-fantasma-123"])
    assert exc_info_r.value.code == 1
    assert "no existe" in capsys.readouterr().err.lower()


def test_cli_produce_exposes_device_and_allow_check_warnings_flags() -> None:
    parser = app.build_parser()
    args = parser.parse_args(
        [
            "produce",
            "-i",
            "voz.wav",
            "-p",
            "demo",
            "--device",
            "cuda",
            "--allow-check-warnings",
        ]
    )
    assert args.device == "cuda"
    assert args.allow_check_warnings is True
