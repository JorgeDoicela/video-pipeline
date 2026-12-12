"""Pruebas unitarias para los esquemas declarativos de los 30 componentes y CLI `catalog`."""

from __future__ import annotations

import json

import pytest

from video_pipeline.cli.app import main
from video_pipeline.scenes.components import COMPONENT_REGISTRY
from video_pipeline.scenes.schemas import (
    COMPONENT_SCHEMAS,
    describe_components,
    get_component_schema,
    list_component_summaries,
)


def test_every_registered_component_has_a_schema() -> None:
    assert set(COMPONENT_SCHEMAS.keys()) == set(COMPONENT_REGISTRY.keys())
    assert len(COMPONENT_SCHEMAS) == 37


def test_schema_examples_only_use_declared_props() -> None:
    for name, schema in COMPONENT_SCHEMAS.items():
        unknown = set(schema.example.keys()) - schema.allowed_prop_names
        assert not unknown, f"Ejemplo de '{name}' usa props no declarados: {unknown}"


def test_all_30_schema_examples_render_cleanly() -> None:
    for name, schema in COMPONENT_SCHEMAS.items():
        renderer = COMPONENT_REGISTRY[name]
        html_out, gsap_out = renderer(f"sc_{name}", dict(schema.example), 0.0, 2.0)
        assert isinstance(html_out, str) and html_out.strip()
        assert isinstance(gsap_out, str)


def test_describe_components_and_unknown_suggestion() -> None:
    details = describe_components(["scene_3d", "infinite_canvas"])
    assert [d["name"] for d in details] == ["scene_3d", "infinite_canvas"]
    assert all("props" in d and "example" in d for d in details)

    with pytest.raises(ValueError, match="scene_3d"):
        get_component_schema("scene_3")


def test_list_component_summaries_is_compact() -> None:
    summaries = list_component_summaries()
    assert len(summaries) == 37
    payload = json.dumps(summaries, ensure_ascii=False, separators=(",", ":"))
    assert len(payload) < 6400


def test_cli_catalog_and_describe_json(capsys: pytest.CaptureFixture[str]) -> None:
    main(["catalog", "--json"])
    out = capsys.readouterr().out
    data = json.loads(out)
    assert len(data["components"]) == 37
    assert "iris_wipe" in data["transitions"]
    assert "flash_cut" in data["transitions"]
    assert "full_bleed" in data["presentations"]
    assert "counter_hud" in data["overlay_types"]
    assert "explainer_scenes_9_16" in data["templates"]
    assert "dark_violet" in data["styles"]

    main(["catalog", "describe", "keyboard_type", "--json"])
    out_desc = capsys.readouterr().out
    desc_data = json.loads(out_desc)
    assert len(desc_data["components"]) == 1
    assert desc_data["components"][0]["name"] == "keyboard_type"
    prop_names = {p["name"] for p in desc_data["components"][0]["props"]}
    assert {"typed_text", "active_keys", "suggestions"} <= prop_names
