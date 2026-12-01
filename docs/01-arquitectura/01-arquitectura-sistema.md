# 01 — Arquitectura del Sistema

Este documento describe la arquitectura global del sistema de generacion de video programatico mediante agentes de inteligencia artificial y su integracion con las capas del sistema operativo.

---

## 1. Vision General del Sistema

El sistema implementa una tuberia automatizada de produccion audiovisual orientada a sustituir la edicion manual por generacion declarativa mediante codigo y modelos locales de lenguaje:

```mermaid
flowchart TD
    subgraph Ingesta ["1. Ingesta y Sincronizacion"]
        A["Clip de Entrada (Audio/Video Crudo)"] --> B["faster-whisper (Local en CPU/int8)"]
        B --> C["transcript.json (Word-Level Timestamps)"]
    end

    subgraph Edicion ["2. Procesamiento de Medios y Audio"]
        A --> D["audio/silence.py (FFmpeg)"]
        D --> E["cut.mp4 / cut.wav (Tomas continuas)"]
        E --> M["audio/mix.py (Voz + SFX adelay/alimiter)"]
    end

    subgraph Generacion ["3. Orquestacion Multi-Escena y Diseño"]
        C --> F["scenes/ (30 Primitivas + 2D/3D/Video/Manim + cue_word) / design/ / integrations/"]
        F --> G["index.html (Composicion GSAP / SVG / Canvas 2D)"]
    end

    subgraph Render ["4. Compilacion y Renderizado"]
        M --> H["HyperFrames Engine (Chromium Headless)"]
        G --> H
        H --> I["FFmpeg (Aceleracion GPU VA-API / AMF)"]
        I --> J["Video Final MP4 (1080p)"]
    end
```

---

## 2. Separacion de Responsabilidades en 3 Capas (Linux/Nix y Windows)

Para garantizar la estabilidad grafica y la reproducibilidad en ambas estaciones de trabajo (Debian con Nix Flakes y Windows 11 nativo), el pipeline se distribuye en tres niveles tecnicos:

| Nivel | Debian (Nix Flakes) | Windows 11 Nativo | Justificacion de Ingenieria |
| :--- | :--- | :--- | :--- |
| **Capa 1: Sistema Base** | `apt` (`/usr/bin/ffmpeg 7.1.5`), Mesa (`radeonsi_dri.so`), VA-API y DRM. | `winget` (`Gyan.FFmpeg`), drivers GPU nativos (Direct3D11/AMF/NVENC) o CPU. | **Acceso nativo a GPU sin desajuste de ABI:** La codificacion y el renderizado WebGL/Three.js enlazan directamente con los controladores graficos del sistema anfitrion. |
| **Capa 2: Entorno Declarativo** | Nix Flakes + Home Manager (`nodejs_22`, `pnpm`, `uv`, `blender` opcional en `modules/apps.nix` o `/opt/blender*`). | `winget` (`astral-sh.uv`, `OpenJS.NodeJS.LTS`, `BlenderFoundation.Blender`) y `pnpm`. | **Hermetismo y Reproducibilidad Multiplataforma:** Runtimes CLI estandarizados y autodeteccion multiplataforma (`resolve_blender`, `resolve_pnpm`, `resolve_ffmpeg`) para que Linux y Windows ejecuten exactamente el mismo codigo. |
| **Capa 3: Espacio de Proyecto** | `.venv/` + `node_modules/` + `profiles/` + `projects/` (o `VIDEO_PIPELINE_WORKSPACE`) + `assets/`. | `.venv\` + `node_modules\` + `profiles\` + `projects\` (o `VIDEO_PIPELINE_WORKSPACE`) + `assets\`. | **Cero Contaminacion y Desacoplamiento:** Las librerias de IA y dependencias web quedan aisladas dentro del repositorio sin privilegios de administrador, y las producciones pueden almacenarse en un workspace externo versionado por separado con trazabilidad en `catalog.jsonl`. |

### 2.1. Desacoplamiento de Motor y Producciones Multi-Canal / Multi-Negocio

El paquete [domain/](../../src/video_pipeline/domain/) separa el repositorio del motor (`video-pipeline`) de los entregables, perfiles y activos de marca de cada canal o negocio:

* **Perfiles declarativos aislados (`<workspace>/profiles/*.json` > `profiles/*.json`):** Encapsulan plantilla, diseño en 3 niveles, overrides, musica, limpieza vocal y glosario tecnico de Whisper (`tech_short`, `editorial_essay`, `client_clean` como semillas del motor). Con `VIDEO_PIPELINE_WORKSPACE` o `--output-dir`, `profiles init` guarda en `<workspace>/profiles/` sin tocar el repositorio motor.
* **Workspaces externos (`VIDEO_PIPELINE_WORKSPACE` / `--output-dir`):** Organizan proyectos bajo `<workspace>/<canal>/<YYYY-MM-DD>_<slug>/` bloqueando *path traversal* y manteniendo limpio el motor.
* **Cascada jerarquica de assets (lectura y escritura aislada):** Todos los consumidores (`scenes/`, `audio/mix.py`, `audio/sfx.py`, `integrations/manim/`, `export/`) resuelven activos (`icons`, `maps`, `images`, `audio`, `music`, `models`, `videos`, `manim`) en orden estricto: `<proyecto>/assets/` > ancestros jerarquicos de `<canal>/assets/` > `<workspace>/assets/` > `assets/` semilla del motor. Los comandos de escritura (`assets`, `genai`, `manim`) respetan `--project`, `--channel`, `--output-dir` y `VIDEO_PIPELINE_WORKSPACE` para no ensuciar `assets/` del motor.
* **Historial append-only (`catalog.jsonl`):** Registra cada evento `scaffold`, `produce` y `render` en la raiz del workspace sin conflictos de merge.
* **Empaquetado estándar `src/`, raíz dinámica y gobernanza:** El motor sigue layout `src/video_pipeline/` (`pyproject.toml` con `setuptools`, `package-data` para `scenes/css/*.css` y `scenes/css/components/*/*.css`, y entrypoint `video-pipeline`), usa patrón **Command Registry** en `cli/commands/` (11 módulos), separa código ejecutable de `assets/` (`examples/manim/`), resuelve su raíz dinámicamente mediante `find_repo_root()` (con override opcional `VIDEO_PIPELINE_ROOT`) y valida invariantes estructurales y de plantillas en CI con [`tests/integration/test_architecture.py`](../../tests/integration/test_architecture.py) y [`tests/integration/test_templates_contract.py`](../../tests/integration/test_templates_contract.py) (cero `argparse` fuera de `cli/`, cero imports legacy a `core/`, cero `.py` en `assets/`, cero cadenas `.parent.parent` manuales, grafo de imports acíclico y cumplimiento HyperFrames/estética en las 7 plantillas).

---

## 3. Inventario Exhaustivo de Herramientas del Pipeline

A continuacion se detalla la totalidad de herramientas, runtimes, motores y bibliotecas que componen la arquitectura:

| Herramienta / Paquete | Version Referencia | Categoria / Rol Tecnico | Licencia | Funcion Exacta en el Pipeline |
| :--- | :--- | :--- | :--- | :--- |
| **FFmpeg** | `7.1.5` | Motor de Medios y Codecs | LGPL / GPL | Deteccion de silencios (`silencedetect`), corte algoritmico (`trim/atrim`), ensamblaje (`concat`) y multiplexado final. |
| **FFprobe** | `7.1.5` | Inspeccion de Streams | LGPL / GPL | Extraccion de metadatos de duracion, canales y formato de video/audio sin decodificacion completa. |
| **faster-whisper** | `1.2.1` | Transcripcion Speech-to-Text | MIT | Extraccion de coordenadas temporales exactas palabra por palabra (*word-level timestamps*) en formato JSON. |
| **CTranslate2** | `4.8.5` | Motor de Inferencia Neuronal | MIT | Aceleracion de modelos Whisper en CPU mediante cuantizacion `int8` y multi-threading. |
| **Silero VAD** | Integrado en Whisper | Deteccion de Actividad Vocal | MIT | Filtro de voz que descarta segmentos sin fonacion para evitar alucinaciones del modelo de lenguaje. |
| **PyAV (`av`)** | `13.1.0` | Bindings Python de FFmpeg | BSD | Decodificacion y manipulacion de streams de audio directamente en memoria para alimentar a Whisper. |
| **Node.js** | `22.x LTS` | Runtime JavaScript del Servidor | MIT | Entorno de ejecucion para la CLI de HyperFrames y los workers paralelos de renderizado. |
| **pnpm** | `10.x` | Gestor de Paquetes Node | MIT | Gestion eficiente de dependencias mediante enlaces duros en Content-Addressable Store. |
| **Python** | `3.13 / 3.11+` | Runtime del Paquete `video_pipeline` | PSF | Ejecucion del paquete `src/video_pipeline/` y la CLI `video-pipeline` (`audio/transcribe.py`, `audio/silence.py`, etc.). |
| **uv** | `0.13.4` | Gestor de Entornos Python | Apache 2.0 / MIT | Creacion ultra-rapida y determinista del entorno virtual `.venv` y resolucion de paquetes sin privilegios `sudo`. |
| **HyperFrames** | `0.9.18` | Motor de Renderizado Programatico | Apache 2.0 | Compilador de escenas web a video MP4, orquestador de workers y servidor de previsualizacion en vivo. |
| **Chrome Headless Shell** | `v152.0+` | Navegador Headless de Captura | BSD / Chromium | Renderizado cuadro a cuadro determinista via `BeginFrame` API sin perdida de fotogramas por sobrecarga. |
| **GSAP + MotionPathPlugin** | `3.15.0` | Motor de Animacion y Timelines | Estandar Web (CDN) | Interpolacion de movimientos, camara virtual 2D (`infinite_canvas`), trazos SVG con punta luminosa (`svg_draw`) y sincronizacion temporal. |
| **Three.js + GLTFLoader** | `0.187.0` | Motor WebGL 3D Determinista | MIT | Renderizado 3D offline conducido por `onUpdate` de GSAP (`scene_3d`), primitivos procedurales y carga de mallas `.glb`/`.gltf`. |
| **Blender** | `4.x` *(Opcional)* | Modelado y Exportacion 3D | GPLv3 | Creacion y exportacion local de modelos organicos en formato `glTF Binary (.glb)` hacia `assets/models/`. |
| **SVG** | W3C Standard | Graficos Vectoriales Dinamicos | Abierto | Representacion procedural de nodos, redes, conexiones Bezier, paquetes de datos y filtros de resplandor (*bloom*). |
| **Prism.js** | CDN / Modular | Resaltado de Sintaxis | MIT | Formateo visual y coloreado sintactico de bloques de codigo en Formato 2. |
| **Ruff** | `0.9.x` | Linter y Formateador Python | MIT | Verificación estática de código, tipado, optimización de imports y estilo PEP8. |
| **pytest** | `9.x` | Framework de Pruebas Unitarias | MIT | Ejecución de tests automatizados de algoritmos de audio, recorte y scaffolding. |
| **Git** | `2.x` | Control de Versiones | GPLv2 | Trazabilidad del codigo, configuraciones de proyectos y gestion de cambios. |
| **GitHub CLI (`gh`)** | `2.x` | Automatizacion de Repositorio Remoto | MIT | Publicacion remota, sincronizacion y autenticacion sin interaccion grafica. |

---

## 4. Filosofia de Coste Cero

El pipeline se adhiere a una politica estricta de **cero costes adicionales**:

1. **Inferencia de Audio Local:** La transcripcion temporalizada se ejecuta en local mediante `faster-whisper` (basado en CTranslate2), eliminando la dependencia de APIs comerciales de audio.
2. **Generacion Vectorial por Codigo:** Los recursos visuales, esquemas de sistemas y elementos tipograficos se generan como codigo fuente web (HTML5, SVG y CSS3), prescindiendo de servicios de generacion de video por GPU en la nube.
3. **Efectos de Sonido Locales:** Los efectos sonoros (SFX) se vinculan desde paquetes locales con licencias de uso libre (Creative Commons), descartando servicios de sintetizacion de audio de pago por caracter.
4. **Licenciamiento Libre:** HyperFrames opera bajo licencia Apache 2.0 y FFmpeg bajo LGPL/GPL, permitiendo su uso sin restricciones de licenciamiento comercial.

---

## 5. Enlaces Relacionados

* Consultar la especificacion del nucleo de audio en [01-nucleo-procesamiento.md](../02-nucleo-y-cli/01-nucleo-procesamiento.md).
* Consultar la arquitectura de HyperFrames en [01-motor-renderizado-hyperframes.md](../03-renderizado-y-formatos/01-motor-renderizado-hyperframes.md).
* Volver al catalogo maestro en [00-indice-general.md](../00-indice-general.md).
