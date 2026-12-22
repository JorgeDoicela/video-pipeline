"""Pruebas unitarias para el validador estático de storyboards y `storyboard --validate`."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from video_pipeline.cli.app import main
from video_pipeline.domain.runtime import REPO_ROOT
from video_pipeline.scenes.models import SceneSpec, StoryboardSpec
from video_pipeline.scenes.validator import validate_storyboard, validate_storyboard_file


@pytest.mark.parametrize("template_name", ["explainer_scenes_9_16", "explainer_scenes_16_9"])
def test_template_storyboards_pass_validation(template_name: str) -> None:
    tpl_dir = REPO_ROOT / "templates" / template_name
    report = validate_storyboard_file(tpl_dir / "storyboard.json", project_dir=tpl_dir)
    assert report.valid, f"Errores inesperados en {template_name}: {report.errors}"


def test_validator_catches_unknown_component_and_unknown_prop_with_hints() -> None:
    spec = StoryboardSpec(
        title="Test inválido",
        duration=10.0,
        scenes=[
            SceneSpec(
                id="s1",
                start=0.0,
                end=5.0,
                headline="Escena 1",
                component="scene_3",
                props={},
            ),
            SceneSpec(
                id="s2",
                start=5.0,
                end=10.0,
                headline="Escena 2",
                component="keyboard_type",
                props={"typed_txt": "hola"},
            ),
        ],
    )
    report = validate_storyboard(spec)
    assert not report.valid
    messages = [e.message for e in report.errors]
    assert any("scene_3d" in m for m in messages)
    assert any("typed_text" in m for m in messages)


def test_validator_catches_bad_timings_duplicate_ids_and_warns_missing_sfx() -> None:
    spec = StoryboardSpec(
        title="Tiempos",
        duration=6.0,
        scenes=[
            SceneSpec(
                id="dup",
                start=2.0,
                end=1.0,
                headline="Invertido",
                component="stat_callout",
                props={"value": "10"},
                sfx="sfx_inexistente_xyz",
            ),
            SceneSpec(
                id="dup",
                start=2.0,
                end=8.0,
                headline="Duplicado",
                component="stat_callout",
                props={"value": "20"},
                sfx="whoosh",
            ),
        ],
    )
    report = validate_storyboard(spec)
    assert not report.valid
    err_fields = {e.field for e in report.errors}
    assert "end" in err_fields
    assert "id" in err_fields
    warn_fields = {w.field for w in report.warnings}
    assert "sfx" in warn_fields
    assert "end" in warn_fields


def test_cli_storyboard_validate_flag(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    proj = tmp_path / "demo"
    proj.mkdir()
    spec_path = proj / "storyboard.json"
    spec_path.write_text(
        json.dumps(
            {
                "title": "Demo",
                "duration": 5.0,
                "scenes": [
                    {
                        "id": "s1",
                        "start": 0.0,
                        "end": 5.0,
                        "headline": "Hola",
                        "component": "stat_callout",
                        "props": {"value": "42", "label": "Respuesta"},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    main(["storyboard", str(proj), "--validate"])
    out = capsys.readouterr().out
    assert "Storyboard válido" in out

    # Inyectar un prop inválido debe salir con código 1 sin crear index.html
    spec_path.write_text(
        json.dumps(
            {
                "title": "Demo",
                "duration": 5.0,
                "scenes": [
                    {
                        "id": "s1",
                        "start": 0.0,
                        "end": 5.0,
                        "headline": "Hola",
                        "component": "stat_callout",
                        "props": {"valu": "42"},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(SystemExit) as exc_info:
        main(["storyboard", str(proj), "--validate"])
    assert exc_info.value.code == 1
    assert not (proj / "index.html").exists()


def test_validator_checks_audio_src_and_unknown_root_keys(tmp_path: Path) -> None:
    proj = tmp_path / "demo_audio_src"
    proj.mkdir()
    spec_path = proj / "storyboard.json"
    spec_path.write_text(
        json.dumps(
            {
                "title": "Demo",
                "duration": 4.0,
                "audio_src": "assets/audio/no_existe.wav",
                "auido_src": "typo",
                "scenes": [
                    {
                        "id": "s1",
                        "start": 0.0,
                        "end": 4.0,
                        "headline": "Hola",
                        "component": "stat_callout",
                        "props": {"value": "10", "label": "Ok"},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    report = validate_storyboard_file(spec_path, project_dir=proj)
    assert not report.valid
    assert any(e.field == "audio_src" for e in report.errors)
    assert any(w.field == "auido_src" and "audio_src" in w.message for w in report.warnings)

    # Crear archivo válido y quitar clave desconocida -> válido sin warnings
    audio_file = proj / "assets" / "audio" / "voz.wav"
    audio_file.parent.mkdir(parents=True)
    audio_file.write_bytes(b"RIFFdemo")
    spec_path.write_text(
        json.dumps(
            {
                "title": "Demo",
                "duration": 4.0,
                "audio_src": "assets/audio/voz.wav",
                "scenes": [
                    {
                        "id": "s1",
                        "start": 0.0,
                        "end": 4.0,
                        "headline": "Hola",
                        "component": "stat_callout",
                        "props": {"value": "10", "label": "Ok"},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    ok_report = validate_storyboard_file(spec_path, project_dir=proj)
    assert ok_report.valid
    assert not ok_report.warnings
