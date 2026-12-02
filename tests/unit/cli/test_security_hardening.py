"""Pruebas de endurecimiento de seguridad para CSS externo, caché GenAI, logs CLI y preview-sheet."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pytest

from video_pipeline.cli.output import redact_secrets, run_with_cli_output
from video_pipeline.design.renderer import resolve_external_css_target
from video_pipeline.export.preview import build_preview_sheet_command, parse_times_argument
from video_pipeline.integrations.genai.cache import CACHE_FILENAME, lookup_cached_asset


def test_external_css_blocks_path_traversal_and_absolute_paths(tmp_path: Path) -> None:
    proj = tmp_path / "proj"
    proj.mkdir()
    html_file = proj / "index.html"

    traversal_html = '<link rel="stylesheet" href="../../escape.css" data-pipeline-css="design" />'
    with pytest.raises(ValueError, match="Path traversal"):
        resolve_external_css_target(traversal_html, html_file, "design")

    abs_target = (tmp_path / "outside.css").resolve()
    abs_html = f'<link rel="stylesheet" href="{abs_target}" data-pipeline-css="design" />'
    with pytest.raises(ValueError, match="absoluta"):
        resolve_external_css_target(abs_html, html_file, "design")


def test_genai_cache_lookup_blocks_path_traversal(tmp_path: Path) -> None:
    secret = tmp_path / "secret.env"
    secret.write_text("GEMINI_API_KEY=AIzaSuperSecret000000000000000000", encoding="utf-8")
    cache_dir = tmp_path / "assets" / "images"
    cache_dir.mkdir(parents=True)
    (cache_dir / CACHE_FILENAME).write_text(
        json.dumps({"deadbeef": {"kind": "image", "model": "x", "path": "../../secret.env"}}),
        encoding="utf-8",
    )

    assert lookup_cached_asset(cache_dir, "deadbeef") is None
    dest = tmp_path / "copied.env"
    assert lookup_cached_asset(cache_dir, "deadbeef", requested_output=dest) is None
    assert not dest.exists()


def test_cli_output_redacts_api_keys_bearer_and_query_tokens(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    proj = tmp_path / "sec_proj"
    proj.mkdir()

    leaked_key = "AIzaSyFakeSecretKey1234567890ABCDEFG"
    leaked_bearer = "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.fake"

    def leaky_handler(_args: argparse.Namespace) -> None:
        print(f"Authorization: {leaked_bearer}")
        raise RuntimeError(f"Request failed: https://api.example.com?key={leaked_key}")

    args = argparse.Namespace(subcommand="genai", project=str(proj))
    rc = run_with_cli_output(leaky_handler, args, json_mode=True)
    assert rc == 1

    out = capsys.readouterr().out
    assert leaked_key not in out
    assert "eyJhbGci" not in out
    assert "[REDACTED" in out

    data = json.loads(out)
    log_text = Path(data["log"]).read_text(encoding="utf-8")
    assert leaked_key not in log_text
    assert "eyJhbGci" not in log_text
    assert redact_secrets(f"token={leaked_key}")


def test_preview_sheet_rejects_nan_and_inf_timestamps(tmp_path: Path) -> None:
    for bad in ("nan", "inf", "-inf", "1,nan,3"):
        with pytest.raises(ValueError):
            parse_times_argument(bad)

    with pytest.raises(ValueError):
        build_preview_sheet_command(
            "ffmpeg", tmp_path / "v.mp4", tmp_path / "o.jpg", [float("nan")]
        )


def test_preview_sheet_enforces_resource_dos_bounds(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        build_preview_sheet_command("ffmpeg", tmp_path / "v.mp4", tmp_path / "o.jpg", [0.1] * 100)
    with pytest.raises(ValueError):
        build_preview_sheet_command(
            "ffmpeg", tmp_path / "v.mp4", tmp_path / "o.jpg", [0.1], cols=50
        )
    with pytest.raises(ValueError):
        build_preview_sheet_command(
            "ffmpeg", tmp_path / "v.mp4", tmp_path / "o.jpg", [0.1], width=99999
        )


def test_redact_secrets_covers_env_headers_and_basic_auth_urls() -> None:
    sample = (
        "GEMINI_API_KEY=secret123 x-goog-api-key: goog456 "
        "https://admin:superpass@proxy.internal/api"
    )
    redacted = redact_secrets(sample)
    assert "secret123" not in redacted
    assert "goog456" not in redacted
    assert "superpass" not in redacted
