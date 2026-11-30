"""Utilidades HTTP y saneamiento de slugs compartidas por fetchers de assets."""

from __future__ import annotations

import re
import urllib.request

USER_AGENT = "video-pipeline-asset-fetcher/1.0 (local-deterministic-studio)"


def _sanitize_slug(raw: str) -> str:
    clean = re.sub(r"[^a-zA-Z0-9_-]+", "-", raw.strip().lower()).strip("-")
    if not clean:
        raise ValueError(f"Identificador de asset inválido: '{raw}'")
    return clean


def _http_get_bytes(url: str, timeout: float = 15.0) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
        return resp.read()
