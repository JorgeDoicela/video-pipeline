"""Descarga de audio CC0, importación local y normalización WAV vía FFmpeg."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import urllib.parse
from pathlib import Path

from video_pipeline.domain.paths import resolve_asset_write_dir
from video_pipeline.domain.runtime import REPO_ROOT as _REPO_ROOT
from video_pipeline.integrations.assets import _http
from video_pipeline.integrations.assets._http import _sanitize_slug

FREESOUND_SEARCH_URL = "https://freesound.org/apiv2/search/text/"


def build_audio_normalize_command(
    input_path: Path,
    output_path: Path,
    max_duration: float | None = None,
) -> list[str]:
    """
    Construye el comando FFmpeg determinista para convertir cualquier muestra de audio CC0
    a WAV PCM estéreo 48,000 Hz 16-bit con limitación segura de picos.
    """
    ffmpeg_bin = shutil.which("ffmpeg") or "ffmpeg"
    cmd = [
        ffmpeg_bin,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(input_path),
    ]
    if max_duration is not None:
        if max_duration <= 0:
            raise ValueError(f"max_duration debe ser positivo (recibido: {max_duration}).")
        cmd.extend(["-t", f"{max_duration:.3f}"])
    cmd.extend(
        [
            "-af",
            "alimiter=limit=0.92",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-c:a",
            "pcm_s16le",
            str(output_path),
        ]
    )
    return cmd


def _resolve_freesound_preview_url(query: str, api_key: str) -> str:
    """Consulta Freesound API v2 filtrando estrictamente por licencia Creative Commons 0 (CC0)."""
    params = urllib.parse.urlencode(
        {
            "query": query,
            "filter": 'license:"Creative Commons 0"',
            "fields": "id,name,previews,license,duration",
            "page_size": "5",
        }
    )
    url = f"{FREESOUND_SEARCH_URL}?{params}"
    raw = _http._http_get_bytes(
        url,
        timeout=15.0,
        headers={"Authorization": f"Token {api_key}"},
    ).decode("utf-8")
    payload = json.loads(raw)
    results = payload.get("results") or []
    if not results:
        raise ValueError(f"No se encontraron sonidos CC0 en Freesound para la búsqueda: '{query}'")
    previews = results[0].get("previews") or {}
    preview_url = previews.get("preview-hq-ogg") or previews.get("preview-hq-mp3")
    if not preview_url:
        raise ValueError(f"El resultado CC0 '{results[0].get('name')}' no incluye URL de preview.")
    return str(preview_url)


def fetch_audio_cc0(
    name: str,
    url: str | None = None,
    freesound_query: str | None = None,
    source_path: str | Path | None = None,
    kind: str = "sfx",
    target_dir: Path | None = None,
    max_duration: float | None = None,
    api_key: str | None = None,
    force: bool = False,
    *,
    project: str | Path | None = None,
    channel: str | None = None,
    workspace_root: str | Path | None = None,
) -> Path:
    """
    Importa o descarga un efecto de sonido o pista musical (archivo local --file, URL directa
    o Freesound API v2 CC0) y lo normaliza con FFmpeg a WAV PCM 48kHz 16-bit estéreo en
    el destino aislado (proyecto -> canal -> workspace -> assets/audio/ o assets/music/).
    """
    if kind not in {"sfx", "music"}:
        raise ValueError("El parámetro 'kind' debe ser 'sfx' o 'music'.")

    subdir = "music" if kind == "music" else "audio"
    dest_dir = target_dir or resolve_asset_write_dir(
        subdir,
        project=project,
        channel=channel,
        workspace_root=workspace_root,
        base_dir=_REPO_ROOT,
    )
    dest_dir.mkdir(parents=True, exist_ok=True)

    out_slug = _sanitize_slug(name)
    out_path = dest_dir / f"{out_slug}.wav"
    if out_path.exists() and not force:
        return out_path

    if source_path is not None:
        local_src = Path(source_path)
        if not local_src.is_file():
            raise FileNotFoundError(f"No se encontró el archivo de audio local: '{source_path}'.")
        cmd = build_audio_normalize_command(local_src, out_path, max_duration=max_duration)
        subprocess.run(cmd, check=True)
        print(f"[Assets:Audio] Importado y normalizado WAV 48kHz 16-bit ({kind}): {out_path.name}")
        return out_path

    effective_url = url
    if not effective_url:
        if not freesound_query:
            raise ValueError(
                "Debes proporcionar --file <ruta_local>, --url <url_directa_cc0> o --freesound <busqueda_cc0>."
            )
        resolved_key = api_key or os.environ.get("FREESOUND_API_KEY", "").strip()
        if not resolved_key:
            raise RuntimeError(
                "Para buscar en Freesound API v2 define la variable de entorno FREESOUND_API_KEY "
                "o utiliza --file / --url con un archivo de audio."
            )
        effective_url = _resolve_freesound_preview_url(freesound_query, resolved_key)

    raw_bytes = _http._http_get_bytes(effective_url, timeout=25.0)
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_in = Path(tmp_dir) / "download_raw.audio"
        tmp_in.write_bytes(raw_bytes)
        cmd = build_audio_normalize_command(tmp_in, out_path, max_duration=max_duration)
        subprocess.run(cmd, check=True)

    print(f"[Assets:Audio] Normalizado WAV 48kHz 16-bit ({kind}): {out_path.name}")
    return out_path
