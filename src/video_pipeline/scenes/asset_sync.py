"""Sincronización de assets locales (imágenes, modelos 3D/Three.js, vídeo y scripts runtime) por proyecto."""

from __future__ import annotations

import json
import os
import re
import shutil
from pathlib import Path

from video_pipeline.domain.paths import (
    find_asset_in_cascade,
    resolve_asset_search_dirs,
)
from video_pipeline.domain.runtime import REPO_ROOT, resolve_gsap_vendor
from video_pipeline.scenes.components.media_3d import (
    _resolve_blender_clip_filename,
    _resolve_manim_clip_filename,
    _resolve_subject_depth_bg_filename,
    _resolve_subject_depth_fg_filename,
)
from video_pipeline.scenes.models import StoryboardSpec


def _link_or_copy(src: Path, dst: Path) -> None:
    """Enlaza `src` -> `dst` vía hardlink (0 bytes duplicados) con fallback seguro a copia."""
    if dst.exists():
        try:
            if os.path.samefile(src, dst):
                return
        except OSError:
            pass
        dst.unlink()
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def _sync_local_image_assets(project_dir: Path, storyboard: StoryboardSpec) -> None:
    """
    Copia los recortes de imagen referenciados por escenas 'image_cutout', 'retro_hero' y
    adjuntos de 'chat_prompt' desde la cascada de assets hacia <project_dir>/assets/images/
    para cumplir con el StaticGuard de HyperFrames.
    """
    for scene in storyboard.scenes:
        image_refs: list[str] = []
        if scene.component == "image_cutout":
            image_refs.append(str(scene.props.get("src", "")).strip() or "cutout.png")
        elif scene.component == "retro_hero":
            img_ref = str(scene.props.get("image_src", "")).strip()
            if img_ref:
                image_refs.append(img_ref)
        elif scene.component == "chat_prompt":
            raw_atts = scene.props.get("attachments")
            if isinstance(raw_atts, list):
                for item in raw_atts:
                    if isinstance(item, dict) and str(item.get("thumb", "")).strip():
                        image_refs.append(str(item["thumb"]).strip())

        for src_raw in image_refs:
            filename = Path(src_raw).name
            src_candidate = find_asset_in_cascade("images", filename, project_dir=project_dir)
            if src_candidate is not None and src_candidate.exists():
                dest_dir = project_dir / "assets" / "images"
                dest_dir.mkdir(parents=True, exist_ok=True)
                dest_file = dest_dir / filename
                if not dest_file.exists() or src_candidate.resolve() != dest_file.resolve():
                    shutil.copy2(src_candidate, dest_file)


def sync_three_vendor_assets(
    project_dir: Path,
    *,
    include_addons: bool = True,
) -> list[Path]:
    """
    Copia o enlaza (hardlink) el runtime ESM local de Three.js desde node_modules/three/
    y `pipeline-3d.js` hacia <project_dir>/assets/vendor/ para renderizado 100% offline.
    """
    repo_root = REPO_ROOT
    three_build = repo_root / "node_modules" / "three" / "build"
    vendor_dir = project_dir / "assets" / "vendor"
    vendor_dir.mkdir(parents=True, exist_ok=True)

    synced: list[Path] = []
    missing_core: list[str] = []
    for fname in ("three.module.js", "three.core.js"):
        src = three_build / fname
        dst = vendor_dir / fname
        if src.exists():
            _link_or_copy(src, dst)
            synced.append(dst)
        elif dst.exists():
            synced.append(dst)
        else:
            missing_core.append(fname)

    pipeline_3d_src = REPO_ROOT / "src" / "video_pipeline" / "scenes" / "js" / "pipeline-3d.js"
    if pipeline_3d_src.is_file():
        dst_p3d = vendor_dir / "pipeline-3d.js"
        _link_or_copy(pipeline_3d_src, dst_p3d)
        synced.append(dst_p3d)

    if missing_core:
        raise FileNotFoundError(
            f"No se encontró el runtime local de Three.js ({', '.join(missing_core)}) en "
            f"'{three_build}'. Ejecuta 'pnpm install' en la raíz del repositorio antes de "
            "sincronizar el runtime 3D."
        )

    if include_addons:
        three_jsm = repo_root / "node_modules" / "three" / "examples" / "jsm"
        addon_files = [
            ("loaders/GLTFLoader.js", "loaders/GLTFLoader.js"),
            ("utils/BufferGeometryUtils.js", "utils/BufferGeometryUtils.js"),
            ("utils/SkeletonUtils.js", "utils/SkeletonUtils.js"),
        ]
        missing_addons: list[str] = []
        for rel_src, rel_dst in addon_files:
            src = three_jsm / rel_src
            dst = vendor_dir / "addons" / rel_dst
            if src.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                _link_or_copy(src, dst)
                synced.append(dst)
            elif dst.exists():
                synced.append(dst)
            else:
                missing_addons.append(rel_src)
        if missing_addons:
            raise FileNotFoundError(
                f"Faltan addons de Three.js ({', '.join(missing_addons)}) en '{three_jsm}'. "
                "Ejecuta 'pnpm install' en la raíz del repositorio."
            )

    return synced


def _sync_local_3d_assets(project_dir: Path, storyboard: StoryboardSpec) -> bool:
    """
    Sincroniza el runtime ESM local de Three.js hacia <project_dir>/assets/vendor/
    y cualquier modelo .glb/.gltf referenciado por escenas 'scene_3d' hacia
    <project_dir>/assets/models/, garantizando renderizado 100% offline.
    Devuelve True si el storyboard contiene al menos una escena 'scene_3d'.
    """
    import shutil

    scenes_3d = [s for s in storyboard.scenes if s.component == "scene_3d"]
    if not scenes_3d:
        return False

    uses_model = any(str(s.props.get("model", "")).strip() for s in scenes_3d)
    sync_three_vendor_assets(project_dir, include_addons=uses_model)

    for scene in scenes_3d:
        model_raw = str(scene.props.get("model", "")).strip()
        if not model_raw:
            continue
        filename = Path(model_raw).name
        dst_models_dir = project_dir / "assets" / "models"
        dst_model = dst_models_dir / filename
        src_model = find_asset_in_cascade("models", filename, project_dir=project_dir)
        if src_model is not None and src_model.exists():
            dst_models_dir.mkdir(parents=True, exist_ok=True)
            if not dst_model.exists() or src_model.resolve() != dst_model.resolve():
                shutil.copy2(src_model, dst_model)
        elif not dst_model.exists():
            searched = ", ".join(
                str(d) for d in resolve_asset_search_dirs("models", project_dir=project_dir)
            )
            raise FileNotFoundError(
                f"No se encontró el modelo 3D '{filename}' en ninguna ruta de búsqueda ({searched}). "
                "Regístralo con 'uv run video-pipeline assets model'."
            )

    return True


def _find_local_motion_path_plugin(repo_root: Path) -> Path | None:
    """Localiza MotionPathPlugin.min.js dentro de node_modules local (HyperFrames o GSAP)."""
    return resolve_gsap_vendor("MotionPathPlugin.min.js", repo_root=repo_root)


def sync_gsap_vendor_assets(
    project_dir: Path,
    *,
    plugins: tuple[str, ...] | list[str] = (),
    include_camera: bool = False,
    include_fx: bool = False,
    repo_root: Path | None = None,
) -> list[Path]:
    """
    Sincroniza `gsap.min.js`, plugins opcionales (ej. `MotionPathPlugin`) y opcionalmente
    `pipeline-camera.js` / `pipeline-fx.js` hacia `<project_dir>/assets/vendor/` para renderizado offline.
    """
    root = repo_root or REPO_ROOT
    vendor_dir = project_dir / "assets" / "vendor"
    vendor_dir.mkdir(parents=True, exist_ok=True)

    targets = ["gsap.min.js"]
    for raw_plugin in plugins:
        clean = raw_plugin.strip()
        if not clean:
            continue
        fname = clean if clean.endswith(".js") else f"{clean}.min.js"
        if fname not in targets:
            targets.append(fname)

    synced: list[Path] = []
    missing: list[str] = []
    for fname in targets:
        src = resolve_gsap_vendor(fname, repo_root=root)
        dst = vendor_dir / fname
        if src is not None and src.is_file():
            _link_or_copy(src, dst)
            synced.append(dst)
        elif dst.is_file():
            synced.append(dst)
        else:
            missing.append(fname)

    if missing:
        raise FileNotFoundError(
            f"No se encontraron los bundles GSAP ({', '.join(missing)}) en node_modules local. "
            "Ejecuta 'pnpm install' en la raíz del repositorio antes de sincronizar vendor."
        )

    runtime_files: list[str] = []
    if include_camera:
        runtime_files.append("pipeline-camera.js")
    if include_fx:
        runtime_files.append("pipeline-fx.js")

    for rt_name in runtime_files:
        rt_src = root / "src" / "video_pipeline" / "scenes" / "js" / rt_name
        if not rt_src.is_file():
            rt_src = REPO_ROOT / "src" / "video_pipeline" / "scenes" / "js" / rt_name
        if rt_src.is_file():
            rt_dst = vendor_dir / rt_name
            _link_or_copy(rt_src, rt_dst)
            synced.append(rt_dst)

    return synced


def _sync_gsap_core_if_available(project_dir: Path) -> bool:
    """Sincroniza `gsap.min.js` hacia `<project_dir>/assets/vendor/` usando `REPO_ROOT` local."""
    if resolve_gsap_vendor("gsap.min.js", repo_root=REPO_ROOT) is None:
        return False
    sync_gsap_vendor_assets(project_dir, repo_root=REPO_ROOT)
    return True


def _sync_motion_path_plugin(project_dir: Path, used_components: set[str]) -> bool:
    """Copia MotionPathPlugin.min.js a <project_dir>/assets/vendor/ para renderizado 100% offline."""
    import shutil

    if not (used_components & {"infinite_canvas", "svg_draw"}):
        return False

    vendor_dir = project_dir / "assets" / "vendor"
    dst = vendor_dir / "MotionPathPlugin.min.js"
    src = _find_local_motion_path_plugin(REPO_ROOT)
    if src is not None:
        vendor_dir.mkdir(parents=True, exist_ok=True)
        if not dst.exists() or src.resolve() != dst.resolve():
            shutil.copy2(src, dst)
        return True
    if dst.exists():
        return True
    raise FileNotFoundError(
        "No se encontró MotionPathPlugin.min.js en node_modules local. "
        "Ejecuta 'pnpm install' en la raíz del repositorio antes de compilar escenas "
        "'infinite_canvas' o 'svg_draw'."
    )


def _storyboard_uses_camera(storyboard: StoryboardSpec) -> bool:
    """Devuelve True si el storyboard o alguna escena declara cámara 2.5D/3D o usa componentes live-camera."""
    if storyboard.camera is not None:
        return True
    return any(s.camera is not None or s.component == "code_ide_live" for s in storyboard.scenes)


def _sync_pipeline_js_runtimes(project_dir: Path, storyboard: StoryboardSpec) -> set[str]:
    """Sincroniza runtimes JS deterministas bajo demanda (`pipeline-camera.js`, `pipeline-ide.js`, `pipeline-fx.js`)."""
    needed: set[str] = set()
    if _storyboard_uses_camera(storyboard):
        needed.add("pipeline-camera.js")
    if any(s.component == "code_ide_live" for s in storyboard.scenes):
        needed.add("pipeline-ide.js")
    if any(
        s.component == "canvas_fx" and isinstance(s.props.get("layers"), list) and s.props["layers"]
        for s in storyboard.scenes
    ):
        needed.add("pipeline-fx.js")
    if not needed:
        return needed

    vendor_dir = project_dir / "assets" / "vendor"
    vendor_dir.mkdir(parents=True, exist_ok=True)
    js_dir = REPO_ROOT / "src" / "video_pipeline" / "scenes" / "js"
    for fname in sorted(needed):
        src = js_dir / fname
        if src.is_file():
            _link_or_copy(src, vendor_dir / fname)
    return needed


def _ensure_runtime_scripts(
    content: str,
    used_components: set[str],
    extra_vendor_scripts: set[str] | None = None,
) -> str:
    """Inyecta de forma idempotente MotionPathPlugin, runtimes de cámara/IDE/FX e importmap Three.js."""
    # Migrar enlaces CDN heredados de GSAP a vendor local offline
    content = re.sub(
        r'(<script\b[^>]*\bsrc=")https?://[^"]*/(gsap(?:\.min)?\.js|MotionPathPlugin(?:\.min)?\.js)("[^>]*>)',
        lambda m: f"{m.group(1)}./assets/vendor/{m.group(2)}{m.group(3)}",
        content,
    )
    if (used_components & {"infinite_canvas", "svg_draw"}) and "MotionPathPlugin" not in content:
        gsap_tag = r'(<script\s+src="[^"]*gsap(?:\.min)?\.js"[^>]*></script>)'
        mp_tag = '\n    <script src="./assets/vendor/MotionPathPlugin.min.js"></script>'
        if re.search(gsap_tag, content):
            content = re.sub(gsap_tag, lambda m: m.group(1) + mp_tag, content, count=1)

    vp_pattern = r"\s*<!-- @vp-runtimes:start -->.*?<!-- @vp-runtimes:end -->"
    if extra_vendor_scripts:
        tags = "\n".join(
            f'    <script src="./assets/vendor/{fname}"></script>'
            for fname in sorted(extra_vendor_scripts)
        )
        vp_block = f"\n    <!-- @vp-runtimes:start -->\n{tags}\n    <!-- @vp-runtimes:end -->"
        if re.search(vp_pattern, content, flags=re.DOTALL):
            content = re.sub(vp_pattern, lambda _: vp_block, content, count=1, flags=re.DOTALL)
        elif "</head>" in content:
            content = content.replace("</head>", f"{vp_block}\n  </head>", 1)
    elif re.search(vp_pattern, content, flags=re.DOTALL):
        content = re.sub(vp_pattern, "", content, count=1, flags=re.DOTALL)

    three_pattern = r"\s*<!-- @three-runtime:start -->.*?<!-- @three-runtime:end -->"
    if "scene_3d" in used_components:
        importmap_block = (
            "\n    <!-- @three-runtime:start -->\n"
            '    <script type="importmap">\n'
            "      {\n"
            '        "imports": {\n'
            '          "three": "./assets/vendor/three.module.js",\n'
            '          "three/addons/": "./assets/vendor/addons/"\n'
            "        }\n"
            "      }\n"
            "    </script>\n"
            "    <!-- @three-runtime:end -->"
        )
        if re.search(three_pattern, content, flags=re.DOTALL):
            content = re.sub(
                three_pattern, lambda _: importmap_block, content, count=1, flags=re.DOTALL
            )
        elif "</head>" in content:
            content = content.replace("</head>", f"{importmap_block}\n  </head>", 1)
    elif re.search(three_pattern, content, flags=re.DOTALL):
        content = re.sub(three_pattern, "", content, count=1, flags=re.DOTALL)

    return content


def _sync_local_video_assets(project_dir: Path, storyboard: StoryboardSpec) -> None:
    """
    Asegura que los archivos de video referenciados por escenas 'video_clip' y 'manim_clip'
    existan dentro de <project_dir>, compilando scripts Manim bajo demanda cuando corresponda
    o copiando clips desde assets/videos/ para cumplir el StaticGuard y media check de HyperFrames.
    """
    import shutil

    repo_root = REPO_ROOT
    fallback_cut = repo_root / "templates" / "talking_head_9_16" / "cut.mp4"

    # Detectar tema y overrides activos del proyecto para sincronizar compilaciones Manim bajo demanda
    project_theme = "dark_violet"
    project_overrides: dict[str, str] | None = None
    pkg_file = project_dir / "package.json"
    if pkg_file.exists():
        try:
            pkg_meta = json.loads(pkg_file.read_text(encoding="utf-8"))
            v_design = pkg_meta.get("videoDesign", {})
            project_theme = v_design.get("style") or pkg_meta.get("videoStyle") or project_theme
            raw_ov = v_design.get("overrides")
            if isinstance(raw_ov, dict) and raw_ov:
                project_overrides = {str(k): str(v) for k, v in raw_ov.items()}
        except (OSError, json.JSONDecodeError):
            pass

    for scene in storyboard.scenes:
        if scene.component not in {
            "video_clip",
            "manim_clip",
            "blender_clip",
            "subject_depth",
            "split_compare",
        }:
            continue

        if scene.component == "split_compare":
            for key in ("top_src", "bottom_src"):
                raw_v = str(scene.props.get(key, "cut.mp4" if key == "top_src" else "")).strip()
                if not raw_v:
                    continue
                if raw_v == "cut.mp4":
                    dest_cut = project_dir / "cut.mp4"
                    if not dest_cut.exists() and fallback_cut.exists():
                        shutil.copy2(fallback_cut, dest_cut)
                    continue
                fname = Path(raw_v).name
                dest_dir = project_dir / "assets" / "videos"
                dest_file = dest_dir / fname
                cand = find_asset_in_cascade("videos", fname, project_dir=project_dir)
                if cand is not None and cand.exists():
                    dest_dir.mkdir(parents=True, exist_ok=True)
                    if not dest_file.exists() or cand.resolve() != dest_file.resolve():
                        shutil.copy2(cand, dest_file)
                elif not dest_file.exists():
                    searched = ", ".join(
                        str(d) for d in resolve_asset_search_dirs("videos", project_dir=project_dir)
                    )
                    raise FileNotFoundError(
                        f"No se encontró el clip de vídeo '{fname}' para la escena '{scene.id}' "
                        f"en ninguna ruta de búsqueda ({searched})."
                    )
            continue

        if scene.component == "subject_depth":
            bg_raw = str(scene.props.get("src", "cut.mp4")).strip() or "cut.mp4"
            if bg_raw == "cut.mp4":
                bg_resolved = project_dir / "cut.mp4"
                if not bg_resolved.exists() and fallback_cut.exists():
                    shutil.copy2(fallback_cut, bg_resolved)
            else:
                bg_fname = Path(bg_raw).name
                bg_dest_dir = project_dir / "assets" / "videos"
                bg_resolved = bg_dest_dir / bg_fname
                bg_cand = find_asset_in_cascade("videos", bg_fname, project_dir=project_dir)
                if bg_cand is not None and bg_cand.exists():
                    bg_dest_dir.mkdir(parents=True, exist_ok=True)
                    if not bg_resolved.exists() or bg_cand.resolve() != bg_resolved.resolve():
                        shutil.copy2(bg_cand, bg_resolved)
                elif not bg_resolved.exists():
                    searched = ", ".join(
                        str(d) for d in resolve_asset_search_dirs("videos", project_dir=project_dir)
                    )
                    raise FileNotFoundError(
                        f"No se encontró el clip base '{bg_fname}' para la escena '{scene.id}' "
                        f"en ninguna ruta de búsqueda ({searched})."
                    )

            fg_raw = _resolve_subject_depth_fg_filename(scene.props)
            fg_fname = Path(fg_raw).name
            fg_dest_dir = project_dir / "assets" / "videos"
            fg_dest = fg_dest_dir / fg_fname

            if bool(scene.props.get("auto_matte", False)):
                import subprocess

                from video_pipeline.domain.runtime import resolve_ffmpeg
                from video_pipeline.integrations.image import VideoMatteConfig, matte_video_clip

                matte_start = float(scene.props.get("matte_start", 0.0) or 0.0)
                matte_duration = (
                    float(scene.props["matte_duration"])
                    if scene.props.get("matte_duration") is not None
                    else float(scene.duration)
                )
                matte_fps = (
                    float(scene.props["matte_fps"])
                    if scene.props.get("matte_fps") is not None
                    else None
                )
                matte_force = bool(scene.props.get("matte_force", False))

                matte_input = bg_resolved
                effective_start = matte_start
                effective_duration: float | None = matte_duration

                if matte_start > 0.0:
                    # Extraer segmento base sincronizado para garantizar alineación cuadro a cuadro
                    # entre bg_vid y fg_vid (ambos inician exactamente en t=0.0 del segmento).
                    bg_seg_rel = _resolve_subject_depth_bg_filename(scene.props)
                    bg_seg_dest = project_dir / "assets" / "videos" / Path(bg_seg_rel).name
                    bg_seg_dest.parent.mkdir(parents=True, exist_ok=True)
                    needs_seg = (
                        matte_force
                        or not bg_seg_dest.is_file()
                        or bg_seg_dest.stat().st_size == 0
                        or (
                            bg_resolved.is_file()
                            and bg_resolved.stat().st_mtime > bg_seg_dest.stat().st_mtime
                        )
                    )
                    if needs_seg:
                        ffmpeg_bin = resolve_ffmpeg()
                        seg_cmd: list[str] = [
                            ffmpeg_bin,
                            "-y",
                            "-v",
                            "error",
                            "-ss",
                            f"{matte_start:.3f}",
                            "-i",
                            str(bg_resolved),
                            "-t",
                            f"{matte_duration:.3f}",
                            "-an",
                            "-c:v",
                            "libx264",
                            "-crf",
                            "18",
                            "-pix_fmt",
                            "yuv420p",
                            "-g",
                            "12",
                        ]
                        if matte_fps is not None:
                            seg_cmd.extend(["-r", f"{matte_fps:.6f}"])
                        seg_cmd.append(str(bg_seg_dest))
                        subprocess.run(seg_cmd, check=True)
                    matte_input = bg_seg_dest
                    effective_start = 0.0
                    effective_duration = None

                matte_cfg = VideoMatteConfig(
                    start=effective_start,
                    duration=effective_duration,
                    fps=matte_fps,
                    max_width=(
                        int(scene.props["matte_max_width"])
                        if scene.props.get("matte_max_width") is not None
                        else None
                    ),
                    method=str(scene.props.get("matte_method", "ai")).strip().lower(),  # type: ignore[arg-type]
                    model_name=str(scene.props.get("matte_model", "rmbg-1.4")).strip(),
                    key_color=scene.props.get("matte_key_color"),
                    temporal_smooth=float(scene.props.get("matte_temporal_smooth", 0.30)),
                )
                matte_video_clip(
                    input_path=matte_input,
                    output_path=fg_dest,
                    config=matte_cfg,
                    force=matte_force,
                )
            else:
                fg_cand = find_asset_in_cascade("videos", fg_fname, project_dir=project_dir)
                if fg_cand is not None and fg_cand.exists():
                    fg_dest_dir.mkdir(parents=True, exist_ok=True)
                    if not fg_dest.exists() or fg_cand.resolve() != fg_dest.resolve():
                        shutil.copy2(fg_cand, fg_dest)
                elif not fg_dest.exists():
                    searched = ", ".join(
                        str(d) for d in resolve_asset_search_dirs("videos", project_dir=project_dir)
                    )
                    raise FileNotFoundError(
                        f"No se encontró el video alfa de primer plano '{fg_fname}' para la escena "
                        f"'{scene.id}' en ninguna ruta de búsqueda ({searched}). Genéralo con "
                        "'video-pipeline image matte-video' o activa 'auto_matte: true'."
                    )
            continue

        if scene.component == "blender_clip" and (
            scene.props.get("script") or scene.props.get("preset")
        ):
            from video_pipeline.integrations.blender import render_blender_scene

            target_ref = str(scene.props.get("script") or scene.props.get("preset")).strip()
            src_raw = _resolve_blender_clip_filename(scene.props)
            render_blender_scene(
                target_ref,
                slug=Path(src_raw).stem,
                aspect=str(scene.props.get("aspect") or storyboard.aspect_ratio or "9:16"),
                quality=str(scene.props.get("quality") or "draft"),
                duration=float(scene.props.get("duration") or scene.duration),
                fps=scene.props.get("fps"),
                mood=str(scene.props.get("mood") or "sunset"),
                transparent=bool(scene.props.get("transparent", False)),
                params=dict(scene.props.get("params") or {}),
                project=project_dir,
                force=bool(scene.props.get("force_render", False)),
            )
            continue

        if scene.component == "manim_clip" and scene.props.get("script"):
            src_raw = _resolve_manim_clip_filename(scene.props)
            filename = Path(src_raw).name
            dest_dir = project_dir / "assets" / "videos"
            dest_file = dest_dir / filename
            script_ref = Path(str(scene.props["script"]))
            script_path = script_ref
            if not script_ref.is_absolute():
                script_name = (
                    script_ref.name if script_ref.suffix == ".py" else f"{script_ref.name}.py"
                )
                cascade_script = find_asset_in_cascade(
                    "manim", script_name, project_dir=project_dir
                )
                for candidate in (
                    project_dir / script_ref,
                    cascade_script,
                    repo_root / script_ref,
                ):
                    if candidate is not None and candidate.is_file():
                        script_path = candidate
                        break

            if not script_path.is_file():
                raise FileNotFoundError(
                    f"No se encontró el script Manim '{scene.props['script']}' para la escena '{scene.id}'."
                )

            dest_mtime = dest_file.stat().st_mtime if dest_file.exists() else -1.0
            pkg_changed = pkg_file.exists() and pkg_file.stat().st_mtime > dest_mtime
            script_changed = script_path.stat().st_mtime > dest_mtime
            needs_render = (
                bool(scene.props.get("force_render", False))
                or not dest_file.exists()
                or script_changed
                or pkg_changed
            )
            if needs_render:
                from video_pipeline.integrations.manim import render_manim_scene

                render_manim_scene(
                    script_path=script_path,
                    scene_class=scene.props.get("scene_class"),
                    slug=Path(filename).stem,
                    aspect=str(scene.props.get("aspect") or storyboard.aspect_ratio or "16:9"),
                    quality=str(scene.props.get("quality") or "prod"),
                    fps=scene.props.get("fps"),
                    theme_slug=str(scene.props.get("style") or project_theme),
                    overrides=project_overrides,
                    transparent=bool(scene.props.get("transparent", False)),
                    output_dir=dest_dir,
                )
            continue

        if scene.component == "manim_clip":
            src_raw = _resolve_manim_clip_filename(scene.props)
        elif scene.component == "blender_clip":
            src_raw = _resolve_blender_clip_filename(scene.props)
        else:
            src_raw = str(scene.props.get("src", "cut.mp4")).strip() or "cut.mp4"
        if src_raw == "cut.mp4":
            dest_cut = project_dir / "cut.mp4"
            if not dest_cut.exists() and fallback_cut.exists():
                shutil.copy2(fallback_cut, dest_cut)
            continue

        filename = Path(src_raw).name
        src_candidate = find_asset_in_cascade("videos", filename, project_dir=project_dir)
        dest_dir = project_dir / "assets" / "videos"
        dest_file = dest_dir / filename
        if src_candidate is not None and src_candidate.exists():
            dest_dir.mkdir(parents=True, exist_ok=True)
            if not dest_file.exists() or src_candidate.resolve() != dest_file.resolve():
                shutil.copy2(src_candidate, dest_file)
        elif not dest_file.exists():
            searched = ", ".join(
                str(d) for d in resolve_asset_search_dirs("videos", project_dir=project_dir)
            )
            raise FileNotFoundError(
                f"No se encontró el clip de vídeo '{filename}' para la escena '{scene.id}' "
                f"en ninguna ruta de búsqueda ({searched})."
            )
