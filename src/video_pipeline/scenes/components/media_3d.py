"""Componentes multimedia, 3D WebGL (Three.js), vídeo y Manim (image_cutout, scene_3d, video_clip, manim_clip)."""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any


def _render_image_cutout(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """
    Muestra una imagen procesada o recorte transparente (cutout PNG/WEBP de assets/images/)
    con animación de entrada determinista, flotación sutil y título/etiqueta tipográfica limpia.
    """
    src_raw = str(props.get("src", "")).strip()
    if not src_raw:
        src_raw = "assets/images/cutout.png"
    elif src_raw.startswith("../../assets/"):
        src_raw = src_raw.removeprefix("../../")
    elif "/" not in src_raw and "\\" not in src_raw:
        src_raw = f"assets/images/{src_raw}"
    src_attr = html.escape(src_raw, quote=True)

    title = html.escape(str(props.get("title", "")), quote=False)
    title_attr = html.escape(str(props.get("title", "")), quote=True)
    subtitle = html.escape(str(props.get("subtitle", "")), quote=False)
    max_width = int(props.get("max_width", 720))
    float_motion = bool(props.get("float_motion", True))

    title_html = f'<div class="ng-cutout-title">{title}</div>' if title else ""
    sub_html = f'<div class="ng-spot-sub">{subtitle}</div>' if subtitle else ""

    markup = f"""
    <div id="{scene_id}_cutout_wrap" class="ng-cutout-wrap">
      <div id="{scene_id}_cutout_stage" class="ng-cutout-stage">
        <img id="{scene_id}_cutout_img" class="ng-cutout-img" src="{src_attr}"
          style="max-width: {max_width}px;" alt="{title_attr}" data-layout-ignore />
      </div>
      {title_html}
      {sub_html}
    </div>"""

    t_in = start + 0.08
    gsap_lines = [
        f'tl.fromTo("#{scene_id}_cutout_img", {{ opacity: 0, y: 42, scale: 0.90 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.45, ease: "back.out(1.6)" }}, {t_in:.3f});',
    ]
    if float_motion and dur >= 1.4:
        float_dur = round(max(0.5, (dur - 0.55) / 2.0), 3)
        gsap_lines.append(
            f'tl.to("#{scene_id}_cutout_stage", {{ y: -14, duration: {float_dur:.3f}, yoyo: true, repeat: 1, ease: "sine.inOut" }}, {t_in + 0.45:.3f});'
        )
    if title:
        gsap_lines.append(
            f'tl.fromTo("#{scene_id}_cutout_wrap .ng-cutout-title", {{ opacity: 0, y: 18 }}, {{ opacity: 1, y: 0, duration: 0.32, ease: "power2.out" }}, {t_in + 0.16:.3f});'
        )
    return markup, "\n".join(gsap_lines)


def _render_scene_3d(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """
    Motor 3D WebGL 100% determinista sobre Three.js sincronizado cuadro a cuadro mediante
    el timeline de GSAP (onUpdate, cero requestAnimationFrame). Soporta 9 primitivos 3D
    procedurales (cross, altar, scales, gavel, bars, columns, cube, torus, sphere),
    carga de modelos externos .glb/.gltf desde assets/models/, estilos edges/wireframe/solid
    y suelo de grilla de puntos 3D en perspectiva con niebla.
    """
    preset = str(props.get("preset", "cross")).strip().lower()
    model_raw = str(props.get("model", "")).strip()
    if model_raw.startswith("../../assets/"):
        model_raw = model_raw.removeprefix("../../")
    elif model_raw and "/" not in model_raw and "\\" not in model_raw:
        model_raw = f"assets/models/{model_raw}"

    render_style = str(props.get("render_style", "edges")).strip().lower()
    if render_style not in {"edges", "wireframe", "solid"}:
        render_style = "edges"

    dot_grid = bool(props.get("dot_grid", True))
    camera_orbit = bool(props.get("camera_orbit", True))
    cam_dist = float(props.get("camera_distance", 5.2))
    cam_elev = float(props.get("camera_elevation", 1.5))
    rot_turns = float(props.get("rotation_turns", 0.45))
    custom_color = str(props.get("color", "")).strip()
    width = int(props.get("width", 860))
    height = int(props.get("height", 660))
    title = html.escape(str(props.get("title", "")), quote=False)
    subtitle = html.escape(str(props.get("subtitle", "")), quote=False)

    title_html = f'<div class="ng-3d-title">{title}</div>' if title else ""
    sub_html = f'<div class="ng-spot-sub">{subtitle}</div>' if subtitle else ""

    cfg_json = json.dumps(
        {
            "sceneId": scene_id,
            "preset": preset,
            "model": model_raw,
            "renderStyle": render_style,
            "dotGrid": dot_grid,
            "cameraOrbit": camera_orbit,
            "camDist": cam_dist,
            "camElev": cam_elev,
            "rotTurns": rot_turns,
            "color": custom_color,
            "width": width,
            "height": height,
        },
        ensure_ascii=False,
    ).replace("</", "<\\/")

    loader_import = (
        'import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";\n' if model_raw else ""
    )

    module_script = f"""<script type="module">
import * as THREE from "three";
{loader_import}
const cfg = {cfg_json};
const canvas = document.getElementById(cfg.sceneId + "_canvas3d");
if (canvas) {{
  const rootStyle = getComputedStyle(document.documentElement);
  const bgHex = rootStyle.getPropertyValue("--bg").trim() || "#09090b";
  const accentHex = cfg.color || rootStyle.getPropertyValue("--accent-primary").trim() || "#ffffff";
  const textHex = rootStyle.getPropertyValue("--text-primary").trim() || "#fafafa";

  const renderer = new THREE.WebGLRenderer({{ canvas, antialias: true, alpha: true, preserveDrawingBuffer: true }});
  renderer.setPixelRatio(1);
  renderer.setSize(cfg.width, cfg.height, false);

  const scene = new THREE.Scene();
  scene.fog = new THREE.FogExp2(new THREE.Color(bgHex), 0.085);

  const camera = new THREE.PerspectiveCamera(40, cfg.width / cfg.height, 0.1, 100);
  camera.position.set(0, cfg.camElev, cfg.camDist);
  camera.lookAt(0, 0.2, 0);

  const ambLight = new THREE.AmbientLight(0xffffff, 0.75);
  const dirLight = new THREE.DirectionalLight(0xffffff, 1.35);
  dirLight.position.set(4, 7, 5);
  scene.add(ambLight, dirLight);

  if (cfg.dotGrid) {{
    const pts = [];
    for (let gx = -12; gx <= 12; gx++) {{
      for (let gz = -12; gz <= 12; gz++) {{
        pts.push(gx * 0.65, -1.35, gz * 0.65);
      }}
    }}
    const gridGeo = new THREE.BufferGeometry();
    gridGeo.setAttribute("position", new THREE.Float32BufferAttribute(pts, 3));
    const gridMat = new THREE.PointsMaterial({{ color: new THREE.Color(textHex), size: 0.045, transparent: true, opacity: 0.35 }});
    scene.add(new THREE.Points(gridGeo, gridMat));
  }}

  const subject = new THREE.Group();
  scene.add(subject);

  const lineColor = new THREE.Color(accentHex);
  const lineMat = new THREE.LineBasicMaterial({{ color: lineColor }});
  const wireMat = new THREE.MeshBasicMaterial({{ color: lineColor, wireframe: true }});
  const solidMat = new THREE.MeshStandardMaterial({{ color: lineColor, roughness: 0.38, metalness: 0.2 }});

  const addShape = (geo, x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0) => {{
    let obj;
    if (cfg.renderStyle === "edges") {{
      obj = new THREE.LineSegments(new THREE.EdgesGeometry(geo, 18), lineMat);
    }} else if (cfg.renderStyle === "wireframe") {{
      obj = new THREE.Mesh(geo, wireMat);
    }} else {{
      obj = new THREE.Mesh(geo, solidMat);
    }}
    obj.position.set(x, y, z);
    obj.rotation.set(rx, ry, rz);
    subject.add(obj);
    return obj;
  }};

  const buildPreset = (name) => {{
    if (name === "altar") {{
      addShape(new THREE.BoxGeometry(2.6, 0.45, 1.8), 0, -0.95, 0);
      addShape(new THREE.BoxGeometry(2.1, 0.95, 1.35), 0, -0.25, 0);
      addShape(new THREE.BoxGeometry(2.35, 0.22, 1.55), 0, 0.35, 0);
    }} else if (name === "scales") {{
      addShape(new THREE.CylinderGeometry(0.55, 0.72, 0.2, 16), 0, -1.0, 0);
      addShape(new THREE.CylinderGeometry(0.08, 0.1, 2.2, 12), 0, 0.1, 0);
      addShape(new THREE.BoxGeometry(2.5, 0.09, 0.09), 0, 1.1, 0);
      addShape(new THREE.CylinderGeometry(0.45, 0.35, 0.12, 16), -1.15, 0.25, 0);
      addShape(new THREE.CylinderGeometry(0.45, 0.35, 0.12, 16), 1.15, 0.45, 0);
      addShape(new THREE.CylinderGeometry(0.02, 0.02, 0.85, 6), -1.15, 0.68, 0);
      addShape(new THREE.CylinderGeometry(0.02, 0.02, 0.65, 6), 1.15, 0.78, 0);
    }} else if (name === "gavel") {{
      addShape(new THREE.CylinderGeometry(0.95, 1.05, 0.26, 20), 0.3, -0.95, 0);
      addShape(new THREE.CylinderGeometry(0.38, 0.38, 1.2, 16), 0.3, 0.15, 0, 0, 0, Math.PI / 2);
      addShape(new THREE.CylinderGeometry(0.08, 0.1, 2.1, 10), -0.75, 0.15, 0, 0, 0, Math.PI / 2);
    }} else if (name === "bars") {{
      addShape(new THREE.BoxGeometry(2.6, 0.14, 0.18), 0, 1.35, 0);
      addShape(new THREE.BoxGeometry(2.6, 0.14, 0.18), 0, -1.05, 0);
      for (let i = -2; i <= 2; i++) {{
        addShape(new THREE.CylinderGeometry(0.055, 0.055, 2.35, 10), i * 0.52, 0.15, 0);
      }}
    }} else if (name === "columns") {{
      addShape(new THREE.BoxGeometry(2.9, 0.22, 1.1), 0, -1.05, 0);
      addShape(new THREE.BoxGeometry(2.9, 0.24, 1.1), 0, 1.2, 0);
      for (const cx of [-0.95, 0, 0.95]) {{
        addShape(new THREE.CylinderGeometry(0.22, 0.25, 2.05, 14), cx, 0.08, 0);
      }}
    }} else if (name === "cube") {{
      addShape(new THREE.BoxGeometry(1.8, 1.8, 1.8), 0, 0.15, 0);
    }} else if (name === "torus") {{
      addShape(new THREE.TorusGeometry(1.15, 0.38, 14, 32), 0, 0.2, 0);
    }} else if (name === "sphere") {{
      addShape(new THREE.IcosahedronGeometry(1.35, 2), 0, 0.2, 0);
    }} else {{
      addShape(new THREE.BoxGeometry(0.32, 2.65, 0.32), 0, 0.15, 0);
      addShape(new THREE.BoxGeometry(1.65, 0.32, 0.32), 0, 0.65, 0);
    }}
  }};

  let lastProgress = 0;
  const renderAt = (p) => {{
    lastProgress = p;
    const angle = p * Math.PI * 2 * cfg.rotTurns;
    if (cfg.cameraOrbit) {{
      camera.position.x = Math.sin(angle) * cfg.camDist;
      camera.position.z = Math.cos(angle) * cfg.camDist;
      camera.position.y = cfg.camElev + Math.sin(p * Math.PI) * 0.22;
      camera.lookAt(0, 0.2, 0);
    }} else {{
      subject.rotation.y = angle;
    }}
    renderer.render(scene, camera);
  }};

  window.__hf3d = window.__hf3d || {{}};
  window.__hf3d[cfg.sceneId] = renderAt;

  if (cfg.model) {{
    const loader = new GLTFLoader();
    window.__hf3dReady = (window.__hf3dReady || Promise.resolve()).then(
      () => new Promise((resolve) => {{
        loader.load(
          cfg.model,
          (gltf) => {{
            const root = gltf.scene;
            const box = new THREE.Box3().setFromObject(root);
            const size = new THREE.Vector3();
            const center = new THREE.Vector3();
            box.getSize(size);
            box.getCenter(center);
            const maxDim = Math.max(size.x, size.y, size.z) || 1;
            const normScale = 2.4 / maxDim;
            root.scale.setScalar(normScale);
            root.position.set(-center.x * normScale, -center.y * normScale + 0.15, -center.z * normScale);
            root.traverse((child) => {{
              if (child.isMesh) {{
                if (cfg.renderStyle === "edges") {{
                  const edges = new THREE.LineSegments(new THREE.EdgesGeometry(child.geometry, 20), lineMat);
                  child.add(edges);
                  child.material = new THREE.MeshBasicMaterial({{ color: new THREE.Color(bgHex), polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1 }});
                }} else if (cfg.renderStyle === "wireframe") {{
                  child.material = wireMat;
                }} else {{
                  child.material = solidMat;
                }}
              }}
            }});
            subject.add(root);
            renderAt(lastProgress);
            resolve();
          }},
          undefined,
          () => {{
            buildPreset(cfg.preset);
            renderAt(lastProgress);
            resolve();
          }}
        );
      }})
    );
  }} else {{
    buildPreset(cfg.preset);
    renderAt(0);
  }}
}}
</script>"""

    markup = f"""
    <div id="{scene_id}_3d_wrap" class="ng-3d-wrap">
      {title_html}
      <canvas id="{scene_id}_canvas3d" class="ng-3d-canvas" width="{width}" height="{height}" data-layout-ignore></canvas>
      {sub_html}
      {module_script}
    </div>"""

    gsap = (
        f"(() => {{\n"
        f"  const proxy = {{ p: 0 }};\n"
        f'  tl.to(proxy, {{ p: 1, duration: {dur:.3f}, ease: "none", onUpdate: () => {{ if (window.__hf3d && window.__hf3d["{scene_id}"]) window.__hf3d["{scene_id}"](proxy.p); }} }}, {start:.3f});\n'
        f"}})();"
    )
    return markup, gsap


def _render_video_clip(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """
    Componente híbrido para integrar clips de video reales (presentador a cámara 'cut.mp4',
    screencasts de terminal/IDE o B-roll en assets/videos/) dentro de un storyboard multi-escena.
    Soporta layout_mode: 'card' (marco centrado simétrico), 'full' (escenario completo) y
    'pip' (ventana combinada con panel de puntos clave), cumpliendo el contrato data-start /
    data-duration determinista de HyperFrames.
    """
    src_raw = str(props.get("src", "cut.mp4")).strip() or "cut.mp4"
    if src_raw.startswith("../../assets/"):
        src_raw = src_raw.removeprefix("../../")
    elif src_raw != "cut.mp4" and "/" not in src_raw and "\\" not in src_raw:
        src_raw = f"assets/videos/{src_raw}"
    src_attr = html.escape(src_raw, quote=True)

    layout_mode = str(props.get("layout_mode", "card")).strip().lower()
    if layout_mode not in {"card", "full", "pip"}:
        layout_mode = "card"

    tag = html.escape(str(props.get("tag", "")).strip(), quote=False)
    title = html.escape(str(props.get("title", "")).strip(), quote=False)
    subtitle = html.escape(str(props.get("subtitle", "")).strip(), quote=False)
    raw_items = [html.escape(str(it), quote=False) for it in (props.get("items") or [])[:5]]
    muted_attr = " muted" if bool(props.get("muted", True)) else ""

    video_el = (
        f'<video id="{scene_id}_vid_el" class="ng-vid-el" src="{src_attr}" '
        f'data-start="{start:.2f}" data-duration="{dur:.2f}"{muted_attr} playsinline></video>'
    )
    tag_html = f'<div class="ng-vid-tag" data-layout-ignore>{tag}</div>' if tag else ""
    title_html = f'<h3 class="ng-vid-title">{title}</h3>' if title else ""
    sub_html = f'<p class="ng-vid-sub">{subtitle}</p>' if subtitle else ""

    t_in = start + 0.06
    gsap_lines: list[str] = []

    if layout_mode == "full":
        caption_block = (
            f'<div id="{scene_id}_vid_overlay" class="ng-vid-overlay">{tag_html}{title_html}{sub_html}</div>'
            if (tag or title or subtitle)
            else ""
        )
        markup = f"""
    <div id="{scene_id}_vid_wrap" class="ng-vid-wrap ng-vid-mode-full">
      <div id="{scene_id}_vid_frame" class="ng-vid-frame ng-vid-frame-full">
        {video_el}
        {caption_block}
      </div>
    </div>"""
        gsap_lines.append(
            f'tl.fromTo("#{scene_id}_vid_frame", {{ opacity: 0, scale: 0.96 }}, {{ opacity: 1, scale: 1, duration: 0.38, ease: "power2.out" }}, {t_in:.3f});'
        )
        if caption_block:
            gsap_lines.append(
                f'tl.fromTo("#{scene_id}_vid_overlay", {{ opacity: 0, y: 18 }}, {{ opacity: 1, y: 0, duration: 0.36, ease: "power2.out" }}, {t_in + 0.16:.3f});'
            )
    elif layout_mode == "pip":
        items_li = "".join(
            f'<li id="{scene_id}_vitem_{idx}" class="ng-vid-item" style="opacity: 0;">{it}</li>'
            for idx, it in enumerate(raw_items)
        )
        list_html = f'<ul class="ng-vid-list">{items_li}</ul>' if raw_items else ""
        markup = f"""
    <div id="{scene_id}_vid_wrap" class="ng-vid-wrap ng-vid-mode-pip">
      <div id="{scene_id}_vid_frame" class="ng-vid-frame ng-vid-frame-pip">
        {video_el}
      </div>
      <div id="{scene_id}_vid_panel" class="ng-vid-panel">
        {tag_html}
        {title_html}
        {sub_html}
        {list_html}
      </div>
    </div>"""
        gsap_lines.append(
            f'tl.fromTo("#{scene_id}_vid_frame", {{ opacity: 0, y: 24, scale: 0.94 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.4, ease: "power2.out" }}, {t_in:.3f});'
        )
        gsap_lines.append(
            f'tl.fromTo("#{scene_id}_vid_panel", {{ opacity: 0, y: 20 }}, {{ opacity: 1, y: 0, duration: 0.38, ease: "power2.out" }}, {t_in + 0.12:.3f});'
        )
        for idx in range(len(raw_items)):
            gsap_lines.append(
                f'tl.fromTo("#{scene_id}_vitem_{idx}", {{ opacity: 0, x: -14 }}, {{ opacity: 1, x: 0, duration: 0.3, ease: "power2.out" }}, {t_in + 0.24 + idx * 0.18:.3f});'
            )
    else:
        meta_block = (
            f'<div id="{scene_id}_vid_meta" class="ng-vid-meta">{tag_html}{title_html}{sub_html}</div>'
            if (tag or title or subtitle)
            else ""
        )
        markup = f"""
    <div id="{scene_id}_vid_wrap" class="ng-vid-wrap ng-vid-mode-card">
      <div id="{scene_id}_vid_frame" class="ng-vid-frame ng-vid-frame-card">
        {video_el}
      </div>
      {meta_block}
    </div>"""
        gsap_lines.append(
            f'tl.fromTo("#{scene_id}_vid_frame", {{ opacity: 0, y: 28, scale: 0.94 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.42, ease: "power2.out" }}, {t_in:.3f});'
        )
        if meta_block:
            gsap_lines.append(
                f'tl.fromTo("#{scene_id}_vid_meta", {{ opacity: 0, y: 14 }}, {{ opacity: 1, y: 0, duration: 0.34, ease: "power2.out" }}, {t_in + 0.16:.3f});'
            )

    return markup, "\n".join(gsap_lines)


def _resolve_manim_clip_filename(props: dict[str, Any]) -> str:
    """Resuelve el nombre de archivo de video (.mp4/.webm) para una escena manim_clip."""
    src_raw = str(props.get("src", "")).strip()
    if src_raw:
        return src_raw
    script_raw = str(props.get("script", "")).strip()
    scene_cls = str(props.get("scene_class", "")).strip()
    slug_raw = str(props.get("slug", "")).strip()
    ext = "webm" if bool(props.get("transparent", False)) else "mp4"
    if slug_raw:
        base = re.sub(r"[^a-zA-Z0-9_\-]+", "_", slug_raw.lower()).strip("_") or "manim_clip"
        return f"{base}.{ext}"
    if script_raw:
        stem = Path(script_raw).stem
        raw_name = f"{stem}_{scene_cls}" if scene_cls else stem
        base = re.sub(r"[^a-zA-Z0-9_\-]+", "_", raw_name.lower()).strip("_") or "manim_clip"
        return f"{base}.{ext}"
    return "cut.mp4"


def _render_manim_clip(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """
    Componente de primera clase para animaciones matemáticas/algorítmicas de Manim.
    Acepta un clip pre-renderizado ('src') o un script ('script' + 'scene_class') compilado
    automáticamente por video_pipeline.integrations.manim, reutilizando el contrato determinista de video_clip.
    """
    effective_props = dict(props)
    effective_props["src"] = _resolve_manim_clip_filename(props)
    effective_props.setdefault("muted", True)
    return _render_video_clip(scene_id, effective_props, start, dur)


def _resolve_blender_clip_filename(props: dict[str, Any]) -> str:
    """Resuelve el nombre de archivo de video (.mp4/.webm) para una escena blender_clip."""
    src_raw = str(props.get("src", "")).strip()
    if src_raw:
        return src_raw
    slug_raw = str(props.get("slug", "")).strip()
    preset_raw = str(props.get("preset", "")).strip()
    script_raw = str(props.get("script", "")).strip()
    ext = "webm" if bool(props.get("transparent", False)) else "mp4"
    raw_name = slug_raw or preset_raw or (Path(script_raw).stem if script_raw else "")
    if raw_name:
        base = re.sub(r"[^a-zA-Z0-9_\-]+", "_", raw_name.lower()).strip("_") or "blender_clip"
        return f"{base}.{ext}"
    return "cut.mp4"


def _render_blender_clip(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """
    Componente de primera clase para planos 3D cinematográficos de Blender (EEVEE).
    Acepta un clip pre-renderizado ('src'), un preset oficial ('preset') o un script ('script')
    compilado bajo demanda con caché SHA-256, montado por defecto en modo 'full'.
    """
    effective_props = dict(props)
    effective_props["src"] = _resolve_blender_clip_filename(props)
    effective_props.setdefault("muted", True)
    effective_props.setdefault("layout_mode", "full")
    return _render_video_clip(scene_id, effective_props, start, dur)
