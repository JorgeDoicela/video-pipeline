"""Pruebas unitarias para salida compacta CLI (`--json` / `--quiet`) y logs en `.logs/`."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pytest

from video_pipeline.cli.app import main
from video_pipeline.cli.output import run_with_cli_output, strip_ansi


def test_strip_ansi_removes_escape_codes() -> None:
    assert strip_ansi("\x1b[32mCheck passed\x1b[0m") == "Check passed"


def test_json_mode_captures_verbose_stdout_and_writes_project_log(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    proj = tmp_path / "demo"
    proj.mkdir()

    def noisy_handler(_args: argparse.Namespace) -> None:
        print("[Exec] pnpm exec hyperframes check")
        for i in range(25):
            print(f"craft {i + 1}/25")
        print("\x1b[32mCheck passed: 0 errors, 0 warnings\x1b[0m")

    args = argparse.Namespace(subcommand="check", project=str(proj))
    rc = run_with_cli_output(noisy_handler, args, json_mode=True)
    assert rc == 0

    out = capsys.readouterr().out.strip()
    data = json.loads(out)
    assert data["ok"] is True
    assert data["command"] == "check"
    assert data["summary"] == "Check passed: 0 errors, 0 warnings"
    log_file = Path(data["log"])
    assert log_file.is_file()
    assert "craft 25/25" in log_file.read_text(encoding="utf-8")


def test_json_mode_formats_errors_with_tail(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    proj = tmp_path / "broken"
    proj.mkdir()

    def failing_handler(_args: argparse.Namespace) -> None:
        print("step 1 ok")
        print("step 2 failed: missing asset")
        raise RuntimeError("Render aborted")

    args = argparse.Namespace(subcommand="render", project=str(proj))
    rc = run_with_cli_output(failing_handler, args, json_mode=True)
    assert rc == 1

    data = json.loads(capsys.readouterr().out.strip())
    assert data["ok"] is False
    assert data["command"] == "render"
    assert "Render aborted" in data["error"]
    assert any("missing asset" in line for line in data["tail"])


def test_global_json_flag_works_with_storyboard_validate(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    proj = tmp_path / "sb_ok"
    proj.mkdir()
    (proj / "storyboard.json").write_text(
        json.dumps(
            {
                "title": "OK",
                "duration": 4.0,
                "scenes": [
                    {
                        "id": "s1",
                        "start": 0.0,
                        "end": 4.0,
                        "headline": "Hola",
                        "component": "stat_callout",
                        "props": {"value": "100%"},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    main(["--json", "storyboard", str(proj), "--validate"])
    data = json.loads(capsys.readouterr().out.strip())
    assert data["ok"] is True
    assert data["command"] == "storyboard"
    assert "Storyboard válido" in data["summary"]
