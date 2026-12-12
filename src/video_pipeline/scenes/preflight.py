"""Preflight estático rápido (<0.2s) de contratos HyperFrames antes de lanzar Chromium."""

from __future__ import annotations

import re
import shutil
import subprocess
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_THIRD_PARTY_VENDOR_SCRIPTS: frozenset[str] = frozenset(
    {
        "gsap.min.js",
        "gsap.js",
        "motionpathplugin.min.js",
        "motionpathplugin.js",
        "three.module.js",
        "three.core.js",
        "three.min.js",
        "gltfloader.js",
        "buffergeometryutils.js",
        "skeletonutils.js",
        "pipeline-3d.js",
        "pipeline-camera.js",
        "pipeline-ide.js",
        "pipeline-fx.js",
    }
)

_GSAP_TRANSFORM_PROPS_RE = (
    r"\b(?:scale|scaleX|scaleY|x|y|z|rotate|rotation|rotateX|rotateY|rotateZ|skewX|skewY)\s*:"
)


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


def _is_external_ref(ref: str) -> bool:
    return ref.startswith(("http://", "https://", "data:", "//"))


def _resolve_project_file(p_dir: Path, ref: str) -> Path | None:
    """Resuelve `p_dir / ref` garantizando contención dentro de `p_dir` (sin path traversal en Linux/macOS/Windows)."""
    normalized = ref.replace("\\", "/")
    raw_path = Path(normalized)
    if raw_path.is_absolute() or re.match(r"^[a-zA-Z]:", normalized):
        return None
    candidate = (p_dir / raw_path).resolve()
    if not candidate.is_relative_to(p_dir):
        return None
    return candidate


def _strip_css_comments(css_text: str) -> str:
    """Elimina comentarios de bloque CSS `/* ... */` preservando saltos de línea."""
    return re.sub(r"/\*[\s\S]*?\*/", "", css_text)


def _strip_js_comments(js_text: str) -> str:
    """Elimina comentarios JS `//` y `/* ... */` respetando literales de cadena (`'`, `\"`, `` ` ``)."""
    out: list[str] = []
    n = len(js_text)
    i = 0
    in_quote: str | None = None
    while i < n:
        ch = js_text[i]
        if in_quote:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(js_text[i + 1])
                i += 2
                continue
            if ch == in_quote:
                in_quote = None
            i += 1
            continue
        if ch in {"'", '"', "`"}:
            in_quote = ch
            out.append(ch)
            i += 1
            continue
        if ch == "/" and i + 1 < n:
            nxt = js_text[i + 1]
            if nxt == "/":
                i += 2
                while i < n and js_text[i] != "\n":
                    i += 1
                continue
            if nxt == "*":
                i += 2
                while i + 1 < n and not (js_text[i] == "*" and js_text[i + 1] == "/"):
                    i += 1
                i = min(n, i + 2)
                continue
        out.append(ch)
        i += 1
    return "".join(out)


def _collect_local_stylesheets(
    p_dir: Path,
    html_text: str,
    issues: list[PreflightIssue],
) -> list[tuple[str, str]]:
    """Extrae bloques `<style>` inline y `<link rel='stylesheet'>` locales sin depender del orden de atributos."""
    chunks: list[tuple[str, str]] = [
        (
            "index.html",
            _strip_css_comments(
                "\n".join(re.findall(r"<style[^>]*>([\s\S]*?)</style>", html_text))
            ),
        )
    ]
    for attrs in re.findall(r"<link\b([^>]*)>", html_text):
        rel_m = re.search(r'\brel=["\']([^"\']+)["\']', attrs)
        if not rel_m or "stylesheet" not in rel_m.group(1).lower().split():
            continue
        href_m = re.search(r'\bhref=["\']([^"\']+)["\']', attrs)
        if not href_m:
            continue
        href = href_m.group(1).strip()
        if not href or _is_external_ref(href):
            continue
        css_path = _resolve_project_file(p_dir, href)
        if css_path is None:
            issues.append(
                PreflightIssue(
                    level="error",
                    code="path_traversal_asset",
                    message=f"Ruta CSS local fuera del directorio del proyecto: '{href}'.",
                )
            )
            continue
        if not css_path.is_file():
            issues.append(
                PreflightIssue(
                    level="error",
                    code="missing_stylesheet",
                    message=f"Hoja CSS local inexistente: '{href}'.",
                )
            )
        else:
            chunks.append((href, _strip_css_comments(css_path.read_text(encoding="utf-8"))))
    return chunks


def _collect_local_user_scripts(
    p_dir: Path,
    html_text: str,
) -> list[tuple[str, str]]:
    """Recolecta scripts inline y scripts locales de autor (excluyendo bundles vendor de terceros)."""
    inline_parts: list[str] = []
    external_chunks: list[tuple[str, str]] = []

    for match in re.finditer(r"<script\b([^>]*)>([\s\S]*?)</script>", html_text):
        attrs, body = match.group(1), match.group(2)
        type_m = re.search(r'\btype=["\']([^"\']+)["\']', attrs)
        if type_m and type_m.group(1).strip().lower() == "importmap":
            continue
        src_m = re.search(r'\bsrc=["\']([^"\']+)["\']', attrs)
        if src_m:
            src = src_m.group(1).strip()
            if not src or _is_external_ref(src):
                continue
            if Path(src).name.lower() in _THIRD_PARTY_VENDOR_SCRIPTS:
                continue
            script_path = _resolve_project_file(p_dir, src)
            if script_path is not None and script_path.is_file():
                external_chunks.append(
                    (src, _strip_js_comments(script_path.read_text(encoding="utf-8")))
                )
        elif body.strip():
            inline_parts.append(_strip_js_comments(body))

    chunks: list[tuple[str, str]] = []
    if inline_parts:
        chunks.append(("index.html", "\n".join(inline_parts)))
    chunks.extend(external_chunks)
    return chunks


def _detect_css_gsap_transform_conflicts(css_text: str, js_text: str) -> list[tuple[str, str]]:
    """Detecta selectores `#id` o `.class` (simples o compuestos por coma) con `transform:` en CSS y animados con GSAP."""
    css_transforms: dict[str, str] = {}
    for match in re.finditer(r"([^{}]+)\{([^}]*)\}", css_text, flags=re.DOTALL):
        raw_selectors, body = match.group(1), match.group(2)
        t_match = re.search(r"(?<![-\w])transform\s*:\s*([^;]+);", body)
        if not t_match:
            continue
        val = t_match.group(1).strip()
        if val.lower() == "none":
            continue
        for part in raw_selectors.split(","):
            sel = part.strip()
            if re.fullmatch(r"[#.][\w-]+", sel):
                css_transforms[sel] = val

    conflicts: list[tuple[str, str]] = []
    for selector, transform_val in css_transforms.items():
        escaped = re.escape(selector)
        pattern = (
            rf'(?:tl|gsap)\.(?:to|from|fromTo)\(\s*["\'][^"\']*{escaped}[^"\']*["\']'
            rf"[\s\S]{{0,240}}?{_GSAP_TRANSFORM_PROPS_RE}"
        )
        if re.search(pattern, js_text):
            conflicts.append((selector, transform_val))
    return conflicts


def _detect_preserve_3d_z_clip(
    css_chunks: list[tuple[str, str]],
    js_text: str,
) -> list[tuple[str, str]]:
    """
    Detecta riesgo de recorte diagonal contra el plano Z=0: regla CSS que combina
    `transform-style: preserve-3d` y un fondo opaco (`background*`) mientras JS anima `rotateX`/`rotateY`.
    """
    if not re.search(r"\b(?:rotateX|rotateY)\s*:", js_text):
        return []
    hits: list[tuple[str, str]] = []
    for css_file, css_body in css_chunks:
        for match in re.finditer(r"([#.][\w-]+)\s*\{([^}]*)\}", css_body, flags=re.DOTALL):
            selector, body = match.group(1), match.group(2)
            if not re.search(r"transform-style\s*:\s*preserve-3d\b", body):
                continue
            bg_m = re.search(r"background(?:-color|-image)?\s*:\s*([^;]+);", body)
            if not bg_m:
                continue
            bg_val = bg_m.group(1).strip().lower()
            if bg_val in {"none", "transparent"} or re.fullmatch(
                r"rgba\(\s*\d+\s*,\s*\d+\s*,\s*\d+\s*,\s*0(?:\.0+)?\s*\)", bg_val
            ):
                continue
            hits.append((css_file, selector))
    return hits


def _scan_balanced_braces(text: str, start_idx: int) -> tuple[str, int] | None:
    """Devuelve el bloque `{...}` balanceado a partir de `start_idx` (ignorando strings simples)."""
    n = len(text)
    i = start_idx
    while i < n and text[i].isspace():
        i += 1
    if i >= n or text[i] != "{":
        return None
    depth = 0
    in_quote: str | None = None
    j = i
    while j < n:
        ch = text[j]
        if in_quote:
            if ch == "\\" and j + 1 < n:
                j += 2
                continue
            if ch == in_quote:
                in_quote = None
        else:
            if ch in {"'", '"', "`"}:
                in_quote = ch
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return text[i : j + 1], j + 1
        j += 1
    return None


def _detect_missing_immediate_render(
    js_chunks: list[tuple[str, str]],
) -> list[tuple[str, str, float]]:
    """Detecta llamadas `tl.fromTo(target, fromVars, toVars, t)` con `t > 0.05` sin `immediateRender: false`."""
    hits: list[tuple[str, str, float]] = []
    call_re = re.compile(r"\b[\w$]+\.fromTo\(\s*(['\"][^'\"]+['\"])\s*,")
    for js_file, js_body in js_chunks:
        for match in call_re.finditer(js_body):
            target = match.group(1)
            first = _scan_balanced_braces(js_body, match.end())
            if first is None:
                continue
            _, after_first = first
            comma1 = js_body.find(",", after_first)
            if comma1 == -1 or comma1 - after_first > 8:
                continue
            second = _scan_balanced_braces(js_body, comma1 + 1)
            if second is None:
                continue
            to_vars, after_second = second
            pos_m = re.match(
                r"\s*,\s*([0-9]+(?:\.[0-9]+)?)\s*\)", js_body[after_second : after_second + 32]
            )
            if not pos_m:
                continue
            t_pos = float(pos_m.group(1))
            if t_pos > 0.05 and "immediateRender" not in to_vars:
                hits.append((js_file, target, t_pos))
    return hits


def run_composition_preflight(
    project_dir: Path | str,
    *,
    check_media_durations: bool = True,
) -> PreflightReport:
    """
    Ejecuta validación estática rápida (<0.2s) sobre un proyecto HyperFrames:
      1. Presencia de `index.html` y contrato raíz/timeline determinista (inline o script local modular).
      2. Existencia en disco de recursos locales (`src=` / `href=`).
      3. Prohibiciones CSS/JS (`transition:`, `requestAnimationFrame`, `letterSpacing`) en HTML, CSS y JS locales.
      4. Conflictos StaticGuard (`transform:` CSS + tween GSAP en el mismo selector `#id`/`.class`).
      5. Riesgos 3D/GSAP (`preserve-3d` sobre fondo opaco con `rotateX`/`rotateY`, y `fromTo` diferido sin `immediateRender: false`).
      6. Ajuste de `data-duration` contra duración real de `<audio>`/`<video>` vía `ffprobe`/`wave`.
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

    # 1. Contrato raíz en index.html
    root_tokens = (
        (
            'data-composition-id="main"',
            "missing_composition_root",
            'Falta data-composition-id="main".',
        ),
        ('data-start="0"', "missing_data_start", 'Falta data-start="0" en el contenedor raíz.'),
        ("data-duration=", "missing_data_duration", "Falta data-duration en el contenedor raíz."),
    )
    for token, code, msg in root_tokens:
        if token not in html_text:
            issues.append(PreflightIssue(level="error", code=code, message=msg))

    # 2. Hojas CSS locales + existencia de assets/scripts locales
    css_chunks = _collect_local_stylesheets(p_dir, html_text, issues)

    for tag, src in re.findall(
        r'<(audio|video|img|source|script)\b[^>]*\bsrc=["\']([^"\']+)["\']', html_text
    ):
        if _is_external_ref(src):
            continue
        asset_path = _resolve_project_file(p_dir, src)
        if asset_path is None:
            issues.append(
                PreflightIssue(
                    level="error",
                    code="path_traversal_asset",
                    message=f"Recurso local <{tag}> fuera del directorio del proyecto: '{src}'.",
                )
            )
        elif not asset_path.is_file():
            issues.append(
                PreflightIssue(
                    level="error",
                    code="missing_local_asset",
                    message=f"Recurso local <{tag}> inexistente en disco: '{src}'.",
                )
            )

    # Recolectar scripts locales de autor (inline + <script src="./..."> no-vendor)
    js_chunks = _collect_local_user_scripts(p_dir, html_text)
    combined_js = "\n".join(body for _, body in js_chunks)

    if "window.__timelines" not in combined_js and "window.__timelines" not in html_text:
        issues.append(
            PreflightIssue(
                level="error",
                code="missing_window_timelines",
                message="Falta registro en window.__timelines (en index.html o script local).",
            )
        )
    if not re.search(r"\b[\w$]+\.seek\(\s*0\s*\)", combined_js) and "tl.seek(0)" not in html_text:
        issues.append(
            PreflightIssue(
                level="error",
                code="missing_seek_zero",
                message="Falta tl.seek(0) al inicializar el timeline GSAP.",
            )
        )

    # 3. Prohibiciones deterministas CSS/JS (en HTML, CSS locales y JS locales de autor)
    for css_name, css_body in css_chunks:
        if re.search(r"(?<![-\w])transition\s*:", css_body):
            issues.append(
                PreflightIssue(
                    level="error",
                    code="forbidden_css_transition",
                    message="Se detectó 'transition:' en CSS (prohibido en HyperFrames determinista).",
                    file=css_name,
                )
            )

    for js_name, js_body in js_chunks:
        if "requestAnimationFrame" in js_body:
            issues.append(
                PreflightIssue(
                    level="error",
                    code="forbidden_raf",
                    message="Se detectó 'requestAnimationFrame' en script (prohibido en HyperFrames).",
                    file=js_name,
                )
            )
        if "letterSpacing" in js_body:
            issues.append(
                PreflightIssue(
                    level="error",
                    code="forbidden_gsap_letter_spacing",
                    message="Se detectó 'letterSpacing' en GSAP (causa reflow no determinista).",
                    file=js_name,
                )
            )

    # 4. Conflictos StaticGuard CSS transform + GSAP (inline + CSS/JS locales)
    combined_css = "\n".join(body for _, body in css_chunks)
    for selector, transform_val in _detect_css_gsap_transform_conflicts(combined_css, combined_js):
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

    # 4b. Advertencias proactivas 3D y GSAP diferido
    for css_name, selector in _detect_preserve_3d_z_clip(css_chunks, combined_js):
        issues.append(
            PreflightIssue(
                level="warning",
                code="preserve_3d_z_clip",
                message=(
                    f"Riesgo de recorte Z-plane: '{selector}' combina 'transform-style: preserve-3d' "
                    "con fondo opaco mientras GSAP anima rotateX/rotateY. Retira 'preserve-3d' del "
                    "contenedor con fondo o desplaza los hijos en eje Z."
                ),
                file=css_name,
            )
        )

    for js_name, target, t_pos in _detect_missing_immediate_render(js_chunks):
        issues.append(
            PreflightIssue(
                level="warning",
                code="missing_immediate_render",
                message=(
                    f"tl.fromTo({target}, ..., {t_pos:.2f}) en t > 0 sin 'immediateRender: false' "
                    "en toVars; GSAP aplicará fromVars en t=0 y puede alterar el estado inicial."
                ),
                file=js_name,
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
            if src_m and not _is_external_ref(src_m.group(1)):
                media_path = _resolve_project_file(p_dir, src_m.group(1))
                if media_path is not None and media_path.is_file():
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
