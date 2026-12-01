"""Pruebas unitarias de seguridad, portabilidad Windows y prevención de regresiones."""

from __future__ import annotations

import subprocess
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from video_pipeline.audio.silence import detect_silence
from video_pipeline.captions.sync import generate_html_and_gsap, inject_into_html
from video_pipeline.design.facade import apply_style_to_project
from video_pipeline.domain.paths import (
    find_asset_in_cascade,
    infer_workspace_root_from_project,
    resolve_asset_search_dirs,
    sanitize_slug,
)
from video_pipeline.domain.profiles import ChannelProfile, resolve_profile_path, save_profile
from video_pipeline.domain.runtime import resolve_project_dir
from video_pipeline.integrations.assets.icons import normalize_iconify_svg


def test_path_traversal_blocked_in_domain_resolvers(tmp_path: Path) -> None:
    secret = tmp_path / "secret.json"
    secret.write_text('{"secret": true}', encoding="utf-8")

    projects_root = tmp_path / "repo"
    (projects_root / "projects").mkdir(parents=True)
    resolved = resolve_project_dir("../../secret.json", base_dir=projects_root)
    assert resolved != secret

    profiles_dir = tmp_path / "profiles"
    profiles_dir.mkdir()
    with pytest.raises(FileNotFoundError):
        resolve_profile_path("../secret", profiles_dir=profiles_dir)

    with pytest.raises(ValueError, match="Tipo de asset inválido"):
        resolve_asset_search_dirs("../etc")

    assert find_asset_in_cascade("icons", "../secret.json", base_dir=tmp_path) is None
    assert find_asset_in_cascade("icons", str(secret), base_dir=tmp_path) is None

    evil_profile = ChannelProfile(slug="../../evil", name="Evil")
    saved = save_profile(evil_profile, profiles_dir=profiles_dir)
    assert saved.parent.resolve() == profiles_dir.resolve()
    assert saved.name == "evil.json"


def test_sanitize_slug_handles_accents_and_windows_reserved_names() -> None:
    assert sanitize_slug("Introducción Técnica") == "introduccion-tecnica"
    assert sanitize_slug("CON") == "_con"
    assert sanitize_slug("nul") == "_nul"
    assert sanitize_slug("COM1") == "_com1"


def test_infer_workspace_root_verifies_channel_hierarchy(tmp_path: Path) -> None:
    moved_proj = tmp_path / "otros" / "mi-video"
    moved_proj.mkdir(parents=True)
    # Aunque el proyecto declare channel="clientes/acme", su ruta no coincide -> no asciende ciegamente
    assert infer_workspace_root_from_project(moved_proj, "clientes/acme") == moved_proj.parent


def test_normalize_iconify_svg_sanitizes_scripts_and_preserves_inner_rect() -> None:
    malicious = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" '
        'onclick="alert(1)"><script>alert(1)</script><rect width="10" height="8" onload="x()"/></svg>'
    )
    cleaned = normalize_iconify_svg(malicious)
    assert "<script" not in cleaned.lower()
    assert "onclick" not in cleaned.lower()
    assert "onload" not in cleaned.lower()
    assert 'width="10"' in cleaned
    assert 'width="24"' not in cleaned


def test_apply_style_to_project_refuses_to_overwrite_corrupt_package_json(tmp_path: Path) -> None:
    proj = tmp_path / "broken_pkg"
    proj.mkdir()
    (proj / "index.html").write_text(
        '<html><head><style></style></head><body><div id="root" data-composition-id="main"></div></body></html>',
        encoding="utf-8",
    )
    pkg = proj / "package.json"
    pkg.write_text("{corrupt json", encoding="utf-8")

    with pytest.raises(ValueError, match="JSON inválido"):
        apply_style_to_project(proj, design_slug="editorial")
    assert pkg.read_text(encoding="utf-8") == "{corrupt json"


def test_detect_silence_handles_negative_start_and_trailing_open_silence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_stderr = (
        "[silencedetect @ 0x1] silence_start: -0.001\n"
        "[silencedetect @ 0x1] silence_end: 0.85 | silence_duration: 0.851\n"
        "[silencedetect @ 0x1] silence_start: 4.2e+00\n"
    )
    fake_proc = MagicMock(stderr=fake_stderr)
    monkeypatch.setattr("video_pipeline.audio.silence._resolve_media_bin", lambda _: "ffmpeg")
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: fake_proc)

    intervals = detect_silence("dummy.wav", total_duration=5.5)
    assert intervals == [(0.0, 0.85), (4.2, 5.5)]


def test_captions_never_overlap_and_inject_fails_without_anchors(tmp_path: Path) -> None:
    groups = [
        [{"word": "Uno", "start": 1.000, "end": 1.005}],
        [{"word": "Dos", "start": 1.010, "end": 1.500}],
    ]
    _, gsap_code = generate_html_and_gsap(groups)
    assert 'tl.set("#cw_0_0", { className: "word active" }, 1.000);' in gsap_code
    assert 'tl.set("#cg_0", { opacity: 0, display: "none" }, 1.010);' in gsap_code

    bad_html = tmp_path / "no_anchors.html"
    bad_html.write_text("<html><body><p>hola</p></body></html>", encoding="utf-8")
    with pytest.raises(ValueError, match="punto de inserción"):
        inject_into_html(bad_html, "<div>cap</div>", "// gsap")
