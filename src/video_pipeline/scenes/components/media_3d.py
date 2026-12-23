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
    }} else if (name === "rubik_burst") {{
      const palette = [0xef4444, 0xf97316, 0xfacc15, 0x22c55e, 0x3b82f6, 0xa855f7];
      const cellSize = 0.44;
      const gap = 0.06;
      const step = cellSize + gap;
      const cubies = [];
      let idx = 0;
      for (let gx = -1; gx <= 1; gx++) {{
        for (let gy = -1; gy <= 1; gy++) {{
          for (let gz = -1; gz <= 1; gz++) {{
            const cGeo = new THREE.BoxGeometry(cellSize, cellSize, cellSize);
            let obj;
            if (cfg.renderStyle === "edges") {{
              const cMat = new THREE.LineBasicMaterial({{ color: palette[idx % palette.length] }});
              obj = new THREE.LineSegments(new THREE.EdgesGeometry(cGeo, 18), cMat);
            }} else if (cfg.renderStyle === "wireframe") {{
              const cMat = new THREE.MeshBasicMaterial({{ color: palette[idx % palette.length], wireframe: true }});
              obj = new THREE.Mesh(cGeo, cMat);
            }} else {{
              const cMat = new THREE.MeshStandardMaterial({{ color: palette[idx % palette.length], roughness: 0.32, metalness: 0.12 }});
              obj = new THREE.Mesh(cGeo, cMat);
            }}
            const bx = gx * step;
            const by = gy * step + 0.15;
            const bz = gz * step;
            obj.position.set(bx, by, bz);
            subject.add(obj);
            const len = Math.hypot(gx, gy, gz) || 1;
            cubies.push({{
              obj,
              bx,
              by,
              bz,
              dx: (gx / len) * 1.45,
              dy: (gy / len) * 1.45,
              dz: (gz / len) * 1.45,
              spin: ((idx % 5) - 2) * 0.9,
            }});
            idx++;
          }}
        }}
      }}
      subject.userData.rubikCubies = cubies;
    }} else {{
      addShape(new THREE.BoxGeometry(0.32, 2.65, 0.32), 0, 0.15, 0);
      addShape(new THREE.BoxGeometry(1.65, 0.32, 0.32), 0, 0.65, 0);
    }}
  }};

  let lastProgress = 0;
  const renderAt = (p) => {{
    lastProgress = p;
    const angle = p * Math.PI * 2 * cfg.rotTurns;
    if (subject.userData.rubikCubies) {{
      const burst = Math.sin(Math.min(1, Math.max(0, p)) * Math.PI);
      const easeBurst = burst * burst * (3 - 2 * burst);
      for (const c of subject.userData.rubikCubies) {{
        c.obj.position.set(
          c.bx + c.dx * easeBurst,
          c.by + c.dy * easeBurst,
          c.bz + c.dz * easeBurst
        );
        c.obj.rotation.set(
          easeBurst * c.spin * 1.4,
          easeBurst * c.spin * 1.8,
          easeBurst * c.spin * 0.8
        );
      }}
      subject.rotation.x = 0.38 + p * 0.45;
      subject.rotation.y = angle;
    }}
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
    Soporta layout_mode: 'card' (marco centrado simétrico), 'full' (pantalla completa) y
    'pip' (presentador en tarjeta superior + panel inferior 'list', 'timeline' NLE o 'terminal'),
    visor opcional 'rec_hud', y sincronización de segmentos por escena ('sync_to_scene' / 'clip_start').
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

    panel_mode = str(props.get("panel_mode", "list")).strip().lower()
    if panel_mode not in {"list", "timeline", "terminal"}:
        panel_mode = "list"

    rec_hud = bool(props.get("rec_hud", False))
    look_filters = {
        "none": "",
        "bw": "grayscale(1) contrast(1.08)",
        "bw_noir": "grayscale(1) contrast(1.26) brightness(0.95)",
        "cinema_warm": "contrast(1.06) saturate(1.08) sepia(0.12)",
        "cinema_cool": "contrast(1.08) saturate(0.94) hue-rotate(-6deg)",
        "muted": "saturate(0.55) contrast(1.05)",
    }
    look = str(props.get("look", "none")).strip().lower()
    if look not in look_filters:
        look = "none"
    tag = html.escape(str(props.get("tag", "")).strip(), quote=False)
    title = html.escape(str(props.get("title", "")).strip(), quote=False)
    subtitle = html.escape(str(props.get("subtitle", "")).strip(), quote=False)
    raw_items = [html.escape(str(it), quote=False) for it in (props.get("items") or [])[:5]]
    muted_attr = " muted" if bool(props.get("muted", True)) else ""
    obj_pos = str(props.get("object_position", "")).strip()
    obj_pos_attr = (
        f' style="object-position: {html.escape(obj_pos, quote=True)};"' if obj_pos else ""
    )
    is_opening = start <= 0.01

    vid_cls = f"ng-vid-el ng-vid-look-{look}" if look != "none" else "ng-vid-el"
    video_el = (
        f'<video id="{scene_id}_vid_el" class="{vid_cls}" src="{src_attr}" '
        f'data-start="{start:.2f}" data-duration="{dur:.2f}"{muted_attr}{obj_pos_attr} playsinline></video>'
    )
    rec_hud_html = ""
    if rec_hud:
        tc_sec = int(max(0.0, start))
        tc_label = f"{tc_sec // 60:02d}:{tc_sec % 60:02d}"
        rec_hud_html = f"""
        <div class="ng-vid-rec-hud" aria-hidden="true" data-layout-ignore>
          <span class="ng-vid-rec-corner ng-vid-rc-tl"></span>
          <span class="ng-vid-rec-corner ng-vid-rc-tr"></span>
          <span class="ng-vid-rec-corner ng-vid-rc-bl"></span>
          <span class="ng-vid-rec-corner ng-vid-rc-br"></span>
          <div class="ng-vid-rec-top">
            <span class="ng-vid-rec-badge"><span class="ng-vid-rec-dot"></span>REC</span>
            <span class="ng-vid-rec-tc">{tc_label}</span>
          </div>
        </div>"""

    tag_html = f'<div class="ng-vid-tag" data-layout-ignore>{tag}</div>' if tag else ""
    title_html = f'<h3 class="ng-vid-title">{title}</h3>' if title else ""
    sub_html = f'<p class="ng-vid-sub">{subtitle}</p>' if subtitle else ""

    t_in = 0.0 if is_opening else start + 0.06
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
        {rec_hud_html}
        {caption_block}
      </div>
    </div>"""
        ken_burns = bool(props.get("ken_burns", True))
        if is_opening:
            if ken_burns:
                gsap_lines.append(
                    f'tl.fromTo("#{scene_id}_vid_frame", {{ scale: 1.0 }}, {{ scale: 1.03, duration: {max(0.4, dur):.3f}, ease: "none" }}, 0.000);'
                )
        else:
            if ken_burns:
                gsap_lines.append(
                    f'tl.fromTo("#{scene_id}_vid_frame", {{ scale: 0.98 }}, {{ scale: 1, duration: 0.34, ease: "power2.out", immediateRender: false }}, {start:.3f});'
                )
        if caption_block:
            gsap_lines.append(
                f'tl.fromTo("#{scene_id}_vid_overlay", {{ opacity: 0, y: 18 }}, {{ opacity: 1, y: 0, duration: 0.36, ease: "power2.out", immediateRender: false }}, {t_in + 0.16:.3f});'
            )
    elif layout_mode == "pip":
        if panel_mode == "timeline":
            track_label = html.escape(
                str(props.get("track_label", "EDICIÓN AUTOMÁTICA")).strip() or "EDICIÓN AUTOMÁTICA",
                quote=False,
            )
            vid_widths = (12, 8, 15, 7, 11, 14, 9, 13, 11)
            cap_widths = (9, 7, 11, 6, 10, 8, 12, 9, 7, 10, 11)
            vid_blocks = "".join(
                f'<span class="ng-vid-tl-clip" style="flex:{w};"></span>' for w in vid_widths
            )
            cap_blocks = "".join(
                f'<span class="ng-vid-tl-cap" style="flex:{w};"></span>' for w in cap_widths
            )
            panel_inner = f"""
        <div class="ng-vid-tl-head" data-layout-ignore>
          <span class="ng-vid-tl-title">{track_label}</span>
          <span class="ng-vid-tl-meta">30 FPS · SYNC</span>
        </div>
        <div class="ng-vid-tl-stage" data-layout-ignore>
          <div class="ng-vid-tl-row">
            <span class="ng-vid-tl-icon">V1</span>
            <div class="ng-vid-tl-track">{vid_blocks}</div>
          </div>
          <div class="ng-vid-tl-row">
            <span class="ng-vid-tl-icon ng-vid-tl-icon-aa">Aa</span>
            <div class="ng-vid-tl-track">{cap_blocks}</div>
          </div>
          <div class="ng-vid-tl-row">
            <span class="ng-vid-tl-icon">A1</span>
            <div class="ng-vid-tl-track ng-vid-tl-audio"></div>
          </div>
          <div id="{scene_id}_vid_playhead" class="ng-vid-tl-playhead"></div>
        </div>"""
            gsap_lines.append(
                f'tl.fromTo("#{scene_id}_vid_playhead", {{ x: 0 }}, {{ x: 740, duration: {max(0.5, dur - 0.1):.3f}, ease: "none" }}, {t_in:.3f});'
            )
        elif panel_mode == "terminal":
            term_title = html.escape(
                str(props.get("terminal_title", "Claude Code")).strip() or "Claude Code",
                quote=False,
            )
            cmd_raw = str(props.get("command", "> /editar")).strip() or "> /editar"
            cmd_js = json.dumps(cmd_raw, ensure_ascii=False)
            panel_inner = f"""
        <div class="ng-vid-term-bar" data-layout-ignore>
          <span class="ng-vid-term-dots"><i></i><i></i><i></i></span>
          <span class="ng-vid-term-title">{term_title}</span>
        </div>
        <div class="ng-vid-term-box">
          <span id="{scene_id}_vid_cmd" class="ng-vid-term-cmd"></span><span id="{scene_id}_vid_cur" class="ng-vid-term-cur"></span>
        </div>"""
            type_dur = max(0.45, min(1.8, dur * 0.55))
            gsap_lines.append(
                f"""(() => {{
  const full = {cmd_js};
  const el = document.getElementById("{scene_id}_vid_cmd");
  const proxy = {{ n: 0 }};
  tl.to(proxy, {{
    n: full.length,
    duration: {type_dur:.3f},
    ease: "none",
    onUpdate: () => {{ if (el) el.textContent = full.slice(0, Math.round(proxy.n)); }}
  }}, {t_in + 0.12:.3f});
}})();"""
            )
        else:
            items_li = "".join(
                f'<li id="{scene_id}_vitem_{idx}" class="ng-vid-item" style="opacity: 0;">{it}</li>'
                for idx, it in enumerate(raw_items)
            )
            list_html = f'<ul class="ng-vid-list">{items_li}</ul>' if raw_items else ""
            panel_inner = f"{tag_html}{title_html}{sub_html}{list_html}"
            for idx in range(len(raw_items)):
                gsap_lines.append(
                    f'tl.fromTo("#{scene_id}_vitem_{idx}", {{ opacity: 0, x: -14 }}, {{ opacity: 1, x: 0, duration: 0.3, ease: "power2.out" }}, {t_in + 0.24 + idx * 0.18:.3f});'
                )

        panel_cls = f"ng-vid-panel ng-vid-panel-{panel_mode}"
        markup = f"""
    <div id="{scene_id}_vid_wrap" class="ng-vid-wrap ng-vid-mode-pip">
      <div id="{scene_id}_vid_frame" class="ng-vid-frame ng-vid-frame-pip">
        {video_el}
        {rec_hud_html}
      </div>
      <div id="{scene_id}_vid_panel" class="{panel_cls}">
        {panel_inner}
      </div>
    </div>"""
        if is_opening:
            gsap_lines.insert(
                0,
                f'tl.fromTo("#{scene_id}_vid_frame", {{ scale: 0.96 }}, {{ scale: 1, duration: 0.38, ease: "power2.out" }}, 0.000);',
            )
        else:
            gsap_lines.insert(
                0,
                f'tl.fromTo("#{scene_id}_vid_frame", {{ y: 18, scale: 0.96 }}, {{ y: 0, scale: 1, duration: 0.36, ease: "power2.out", immediateRender: false }}, {start:.3f});',
            )
        gsap_lines.insert(
            1,
            f'tl.fromTo("#{scene_id}_vid_panel", {{ opacity: 0, y: 20 }}, {{ opacity: 1, y: 0, duration: 0.36, ease: "power2.out", immediateRender: false }}, {t_in + 0.08:.3f});',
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
        {rec_hud_html}
      </div>
      {meta_block}
    </div>"""
        if is_opening:
            gsap_lines.append(
                f'tl.fromTo("#{scene_id}_vid_frame", {{ scale: 0.96 }}, {{ scale: 1, duration: 0.38, ease: "power2.out" }}, 0.000);'
            )
        else:
            gsap_lines.append(
                f'tl.fromTo("#{scene_id}_vid_frame", {{ y: 20, scale: 0.96 }}, {{ y: 0, scale: 1, duration: 0.38, ease: "power2.out", immediateRender: false }}, {start:.3f});'
            )
        if meta_block:
            gsap_lines.append(
                f'tl.fromTo("#{scene_id}_vid_meta", {{ opacity: 0, y: 14 }}, {{ opacity: 1, y: 0, duration: 0.34, ease: "power2.out", immediateRender: false }}, {t_in + 0.16:.3f});'
            )

    # Impact frames deterministas (sakuga B/N, inversión o destello blanco en instantes clave)
    raw_impacts = props.get("impact_frames")
    if isinstance(raw_impacts, list):
        impact_filters = {
            "bw": "grayscale(1) contrast(3.4) brightness(1.35)",
            "invert": "invert(1) contrast(2.4)",
            "flash": "brightness(3.0) contrast(1.4)",
        }
        for imp in raw_impacts:
            if not isinstance(imp, dict):
                continue
            rel_t = max(0.0, float(imp.get("at", 0.0)))
            if rel_t >= dur:
                continue
            imp_dur = max(0.033, min(0.35, float(imp.get("duration", 0.08))))
            imp_style = str(imp.get("style", "bw")).strip().lower()
            flt = impact_filters.get(imp_style, impact_filters["bw"])
            t_abs = round(start + rel_t, 3)
            t_end = round(min(start + dur, t_abs + imp_dur), 3)
            restore_filter = look_filters[look] or "none"
            gsap_lines.append(f'tl.set("#{scene_id}_vid_el", {{ filter: "{flt}" }}, {t_abs:.3f});')
            gsap_lines.append(
                f'tl.set("#{scene_id}_vid_el", {{ filter: "{restore_filter}" }}, {t_end:.3f});'
            )

    # Camera shakes deterministas con amortiguación exponencial y sobre-escala anti-bordes
    raw_shakes = props.get("camera_shakes")
    if isinstance(raw_shakes, list):
        shake_pattern = (
            (1.0, -0.7, 1.2),
            (-0.85, 0.8, -1.0),
            (0.65, 0.55, 0.75),
            (-0.45, -0.5, -0.5),
            (0.22, 0.2, 0.25),
        )
        for shk in raw_shakes:
            if not isinstance(shk, dict):
                continue
            rel_t = max(0.0, float(shk.get("at", 0.0)))
            if rel_t >= dur:
                continue
            intensity = max(2.0, min(60.0, float(shk.get("intensity", 16.0))))
            shk_dur = max(0.10, min(1.0, float(shk.get("duration", 0.26))))
            step_d = round(shk_dur / (len(shake_pattern) + 1), 3)
            scale_pad = round(1.0 + min(0.12, (intensity * 2.2) / 1080.0 + 0.02), 3)
            t_cur = start + rel_t
            for dx_f, dy_f, rot_f in shake_pattern:
                dx = round(intensity * dx_f, 1)
                dy = round(intensity * dy_f, 1)
                rot = round(min(3.5, (intensity / 14.0) * rot_f), 2)
                gsap_lines.append(
                    f'tl.to("#{scene_id}_vid_frame", {{ x: {dx}, y: {dy}, rotation: {rot}, scale: {scale_pad}, duration: {step_d:.3f}, ease: "power1.out" }}, {t_cur:.3f});'
                )
                t_cur += step_d
            gsap_lines.append(
                f'tl.to("#{scene_id}_vid_frame", {{ x: 0, y: 0, rotation: 0, scale: 1, duration: {step_d:.3f}, ease: "power2.out" }}, {t_cur:.3f});'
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


def _normalize_video_rel_src(raw_val: str, *, default_name: str = "cut.mp4") -> str:
    src_raw = raw_val.strip() or default_name
    if src_raw.startswith("../../assets/"):
        return src_raw.removeprefix("../../")
    if src_raw != "cut.mp4" and "/" not in src_raw and "\\" not in src_raw:
        return f"assets/videos/{src_raw}"
    return src_raw


def _resolve_subject_depth_fg_filename(props: dict[str, Any]) -> str:
    """Resuelve el archivo de primer plano transparente (.webm) para una escena `subject_depth`."""
    fg_raw = str(props.get("fg_src", "")).strip()
    if fg_raw:
        return _normalize_video_rel_src(fg_raw, default_name="subject_matte.webm")
    slug_raw = str(props.get("slug", "")).strip()
    if slug_raw:
        base = re.sub(r"[^a-zA-Z0-9_\-]+", "_", slug_raw.lower()).strip("_") or "subject_matte"
        return f"assets/videos/{base}.webm"
    src_raw = str(props.get("src", "cut.mp4")).strip() or "cut.mp4"
    stem = Path(src_raw).stem
    base = re.sub(r"[^a-zA-Z0-9_\-]+", "_", stem.lower()).strip("_") or "subject"
    return f"assets/videos/{base}_matte.webm"


def _resolve_subject_depth_bg_filename(props: dict[str, Any]) -> str:
    """Resuelve el video base para `subject_depth`, usando segmento sincronizado si `auto_matte` y `matte_start > 0`."""
    if bool(props.get("auto_matte", False)) and float(props.get("matte_start", 0.0) or 0.0) > 0.0:
        fg_path = _resolve_subject_depth_fg_filename(props)
        fg_stem = Path(fg_path).stem
        return f"assets/videos/{fg_stem}_bg.mp4"
    return _normalize_video_rel_src(str(props.get("src", "cut.mp4")), default_name="cut.mp4")


def _render_subject_depth(
    scene_id: str, props: dict[str, Any], start: float, dur: float
) -> tuple[str, str]:
    """
    Componente cinematográfico de profundidad por 3 capas sincronizadas:
      1. Fondo: clip de video original (`src`, por defecto `cut.mp4`).
      2. Capa intermedia (detrás del sujeto): tipografía cinética (`text`, `kicker`, `subtext`)
         y anillo orbital SVG opcional (`orbit_ring`).
      3. Primer plano: sujeto recortado con canal alfa (`fg_src` o generado bajo demanda vía
         `auto_matte: true` por `video_pipeline.integrations.image.video_matting`).
    Cumple estrictamente el contrato determinista HyperFrames (id único, data-start, data-duration,
    cero transition CSS y cero letterSpacing en GSAP).
    """
    bg_src = _resolve_subject_depth_bg_filename(props)
    fg_src = _resolve_subject_depth_fg_filename(props)

    bg_attr = html.escape(bg_src, quote=True)
    fg_attr = html.escape(fg_src, quote=True)

    text_raw = str(props.get("text", "TEXTO")).strip() or "TEXTO"
    kicker_raw = str(props.get("kicker", "")).strip()
    subtext_raw = str(props.get("subtext", "")).strip()

    text_html = html.escape(text_raw, quote=False)
    kicker_html = (
        f'<div id="{scene_id}_sd_kicker" class="ng-sd-kicker" data-layout-ignore>{html.escape(kicker_raw, quote=False)}</div>'
        if kicker_raw
        else ""
    )
    subtext_html = (
        f'<div id="{scene_id}_sd_sub" class="ng-sd-sub">{html.escape(subtext_raw, quote=False)}</div>'
        if subtext_raw
        else ""
    )

    text_style = str(props.get("text_style", "extruded")).strip().lower()
    if text_style not in {"bold_clean", "extruded", "outline"}:
        text_style = "extruded"

    layout_mode = str(props.get("layout_mode", "full")).strip().lower()
    if layout_mode not in {"full", "card"}:
        layout_mode = "full"

    aspect_map = {
        "16:9": "16 / 9",
        "9:16": "9 / 16",
        "4:5": "4 / 5",
        "1:1": "1 / 1",
    }
    aspect_raw = str(props.get("aspect_ratio", "auto")).strip().lower()
    stage_aspect_style = (
        f' style="aspect-ratio: {aspect_map[aspect_raw]};"'
        if layout_mode == "card" and aspect_raw in aspect_map
        else ""
    )

    motion = str(props.get("motion", "pop_up")).strip().lower()
    if motion not in {"pop_up", "slide_rise", "zoom_punch"}:
        motion = "pop_up"

    font_size = max(48, min(320, int(props.get("font_size", 156))))
    offset_y = max(-40.0, min(40.0, float(props.get("offset_y", -8.0))))
    orbit_ring = bool(props.get("orbit_ring", False))
    muted_attr = " muted" if bool(props.get("muted", True)) else ""

    custom_color = str(props.get("text_color", "")).strip()
    color_style = (
        f"color: {html.escape(custom_color, quote=True)}; "
        if re.fullmatch(r"#[0-9a-fA-F]{3,8}", custom_color)
        else ""
    )

    orbit_svg = ""
    if orbit_ring:
        orbit_svg = (
            f'<svg id="{scene_id}_sd_orbit" class="ng-sd-orbit" viewBox="0 0 900 320" '
            f'aria-hidden="true" data-layout-ignore>'
            f'<ellipse id="{scene_id}_sd_orbit_ring" cx="450" cy="160" rx="400" ry="96" '
            f'fill="none" stroke="var(--scene-accent, var(--accent-primary))" '
            f'stroke-width="4" stroke-dasharray="18 12" opacity="0.88" />'
            f'<circle id="{scene_id}_sd_orbit_dot" cx="850" cy="160" r="10" '
            f'fill="var(--scene-accent, var(--accent-primary))" />'
            f"</svg>"
        )

    bg_video = (
        f'<video id="{scene_id}_sd_bg" class="ng-sd-video ng-sd-bg" src="{bg_attr}" '
        f'data-start="{start:.2f}" data-duration="{dur:.2f}"{muted_attr} playsinline></video>'
    )
    fg_video = (
        f'<video id="{scene_id}_sd_fg" class="ng-sd-video ng-sd-fg" src="{fg_attr}" '
        f'data-start="{start:.2f}" data-duration="{dur:.2f}" muted playsinline data-layout-ignore></video>'
    )

    markup = f"""
    <div id="{scene_id}_sd_wrap" class="ng-sd-wrap ng-sd-mode-{layout_mode}">
      <div id="{scene_id}_sd_stage" class="ng-sd-stage ng-sd-stage-{layout_mode}"{stage_aspect_style}>
        {bg_video}
        <div id="{scene_id}_sd_mid" class="ng-sd-mid">
          <div class="ng-sd-mid-inner" style="transform: translateY({offset_y:.1f}%);">
            {orbit_svg}
            {kicker_html}
            <h2 id="{scene_id}_sd_text" class="ng-sd-text ng-sd-style-{text_style}" style="{color_style}font-size: {font_size}px;">{text_html}</h2>
            {subtext_html}
          </div>
        </div>
        {fg_video}
      </div>
    </div>"""

    t_in = start + 0.08
    gsap_lines: list[str] = [
        f'tl.fromTo("#{scene_id}_sd_stage", {{ opacity: 0, scale: 0.97 }}, {{ opacity: 1, scale: 1, duration: 0.34, ease: "power2.out", immediateRender: false }}, {start:.3f});',
    ]

    if motion == "slide_rise":
        gsap_lines.append(
            f'tl.fromTo("#{scene_id}_sd_text", {{ opacity: 0, y: 110 }}, {{ opacity: 1, y: 0, duration: 0.52, ease: "power3.out", immediateRender: false }}, {t_in:.3f});'
        )
    elif motion == "zoom_punch":
        gsap_lines.append(
            f'tl.fromTo("#{scene_id}_sd_text", {{ opacity: 0, scale: 1.42 }}, {{ opacity: 1, scale: 1, duration: 0.42, ease: "expo.out", immediateRender: false }}, {t_in:.3f});'
        )
    else:
        gsap_lines.append(
            f'tl.fromTo("#{scene_id}_sd_text", {{ opacity: 0, y: 54, scale: 0.84 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.48, ease: "back.out(1.6)", immediateRender: false }}, {t_in:.3f});'
        )

    if kicker_raw:
        gsap_lines.append(
            f'tl.fromTo("#{scene_id}_sd_kicker", {{ opacity: 0, y: 18 }}, {{ opacity: 1, y: 0, duration: 0.32, ease: "power2.out", immediateRender: false }}, {t_in + 0.10:.3f});'
        )
    if subtext_raw:
        gsap_lines.append(
            f'tl.fromTo("#{scene_id}_sd_sub", {{ opacity: 0, y: 18 }}, {{ opacity: 1, y: 0, duration: 0.34, ease: "power2.out", immediateRender: false }}, {t_in + 0.18:.3f});'
        )
    if orbit_ring:
        orbit_dur = max(0.8, dur - 0.16)
        gsap_lines.append(
            f'tl.fromTo("#{scene_id}_sd_orbit", {{ opacity: 0, scale: 0.82 }}, {{ opacity: 1, scale: 1, duration: 0.42, ease: "power2.out", immediateRender: false }}, {t_in:.3f});'
        )
        gsap_lines.append(
            f'tl.to("#{scene_id}_sd_orbit_ring", {{ rotation: 16, svgOrigin: "450 160", duration: {orbit_dur:.3f}, ease: "sine.inOut" }}, {t_in:.3f});'
        )
        gsap_lines.append(
            f'tl.to("#{scene_id}_sd_orbit_dot", {{ rotation: 360, svgOrigin: "450 160", duration: {orbit_dur:.3f}, ease: "none" }}, {t_in:.3f});'
        )

    return markup, "\n".join(gsap_lines)
