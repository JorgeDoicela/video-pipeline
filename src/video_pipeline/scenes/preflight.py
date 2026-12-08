"""Preflight estático rápido (<0.2s) de contratos HyperFrames antes de lanzar Chromium."""

from __future__ import annotations

import re
import shutil
import subprocess
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class PreflightIssue:
    """Incidencia detectada durante el preflight estático de una composición HyperFrames."""

    level: str  # "error" | "warning"
    code: str
    message: str
    file: str = "index.html"

    def to_dict(self) -> dict[str, str]:
        return {
            "level": self.level,
            "code": self.code,
            "message": self.message,
            "file": self.file,
        }


@dataclass(frozen=True)
class PreflightReport:
    """Resultado consolidado del preflight estático."""

    project_dir: Path
    issues: tuple[PreflightIssue, ...] = ()

    @property
    def errors(self) -> tuple[PreflightIssue, ...]:
        return tuple(i for i in self.issues if i.level == "error")

    @property
    def warnings(self) -> tuple[PreflightIssue, ...]:
        return tuple(i for i in self.issues if i.level == "warning")

    @property
    def ok(self) -> bool:
        return len(self.errors) == 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "project": str(self.project_dir),
            "error_count": len(self.errors),
            "warning_count": len(self.warnings),
            "issues": [i.to_dict() for i in self.issues],
        }


def _probe_media_duration(media_path: Path) -> float | None:
    """Mide duración real en segundos (wave para WAV PCM, ffprobe para MP4/MOV/otros)."""
    if media_path.suffix.lower() == ".wav":
        try:
            with wave.open(str(media_path), "rb") as wf:
                rate = wf.getframerate()
                if rate > 0:
                    return wf.getnframes() / float(rate)
        except (wave.Error, OSError):
            pass
    ffprobe_bin = shutil.which("ffprobe")
    if ffprobe_bin and "ffprobe" in Path(ffprobe_bin).stem.lower():
        proc = subprocess.run(
            [
                ffprobe_bin,
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(media_path),
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        stdout = getattr(proc, "stdout", "")
        if getattr(proc, "returncode", 1) == 0 and isinstance(stdout, str) and stdout.strip():
            try:
                return float(stdout.strip())
            except ValueError:
                return None
    return None


def _detect_css_gsap_transform_conflicts(css_text: str, js_text: str) -> list[tuple[str, str]]:
    """Detecta `#id` que declaran `transform:` en CSS y además son animados con GSAP en JS."""
    css_transforms: dict[str, str] = {}
    for match in re.finditer(r"(#[\w-]+)\s*\{([^}]*)\}", css_text, flags=re.DOTALL):
        selector, body = match.group(1), match.group(2)
        t_match = re.search(r"\btransform\s*:\s*([^;]+);", body)
        if t_match:
            css_transforms[selector] = t_match.group(1).strip()

    conflicts: list[tuple[str, str]] = []
    for selector, transform_val in css_transforms.items():
        escaped = re.escape(selector)
        # Busca tweens GSAP (tl.to / tl.from / tl.fromTo / gsap.to / gsap.fromTo) que animen scale/x/y/rotation
        pattern = (
            rf'(?:tl|gsap)\.(?:to|from|fromTo)\(\s*["\']{escaped}["\']'
            r"[\s\S]{0,220}?\b(?:scale|scaleX|scaleY|x|y|rotation)\s*:"
        )
        if re.search(pattern, js_text):
            conflicts.append((selector, transform_val))
    return conflicts


def run_composition_preflight(
    project_dir: Path | str,
    *,
    check_media_durations: bool = True,
) -> PreflightReport:
    """
    Ejecuta validación estática rápida (<0.2s) sobre un proyecto HyperFrames:
      1. Presencia de `index.html` y contrato raíz/timeline determinista.
      2. Existencia en disco de recursos locales (`src=` / `href=`).
      3. Prohibiciones CSS/JS (`transition:`, `requestAnimationFrame`, `letterSpacing`).
      4. Conflictos StaticGuard (`transform:` CSS + tween GSAP en el mismo `#id`).
      5. Ajuste de `data-duration` contra duración real de `<audio>`/`<video>` vía `ffprobe`/`wave`.
    """
    p_dir = Path(project_dir).resolve()
    issues: list[PreflightIssue] = []

    html_file = p_dir / "index.html"
    if not html_file.is_file():
        issues.append(
            PreflightIssue(
                level="error",
                code="missing_index_html",
                message=f"No se encontró index.html en '{p_dir}'.",
            )
        )
        return PreflightReport(project_dir=p_dir, issues=tuple(issues))

    html_text = html_file.read_text(encoding="utf-8")

    # 1. Contrato raíz y timeline determinista
    required_tokens = (
        (
            'data-composition-id="main"',
            "missing_composition_root",
            'Falta data-composition-id="main".',
        ),
        ('data-start="0"', "missing_data_start", 'Falta data-start="0" en el contenedor raíz.'),
        ("data-duration=", "missing_data_duration", "Falta data-duration en el contenedor raíz."),
        ("window.__timelines", "missing_window_timelines", "Falta registro en window.__timelines."),
        ("tl.seek(0)", "missing_seek_zero", "Falta tl.seek(0) al inicializar el timeline GSAP."),
    )
    for token, code, msg in required_tokens:
        if token not in html_text:
            issues.append(PreflightIssue(level="error", code=code, message=msg))

    # 2. Hojas CSS locales + existencia de assets/scripts
    css_chunks: list[tuple[str, str]] = [
        ("index.html", "\n".join(re.findall(r"<style[^>]*>([\s\S]*?)</style>", html_text)))
    ]
    for href in re.findall(r'<link\b[^>]*rel="stylesheet"[^>]*href="([^"]+)"', html_text):
        if href.startswith(("http://", "https://", "data:")):
            continue
        css_path = (p_dir / href).resolve()
        if not css_path.is_file():
            issues.append(
                PreflightIssue(
                    level="error",
                    code="missing_stylesheet",
                    message=f"Hoja CSS local inexistente: '{href}'.",
                )
            )
        else:
            css_chunks.append((href, css_path.read_text(encoding="utf-8")))

    for tag, src in re.findall(
        r"<(audio|video|img|source|script)\b[^>]*\bsrc=\"([^\"]+)\"", html_text
    ):
        if src.startswith(("http://", "https://", "data:")):
            continue
        asset_path = (p_dir / src).resolve()
        if not asset_path.is_file():
            issues.append(
                PreflightIssue(
                    level="error",
                    code="missing_local_asset",
                    message=f"Recurso local <{tag}> inexistente en disco: '{src}'.",
                )
            )

    # 3. Prohibiciones deterministas CSS/JS
    for css_name, css_body in css_chunks:
        if re.search(r"\btransition\s*:", css_body):
            issues.append(
                PreflightIssue(
                    level="error",
                    code="forbidden_css_transition",
                    message="Se detectó 'transition:' en CSS (prohibido en HyperFrames determinista).",
                    file=css_name,
                )
            )

    js_body = "\n".join(re.findall(r"<script(?:\s[^>]*)?>([\s\S]*?)</script>", html_text))
    if "requestAnimationFrame" in js_body:
        issues.append(
            PreflightIssue(
                level="error",
                code="forbidden_raf",
                message="Se detectó 'requestAnimationFrame' en script (prohibido en HyperFrames).",
            )
        )
    if "letterSpacing" in js_body:
        issues.append(
            PreflightIssue(
                level="error",
                code="forbidden_gsap_letter_spacing",
                message="Se detectó 'letterSpacing' en GSAP (causa reflow no determinista).",
            )
        )

    # 4. Conflictos StaticGuard CSS transform + GSAP
    combined_css = "\n".join(body for _, body in css_chunks)
    for selector, transform_val in _detect_css_gsap_transform_conflicts(combined_css, js_body):
        issues.append(
            PreflightIssue(
                level="error",
                code="css_gsap_transform_conflict",
                message=(
                    f"Conflicto StaticGuard: '{selector}' declara CSS 'transform: {transform_val}' "
                    "y además es animado por GSAP. Mueve el estado inicial a gsap.set()."
                ),
            )
        )

    # 5. Contrato de <video>/<audio> y duración real vs data-duration
    seen_ids: set[str] = set()
    for match in re.finditer(r"<(video|audio)\b([^>]*)>", html_text):
        tag_name, attrs = match.group(1), match.group(2)
        if "data-start=" not in attrs:
            continue
        id_m = re.search(r'\bid="([^"]+)"', attrs)
        if not id_m:
            issues.append(
                PreflightIssue(
                    level="error",
                    code="missing_media_id",
                    message=f"Etiqueta <{tag_name}> con data-start sin atributo id único.",
                )
            )
        else:
            mid = id_m.group(1)
            if mid in seen_ids:
                issues.append(
                    PreflightIssue(
                        level="error",
                        code="duplicate_media_id",
                        message=f"ID de medio duplicado: '{mid}'.",
                    )
                )
            seen_ids.add(mid)

        dur_m = re.search(r'\bdata-duration="([0-9.]+)"', attrs)
        if not dur_m:
            issues.append(
                PreflightIssue(
                    level="error",
                    code="missing_media_duration",
                    message=f"Etiqueta <{tag_name}> con data-start sin atributo data-duration.",
                )
            )
            continue

        if check_media_durations:
            src_m = re.search(r'\bsrc="([^"]+)"', attrs)
            if src_m and not src_m.group(1).startswith(("http://", "https://", "data:")):
                media_path = (p_dir / src_m.group(1)).resolve()
                if media_path.is_file():
                    declared = float(dur_m.group(1))
                    actual = _probe_media_duration(media_path)
                    if actual is not None and declared > actual + 0.25:
                        issues.append(
                            PreflightIssue(
                                level="warning",
                                code="clip_media_fit",
                                message=(
                                    f"<{tag_name} src='{src_m.group(1)}'> declara data-duration={declared:.2f}s "
                                    f"pero la duración real es {actual:.2f}s."
                                ),
                            )
                        )

    return PreflightReport(project_dir=p_dir, issues=tuple(issues))
