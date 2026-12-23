# Indice General de Documentacion Tecnica — Video Pipeline

Este documento constituye el catalogo maestro de la biblioteca documental Docs-as-Code para el entorno local de produccion de video programatico gobernado por agentes de inteligencia artificial.

---

## 1. Mapeo de Modulos Tecnicos

La documentacion esta estructurada bajo taxonomia jerarquica numerica para garantizar un orden de lectura logico, modular y desacoplado:

| Modulo | Ruta | Descripcion Tecnica |
| :--- | :--- | :--- |
| **01** | [01-arquitectura/01-arquitectura-sistema.md](./01-arquitectura/01-arquitectura-sistema.md) | Vision general del sistema, principio de separacion en 3 capas (Debian, Nix, Workspace), desacoplamiento multi-canal (`VIDEO_PIPELINE_WORKSPACE`, `profiles/`), modelo de coste cero y diagrama de flujo end-to-end. |
| **02** | [02-nucleo-y-cli/01-nucleo-procesamiento.md](./02-nucleo-y-cli/01-nucleo-procesamiento.md) | Especificacion tecnica del nucleo (`src/video_pipeline/`): transcripcion palabra por palabra (`faster-whisper`), corte de silencios (`FFmpeg`), motor de temas visuales y Design Tokens (`design/`), motor multi-escena con 42 componentes, 12 transiciones (incluyendo `hard_cut` e `impact_cut`), micro-edicion de accion (`clip_start`, `clip_end`, `speed`, `impact_frames`, `camera_shakes`), runtimes offline (`pipeline-3d.js`, `pipeline-camera.js`, `pipeline-ide.js`, `pipeline-fx.js`) y preflight estatico modular (`scenes/`, `preflight.py`), orquestador declarativo multi-plano (`shots/`), integracion Manim (`integrations/manim/`), motor de escenas 3D narrativas en Blender EEVEE (`integrations/blender/`), conector opcional Google Gemini API con emision de `.timeline.json` en TTS (`integrations/genai/`), exportador modular a editores NLE con FCPXML, stems, `preview-sheet --mp4 --stamp` y analizador forense `analyze` (`export/`), mezclador declarativo `mix` y mezcla nativa de pistas de `video_clip` con `atempo` y `loudnorm` (`audio/`), sincronizacion offline `assets sync-vendor [--camera] [--fx]`, extraccion `image frame`, scaffolding 100% offline de las 11 plantillas (`pipeline/scaffold.py`), perfiles de canal e historial (`domain/`), motor de subtitulos cineticos (`captions/sync.py`) y orquestador maestro end-to-end (`cli/app.py` y `pipeline/orchestrator.py`). |
| **02.2** | [02-nucleo-y-cli/02-integracion-artcraft.md](./02-nucleo-y-cli/02-integracion-artcraft.md) | Integracion opcional multiplataforma (Windows, Linux y macOS) con la suite local ArtCraft (`integrations/artcraft/`): descubrimiento de binarios, diagnostico `doctor`, deteccion de deriva de contrato `probe`, generacion de servidores MCP con roots acotados (`mcp-config`) y adaptadores headless con cache SHA-256 versionada para SoundCraft, EffectCraft y PhotoCraft. |
| **03** | [03-renderizado-y-formatos/01-motor-renderizado-hyperframes.md](./03-renderizado-y-formatos/01-motor-renderizado-hyperframes.md) | Especificacion del motor de composicion visual: arquitectura web sin empaquetadores (HTML5/GSAP), gestion temporal en segundos y renderizado headless con aceleracion GPU AMD. |
| **03.2** | [03-renderizado-y-formatos/02-formatos-de-video.md](./03-renderizado-y-formatos/02-formatos-de-video.md) | Definicion de contratos de diseño y catalogo completo de las 11 plantillas esenciales de video (9:16, 16:9, 4:3, 1:1 y 4:5), incluyendo `one_take_16_9`/`9_16` (camara continua 2D/2.5D con `createOneTakeCamera`), `cinema_full_bleed_16_9`/`9_16` (WebGL 3D determinista), `explainer_scenes_9_16` y `explainer_scenes_16_9` con sus componentes narrativos, cámara virtual 2.5D/3D con motion blur, capa óptica `postfx`, modo `full_bleed` y capas HUD `overlays`. |
| **04** | [04-sistema-de-diseno/01-sistema-de-diseno-y-estilos.md](./04-sistema-de-diseno/01-sistema-de-diseno-y-estilos.md) | Especificacion exhaustiva de la arquitectura de diseño componible en 3 niveles: 3 Diseños Macro (`--design`), 4 Temas WCAG AA (`--style`), 3 Layouts, 3 Perfiles Motion, subtítulos `minimal_clean` y Overrides (`--set`). |
| **04.2** | [04-sistema-de-diseno/02-recursos-y-assets.md](./04-sistema-de-diseno/02-recursos-y-assets.md) | Especificacion de 15 efectos de sonido WAV (`assets/audio/`), 6 bases musicales loopables (`assets/music/`), 5 mapas geográficos SVG (`assets/maps/`), 18 iconos técnicos vectoriales SVG (`assets/icons/`), recortes de imágenes (`assets/images/` con `src/video_pipeline/integrations/image/processor.py`), modelos 3D glTF/GLB (`assets/models/`) y tipografias locales (`assets/fonts/`). |
| **05** | [05-operacion-y-flujos/01-guia-operativa-y-flujos.md](./05-operacion-y-flujos/01-guia-operativa-y-flujos.md) | Runbooks paso a paso: captura de medios, ejecucion de scripts de linea de comandos, conmutacion de diseños en 3 niveles, operacion multi-canal con perfiles e historial (`catalog.jsonl`), integracion con agentes LLM y compilacion determinista a MP4. |

---

## 2. Punteros de Retorno y Navegacion

* Para volver a la guia rapida de instalacion y uso basico del proyecto, consulta el [README.md de la raiz](../README.md).
