# Directrices de Ingeniería y Comportamiento del Agente — video-pipeline

Este archivo define las reglas obligatorias de comportamiento, estándares de calidad y principios de ingeniería para cualquier agente que opere en este repositorio.

---

## 1. Misión y Filosofía del Repositorio

* **Propósito:** Pipeline 100% local, soberano y de coste marginal cero para la producción programática de video técnico y educativo mediante IA.
* **Stack Tecnológico:**
  * **Transcripción:** `faster-whisper` (CTranslate2, modelo int8, marcas de tiempo palabra por palabra).
  * **Procesamiento de Audio/Video:** FFmpeg con aceleración nativa VA-API (Mesa/Radeon ACO).
  * **Renderizado y Motion Graphics:** HyperFrames (Chrome Headless Shell con `BeginFrame` determinista), GSAP 3.15.0 (+ `MotionPathPlugin`) y Three.js (WebGL determinista + `GLTFLoader` para modelos `.glb` de Blender).
* **Política de Cero Costes en la Nube (Núcleo Local por Defecto):** El pipeline base funciona 100% localmente y a coste marginal cero, sin depender de APIs SaaS cerradas (ElevenLabs, fal.ai, HeyGen SaaS, OpenAI Audio). El conector opcional [genai](../src/video_pipeline/integrations/genai/) (`video-pipeline genai`) opera estrictamente bajo demanda del usuario mediante su propia variable de entorno `GEMINI_API_KEY`.

---

## 2. Estándares de Ingeniería y Calidad Profesional

* **Perfil Senior:** Opera siempre como un ingeniero de software senior (+10 años en producción). Cero parches, hacks o apaños temporales.
* **Tono Sobrio y Libre de Emojis:**
  * Queda estrictamente prohibido el uso de emojis en documentación, código fuente, commits y mensajes.
  * Prohibido el uso de lenguaje publicitario o inflado. Toda explicación debe ser fáctica, medible y técnicamente rigurosa.
* **Separación de Capas del Sistema (Arquitectura de 3 Capas):**
  * **Capa 1 (Debian Host):** FFmpeg nativo (`/usr/bin/ffmpeg`) para soporte directo de drivers gráficos AMD (`radeonsi_dri.so`).
  * **Capa 2 (Nix Flakes / Home Manager):** Gestores de paquetes (`uv`, `nodejs_22`, `pnpm`, `git`, `gh`).
  * **Capa 3 (Espacio de Trabajo):** Entorno virtual local Python (`.venv`) y módulos de Node.js (`node_modules`).

---

## 3. Contrato de Renderizado HyperFrames

Toda composición HTML dentro de `templates/` o `projects/` debe cumplir estrictamente las reglas del motor HyperFrames:

1. **Elemento Raíz de la Composición:**
   * El elemento contenedor raíz debe incluir los atributos:
     * `data-composition-id="main"`
     * `data-start="0"`
     * `data-duration="<segundos>"`
     * `data-width="<ancho>"` y `data-height="<alto>"`
   * No debe haber elementos hermanos gráficos fuera del contenedor raíz dentro de `<body>`.
2. **Animaciones Deterministas con GSAP:**
   * La línea de tiempo de GSAP debe inicializarse siempre pausada: `const tl = gsap.timeline({ paused: true });`.
   * Debe registrarse obligatoriamente en el objeto global: `window.__timelines["main"] = tl;`.
   * Debe posicionarse en el inicio: `tl.seek(0);`.
   * **Prohibición de Transiciones CSS:** Nunca utilices `transition:` en CSS para animar propiedades visuales. Las transiciones CSS dependen del reloj del navegador y rompen el renderizado determinista fotograma a fotograma en paralelo. Toda animación debe residir en la línea de tiempo de GSAP.
3. **Medios y Video:**
   * Todo elemento `<video>` o `<audio>` debe contar con `data-start="<tiempo>"` y `data-duration="<duración>"`.
   * Los archivos referenciados en `src` deben existir físicamente en disco.
4. **Accesibilidad Visual (WCAG AA):**
   * El contraste de texto sobre fondo debe cumplir un ratio mínimo de 4.5:1 para texto normal y 3:1 para texto grande.
   * La escala de fuentes para texto legible debe ser de al menos 28px en paneles 1080p, o marcarse con `data-layout-ignore` si se trata de textura gráfica puramente decorativa.
5. **Preferencias Estéticas Obligatorias de Jorge (Restricciones Absolutas):**
   * **Cero pastillas en palabras de subtítulos:** Queda terminantemente prohibido encerrar palabras de subtítulos en pastillas o cajas contenedoras (`background`, `border`, `border-radius`, `padding` en `.word.active`). Los subtítulos deben usar tipografía limpia (`minimal_clean`), iluminando la palabra activa exclusivamente con color (`var(--caption-active)`), opacidad y sombra tipográfica sutil.
   * **Cero cápsulas/pastillas en badges e iconos SVG:** Queda prohibido rodear badges, etiquetas o iconos SVG con cajas o fondos redondeados (`background`, `border`, `padding` en `.badge`, `.hook-badge` o SVGs). Los badges deben ser texto tipográfico limpio (tracking amplio, mayúsculas, peso 700-800, color de acento, fondo y borde transparentes/inexistentes) y los iconos vectoriales deben renderizarse limpios y desnudos sin cápsula.
   * **Cero franjas o bordes de acento asimétricos a la izquierda:** Queda estrictamente prohibido usar `border-left: 6px solid var(--accent-primary)` o barras de acento laterales en tarjetas (`#main-card`, `.panel`, `.lower-third`). Las tarjetas deben tener bordes simétricos y uniformes en los cuatro lados (`border: var(--border-width) solid var(--border)`).
   * **Cero líneas o filetes en títulos o subtítulos:** Queda estrictamente prohibido colocar líneas horizontales decorativas, filetes, subrayados o bordes (`border-top`, `border-bottom`, `text-decoration: underline`, `<hr>`) en títulos, encabezados (`header`, `h1`-`h6`) o subtítulos. Los textos deben ser tipografía pura y limpia respirando directamente sobre el fondo.

---

## 4. Estructura del Proyecto y Convenciones de Directorios

```text
video-pipeline/
├── .agents/           # Directrices, memoria y skills locales del repositorio
│   ├── AGENTS.md         # Reglas obligatorias de ingeniería y comportamiento
│   ├── memory.md         # Memoria técnica y decisiones arquitectónicas
│   └── skills/           # Skills especializadas locales
│       └── diseno-video/ # Estándares visuales limpios, tipografía y HyperFrames
├── src/video_pipeline/# Paquete Python modular por dominios y capas (CLI: `uv run video-pipeline`)
│   ├── cli/              # Bootstrap Command Registry (app.py) y 11 módulos en commands/ (17 subcomandos)
│   ├── domain/           # runtime.py (raíz dinámica `find_repo_root()`), paths.py, profiles.py, history.py
│   ├── pipeline/         # orchestrator.py (produce end-to-end) y scaffold.py (creación desde plantillas)
│   ├── audio/            # silence.py, transcribe.py, sfx.py (15 SFX + 3 camas) y mix.py (ducking + voice-polish)
│   ├── captions/         # sync.py (subtítulos cinéticos GSAP, cortes por puntuación, SRT/VTT)
│   ├── design/           # catalog/ (models, systems, themes, variants), renderer.py y facade.py (sistema 3x3)
│   ├── scenes/           # Motor multi-escena: models, compiler, asset_sync, auto_storyboard, css/components/<dominio>/*.css y 30 componentes en 5 módulos
│   ├── integrations/     # assets/ (Iconify, Natural Earth, CC0, Blender), image/ (ONNX IS-Net), manim/ (presets/ con 7 módulos) y genai/ (Gemini API opcional)
│   └── export/           # segments.py, stems.py, fcpxml.py (FCPXML v1.10) y packager.py (capas alfa)
├── examples/          # Ejemplos ejecutables (examples/manim/ con 5 escenas semilla .py)
├── profiles/          # Perfiles declarativos reutilizables por canal o cliente (tech_short, editorial_essay, client_clean)
├── templates/         # Catálogo de 7 plantillas esenciales (9:16 y 16:9)
│   ├── explainer_scenes_9_16/ # Explainer faceless multi-escena vertical 9:16 (1080x1920)
│   ├── explainer_scenes_16_9/ # Explainer faceless multi-escena horizontal 16:9 (1920x1080)
│   ├── short_quote_9_16/ # Citas, versículos y reflexiones en formato vertical 9:16
│   ├── short_tech_9_16/  # Shorts/Reels/TikTok código y subtítulos (1080x1920)
│   ├── talking_head_9_16/# Presentador vertical 9:16 para Shorts/Reels/TikTok
│   ├── editorial_16_9/   # Narrativa histórica, bíblica y ensayos en 16:9
│   └── talking_head_16_9/# Presentador widescreen 16:9 con lower-third y subtítulos
├── projects/          # Proyectos de video concretos generados a partir de templates
├── assets/            # Recursos multimedia estáticos (audio/ SFX, music/ camas, maps/ SVG, images/ cutouts, models/ glTF-GLB, videos/, icons/ SVG, fonts/)
├── tests/             # Suite espejo 1:1 en tests/unit/<dominio>/ y tests/integration/ (gobernanza, contrato de plantillas y golden baselines)
├── docs/              # Documentación modular Docs-as-Code (00- y subcarpetas 01- a 05-)
├── .github/workflows/ # Pipeline de integración continua (CI) en GitHub Actions
├── package.json       # Dependencias de HyperFrames y scripts de ejecución
└── pyproject.toml     # Dependencias Python, entrypoint `video-pipeline`, extras dev/manim/genai, Ruff y pytest
```

---

## 5. Protocolo Operativo y Verificación Obligatoria

Antes de dar por concluida cualquier modificación o creación de proyecto:

1. **Flujo de Producción Rápido Unificado (Presentador o Faceless Multi-Escena):**
   ```bash
   # Presentador a cámara / pantalla
   uv run video-pipeline produce -i ruta/grabacion.mp4 -p nombre-proyecto -t talking_head_16_9 --auto-render

   # Explainer faceless multi-escena desde solo voz con storyboard, ducking y vocabulario técnico
   uv run video-pipeline produce -i mi_voz.wav -p mi-explainer -t explainer_scenes_9_16 -d cinematic -s dark_violet --storyboard guion.json --replace lidis=Redis --ambient-bed --auto-render
   ```
2. **Validación de Estándares HyperFrames:**
   ```bash
   pnpm exec hyperframes check projects/<nombre_proyecto>
   ```
   No se permiten errores de contraste, layout o media faltante.
3. **Auditoría de Código y Suite de Pruebas:**
   ```bash
   uv run --extra dev ruff check src tests
   uv run --extra dev ruff format --check src tests
   uv run --extra dev pytest tests
   ```
4. **Renderizado de Producción:**
   ```bash
   pnpm exec hyperframes render projects/<nombre_proyecto> -o projects/<nombre_proyecto>/video_<nombre_proyecto>.mp4
   ```
5. **Exportación Modular Opcional a Editores NLE (DaVinci Resolve / Premiere / FCP):**
   ```bash
   uv run video-pipeline export-nle <nombre_proyecto> [--cuts 0,3.7,7.5,11.4] [--split-layers --alpha-format mov]
   ```
