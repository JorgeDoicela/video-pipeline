"""Utilidades HTTP y saneamiento de slugs compartidas por fetchers de assets."""

from __future__ import annotations

import urllib.parse
import urllib.request

from video_pipeline.domain.paths import sanitize_slug

USER_AGENT = "video-pipeline-asset-fetcher/1.0 (local-deterministic-studio)"
_ALLOWED_SCHEMES = {"http", "https"}
DEFAULT_MAX_BYTES = 50 * 1024 * 1024  # 50 MiB


def _sanitize_slug(raw: str) -> str:
    return sanitize_slug(raw, label="identificador de asset")


def _validate_http_url(url: str) -> None:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme.lower() not in _ALLOWED_SCHEMES or not parsed.netloc:
        raise ValueError(f"Esquema de URL no permitido (solo http/https con host válido): '{url}'")


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Valida el esquema de cada salto 30x para impedir redirecciones a file:// u otros protocolos."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _validate_http_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _http_get_bytes(
    url: str,
    timeout: float = 15.0,
    *,
    headers: dict[str, str] | None = None,
    max_bytes: int = DEFAULT_MAX_BYTES,
) -> bytes:
    _validate_http_url(url)
    req_headers = {"User-Agent": USER_AGENT}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    opener = urllib.request.build_opener(_SafeRedirectHandler())
    chunks: list[bytes] = []
    total = 0
    with opener.open(req, timeout=timeout) as resp:  # noqa: S310
        while True:
            chunk = resp.read(65536)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise ValueError(
                    f"La descarga desde '{url}' excede el límite máximo permitido ({max_bytes} bytes)."
                )
            chunks.append(chunk)
    return b"".join(chunks)
