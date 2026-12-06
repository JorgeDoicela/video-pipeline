"""Motor de cámara virtual 2.5D/3D determinista con motion blur direccional para HyperFrames."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

VALID_CAMERA_EASES = {
    "none",
    "linear",
    "sine.inOut",
    "power2.out",
    "power2.inOut",
    "power3.out",
    "power3.inOut",
    "power4.out",
    "expo.out",
}


@dataclass(frozen=True)
class CameraKeyframe:
    """Fotograma clave de cámara 2.5D/3D en segundos relativos o absolutos (o índice `beat`)."""

    at: float
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0
    zoom: float = 1.0
    rotate_x: float = 0.0
    rotate_y: float = 0.0
    rotate_z: float = 0.0
    ease: str = "power3.inOut"
    duration: float | None = None
    beat: int | None = None

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "at": round(float(self.at), 4),
            "x": round(float(self.x), 3),
            "y": round(float(self.y), 3),
            "z": round(float(self.z), 3),
            "zoom": round(float(self.zoom), 4),
            "rx": round(float(self.rotate_x), 3),
            "ry": round(float(self.rotate_y), 3),
            "rz": round(float(self.rotate_z), 3),
            "ease": self.ease,
        }
        if self.duration is not None:
            payload["duration"] = round(float(self.duration), 4)
        return payload


@dataclass(frozen=True)
class CameraRigSpec:
    """Configuración declarativa del rig de cámara 2.5D/3D y motion blur determinista."""

    perspective: float = 1200.0
    motion_blur: bool = True
    motion_blur_strength: float = 1.0
    keyframes: list[CameraKeyframe] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "perspective": round(float(self.perspective), 2),
            "motion_blur": bool(self.motion_blur),
            "motion_blur_strength": round(float(self.motion_blur_strength), 3),
            "keyframes": [kf.to_dict() for kf in self.keyframes],
        }


def parse_camera_spec(raw: Any) -> CameraRigSpec | None:
    """Parsea un diccionario declarativo `camera` de storyboard.json a `CameraRigSpec`."""
    if not raw or not isinstance(raw, dict):
        return None
    raw_kfs = raw.get("keyframes") or []
    keyframes: list[CameraKeyframe] = []
    if isinstance(raw_kfs, list):
        for item in raw_kfs:
            if not isinstance(item, dict):
                continue
            dur_raw = item.get("duration")
            beat_raw = item.get("beat")
            keyframes.append(
                CameraKeyframe(
                    at=float(item.get("at", 0.0)),
                    x=float(item.get("x", 0.0)),
                    y=float(item.get("y", 0.0)),
                    z=float(item.get("z", 0.0)),
                    zoom=float(item.get("zoom", 1.0)),
                    rotate_x=float(item.get("rotate_x", item.get("rx", 0.0))),
                    rotate_y=float(item.get("rotate_y", item.get("ry", 0.0))),
                    rotate_z=float(item.get("rotate_z", item.get("rz", 0.0))),
                    ease=str(item.get("ease", "power3.inOut")).strip() or "power3.inOut",
                    duration=float(dur_raw) if dur_raw is not None else None,
                    beat=int(beat_raw) if beat_raw is not None else None,
                )
            )
    return CameraRigSpec(
        perspective=float(raw.get("perspective", 1200.0)),
        motion_blur=bool(raw.get("motion_blur", True)),
        motion_blur_strength=float(raw.get("motion_blur_strength", 1.0)),
        keyframes=keyframes,
    )


def validate_camera_spec(
    spec: CameraRigSpec,
    *,
    field_prefix: str = "camera",
) -> list[tuple[str, str]]:
    """Valida rangos y estructura de un `CameraRigSpec` devolviendo pares `(field, message)`."""
    issues: list[tuple[str, str]] = []
    if spec.perspective < 200 or spec.perspective > 10000:
        issues.append(
            (
                f"{field_prefix}.perspective",
                f"perspective fuera de rango ({spec.perspective}); esperado entre 200 y 10000.",
            )
        )
    if spec.motion_blur_strength < 0 or spec.motion_blur_strength > 5.0:
        issues.append(
            (
                f"{field_prefix}.motion_blur_strength",
                f"motion_blur_strength inválido ({spec.motion_blur_strength}); esperado entre 0.0 y 5.0.",
            )
        )
    for idx, kf in enumerate(spec.keyframes):
        kf_prefix = f"{field_prefix}.keyframes[{idx}]"
        if kf.at < 0:
            issues.append((f"{kf_prefix}.at", f"Tiempo negativo ({kf.at}) en keyframe de cámara."))
        if kf.zoom <= 0:
            issues.append((f"{kf_prefix}.zoom", f"zoom debe ser > 0 (recibido: {kf.zoom})."))
        if kf.duration is not None and kf.duration <= 0:
            issues.append(
                (f"{kf_prefix}.duration", f"duration debe ser > 0 (recibido: {kf.duration}).")
            )
        if kf.ease not in VALID_CAMERA_EASES:
            issues.append(
                (
                    f"{kf_prefix}.ease",
                    f"ease inválido '{kf.ease}'. Válidos: {sorted(VALID_CAMERA_EASES)}.",
                )
            )
    return issues


def build_camera_svg_defs(filter_ids: str | list[str] = "vp-motion-blur") -> str:
    """Genera las definiciones SVG aisladas por rig para motion blur direccional determinista."""
    ids = [filter_ids] if isinstance(filter_ids, str) else list(dict.fromkeys(filter_ids))
    filters_markup = "".join(
        f'<filter id="{fid}" x="-20%" y="-20%" width="140%" height="140%" color-interpolation-filters="sRGB">'
        f'<feGaussianBlur id="{fid}-node" in="SourceGraphic" stdDeviation="0 0" />'
        f"</filter>"
        for fid in ids
    )
    return (
        '<svg id="vp-camera-svg-defs" width="0" height="0" '
        'style="position:absolute;width:0;height:0;overflow:hidden;pointer-events:none;" '
        'aria-hidden="true" data-layout-ignore>'
        f"<defs>{filters_markup}</defs>"
        "</svg>"
    )


def compile_camera_gsap(
    target_selector: str,
    spec: CameraRigSpec,
    *,
    base_start: float = 0.0,
    total_duration: float = 1.0,
    filter_id: str = "vp-motion-blur",
) -> str:
    """Compila el enlace GSAP determinista para `window.__vpCamera.bindRig(...)`."""
    payload = spec.to_dict()
    payload["baseStart"] = round(float(base_start), 4)
    payload["totalDuration"] = round(max(0.1, float(total_duration)), 4)
    payload["filterId"] = filter_id
    cfg_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    sel_json = json.dumps(target_selector, ensure_ascii=False)
    return (
        f"if (window.__vpCamera) {{\n  window.__vpCamera.bindRig(tl, {sel_json}, {cfg_json});\n}}"
    )
