"""Tests de resolución dinámica de raíz y punto de entrada empaquetado (Fase 1)."""

from __future__ import annotations

from pathlib import Path

from video_pipeline.domain.runtime import REPO_ROOT, ROOT_ENV_VAR, find_repo_root


def test_repo_root_detected_dynamically() -> None:
    assert (REPO_ROOT / "pyproject.toml").is_file()
    assert (REPO_ROOT / "templates").is_dir()
    assert (REPO_ROOT / "assets").is_dir()


def test_find_repo_root_works_with_arbitrary_folder_name(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv(ROOT_ENV_VAR, raising=False)
    renamed_repo = tmp_path / "cualquier-otro-nombre-de-carpeta"
    nested_module = renamed_repo / "src" / "video_pipeline" / "domain" / "runtime.py"
    (renamed_repo / "templates").mkdir(parents=True)
    nested_module.parent.mkdir(parents=True)
    (renamed_repo / "pyproject.toml").write_text("[project]\nname='demo'\n", encoding="utf-8")
    nested_module.write_text("# stub\n", encoding="utf-8")

    assert find_repo_root(start=nested_module) == renamed_repo.resolve()


def test_find_repo_root_honors_env_override(tmp_path: Path, monkeypatch) -> None:
    custom_root = tmp_path / "custom-engine-location"
    custom_root.mkdir()
    monkeypatch.setenv(ROOT_ENV_VAR, str(custom_root))

    assert find_repo_root() == custom_root.resolve()
