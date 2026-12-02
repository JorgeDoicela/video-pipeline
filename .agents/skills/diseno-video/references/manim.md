# Referencia: Escenas Matemáticas y Algorítmicas con Manim

Leer este documento únicamente cuando se creen o rendericen escenas Manim (`src/video_pipeline/integrations/manim/` y `examples/manim/`).

---

## 1. Reglas Obligatorias para Escenas Manim
Toda escena Manim creada para el pipeline debe cumplir estas 3 reglas (sin LaTeX obligatorio y respetando la estética limpia con `build_scene_header()`):
1. **Paleta sincronizada:** Importar siempre `get_pipeline_palette`, `apply_pipeline_background` e `is_vertical_aspect` desde `video_pipeline.integrations.manim` para heredar exactamente `bg`, `surface`, `text_primary`, `accent_primary` y `accent_secondary` del tema activo (`dark_violet`, `paper_warm`, `clean_light`) y sus overrides `--set`.
2. **Fondo seguro para transparencia:** Nunca asignar `self.camera.background_color = ...` directamente; usar siempre `apply_pipeline_background(self, p)` para no anular el canal alfa cuando se renderiza con `--transparent`.
3. **Encuadre adaptativo `9:16`:** Consultar `is_vertical_aspect()` (`frame_width` útil `4.5` en `9:16` vs `14.22` en `16:9`) para reencuadrar ejes, escalas de texto y apilar bloques verticalmente (`arrange(DOWN)`) en Shorts/Reels.

## 2. Catálogo de 7 Presets y Uso Declarativo
* **Presets:** `math_proof`, `algorithm_flow`, `vector_field`, `fourier_epicycles`, `neural_network`, `matrix_transform`, `sorting_algorithm`.
* **Uso en `storyboard.json`:** `"component": "manim_clip"` con `"script": "fourier_series"` (acepta slug o ruta) + `scene_class` opcional, `layout_mode: "card" | "full" | "pip"`, `transparent: true` (`.webm` con canal alfa). Compila bajo demanda con caché inteligente que invalida si cambia el `.py` o `package.json`.

## 3. Comandos CLI Oficiales
```bash
uv run --no-sync video-pipeline manim doctor
uv run --no-sync video-pipeline manim presets
uv run --no-sync video-pipeline manim seed
uv run --no-sync video-pipeline manim list [-p <proyecto>] [--channel <canal>] [--output-dir <workspace>]
uv run --no-sync video-pipeline manim new <slug> --preset math_proof|algorithm_flow|vector_field|fourier_epicycles|neural_network|matrix_transform|sorting_algorithm -s dark_violet [-p <proyecto>] [--channel <canal>] [--output-dir <workspace>]
uv run --no-sync video-pipeline manim render examples/manim/<slug>.py --aspect 16:9|9:16 --quality preview|hd|prod -s dark_violet [--transparent] [-p <proyecto>] [--channel <canal>] [--output-dir <workspace>]
```
