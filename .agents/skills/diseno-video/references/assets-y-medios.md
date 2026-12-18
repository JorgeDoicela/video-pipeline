# Referencia: Gestor de Assets, Procesador de Imágenes y Aislamiento Multi-Negocio

Leer este documento cuando se incorporen iconos, mapas, audio CC0, recortes de imagen, modelos 3D de Blender o se trabaje con workspaces externos de clientes.

---

## 1. Gestor de Assets Abiertos e Imágenes (`integrations/assets/` e `integrations/image/`)
* **Iconos y logos SVG (Iconify — Lucide, Tabler, Simple Icons):**
  `uv run --no-sync video-pipeline assets icon simple-icons:wireshark`
* **Mapas geopolíticos reales (Natural Earth GeoJSON CC0 -> `assets/maps/<name>.svg`):**
  `uv run --no-sync video-pipeline assets map PRK -c KOR,JPN -n korea_real`
* **SFX y música CC0 normalizados a WAV 48kHz 16-bit** (archivo local `--file`, URL directa o Freesound API v2 CC0; cualquier `.wav` en `assets/audio/` se autodescubre por nombre en `storyboard.json`; los 15 SFX + 6 camas semilla —`tension_pulse`, `tech_minimal`, `editorial_warm`, `worship_pad`, `commercial_upbeat`, `cinematic_ambient`— se verifican o regeneran con `uv run --no-sync video-pipeline sfx [--force]`):
  ```bash
  uv run --no-sync video-pipeline assets audio cine_hit --file ./mi_impacto.mp3 --type sfx
  uv run --no-sync video-pipeline assets audio shutter_org --freesound "camera shutter" --type sfx
  ```
* **Eliminación de fondo (IA local ONNX `--model rmbg-1.4` por defecto, `birefnet-lite`, `isnet`, relleno automático de huecos `--no-fill-holes` y extracción cromática contigua `-m color` / `--non-contiguous`), recorte y conversión (`assets/images/`):**
  ```bash
  uv run --no-sync video-pipeline image rembg -i foto.jpg -o assets/images/sujeto.png --trim --outline 6 --shadow 10
  uv run --no-sync video-pipeline image rembg -i logo.png -o assets/images/logo.png -m color --trim
  uv run --no-sync video-pipeline image crop -i captura.png -o assets/images/captura.webp --aspect 9:16 --width 1080 --height 1920
  uv run --no-sync video-pipeline image convert -i raw.png -o assets/images/opt.webp --width 840 --quality 92
  ```
* **Modelos 3D con Blender headless (`assets/models/*.glb`):**
  ```bash
  uv run --no-sync video-pipeline assets seed-models
  uv run --no-sync video-pipeline assets model mi_modelo --blender-script script_bpy.py
  uv run --no-sync video-pipeline assets model cordero --file ruta/al/cordero.blend --decimate 0.5
  ```
* **Extracción de fotogramas desde video (`assets/images/`):**
  `uv run --no-sync video-pipeline image frame -i clip.mp4 --at 0.0 -o assets/images/avatar.jpg [--width 512]`
* **Video matting / rotoscopia local con canal alfa (`assets/videos/*.webm` VP9 `yuva420p` o `.mov` ProRes 4444, EMA adaptativo y caché SHA-256):**
  `uv run --no-sync video-pipeline image matte-video -i cut.mp4 -o assets/videos/cut_matte.webm --start 9.0 --duration 2.5 --model rmbg-1.4 --temporal-smooth 0.30`
* **Normalización de video para HyperFrames (`assets/videos/*.mp4`):**
  `uv run --no-sync video-pipeline assets prep-video -i clip_24fps.mp4 [-o salida.mp4] [--fps 30] [--gop 30] [--keep-audio]`
* **Runtime Three.js y GSAP/FX offline (`assets/vendor/`):**
  `uv run --no-sync video-pipeline assets sync-3d <proyecto> [--no-addons]`
  `uv run --no-sync video-pipeline assets sync-vendor <proyecto> [--plugins MotionPathPlugin] [--camera] [--fx]`
* **Mezcla declarativa de audio (`audio_mix.json` -> WAV 48kHz -14 LUFS con sidechain ducking + SFX):**
  `uv run --no-sync video-pipeline mix -m audio_mix.json -o assets/audio/master_audio.wav [-p <proyecto>] [--duration <seg>]`
* **Inventario local (con soporte multi-negocio):**
  `uv run --no-sync video-pipeline assets list [-p <proyecto>] [--channel <canal>] [--output-dir <workspace>]`

## 2. Aislamiento Multi-Negocio y Clientes (`src/video_pipeline/domain/`)
* Al producir para clientes, marcas externas o múltiples canales, opera siempre fuera del repositorio motor configurando `VIDEO_PIPELINE_WORKSPACE` en `.env` (o pasando `--output-dir <ruta>`).
* Todos los subcomandos de `assets` (`list`, `icon`, `map`, `audio`, `model`) aceptan `-p/--project`, `--channel` y `--output-dir`. Nunca escribas activos de marca externa en `assets/` del motor.
* **Cascada jerárquica de assets:** `<proyecto>/assets/` > ancestros de `<canal>/assets/` > `<workspace>/assets/` > `assets/` semilla del motor.
