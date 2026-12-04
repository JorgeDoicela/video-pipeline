# Referencia: Documental 3D Narrativo con Blender EEVEE (`blender_clip`, `full_bleed`, `overlays`)

Leer este documento únicamente cuando se produzcan videos documentales o narrativos 3D estilizados con Blender EEVEE (`--profile documentary_3d`, `blender_clip`, `presentation: "full_bleed"` u `overlays`).

---

## 1. Arquitectura de Dos Motores
* **Blender EEVEE (`src/video_pipeline/integrations/blender/`):** Renderiza planos 3D cinematográficos reales (multitudes instanciadas, cielos atardecer/noche/día, luces volumétricas, sombras, cámaras en spline) en `TemporaryDirectory` aislado con **caché SHA-256** (`.blender_cache.json`) y codificación FFmpeg determinista (`libx264` MP4 o `libvpx-vp9` `.webm` con canal alfa).
* **HyperFrames + GSAP:** Compone los planos 3D a pantalla completa (`presentation: "full_bleed"`), intercala inserts 2D (`dossier_stamp`), superpone capas HUD declarativas (`overlays`: `counter_hud`, `callout_tag`, `lower_third`), sincroniza subtítulos limpios (`minimal_clean`) y mezcla voz + música + SFX.

## 2. Presets, Moods y Primitivas (`world.py` + `kit.py`)
* **4 Presets oficiales:** `crowd_formation`, `night_spotlight`, `corridor_flythrough`, `serpentine_queue`.
* **5 Moods atmosféricos:** `sunset`, `night_city`, `daylight`, `studio_dark`, `editorial_warm`.
* **Primitivas reutilizables en scripts `bpy`:** `apply_mood`, `make_stylized_material`, `build_lowpoly_figure_mesh`, `spawn_crowd_grid`, `spawn_crowd_path`, `animate_camera_spline` (`clip_end=1000`), `add_spotlight_cone`, `add_waving_flag`.
* **Calidades:** `draft` (`360p24`, 12 samples — iteración rápida), `hd` (`720p30`, 24 samples), `prod` (`1080p60`, 48 samples).

## 3. Uso Declarativo en `storyboard.json` y CLI
* **Raíz:** `"presentation": "full_bleed"`, `"camera_motion": false`, `"caption_position": "hero_top"`.
* **Escena 3D:** `"component": "blender_clip"` con `"preset"` o `"script"` (resuelto en `<proyecto>/assets/blender/` > workspace > `examples/blender/`), `"mood"`, `"quality"`, `"params"`, `"layout_mode": "full"`.
* **Overlays sobre cualquier escena:** `"overlays": [{"type": "counter_hud"|"callout_tag"|"lower_third", "position": "top"|"center"|"bottom"|"top_left"|"top_right"|"bottom_left"|"bottom_right", "start_offset": 0.4, "props": {...}}]`.
* **Inserts 2D documentales:** `"component": "dossier_stamp"` (expediente con sello animado + sub-evento SFX `boom`) y `"component": "counter_hud"`.

```bash
uv run --no-sync video-pipeline --json blender doctor
uv run --no-sync video-pipeline --json blender presets
uv run --no-sync video-pipeline blender new mi_plano --preset crowd_formation -p projects/<slug>
uv run --no-sync video-pipeline --json blender render mi_plano --aspect 9:16 --quality hd --duration 5.0 --mood sunset -p projects/<slug>
uv run --no-sync video-pipeline scaffold mi-doc --profile documentary_3d
```
