"""Pruebas unitarias para el analizador forense de medios de referencia (`export.analyze` y CLI `analyze`)."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from video_pipeline.audio.beats import BeatAnalysis
from video_pipeline.cli.app import build_parser
from video_pipeline.export.analyze import (
    MediaProbeInfo,
    _compute_aspect_ratio,
    _parse_rate,
    analyze_reference_media,
    probe_media_info,
)
from video_pipeline.export.preview import PreviewSheetResult


def test_parse_rate_and_aspect_ratio() -> None:
    assert _parse_rate("30000/1001") == pytest.approx(29.97, abs=0.01)
    assert _parse_rate("30/1") == 30.0
    assert _parse_rate("0/0") == 0.0
    assert _compute_aspect_ratio(1920, 1080) == "16:9"
    assert _compute_aspect_ratio(576, 1024) == "9:16"
    assert _compute_aspect_ratio(0, 0) == "unknown"


def test_probe_media_info_parses_ffprobe_json(tmp_path: Path, monkeypatch) -> None:
    vid = tmp_path / "ref.mp4"
    vid.write_bytes(b"fake")

    fake_json = json.dumps(
        {
            "streams": [
                {
                    "codec_type": "video",
                    "width": 1920,
                    "height": 1080,
                    "avg_frame_rate": "30/1",
                },
                {
                    "codec_type": "audio",
                    "sample_rate": "44100",
                    "channels": 2,
                },
            ],
            "format": {"duration": "16.5"},
        }
    )

    monkeypatch.setattr(
        "video_pipeline.export.analyze.resolve_ffprobe",
        lambda _: "ffprobe",
    )
    monkeypatch.setattr(
        "video_pipeline.export.analyze.subprocess.run",
        lambda *a, **kw: SimpleNamespace(returncode=0, stdout=fake_json, stderr=""),
    )

    info = probe_media_info(vid)
    assert info.width == 1920
    assert info.height == 1080
    assert info.aspect_ratio == "16:9"
    assert info.fps == 30.0
    assert info.duration == 16.5
    assert info.has_audio is True
    assert info.sample_rate == 44100
    assert info.channels == 2


def test_analyze_reference_media_orchestrates_all_outputs(tmp_path: Path, monkeypatch) -> None:
    vid = tmp_path / "demo.mp4"
    vid.write_bytes(b"fake")
    out_dir = tmp_path / "out"

    monkeypatch.setattr(
        "video_pipeline.export.analyze.probe_media_info",
        lambda *a, **kw: MediaProbeInfo(1920, 1080, "16:9", 30.0, 20.0, True, 44100, 2),
    )

    def _fake_extract(src: Path, dst: Path, **kw) -> Path:
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(b"RIFF")
        return dst

    monkeypatch.setattr("video_pipeline.export.analyze.extract_reference_audio", _fake_extract)
    monkeypatch.setattr(
        "video_pipeline.export.analyze.analyze_audio_rhythm",
        lambda _: BeatAnalysis(
            duration=15.0,
            bpm=120.0,
            beats=(0.5, 1.0, 1.5),
            onsets=(0.5, 1.5),
            energy_curve=(),
        ),
    )

    def _fake_transcribe(inp: str, out: str, **kw) -> dict:
        data = {
            "segments": [
                {
                    "start": 0.0,
                    "end": 2.0,
                    "text": "Hola mundo",
                    "words": [{"word": "Hola"}, {"word": "mundo"}],
                }
            ]
        }
        Path(out).write_text(json.dumps(data), encoding="utf-8")
        return data

    monkeypatch.setattr("video_pipeline.export.analyze.transcribe", _fake_transcribe)

    def _fake_sheet(
        project_dir: Path,
        *,
        video_path: str | Path | None = None,
        output_path: str | Path | None = None,
        times: list[float] | None = None,
        count: int = 4,
        cols: int = 2,
        width: int = 1280,
        stamp_timestamps: bool = False,
    ) -> PreviewSheetResult:
        assert project_dir == out_dir.resolve()
        assert video_path == vid.resolve()
        assert stamp_timestamps is True
        return PreviewSheetResult(
            output_path=Path(output_path or (project_dir / "contact_sheet.jpg")),
            video_path=Path(video_path),
            times=tuple(times or (1.5, 5.0)),
            grid=f"{cols}x1",
            width=width,
        )

    monkeypatch.setattr("video_pipeline.export.analyze.generate_preview_sheet", _fake_sheet)

    res = analyze_reference_media(vid, out_dir, max_duration=15.0, count=4, cols=2)
    assert res.bpm == 120.0
    assert res.beat_count == 3
    assert res.word_count == 2
    assert res.analysis_json_path.is_file()
    saved = json.loads(res.analysis_json_path.read_text(encoding="utf-8"))
    assert saved["ok"] is True
    assert saved["probe"]["aspect_ratio"] == "16:9"
    assert saved["word_count"] == 2


def test_cli_parses_analyze_command() -> None:
    parser = build_parser()
    args = parser.parse_args(
        [
            "analyze",
            "-i",
            "ref.mp4",
            "-o",
            "out_dir",
            "--max-duration",
            "16",
            "--count",
            "8",
            "--skip-transcribe",
        ]
    )
    assert args.subcommand == "analyze"
    assert args.input == "ref.mp4"
    assert args.output_dir == "out_dir"
    assert args.max_duration == 16.0
    assert args.count == 8
    assert args.skip_transcribe is True


def test_analyze_rejects_invalid_boundary_params(tmp_path: Path) -> None:
    vid = tmp_path / "demo.mp4"
    vid.write_bytes(b"fake")
    with pytest.raises(ValueError, match="max_duration"):
        analyze_reference_media(vid, tmp_path / "out", max_duration=-2.0)
    with pytest.raises(ValueError, match="count"):
        analyze_reference_media(vid, tmp_path / "out", count=0)
    with pytest.raises(ValueError, match="cols"):
        analyze_reference_media(vid, tmp_path / "out", cols=0)
    with pytest.raises(ValueError, match="width"):
        analyze_reference_media(vid, tmp_path / "out", width=50)
