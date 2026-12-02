# Directrices de Ingeniería — `video-pipeline`

## 1. Misión y Estándar
* **Pipeline 100% local y soberano:** `faster-whisper` (`int8`), `FFmpeg` (VA-API/Mesa), HyperFrames (determinista), GSAP `3.15.0` (+ `MotionPathPlugin`) y `Three.js` (WebGL determinista + `.glb` de Blender). Sin dependencia de APIs SaaS cerradas; el conector opcional `video-pipeline genai` opera solo bajo demanda con `GEMINI_API_KEY` del entorno.
* **Calidad senior:** Cero parches, cero emojis, cero lenguaje publicitario. Arquitectura en 3 capas (Host FFmpeg / Nix / `.venv` + `node_modules`). Código en `src/video_pipeline/`, tests espejo en `tests/`, docs en `docs/00-indice-general.md`.

## 2. Contrato HyperFrames (Obligatorio)
1. **Raíz única:** Contenedor con `data-composition-id="main"`, `data-start="0"`, `data-duration`, `data-width`, `data-height`. Sin hermanos gráficos en `<body>`.
2. **GSAP determinista:** `const tl = gsap.timeline({ paused: true }); window.__timelines["main"] = tl; tl.seek(0);`. Prohibido `transition:` en CSS, `requestAnimationFrame` libre y `letterSpacing` en GSAP.
3. **Medios:** Todo `<video>`/`<audio>` con `data-start` debe declarar `id` único, `data-duration` y apuntar a un archivo existente en disco.
4. **Accesibilidad:** Contraste WCAG AA (`>= 4.5:1` normal, `>= 3:1` grande) y fuente `>= 28px` en 1080p (o `data-layout-ignore` si es decorativa).

## 3. Estándares Estéticos Innegociables de Jorge
1. **Cero pastillas en subtítulos:** Tipografía limpia (`minimal_clean`); sin `background`, `border`, `border-radius` ni `padding` en `.word.active`.
2. **Cero cápsulas en badges e iconos SVG:** `.badge`/`.hook-badge` son texto tipográfico puro transparente y los SVG se renderizan desnudos.
3. **Cero franjas laterales asimétricas:** Prohibido `border-left` grueso en tarjetas/paneles; usar bordes perimetrales simétricos.
4. **Cero líneas en títulos o subtítulos:** Prohibido `border-top`, `border-bottom`, `text-decoration: underline` o `<hr>` en cabeceras, `h1`-`h6` o subtítulos.

## 4. Verificación Obligatoria y Referencias
* **Diseño visual, storyboards y módulos especializados:** Consultar `.agents/skills/diseno-video/SKILL.md` (y sus `references/*.md` solo cuando la tarea use 3D full-bleed, Manim, NLE, GenAI o assets).
* **Auditoría antes de entregar:**
  ```bash
  pnpm exec hyperframes check projects/<nombre_proyecto>
  uv run --no-sync --extra dev ruff check src tests examples
  uv run --no-sync --extra dev ruff format --check src tests examples
  uv run --no-sync --extra dev pytest tests
  ```
