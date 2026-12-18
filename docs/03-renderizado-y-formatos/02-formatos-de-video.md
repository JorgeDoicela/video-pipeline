# 03.2 — Formatos de Video Soportados

Este documento define la especificacion de diseño, contratos tecnicos y ejemplos de codigo para los formatos, relaciones de aspecto y las 9 plantillas esenciales de video que produce el pipeline.

---

## 1. Formato 1: Grabacion a Camara y Pantalla (Talking Head)

* **Proposito:** Videos donde el autor expone un tema en camara o comparte su escritorio, enriquecido con elementos graficos dinamicos sincronizados con el habla.
* **Componentes Visuales:**
  1. **Subtitulos Cineticos:** Palabras individuales que aparecen o cambian de color en el milisegundo exacto de su pronunciacion (estilo tipografia cinetica).
  2. **Tarjetas Flotantes (*Lower-Thirds*):** Paneles informativos con definiciones, comandos de consola o advertencias tecnicas.
  3. **Llamadas de Atencion:** Recuadros, flechas o efectos de zoom focalizados sobre elementos de la grabacion de pantalla.

### 1.1. Arquitectura de Composicion de Capas

Existen dos estrategias tecnicas para ensamblar este formato:

```mermaid
flowchart LR
    subgraph OpcionA ["Estrategia 1: Video como Fondo en HTML"]
        V1["cut.mp4"] --> HF["HyperFrames (Etiqueta &lt;video&gt;)"]
        O1["Overlays HTML/GSAP"] --> HF
        HF --> R1["MP4 Final Directo"]
    end

    subgraph OpcionB ["Estrategia 2: Render Transparente + Multiplexado"]
        O2["Overlays HTML/GSAP"] --> HF2["HyperFrames (--format webm)"]
        HF2 --> W["overlays.webm (Canal Alfa)"]
        V2["cut.mp4"] --> MUX["FFmpeg Overlay Filter"]
        W --> MUX
        MUX --> R2["MP4 Final Multiplexado"]
    end
```

* **Estrategia Recomendada:** La *Estrategia 1* (incrustar el video crudo recortado directamente en la composicion de HyperFrames mediante `<video src="cut.mp4">`) permite al motor de Chrome sincronizar el fotograma exacto del video con las animaciones de texto sin requerir pasadas adicionales de multiplexado en FFmpeg.

### 1.2. Patron de Composicion HTML para Formato 1

```html
<!doctype html>
<html lang="es">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1920, height=1080" />
    <script src="./assets/vendor/gsap.min.js"></script>
    <style>
      body { margin: 0; width: 1920px; height: 1080px; overflow: hidden; background: #000; font-family: sans-serif; }
      #root { position: relative; width: 100%; height: 100%; }
      #bg-video { position: absolute; top: 0; left: 0; width: 100%; height: 100%; object-fit: cover; }
      .lower-third {
        position: absolute; bottom: 80px; left: 80px;
        background: rgba(15, 23, 42, 0.88); backdrop-filter: blur(12px);
        border: 1px solid rgba(255, 255, 255, 0.15); padding: 20px 32px; border-radius: 8px; color: #fff;
        opacity: 0; transform: translateY(30px);
      }
      .kinetic-caption {
        position: absolute; bottom: 220px; width: 100%; text-align: center;
        font-size: 54px; font-weight: 800; color: #f8fafc; text-shadow: 0 4px 16px rgba(0,0,0,0.8);
      }
      .word { opacity: 0.3; }
      .word.active { opacity: 1; color: var(--accent-primary, #38bdf8); }
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-style="dark_violet" data-start="0" data-duration="15" data-width="1920" data-height="1080">
      <video id="bg-video" src="cut.mp4" data-start="0" data-duration="15" muted></video>
      <div id="card" class="lower-third">
        <h3 style="margin:0 0 6px 0; font-size: 32px;">Base de Datos Distribuida</h3>
        <p style="margin:0; font-size: 28px; color: #94a3b8;">Consistencia eventual y particionamiento</p>
      </div>
      <div class="kinetic-caption">
        <span id="w1" class="word">Bienvenidos</span>
        <span id="w2" class="word">al</span>
        <span id="w3" class="word">sistema</span>
      </div>
    </div>
    <script>
      const tl = gsap.timeline({ paused: true });
      // Sincronizacion de lower-third (segundo 2.5 al 6.0)
      tl.to("#card", { opacity: 1, y: 0, duration: 0.4, ease: "power2.out" }, 2.5);
      tl.to("#card", { opacity: 0, y: 20, duration: 0.3, ease: "power2.in" }, 6.0);
      // Sincronizacion palabra por palabra con timestamps de Whisper (GSAP 3 determinista)
      tl.set("#w1", { className: "word active" }, 1.1);
      tl.set("#w2", { className: "word active" }, 1.4);
      tl.set("#w3", { className: "word active" }, 1.7);
      window.__timelines = { main: tl };
      tl.seek(0);
    </script>
  </body>
</html>
```

---

## 2. Formato 2: Explicador Tecnico Abstracto (Sin Rostro)

* **Proposito:** Videos de alta densidad tecnica donde la voz en off guia la visualizacion de conceptos de software, flujos de paquetes en redes, arquitectura de microservicios o estructuras de datos.
* **Motor Grafico Principal:** HyperFrames con SVG, Canvas 2D, Three.js y bloques de codigo estilizados con CSS (`code_spotlight`).

### 2.1. Modelado de Diagramas de Arquitectura con SVG
El agente genera codigo SVG donde los elementos de infraestructura se representan como nodos y aristas:
* **Nodos:** Rectangulos con bordes redondeados y texto tipografico que representan servidores, microservicios, bases de datos o clientes.
* **Conexiones:** Lineas vectoriales con `stroke-dasharray` y `stroke-dashoffset` animados con GSAP para simular flujo continuo de datos o paquetes de red.
* **Resaltado de Codigo:** Bloques `<pre><code>` estilizados con temas de alto contraste, donde GSAP activa el resaltado de lineas especificas al momento en que la voz las explica.

### 2.2. Patron de Animacion SVG para Formato 2

```html
<svg width="1920" height="1080" viewBox="0 0 1920 1080" style="background:#090d16;">
  <!-- Nodo Cliente -->
  <g id="client-node" transform="translate(300, 480)">
    <rect width="240" height="120" rx="12" fill="#1e293b" stroke="#38bdf8" stroke-width="3"/>
    <text x="120" y="68" fill="#f8fafc" font-size="22" font-weight="600" text-anchor="middle">Cliente Web</text>
  </g>

  <!-- Canal de Red -->
  <line id="network-cable" x1="540" y1="540" x2="1380" y2="540" stroke="#334155" stroke-width="6"/>

  <!-- Paquete de Datos Viajando -->
  <circle id="tcp-packet" cx="540" cy="540" r="14" fill="#38bdf8" opacity="0"/>

  <!-- Nodo Servidor API -->
  <g id="server-node" transform="translate(1380, 480)">
    <rect width="240" height="120" rx="12" fill="#1e293b" stroke="#10b981" stroke-width="3"/>
    <text x="120" y="68" fill="#f8fafc" font-size="22" font-weight="600" text-anchor="middle">Servidor API</text>
  </g>
</svg>
<script>
  // En GSAP se anima el envio del paquete de red
  tl.set("#tcp-packet", { opacity: 1 }, 2.0);
  tl.fromTo("#tcp-packet", { cx: 540 }, { cx: 1380, duration: 1.2, ease: "power1.inOut" }, 2.0);
  tl.set("#tcp-packet", { opacity: 0 }, 3.2);
</script>
```

---

## 3. Matriz de Seleccion de Motor

| Caracteristica | Formato 1 (Talking Head) | Formato 2 (Arquitectura/Redes) | Formato 2 (Matematicas/Calculo) |
| :--- | :--- | :--- | :--- |
| **Pista Visual Base** | Grabacion de camara o pantalla | Vacia (generada por codigo) | Vacia (generada por codigo) |
| **Motor Recomendado** | HyperFrames (HTML + GSAP) | HyperFrames (HTML + SVG + GSAP) | Manim (Python / Cairo) |
| **Tiempo de Render** | 0.6x - 1.0x tiempo real | 0.3x - 0.7x tiempo real | 1.5x - 3.0x tiempo real |
| **Manejo de Subtitulos** | Nativo mediante timestamps | Opcional | Raramente utilizado |

---

## 4. Relaciones de Aspecto y Optimizacion para Redes Sociales

El pipeline permite renderizar en cualquier relacion de aspecto ajustando los atributos `data-width` y `data-height` en la composicion HTML:

| Formato | Resolucion | Aspect Ratio | Plataformas Destino | Consideraciones de Zona Segura (Safe Zones) |
| :--- | :--- | :--- | :--- | :--- |
| **Portrait (Vertical)** | `1080x1920` | 9:16 | TikTok, Instagram Reels, YouTube Shorts | Reservar 220px arriba (interfaz de usuario), 350px abajo (descripcion y perfil) y 140px a la derecha (botones de interaccion social). |
| **Landscape (Horizontal)** | `1920x1080` | 16:9 | YouTube, LinkedIn Video, X (Twitter), Web | Widescreen completo. Ideal para diagramas anchos, arquitectura de sistemas y presentaciones de diapositivas. |
| **Square (Cuadrado)** | `1080x1080` | 1:1 | Instagram Feed, LinkedIn Feed | Lectura equilibrada en timelines de escritorio y movil. Maxima atencion en publicaciones estaticas con video integrado. |
| **Feed Portrait** | `1080x1350` | 4:5 | Instagram Post Feed | Maxima cobertura vertical dentro del feed estandar de Instagram sin entrar al visor de Reels. |

### 4.1. Catálogo Completo de las 11 Plantillas Esenciales en `templates/`

Para cubrir producción vertical (TikTok/Reels/Shorts) y horizontal (YouTube/Presentaciones) sin sobrecarga operativa, el directorio `templates/` proporciona **11 plantillas esenciales**, todas integradas al 100% con el motor de 3 niveles de diseño ([`src/video_pipeline/design/facade.py`](../../src/video_pipeline/design/facade.py)):

| Plantilla (`-t`) | Resolución / Ratio | Categoría | Componentes y Estructura Visual |
| :--- | :--- | :--- | :--- |
| `short_quote_9_16` | `1080x1920` (9:16) | Citas / Versículos / Reflexión | Tarjeta tipográfica vertical sin código con cita principal, referencia o autor, contexto editorial y subtítulos cinéticos en zonas seguras. |
| `short_tech_9_16` | `1080x1920` (9:16) | Vertical Técnico (Sin Rostro) | Zonas seguras calibradas para Shorts/Reels/TikTok, ventana de código central y contenedor de subtítulos cinéticos a `y: 1420px`. |
| `talking_head_9_16` | `1080x1920` (9:16) | Presentador Vertical | Video de presentador vertical para Shorts/Reels/TikTok con insignia superior, tarjeta flotante y subtítulos dentro de zonas seguras. |
| `editorial_16_9` | `1920x1080` (16:9) | Narrativa Editorial / Historia / Ensayo | Escenario dividido widescreen con crónica principal, referencia temática y panel lateral de puntos clave sin bloques de código. |
| `talking_head_16_9` | `1920x1080` (16:9) | Presentador Widescreen | Video de cámara o screencast a pantalla completa (`cut.mp4`), tarjeta *lower-third* animada y subtítulos cinéticos sincronizados. |
| `explainer_scenes_9_16` | `1080x1920` (9:16) | Explainer Multi-Escena Faceless / Híbrido / Documental 3D | Orquestación temporal desde `storyboard.json` con soporte `presentation: "full_bleed"`, capas HUD `overlays` (`counter_hud`, `callout_tag`, `lower_third`), atmósfera dinámica, cámara virtual (`camera_motion`), viñeta/grano (`film_grain`), 10 transiciones (incluidas `iris_wipe` y `flash_cut`), 42 componentes vectoriales/Canvas/3D/Video/Matting/Comercial/Manim/Blender/Live-Motion/UI (incluidos `split_compare`, `mosaic_tunnel`, `chat_prompt`, `retro_hero`, `subject_depth`, `code_ide_live`, `kinetic_typo`, `segmented_bar`, `push_notifications`, `blender_clip`, `counter_hud`, `dossier_stamp`, `infinite_canvas`, `svg_draw`, `scene_3d`, `video_clip`, `manim_clip`, `canvas_fx`, `image_cutout` y `custom_scene`), subtítulos `hero_top` con `emphasis_words`, sincronización `cue_word` y mezcla de voz (`--voice-polish`), música/cama con *ducking* y 15 SFX (`audio_mix.wav`). |
| `explainer_scenes_16_9` | `1920x1080` (16:9) | Explainer Widescreen Faceless / Híbrido / Documental 3D | Mismo motor multi-escena de 42 componentes y 10 transiciones con modo `full_bleed` y `overlays` en formato horizontal 16:9 para ensayos, documentales 3D, tutoriales, historia, comparativas y métricas. |
| `cinema_full_bleed_16_9` | `1920x1080` (16:9) | Full-Bleed 3D Cinematográfico | Escenario WebGL Three.js determinista (`preserveDrawingBuffer: true`, sin `requestAnimationFrame`), sincronización automática offline de `assets/vendor/` (`gsap.min.js`, `pipeline-fx.js`, `three.module.js`, `pipeline-3d.js`, `GLTFLoader.js`), manifiesto `audio_mix.json`, 3 actos continuos con revelado por máscara y tarjeta CTA con borde SVG simétrico. |
| `cinema_full_bleed_9_16` | `1080x1920` (9:16) | Full-Bleed 3D Vertical | Mismo motor WebGL 3D determinista y 3 actos continuos optimizado para Shorts/Reels/TikTok con subtítulos `minimal_clean` en zona superior. |
| `one_take_16_9` | `1920x1080` (16:9) | One-Take Cámara Continua | Escenario modular sin cortes en mundo 2D/2.5D (`5760x3240`) conducido por `window.__vpCamera.createOneTakeCamera()` (`pipeline-camera.js`), `gsap.min.js` offline en `assets/vendor/` y manifiesto `audio_mix.json`. |
| `one_take_9_16` | `1080x1920` (9:16) | One-Take Vertical | Mismo controlador determinista de cámara continua (`3240x5760`) calibrado para piezas verticales 9:16 con transiciones de escala y *motion blur* en pico de velocidad. |

---

## 5. Enlaces Relacionados

* Consultar el catálogo de Diseños Macro y Temas en [01-sistema-de-diseno-y-estilos.md](../04-sistema-de-diseno/01-sistema-de-diseno-y-estilos.md).
* Consultar los runbooks paso a paso en [01-guia-operativa-y-flujos.md](../05-operacion-y-flujos/01-guia-operativa-y-flujos.md).
* Volver al indice general en [00-indice-general.md](../00-indice-general.md).
