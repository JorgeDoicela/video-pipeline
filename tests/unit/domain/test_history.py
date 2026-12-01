"""Pruebas de registro append-only, filtrado y ordenamiento del historial catalog.jsonl."""

import json

from video_pipeline.domain.history import load_history, record_history_event
from video_pipeline.pipeline.scaffold import create_project


def test_create_project_with_profile_channel_external_workspace_and_history(tmp_path):
    external_ws = tmp_path / "video-studio"
    proj_path = create_project(
        name="Arquitectura Redis",
        profile="tech_short",
        channel="clientes/acme",
        output_dir=external_ws,
        dated=True,
        title="Redis en Producción",
        overrides={"accent_primary": "#34d399"},
    )

    assert proj_path.parent == external_ws / "clientes" / "acme"
    assert proj_path.name.endswith("_arquitectura-redis")

    pkg = json.loads((proj_path / "package.json").read_text(encoding="utf-8"))
    assert pkg["videoProject"]["channel"] == "clientes/acme"
    assert pkg["videoProject"]["profile"] == "tech_short"
    assert pkg["videoDesign"]["design"] == "cinematic"
    assert pkg["videoDesign"]["overrides"]["accent_primary"] == "#34d399"

    sb = json.loads((proj_path / "storyboard.json").read_text(encoding="utf-8"))
    assert sb["category"] == "TECNOLOGIA"

    # Historial registrado automáticamente en <workspace>/catalog.jsonl
    records = load_history(external_ws)
    assert len(records) == 1
    assert records[0]["action"] == "scaffold"
    assert records[0]["channel"] == "clientes/acme"
    assert records[0]["profile"] == "tech_short"


def test_history_filtering_and_ordering(tmp_path):
    p1 = tmp_path / "tech" / "vid-1"
    p2 = tmp_path / "editorial" / "vid-2"
    p1.mkdir(parents=True)
    p2.mkdir(parents=True)

    record_history_event(
        tmp_path,
        action="scaffold",
        project_slug="vid-1",
        project_dir=p1,
        channel="tech",
        profile="tech_short",
    )
    record_history_event(
        tmp_path,
        action="produce",
        project_slug="vid-2",
        project_dir=p2,
        channel="editorial",
        profile="editorial_essay",
        duration=42.5,
    )

    all_recs = load_history(tmp_path)
    assert [r["project"] for r in all_recs] == ["vid-2", "vid-1"]
    assert len(load_history(tmp_path, channel="tech")) == 1
    assert len(load_history(tmp_path, profile="editorial_essay")) == 1
    assert len(load_history(tmp_path, limit=1)) == 1
