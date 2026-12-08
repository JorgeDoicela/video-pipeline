"""Cliente base, catálogo de modelos, autenticación y carga de archivos para Google Gemini API."""

from __future__ import annotations

import base64
import importlib.metadata
import mimetypes
import os
import re
import shutil
import subprocess
import tempfile
import time
import urllib.parse
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from video_pipeline.integrations.assets.audio_cc0 import build_audio_normalize_command

DEFAULT_IMAGE_MODEL = "gemini-nano-banana-2.1"


DEFAULT_VIDEO_MODEL = "gemini-omni-1.2-flash"


DEFAULT_TTS_MODEL = "gemini-3.8-flash-tts"


DEFAULT_MUSIC_MODEL = "lyria-3.5"


GENAI_MODEL_CATALOG: dict[str, dict[str, str]] = {
    "image": {
        "default": DEFAULT_IMAGE_MODEL,
        "alternatives": "gemini-3-pro-image, gemini-3.1-flash-lite-image",
        "notes": "Soporta hasta 14 imágenes de referencia y relaciones de aspecto 1:1..16:9/9:16 en 1K/2K/4K.",
    },
    "video": {
        "default": DEFAULT_VIDEO_MODEL,
        "alternatives": "gemini-omni-1.2-flash",
        "notes": "Genera 3s-15s (360p/720p/1080p/4k), transiciones entre 2 frames (3s-10s), extensiones (hasta 30s) y edición.",
    },
    "tts": {
        "default": DEFAULT_TTS_MODEL,
        "alternatives": "gemini-3.8-flash-lite-tts",
        "notes": "Voz expresiva v1beta (speech_metadata) para 1 locutor o diálogo multi-personaje.",
    },
    "music": {
        "default": DEFAULT_MUSIC_MODEL,
        "alternatives": "lyria-3.5, lyria-3-pro-preview, lyria-3-clip-preview",
        "notes": "Música instrumental o vocal en v1beta desde texto o inspirada en una imagen de referencia.",
    },
}


DEPRECATED_MODELS: set[str] = {
    "gemini-omni-1.1-flash",
    "gemini-3.1-flash-image",
    "gemini-3.1-flash-tts-preview",
    "lyria-realtime-exp",
}


IMAGE_ASPECT_RATIOS: set[str] = {
    "1:1",
    "1:4",
    "1:8",
    "2:3",
    "3:2",
    "3:4",
    "4:1",
    "4:3",
    "4:5",
    "5:4",
    "8:1",
    "9:16",
    "16:9",
    "21:9",
}


IMAGE_SIZES: set[str] = {"512", "1K", "2K", "4K"}


VIDEO_ASPECT_RATIOS: set[str] = {"16:9", "9:16"}


VIDEO_RESOLUTIONS: set[str] = {"360p", "720p", "1080p", "4k"}


MIN_OMNI_DURATION = 3


MAX_OMNI_DURATION = 15


MAX_OMNI_KEYFRAME_OR_EXTEND = 10


MAX_NANO_BANANA_REFS = 14


MAX_OMNI_REF_IMAGES = 6


MAX_OMNI_REF_VIDEOS_SHORT = 3


MAX_OMNI_REF_VIDEOS_LONG = 1


@dataclass(frozen=True)
class GenAIMediaResult:
    """Resultado estructurado de una generación multimedia con Gemini API."""

    kind: str  # "image" | "video" | "tts" | "music"
    model: str
    output_path: Path
    interaction_id: str | None
    mime_type: str | None = None
    extra_text: str | None = None


def _sanitize_slug(raw: str) -> str:
    from video_pipeline.domain.paths import sanitize_slug

    return sanitize_slug(raw, sep="_", max_length=60, fallback="genai_asset")


def resolve_gemini_api_key() -> str:
    """Obtiene GEMINI_API_KEY desde el entorno sin leer ni almacenar secretos en disco."""
    return os.environ.get("GEMINI_API_KEY", "").strip()


def require_gemini_api_key() -> str:
    """Exige que GEMINI_API_KEY esté definida en .env o en el entorno antes de llamar a la API."""
    key = resolve_gemini_api_key()
    if not key:
        raise RuntimeError(
            "GEMINI_API_KEY no está configurada.\n"
            "Opción recomendada: copia '.env.example' a '.env' en la raíz y define GEMINI_API_KEY=...\n"
            "O expórtala en tu sesión:\n"
            '  PowerShell: $env:GEMINI_API_KEY = "tu_api_key"\n'
            '  Bash      : export GEMINI_API_KEY="tu_api_key"'
        )
    return key


def strip_query_params(url: str | None) -> str:
    """Elimina parámetros de consulta de una URL antes de imprimir o registrar."""
    if not url:
        return ""
    parsed = urllib.parse.urlparse(url)
    return urllib.parse.urlunparse(parsed._replace(query=""))


def sanitize_error(err: Any) -> str:
    """Redacta claves de API, tokens OAuth, headers Bearer y URLs sensibles en mensajes de error."""
    if not err:
        return ""
    err_str = str(err)
    active_key = resolve_gemini_api_key()
    if active_key and len(active_key) >= 8:
        err_str = err_str.replace(active_key, "[REDACTED_KEY]")

    err_str = re.sub(r"AIza[0-9A-Za-z_\-]{20,}", "[REDACTED_KEY]", err_str)
    err_str = re.sub(r"AQ\.[0-9A-Za-z_\-]{16,}", "[REDACTED_KEY]", err_str)
    err_str = re.sub(r"ya29\.[0-9A-Za-z_\-]+", "[REDACTED_TOKEN]", err_str)
    err_str = re.sub(
        r"Bearer\s+[A-Za-z0-9_\-\.]+", "Bearer [REDACTED_TOKEN]", err_str, flags=re.IGNORECASE
    )
    err_str = re.sub(
        r"([?&](?:key|api_key|apiKey|access_token|auth|signature)=)[^&\s\"'<>()]+",
        r"\1[REDACTED_KEY]",
        err_str,
    )
    err_str = re.sub(r"\s+", " ", err_str).strip()
    return err_str[:497] + "..." if len(err_str) > 500 else err_str


def validate_model_name(model: str, expected_kind: str) -> str:
    """Valida que no se usen identificadores heredados o obsoletos."""
    clean = model.strip()
    if not clean:
        return GENAI_MODEL_CATALOG[expected_kind]["default"]
    lower = clean.lower()
    if lower in DEPRECATED_MODELS or any(
        prefix in lower for prefix in ("gemini-2.5", "gemini-2.0", "gemini-1.5")
    ):
        rec = GENAI_MODEL_CATALOG[expected_kind]["default"]
        raise ValueError(
            f"El modelo '{clean}' es obsoleto. Utiliza el modelo actual recomendado: '{rec}'."
        )
    return clean


def load_genai_sdk() -> tuple[Any, Any, Any]:
    """Importa el SDK oficial 'google-genai' bajo demanda (import diferido)."""
    try:
        from google import genai
        from google.genai import errors, types
    except ImportError as exc:
        raise RuntimeError(
            "El SDK opcional 'google-genai' no está instalado en este entorno.\n"
            "Instálalo solo si vas a usar generación en la nube:\n"
            '  uv pip install -e ".[dev,genai]"'
        ) from exc
    return genai, types, errors


def check_genai_environment() -> dict[str, Any]:
    """Diagnostica disponibilidad del SDK google-genai, FFmpeg y estado de GEMINI_API_KEY (sin exponerla)."""
    sdk_available = False
    sdk_version: str | None = None
    try:
        import google.genai  # noqa: F401

        sdk_available = True
        try:
            sdk_version = importlib.metadata.version("google-genai")
        except importlib.metadata.PackageNotFoundError:
            sdk_version = "installed"
    except ImportError:
        pass

    return {
        "sdk_available": sdk_available,
        "sdk_version": sdk_version,
        "api_key_configured": bool(resolve_gemini_api_key()),
        "ffmpeg_bin": shutil.which("ffmpeg"),
        "ffprobe_bin": shutil.which("ffprobe"),
        "models": {k: v["default"] for k, v in GENAI_MODEL_CATALOG.items()},
    }


def _detect_mime_type(path: Path) -> str:
    mime_map = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
        ".mp4": "video/mp4",
        ".mov": "video/quicktime",
        ".webm": "video/webm",
        ".wav": "audio/wav",
        ".mp3": "audio/mpeg",
    }
    ext = path.suffix.lower()
    if ext in mime_map:
        return mime_map[ext]
    guessed, _ = mimetypes.guess_type(str(path))
    return guessed or "application/octet-stream"


def _build_inline_image_part(image_path: str | Path) -> dict[str, str]:
    p = Path(image_path)
    if not p.is_file():
        raise FileNotFoundError(f"No se encontró la imagen de referencia: '{image_path}'.")
    raw = p.read_bytes()
    return {
        "type": "image",
        "data": base64.b64encode(raw).decode("utf-8"),
        "mime_type": _detect_mime_type(p),
    }


def _resolve_asset_output_path(
    *,
    kind_subdir: str,
    slug: str,
    default_ext: str,
    project: str | Path | None = None,
    channel: str | None = None,
    workspace_root: str | Path | None = None,
    output_path: str | Path | None = None,
) -> Path:
    if output_path is not None:
        out = Path(output_path)
    else:
        from video_pipeline.domain.paths import resolve_asset_write_dir

        out = (
            resolve_asset_write_dir(
                kind_subdir,
                project=project,
                channel=channel,
                workspace_root=workspace_root,
            )
            / f"{slug}{default_ext}"
        )
    out.parent.mkdir(parents=True, exist_ok=True)
    return out


_FILE_URI_RE = re.compile(
    r"^(?:https://generativelanguage\.googleapis\.com(?:/v1(?:beta)?)?/)?files/[a-zA-Z0-9_\-]+$"
)


def _is_file_uri(value: str) -> bool:
    if Path(value).is_file():
        return False
    return bool(_FILE_URI_RE.match(value))


def _normalize_file_uri(uri: str) -> str:
    match = re.search(r"files/([a-zA-Z0-9_\-]+)", uri)
    if match:
        return f"https://generativelanguage.googleapis.com/files/{match.group(1)}"
    return strip_query_params(uri)


def _upload_and_wait_active(
    client: Any,
    types: Any,
    media_path: str | Path,
    *,
    default_mime: str,
    strip_audio: bool = False,
    poll_interval: float = 3.0,
    max_timeout: float = 600.0,
) -> tuple[str, str]:
    """Sube un archivo multimedia vía Files API (limpiando audio si se pide) y espera ACTIVE."""
    raw_str = str(media_path).strip()
    if _is_file_uri(raw_str):
        if strip_audio:
            raise ValueError(
                "--strip-audio no puede aplicarse a un URI remoto existente; pasa un archivo local."
            )
        return _normalize_file_uri(raw_str), default_mime

    local_path = Path(raw_str)
    if not local_path.is_file():
        raise FileNotFoundError(f"No se encontró el archivo multimedia local: '{media_path}'.")

    mime_type = _detect_mime_type(local_path)
    with tempfile.TemporaryDirectory(prefix="vp_genai_up_") as tmp_dir:
        upload_src = local_path
        if strip_audio and mime_type.startswith("video/"):
            ffmpeg_bin = shutil.which("ffmpeg")
            if not ffmpeg_bin:
                raise FileNotFoundError("Se requiere 'ffmpeg' en PATH para usar --strip-audio.")
            stripped = Path(tmp_dir) / f"stripped{local_path.suffix or '.mp4'}"
            proc = subprocess.run(
                [ffmpeg_bin, "-y", "-i", str(local_path), "-c:v", "copy", "-an", str(stripped)],
                capture_output=True,
                text=True,
                check=False,
            )
            if proc.returncode != 0:
                raise RuntimeError(
                    f"FFmpeg falló al quitar audio de '{local_path.name}': {sanitize_error(proc.stderr)}"
                )
            upload_src = stripped

        config = types.UploadFileConfig(display_name=local_path.name, mime_type=mime_type)
        uploaded = client.files.upload(file=str(upload_src), config=config)

    file_name = getattr(uploaded, "name", None)
    uri = getattr(uploaded, "uri", None)
    if not file_name:
        raise RuntimeError("La subida mediante Files API no devolvió nombre de archivo.")

    deadline = time.monotonic() + max_timeout
    interval = poll_interval
    while True:
        file_obj = client.files.get(name=file_name)
        state = getattr(file_obj, "state", None)
        state_name = getattr(state, "name", str(state or "")).upper()
        if state_name == "ACTIVE":
            resolved_uri = getattr(file_obj, "uri", uri) or f"files/{file_name}"
            resolved_mime = getattr(file_obj, "mime_type", None) or mime_type
            return _normalize_file_uri(resolved_uri), str(resolved_mime)
        if state_name == "FAILED":
            err = getattr(file_obj, "error", None)
            raise RuntimeError(
                f"Procesamiento remoto fallido para '{local_path.name}': {sanitize_error(err)}"
            )
        if time.monotonic() >= deadline:
            raise TimeoutError(
                f"Tiempo máximo agotado ({max_timeout}s) esperando archivo activo '{file_name}'."
            )
        time.sleep(interval)
        interval = min(interval * 1.25, 15.0)


def _append_uploaded_media(
    input_parts: list[dict[str, str]],
    client: Any,
    types: Any,
    items: list[str | Path],
    *,
    part_type: str,
    default_mime: str,
    strip_audio: bool,
    timeout: float,
) -> None:
    """Sube elementos multimedia y los agrega al arreglo input_parts del SDK."""
    for item in items:
        uri, mime = _upload_and_wait_active(
            client,
            types,
            item,
            default_mime=default_mime,
            strip_audio=strip_audio,
            max_timeout=timeout,
        )
        input_parts.append({"type": part_type, "uri": uri, "mime_type": mime})


def _write_audio_output(
    raw_bytes: bytes,
    dest: Path,
    *,
    raw_ext: str,
    normalize_wav: bool,
) -> None:
    """Escribe bytes de audio y opcionalmente normaliza a WAV PCM 48kHz 16-bit estéreo."""
    if not normalize_wav:
        dest.write_bytes(raw_bytes)
        return
    with tempfile.TemporaryDirectory(prefix="vp_genai_aud_") as tmp_dir:
        raw_tmp = Path(tmp_dir) / f"genai_raw{raw_ext}"
        raw_tmp.write_bytes(raw_bytes)
        cmd = build_audio_normalize_command(raw_tmp, dest)
        proc = subprocess.run(cmd, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        if proc.returncode != 0:
            err_tail = " | ".join(
                proc.stderr.decode("utf-8", errors="replace").strip().splitlines()[-4:]
            )
            raise RuntimeError(
                f"FFmpeg falló al normalizar audio hacia '{dest.name}': {sanitize_error(err_tail)}"
            )
