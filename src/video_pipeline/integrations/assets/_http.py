"""Utilidades HTTP y saneamiento de slugs compartidas por fetchers de assets."""

from __future__ import annotations

import urllib.parse
import urllib.request

from video_pipeline.domain.paths import sanitize_slug

USER_AGENT = "video-pipeline-asset-fetcher/1.0 (local-deterministic-studio)"
_ALLOWED_SCHEMES = {"http", "https"}


def _sanitize_slug(raw: str) -> str:
    return sanitize_slug(raw, label="identificador de asset")


def _validate_http_url(url: str) -> None:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme.lower() not in _ALLOWED_SCHEMES or not parsed.netloc:
        raise ValueError(f"Esquema de URL no permitido (solo http/https con host válido): '{url}'")


def _http_get_bytes(
    url: str,
    timeout: float = 15.0,
    *,
    headers: dict[str, str] | None = None,
) -> bytes:
    _validate_http_url(url)
    req_headers = {"User-Agent": USER_AGENT}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
        return resp.read()
