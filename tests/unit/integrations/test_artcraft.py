"""Pruebas unitarias multiplataforma (Windows/Linux/macOS) para la integración ArtCraft."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from video_pipeline.cli.app import main as cli_main
from video_pipeline.integrations.artcraft import (
    ARTCRAFT_APPS,
    ArtCraftExecutionError,
    build_mcp_config,
    check_artcraft_environment,
    get_artcraft_app,
    inspect_audio_with_soundcraft,
    inspect_image_with_photocraft,
    parse_engine_commands,
    probe_artcraft_app,
    process_audio_with_soundcraft,
    process_image_with_photocraft,
    render_with_effectcraft,
    resolve_artcraft_cli,
    resolve_artcraft_launcher_mcp,
    run_artcraft_cli,
)
from video_pipeline.integrations.artcraft import discovery as artcraft_discovery


def test_registry_get_known_and_unknown_app() -> None:
    spec = get_artcraft_app("EffectCraft")
    assert spec.app_id == "effectcraft"
    assert spec.cli_name == "effectcraft-cli"
    assert spec.mcp_supports_headless is True

    sound = get_artcraft_app("soundcraft")
    assert sound.mcp_supports_headless is False

    with pytest.raises(ValueError, match="desconocida"):
        get_artcraft_app("no_existe")


def test_resolve_cli_prefers_env_var(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_bin = tmp_path / "effectcraft-cli.exe"
    fake_bin.write_text("bin", encoding="utf-8")
    monkeypatch.setenv("EFFECTCRAFT_BIN", str(fake_bin))

    assert resolve_artcraft_cli("effectcraft") == str(fake_bin.resolve())


def test_resolve_cli_invalid_env_var_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EFFECTCRAFT_BIN", "/ruta/inexistente/effectcraft-cli")
    monkeypatch.setattr(artcraft_discovery.shutil, "which", lambda _name: None)

    with pytest.raises(FileNotFoundError, match="EFFECTCRAFT_BIN"):
        resolve_artcraft_cli("effectcraft")


def test_resolve_cli_windows_standard_install_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("PHOTOCRAFT_BIN", raising=False)
    monkeypatch.setenv("PROGRAMFILES", str(tmp_path))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    monkeypatch.setattr(artcraft_discovery.shutil, "which", lambda _name: None)

    exe = tmp_path / "ArtCraft" / "PhotoCraft" / "photocraft-cli.exe"
    exe.parent.mkdir(parents=True)
    exe.write_text("bin", encoding="utf-8")

    resolved = resolve_artcraft_cli("photocraft", platform="win32")
    assert resolved == str(exe.resolve())


def test_resolve_cli_linux_xdg_and_local_bin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SOUNDCRAFT_BIN", raising=False)
    monkeypatch.setenv("XDG_BIN_HOME", str(tmp_path / "xdg-bin"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg-data"))
    monkeypatch.setattr(artcraft_discovery.shutil, "which", lambda _name: None)

    exe = tmp_path / "xdg-bin" / "soundcraft-cli"
    exe.parent.mkdir(parents=True)
    exe.write_text("bin", encoding="utf-8")

    resolved = resolve_artcraft_cli("soundcraft", platform="linux")
    assert resolved == str(exe.resolve())


def test_resolve_cli_macos_app_bundle(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("EFFECTCRAFT_BIN", raising=False)
    monkeypatch.setattr(artcraft_discovery.shutil, "which", lambda _name: None)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)

    exe = tmp_path / "Applications" / "EffectCraft.app" / "Contents" / "MacOS" / "effectcraft-cli"
    exe.parent.mkdir(parents=True)
    exe.write_text("bin", encoding="utf-8")

    resolved = resolve_artcraft_cli("effectcraft", platform="darwin")
    assert resolved == str(exe.resolve())


def test_resolve_launcher_mcp_from_localappdata(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("ARTCRAFT_MCP_BIN", raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setenv("PROGRAMFILES", str(tmp_path / "pf"))
    monkeypatch.setattr(artcraft_discovery.shutil, "which", lambda _name: None)

    launcher = tmp_path / "Programs" / "ArtCraft" / "Launcher" / "craft-ai-mcp.exe"
    launcher.parent.mkdir(parents=True)
    launcher.write_text("bin", encoding="utf-8")

    assert resolve_artcraft_launcher_mcp(platform="win32") == str(launcher.resolve())


def test_check_environment_handles_installed_and_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_ec = tmp_path / "effectcraft-cli"
    fake_ec.write_text("bin", encoding="utf-8")
    monkeypatch.setenv("EFFECTCRAFT_BIN", str(fake_ec))
    monkeypatch.delenv("SOUNDCRAFT_BIN", raising=False)
    monkeypatch.setattr(artcraft_discovery.shutil, "which", lambda _name: None)
    monkeypatch.setattr(artcraft_discovery, "_candidate_cli_paths", lambda _spec, _plat: [])
    monkeypatch.setattr(artcraft_discovery, "_candidate_launcher_mcp_paths", lambda _plat: [])

    def fake_run(cmd: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(
            args=cmd, returncode=0, stdout="effectcraft-cli 0.27.0\n", stderr=""
        )

    monkeypatch.setattr(subprocess, "run", fake_run)

    report = check_artcraft_environment(apps=["effectcraft", "soundcraft"])
    assert report["ready"] is True
    assert report["ready_count"] == 1
    assert report["installed_apps"] == ["effectcraft"]
    assert report["missing_apps"] == ["soundcraft"]
    assert report["apps"]["effectcraft"]["version"] == "0.27.0"
    assert report["apps"]["soundcraft"]["available"] is False


def test_run_and_probe_artcraft_cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_sc = tmp_path / "soundcraft-cli"
    fake_sc.write_text("bin", encoding="utf-8")
    monkeypatch.setenv("SOUNDCRAFT_BIN", str(fake_sc))

    def fake_run(cmd: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        if cmd[1] == "--version":
            return subprocess.CompletedProcess(
                args=cmd, returncode=0, stdout="soundcraft-cli 0.21.0\n", stderr=""
            )
        if cmd[1] == "plugins":
            return subprocess.CompletedProcess(
                args=cmd,
                returncode=0,
                stdout="expander_gate\neq_7band\nde_esser\ncompressor\nmaximizer\n",
                stderr="",
            )
        return subprocess.CompletedProcess(
            args=cmd, returncode=2, stdout="", stderr="unknown subcommand"
        )

    monkeypatch.setattr(subprocess, "run", fake_run)

    probe = probe_artcraft_app("soundcraft")
    assert probe.ok is True
    assert probe.version == "0.21.0"
    assert probe.items_detected == 5
    assert probe.missing_capabilities == ()

    with pytest.raises(ArtCraftExecutionError, match="exit 2"):
        run_artcraft_cli("soundcraft", ["bad-cmd"])

    non_raising = run_artcraft_cli("soundcraft", ["bad-cmd"], check=False)
    assert non_raising.returncode == 2


def test_build_mcp_config_respects_headless_and_scoped_roots(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ec_bin = tmp_path / "effectcraft-cli"
    sc_bin = tmp_path / "soundcraft-cli"
    ec_bin.write_text("bin", encoding="utf-8")
    sc_bin.write_text("bin", encoding="utf-8")
    monkeypatch.setenv("EFFECTCRAFT_BIN", str(ec_bin))
    monkeypatch.setenv("SOUNDCRAFT_BIN", str(sc_bin))

    proj_dir = tmp_path / "demo-video"
    proj_dir.mkdir(parents=True)

    cfg = build_mcp_config(
        mode="apps",
        apps=["effectcraft", "soundcraft"],
        headless=True,
        project="demo-video",
        workspace_root=tmp_path,
    )

    assert set(cfg["mcpServers"]) == {"effectcraft", "soundcraft"}
    ec_args = cfg["mcpServers"]["effectcraft"]["args"]
    sc_args = cfg["mcpServers"]["soundcraft"]["args"]

    assert ec_args[:2] == ["mcp", "--headless"]
    assert "--headless" not in sc_args
    assert sc_args[0] == "mcp"
    assert "--automation-read-root" in ec_args
    assert "--automation-write-root" in ec_args
    assert str(proj_dir.resolve()) in ec_args
    assert str(proj_dir.resolve()) in sc_args


def test_build_mcp_config_unified_mode(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    launcher = tmp_path / "craft-ai-mcp"
    launcher.write_text("bin", encoding="utf-8")
    monkeypatch.setenv("ARTCRAFT_MCP_BIN", str(launcher))

    cfg = build_mcp_config(mode="unified")
    assert cfg == {
        "mcpServers": {
            "artcraft": {
                "command": str(launcher.resolve()),
                "args": ["--stdio"],
            }
        }
    }


def test_soundcraft_adapter_presets_and_cache(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sc_bin = tmp_path / "soundcraft-cli"
    sc_bin.write_text("bin", encoding="utf-8")
    monkeypatch.setenv("SOUNDCRAFT_BIN", str(sc_bin))

    src_wav = tmp_path / "voice.wav"
    src_wav.write_bytes(b"RIFFdemo")
    out_wav = tmp_path / "voice_polished.wav"

    calls: list[list[str]] = []

    def fake_run(cmd: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        if cmd[1] == "--version":
            return subprocess.CompletedProcess(
                args=cmd, returncode=0, stdout="artcraft-cli 0.25.0\n", stderr=""
            )
        calls.append(cmd)
        if cmd[1] == "info":
            return subprocess.CompletedProcess(
                args=cmd, returncode=0, stdout='{"sample_rate":48000,"channels":1}\n', stderr=""
            )
        if "--bounce" in cmd:
            target = Path(cmd[cmd.index("--bounce") + 1])
            target.write_bytes(b"RIFFbounced")
            return subprocess.CompletedProcess(
                args=cmd,
                returncode=0,
                stdout='{"lufs":-14.2,"peak_db":-1.5,"true_peak_db":-1.2}\n',
                stderr="",
            )
        Path(cmd[-1]).write_bytes(b"RIFFconverted")
        return subprocess.CompletedProcess(args=cmd, returncode=0, stdout="ok\n", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)

    info = inspect_audio_with_soundcraft(src_wav)
    assert info["sample_rate"] == 48000

    res1 = process_audio_with_soundcraft(src_wav, out_wav, preset="voice_polish")
    assert res1.cached is False
    assert out_wav.is_file()
    assert "--bounce" in calls[-1]
    assert any("track.new=" in arg for arg in calls[-1])
    assert any('"new_tracks": false' in arg for arg in calls[-1])
    assert any("de_esser" in arg for arg in calls[-1])
    assert res1.metrics == {"lufs": -14.2, "peak_db": -1.5, "true_peak_db": -1.2}

    # Segunda ejecución idéntica -> caché hit con métricas preservadas sin invocar subproceso
    call_count_before = len(calls)
    res2 = process_audio_with_soundcraft(src_wav, out_wav, preset="voice_polish")
    assert res2.cached is True
    assert res2.metrics == res1.metrics
    assert len(calls) == call_count_before


def test_effectcraft_adapter_rgba_webm_and_frame_cache(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ec_bin = tmp_path / "effectcraft-cli"
    ec_bin.write_text("bin", encoding="utf-8")
    monkeypatch.setenv("EFFECTCRAFT_BIN", str(ec_bin))

    tpl = tmp_path / "lower_third.ectemplate"
    tpl.write_text("{}", encoding="utf-8")
    out_webm = tmp_path / "overlay.webm"

    calls: list[list[str]] = []

    def fake_run(cmd: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        if cmd[1] == "--version":
            return subprocess.CompletedProcess(
                args=cmd, returncode=0, stdout="effectcraft-cli 0.27.0\n", stderr=""
            )
        calls.append(cmd)
        out_idx = cmd.index("--out") + 1
        Path(cmd[out_idx]).write_bytes(b"WEBMdata")
        return subprocess.CompletedProcess(args=cmd, returncode=0, stdout="", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)

    res1 = render_with_effectcraft(
        out_webm,
        template_path=tpl,
        template_values={"title": "Hola"},
        channels="rgba",
        quality="draft",
        fps=30,
    )
    assert res1.cached is False
    assert "--webm-codec" in calls[0]
    assert "vp9" in calls[0]
    assert "--values" in calls[0]

    res2 = render_with_effectcraft(
        out_webm,
        template_path=tpl,
        template_values={"title": "Hola"},
        channels="rgba",
        quality="draft",
        fps=30,
    )
    assert res2.cached is True
    assert len(calls) == 1

    # Frame transparente
    out_png = tmp_path / "frame.png"
    res_frame = render_with_effectcraft(
        out_png,
        demo=True,
        frame_only=True,
        channels="rgba",
        time_sec=0.5,
    )
    assert res_frame.frame_only is True
    assert "render-frame" in calls[-1]
    assert "--transparent" in calls[-1]


def test_photocraft_adapter_presets_info_and_cache(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pc_bin = tmp_path / "photocraft-cli"
    pc_bin.write_text("bin", encoding="utf-8")
    monkeypatch.setenv("PHOTOCRAFT_BIN", str(pc_bin))

    src_png = tmp_path / "thumb.png"
    src_png.write_bytes(b"\x89PNGdemo")
    out_webp = tmp_path / "thumb_pop.webp"

    calls: list[list[str]] = []

    def fake_run(cmd: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        if cmd[1] == "--version":
            return subprocess.CompletedProcess(
                args=cmd, returncode=0, stdout="artcraft-cli 0.25.0\n", stderr=""
            )
        calls.append(cmd)
        if cmd[1] == "info":
            return subprocess.CompletedProcess(
                args=cmd, returncode=0, stdout='{"width":1920,"height":1080}\n', stderr=""
            )
        out_idx = cmd.index("--out") + 1 if "--out" in cmd else len(cmd) - 1
        Path(cmd[out_idx]).write_bytes(b"WEBPdata")
        return subprocess.CompletedProcess(args=cmd, returncode=0, stdout="", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)

    info = inspect_image_with_photocraft(src_png)
    assert info["width"] == 1920

    res1 = process_image_with_photocraft(src_png, out_webp, preset="thumbnail_pop", quality=90)
    assert res1.cached is False
    assert res1.commands_count == 3
    assert "filter.sharpen.smartSharpen" in calls[-1]

    call_count_before = len(calls)
    res2 = process_image_with_photocraft(src_png, out_webp, preset="thumbnail_pop", quality=90)
    assert res2.cached is True
    assert len(calls) == call_count_before


def test_cli_artcraft_list_and_mcp_config_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cli_main(["--json", "artcraft", "list"])
    out = json.loads(capsys.readouterr().out)
    assert len(out["apps"]) == len(ARTCRAFT_APPS)

    ec_bin = tmp_path / "effectcraft-cli"
    ec_bin.write_text("bin", encoding="utf-8")
    monkeypatch.setenv("EFFECTCRAFT_BIN", str(ec_bin))

    out_file = tmp_path / "mcp.json"
    cli_main(
        [
            "--json",
            "artcraft",
            "mcp-config",
            "--app",
            "effectcraft",
            "--write",
            str(out_file),
        ]
    )
    written_payload = json.loads(capsys.readouterr().out)
    assert written_payload["ok"] is True
    assert out_file.is_file()
    saved_cfg = json.loads(out_file.read_text(encoding="utf-8"))
    assert "effectcraft" in saved_cfg["mcpServers"]


def test_mcp_config_blocks_path_traversal_and_effectcraft_validates_bounds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ec_bin = tmp_path / "effectcraft-cli"
    ec_bin.write_text("bin", encoding="utf-8")
    monkeypatch.setenv("EFFECTCRAFT_BIN", str(ec_bin))

    with pytest.raises(ValueError, match="path traversal"):
        build_mcp_config(
            mode="apps",
            apps=["effectcraft"],
            project="../fuera",
            workspace_root=tmp_path,
        )

    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not-json", encoding="utf-8")
    tpl = tmp_path / "t.ectemplate"
    tpl.write_text("{}", encoding="utf-8")

    with pytest.raises(ValueError, match="Rango temporal inválido"):
        render_with_effectcraft(tmp_path / "out.webm", demo=True, start=5.0, end=2.0)

    with pytest.raises(ValueError, match="JSON inválido"):
        render_with_effectcraft(tmp_path / "out.webm", template_path=tpl, template_values=bad_json)


def test_probe_detects_contract_drift_and_parse_engine_commands(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sc_bin = tmp_path / "soundcraft-cli"
    sc_bin.write_text("bin", encoding="utf-8")
    monkeypatch.setenv("SOUNDCRAFT_BIN", str(sc_bin))

    def fake_run(cmd: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        if cmd[1] == "--version":
            return subprocess.CompletedProcess(
                args=cmd, returncode=0, stdout="soundcraft-cli 0.99.0\n", stderr=""
            )
        return subprocess.CompletedProcess(
            args=cmd, returncode=0, stdout="eq_7band\ncompressor\n", stderr=""
        )

    monkeypatch.setattr(subprocess, "run", fake_run)
    probe = probe_artcraft_app("soundcraft")
    assert probe.ok is False
    assert "de_esser" in probe.missing_capabilities
    assert "breaking change" in (probe.error or "")

    cmds_file = tmp_path / "cmds.jsonl"
    cmds_file.write_text(
        '# comentario\n{"command":"filter.sharpen.sharpen"}\n'
        '{"id":"image.adjustments.vibrance","params":{"vibrance":10}}\n',
        encoding="utf-8",
    )
    parsed = parse_engine_commands(
        cmd_specs=['filter.sharpen.smartSharpen={"amount":50}'],
        commands_file=cmds_file,
    )
    assert parsed == [
        ("filter.sharpen.sharpen", {}),
        ("image.adjustments.vibrance", {"vibrance": 10}),
        ("filter.sharpen.smartSharpen", {"amount": 50}),
    ]
