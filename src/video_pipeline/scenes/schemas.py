"""Esquemas declarativos y tipados de los 42 componentes del motor multi-escena.

Sirve como fuente de verdad para introspección CLI compacta (`video-pipeline catalog`)
y validación estática previa de `storyboard.json` (`scenes/validator.py`), evitando
que el operador o el agente tenga que leer los módulos `scenes/components/*.py`.
"""

from __future__ import annotations

import difflib
from dataclasses import dataclass
from typing import Any

from video_pipeline.scenes.models import VIDEO_CLIP_LOOK_FILTERS


@dataclass(frozen=True)
class PropSpec:
    """Especificación declarativa de una propiedad aceptada por un componente."""

    name: str
    type: str
    description: str
    required: bool = False
    default: Any = None
    choices: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "name": self.name,
            "type": self.type,
            "description": self.description,
        }
        if self.required:
            data["required"] = True
        if self.default is not None:
            data["default"] = self.default
        if self.choices:
            data["choices"] = list(self.choices)
        return data


@dataclass(frozen=True)
class ComponentSchema:
    """Contrato completo de un componente narrativo de `COMPONENT_REGISTRY`."""

    name: str
    category: str
    summary: str
    props: tuple[PropSpec, ...]
    example: dict[str, Any]

    @property
    def allowed_prop_names(self) -> frozenset[str]:
        return frozenset(p.name for p in self.props)

    @property
    def required_prop_names(self) -> frozenset[str]:
        return frozenset(p.name for p in self.props if p.required)

    def to_summary_dict(self) -> dict[str, str]:
        return {
            "name": self.name,
            "category": self.category,
            "summary": self.summary,
        }

    def to_detail_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "category": self.category,
            "summary": self.summary,
            "props": [p.to_dict() for p in self.props],
            "example": self.example,
        }


def _p(
    name: str,
    type_: str,
    description: str,
    *,
    required: bool = False,
    default: Any = None,
    choices: tuple[str, ...] = (),
) -> PropSpec:
    return PropSpec(
        name=name,
        type=type_,
        description=description,
        required=required,
        default=default,
        choices=choices,
    )


COMPONENT_SCHEMAS: dict[str, ComponentSchema] = {
    "phone_mockup": ComponentSchema(
        name="phone_mockup",
        category="tech_ui",
        summary="Mockup móvil en modo lista de carpetas o cuadrícula 4x4 de apps con HUD y flash.",
        props=(
            _p("mode", "str", "Modo de pantalla.", default="list", choices=("list", "app_grid")),
            _p("app_title", "str", "Título de cabecera en la pantalla móvil."),
            _p("app", "str", "Alias de app_title."),
            _p("items", "list[str|dict]", "Elementos o apps mostradas en pantalla."),
            _p("show_cursor", "bool", "Muestra cursor animado en modo list.", default=False),
            _p("capture_flash", "bool", "Dispara flash de captura en app_grid.", default=False),
            _p("capture_count", "int", "Número de capturas en app_grid.", default=5),
            _p("status", "str", "Etiqueta de estado inferior."),
            _p("detail", "str", "Texto de detalle secundario."),
            _p("clock_start", "str", "Hora inicial del reloj gigante en app_grid."),
            _p("clock_end", "str", "Hora final del reloj gigante en app_grid."),
            _p("alert_text", "str", "Texto de alerta superior en app_grid."),
        ),
        example={
            "mode": "app_grid",
            "app_title": "Monitor",
            "capture_flash": True,
            "capture_count": 5,
        },
    ),
    "network_graph": ComponentSchema(
        name="network_graph",
        category="security",
        summary="Grafo de nodos y aristas con trazado progresivo de rutas de red.",
        props=(
            _p("nodes", "list[dict]", "Lista de nodos ({id, label, x?, y?, role?})."),
            _p("edges", "list[dict]", "Conexiones entre nodos ({from, to, alert?})."),
            _p("center_label", "str", "Etiqueta del nodo central."),
        ),
        example={
            "center_label": "API",
            "nodes": [
                {"id": "a", "label": "Auth", "x": 180, "y": 240},
                {"id": "b", "label": "DB", "x": 620, "y": 240},
            ],
            "edges": [{"from": "a", "to": "b"}],
        },
    ),
    "terminal_grid": ComponentSchema(
        name="terminal_grid",
        category="tech_ui",
        summary="Matriz de 6 consolas en paralelo con LEDs de estado y alerta.",
        props=(_p("screens", "list[dict]", "Consolas ({title, lines, status?})."),),
        example={
            "screens": [{"title": "node-01", "lines": ["$ ping -c 1 10.0.0.1", "OK 0.4ms"]}],
        },
    ),
    "connector_flow": ComponentSchema(
        name="connector_flow",
        category="security",
        summary="Animación de enlace físico/lógico entre host y dispositivo externo.",
        props=(
            _p("left_label", "str", "Etiqueta del nodo izquierdo."),
            _p("right_label", "str", "Etiqueta del nodo derecho."),
            _p("status_text", "str", "Texto de estado de la conexión."),
        ),
        example={
            "left_label": "HOST",
            "right_label": "USB-KEY",
            "status_text": "HANDSHAKE OK",
        },
    ),
    "stat_callout": ComponentSchema(
        name="stat_callout",
        category="editorial",
        summary="Cifra protagonista con subtítulo, nota y barras comparativas opcionales.",
        props=(
            _p("value", "str", "Cifra o dato principal destacado."),
            _p("primary_text", "str", "Alias de value."),
            _p("label", "str", "Subtítulo descriptivo de la cifra."),
            _p("secondary_text", "str", "Alias de label."),
            _p("note", "str", "Nota breve de contexto inferior."),
            _p("bars", "list[dict]", "Barras comparativas opcionales ({label, value, pct?})."),
        ),
        example={"value": "99.98%", "label": "Disponibilidad anual", "note": "Medido en 12 meses"},
    ),
    "timeline_steps": ComponentSchema(
        name="timeline_steps",
        category="editorial",
        summary="Lista de pasos secuenciales numerados con ítem destacado.",
        props=(_p("steps", "list[str|dict]", "Pasos ordenados ({title, detail?, active?})."),),
        example={"steps": [{"title": "Ingesta", "detail": "Audio WAV 48kHz"}, {"title": "Render"}]},
    ),
    "comparison_split": ComponentSchema(
        name="comparison_split",
        category="editorial",
        summary="Comparativa simétrica en dos columnas.",
        props=(
            _p("left", "dict", "Columna izquierda ({title, items, badge?})."),
            _p("right", "dict", "Columna derecha ({title, items, badge?})."),
        ),
        example={
            "left": {"title": "Antes", "items": ["Manual", "Lento"]},
            "right": {"title": "Después", "items": ["Determinista", "Reproducible"]},
        },
    ),
    "quote_focus": ComponentSchema(
        name="quote_focus",
        category="editorial",
        summary="Cita o tesis central con autor y contexto.",
        props=(
            _p("quote", "str", "Texto principal de la cita."),
            _p("author", "str", "Autor o fuente."),
            _p("context", "str", "Contexto breve o obra."),
        ),
        example={"quote": "Simplicidad es fiabilidad.", "author": "E. W. Dijkstra"},
    ),
    "bar_chart": ComponentSchema(
        name="bar_chart",
        category="editorial",
        summary="Gráfico de barras horizontales proporcionales.",
        props=(_p("bars", "list[dict]", "Barras ({label, value (float), suffix?, highlight?})."),),
        example={"bars": [{"label": "Local", "value": 92, "suffix": "%"}]},
    ),
    "code_spotlight": ComponentSchema(
        name="code_spotlight",
        category="tech_ui",
        summary="Bloque de código o CLI con numeración y línea resaltada.",
        props=(
            _p("lines", "list[str]", "Líneas de código a mostrar."),
            _p("highlight_line", "int", "Número de línea resaltada (1-indexado)."),
            _p("language", "str", "Lenguaje mostrado en la cabecera."),
            _p("filename", "str", "Nombre de archivo mostrado en la cabecera."),
        ),
        example={
            "filename": "app.py",
            "language": "python",
            "lines": ["def run():", "    return True"],
            "highlight_line": 2,
        },
    ),
    "icon_spotlight": ComponentSchema(
        name="icon_spotlight",
        category="editorial",
        summary="Icono SVG desnudo (local o Iconify) dentro de anillo de progreso radial.",
        props=(
            _p("icon", "str", "Slug local en assets/icons/ o prefijo Iconify (ej. lucide:shield)."),
            _p("label", "str", "Etiqueta principal bajo el icono."),
            _p("sublabel", "str", "Subtítulo secundario."),
            _p(
                "ring_progress",
                "float",
                "Fracción de llenado del anillo (0.0 a 1.0).",
                default=0.85,
            ),
        ),
        example={"icon": "shield", "label": "Verificado", "ring_progress": 0.9},
    ),
    "radar_map": ComponentSchema(
        name="radar_map",
        category="security",
        summary="Mapa vectorial con barrido radar 360 grados, ruta y objetivos geolocalizados.",
        props=(
            _p(
                "map_preset",
                "str",
                "Preset de mapa en assets/maps/.",
                choices=("korea", "world", "europe", "americas", "asia"),
            ),
            _p("region", "str", "Etiqueta de región mostrada en el HUD."),
            _p("targets", "list[dict]", "Objetivos ({label, x, y})."),
            _p("route", "bool", "Dibuja ruta animada entre objetivos.", default=False),
        ),
        example={"map_preset": "world", "region": "LATAM", "route": True},
    ),
    "xray_scanner": ComponentSchema(
        name="xray_scanner",
        category="security",
        summary="Marco HUD de 4 esquinas con láser horizontal y tarjetas laterales.",
        props=(
            _p("subject", "str", "Elemento central escaneado."),
            _p("callouts", "list[dict]", "Hallazgos laterales ({label, detail?, side?})."),
            _p("footer_tag", "str", "Etiqueta técnica en el pie del marco."),
        ),
        example={
            "subject": "FIRMWARE.BIN",
            "callouts": [
                {"label": "Firma RSA-4096", "detail": "Válida"},
                {"label": "Sin backdoors", "detail": "Verificado"},
            ],
        },
    ),
    "system_alert": ComponentSchema(
        name="system_alert",
        category="security",
        summary="Modal de advertencia del sistema con revelado typewriter y cursor GSAP.",
        props=(
            _p("title", "str", "Título de la alerta."),
            _p("message", "str", "Mensaje principal revelado por caracteres."),
            _p("subtext", "str", "Nota técnica adicional."),
        ),
        example={"title": "ALERTA DE INTEGRIDAD", "message": "Firma no verificada."},
    ),
    "hex_inspector": ComponentSchema(
        name="hex_inspector",
        category="security",
        summary="Volcado hexadecimal con fila activa, puntero inline y tarjeta de hallazgo.",
        props=(
            _p("target_addr", "str", "Dirección hexadecimal destacada (ej. 0x004F10)."),
            _p("tag", "str", "Puntero inline junto a la dirección."),
            _p("finding", "str", "Resumen del hallazgo forense."),
        ),
        example={"target_addr": "0x004F10", "tag": "KEY", "finding": "Clave embebida en binario"},
    ),
    "desktop_monitor": ComponentSchema(
        name="desktop_monitor",
        category="tech_ui",
        summary="Monitor panorámico de SO con escritorio, barra de tareas y emblema central.",
        props=(
            _p("os_name", "str", "Nombre del sistema operativo mostrado."),
            _p("subtitle", "str", "Subtítulo descriptivo."),
        ),
        example={"os_name": "Linux Workstation", "subtitle": "Entorno reproducible"},
    ),
    "keyboard_type": ComponentSchema(
        name="keyboard_type",
        category="tech_ui",
        summary="Teclado QWERTY con teclas activas, caja de texto y sugerencias.",
        props=(
            _p("typed_text", "str", "Texto escrito progresivamente."),
            _p("active_keys", "list[str]", "Teclas resaltadas en el teclado."),
            _p("suggestions", "list[str]", "Barra de sugerencias superior."),
        ),
        example={"typed_text": "sudo ufw enable", "active_keys": ["S", "U", "D", "O"]},
    ),
    "padlock_denied": ComponentSchema(
        name="padlock_denied",
        category="security",
        summary="Candado vectorial encadenado con sello de bloqueo.",
        props=(
            _p("stamp", "str", "Texto del sello principal.", default="ACCESO DENEGADO"),
            _p("detail", "str", "Detalle o motivo del bloqueo."),
        ),
        example={"stamp": "ACCESO DENEGADO", "detail": "Token expirado"},
    ),
    "file_cards": ComponentSchema(
        name="file_cards",
        category="tech_ui",
        summary="Tarjetas de archivos marcadas con código de serie y huella.",
        props=(
            _p("files", "list[str|dict]", "Archivos mostrados (ej. FOTO.JPG, DOC.DOCX)."),
            _p("serial_code", "str", "Código de serie estampado."),
            _p("caption", "str", "Leyenda inferior."),
        ),
        example={"files": ["FOTO.JPG", "VIDEO.MP4"], "serial_code": "SN-4920A"},
    ),
    "toggle_alert": ComponentSchema(
        name="toggle_alert",
        category="tech_ui",
        summary="Panel con interruptor interactivo, alerta de integridad y apagón CRT opcional.",
        props=(
            _p("label", "str", "Etiqueta del interruptor."),
            _p("state_on", "str", "Texto en estado encendido."),
            _p("state_off", "str", "Texto en estado apagado."),
            _p("alert_title", "str", "Título de alerta tras conmutar."),
            _p("alert_detail", "str", "Detalle de la alerta."),
            _p("crt_reboot", "bool", "Activa efecto de apagón CRT determinista.", default=False),
        ),
        example={"label": "Firewall", "state_on": "ACTIVO", "state_off": "APAGADO"},
    ),
    "conveyor_factory": ComponentSchema(
        name="conveyor_factory",
        category="motion_canvas",
        summary="Línea de producción con prensa estampadora y dispositivos en cinta.",
        props=(
            _p("caption", "str", "Leyenda descriptiva de la línea."),
            _p("device_tag", "str", "Etiqueta impresa en cada dispositivo."),
        ),
        example={"caption": "Sellado en fábrica", "device_tag": "OEM-LOCK"},
    ),
    "cta_card": ComponentSchema(
        name="cta_card",
        category="editorial",
        summary="Cierre interactivo con llamada a la acción y mutación de icono.",
        props=(
            _p("cta_text", "str", "Texto principal del botón CTA."),
            _p("clock", "str", "Hora mostrada en el marco móvil."),
            _p("before_label", "str", "Etiqueta inicial (candado seguro)."),
            _p("after_label", "str", "Etiqueta final tras mutación."),
        ),
        example={"cta_text": "Suscríbete", "before_label": "Privado", "after_label": "Rastreado"},
    ),
    "canvas_fx": ComponentSchema(
        name="canvas_fx",
        category="motion_canvas",
        summary="Primitiva Canvas 2D determinista conducida por proxy GSAP.",
        props=(
            _p(
                "effect",
                "str",
                "Efecto visual procedural.",
                default="particles",
                choices=("particles", "matrix", "radar_waves", "noise_field"),
            ),
            _p("title", "str", "Título centrado sobre el lienzo."),
            _p("subtitle", "str", "Subtítulo descriptivo."),
            _p("color", "str", "Color principal CSS o hexadecimal."),
            _p(
                "layers",
                "list[dict]",
                "Capas declarativas de pipeline-fx.js (ambient_glow, bokeh, glossy_spheres, radar_ripples, confetti).",
            ),
        ),
        example={"effect": "radar_waves", "title": "Telemetría", "subtitle": "Tiempo real"},
    ),
    "image_cutout": ComponentSchema(
        name="image_cutout",
        category="media_3d",
        summary="Imagen o recorte transparente con entrada elástica y flotación opcional.",
        props=(
            _p("src", "str", "Ruta o nombre de archivo en assets/images/."),
            _p("title", "str", "Título opcional."),
            _p("subtitle", "str", "Subtítulo opcional."),
            _p("max_width", "int", "Ancho máximo en píxeles."),
            _p("float_motion", "bool", "Activa flotación determinista suave.", default=False),
        ),
        example={"src": "sujeto.png", "title": "Arquitectura", "float_motion": True},
    ),
    "infinite_canvas": ComponentSchema(
        name="infinite_canvas",
        category="motion_canvas",
        summary="Cámara 2D sobre lienzo continuo con nodos conectados por curvas Bezier.",
        props=(
            _p("nodes", "list[dict]", "Nodos del recorrido ({id, x, y, title, detail?, scale?})."),
            _p("world_width", "int", "Ancho del mundo virtual.", default=2400),
            _p("world_height", "int", "Alto del mundo virtual.", default=1600),
            _p("viewport_width", "int", "Ancho de cámara."),
            _p("viewport_height", "int", "Alto de cámara."),
            _p("zoom_out_end", "bool", "Revela el mapa completo al final.", default=False),
            _p("show_connectors", "bool", "Dibuja curvas Bezier entre nodos.", default=True),
            _p("writing_head", "bool", "Punta luminosa sobre las conexiones.", default=False),
        ),
        example={
            "zoom_out_end": True,
            "nodes": [
                {"id": "n1", "x": 400, "y": 400, "title": "Origen"},
                {"id": "n2", "x": 1100, "y": 700, "title": "Destino"},
            ],
        },
    ),
    "svg_draw": ComponentSchema(
        name="svg_draw",
        category="motion_canvas",
        summary="Trazos SVG progresivos sincronizados con etiquetas y punta luminosa.",
        props=(
            _p("paths", "list[dict]", "Trazos SVG ({d, at?, duration?, dashed?, label?})."),
            _p("labels", "list[dict]", "Etiquetas cronometradas ({text, x, y, at?})."),
            _p("view_box", "str", "Atributo viewBox del SVG.", default="0 0 800 500"),
            _p("title", "str", "Título de la escena."),
            _p("subtitle", "str", "Subtítulo."),
            _p("strike_through", "bool", "Anima tachado final.", default=False),
            _p("writing_head", "bool", "Punta luminosa MotionPathPlugin.", default=False),
        ),
        example={
            "title": "Flujo de datos",
            "paths": [{"d": "M 80 250 L 720 250", "at": 0.2, "duration": 1.2}],
            "writing_head": True,
        },
    ),
    "scene_3d": ComponentSchema(
        name="scene_3d",
        category="media_3d",
        summary="Escena WebGL 3D determinista Three.js con primitivos o modelos .glb de Blender.",
        props=(
            _p(
                "preset",
                "str",
                "Primitivo procedural 3D.",
                choices=(
                    "cross",
                    "altar",
                    "scales",
                    "gavel",
                    "bars",
                    "columns",
                    "cube",
                    "torus",
                    "sphere",
                    "rubik_burst",
                ),
            ),
            _p("model", "str", "Archivo .glb/.gltf en assets/models/ (prioridad sobre preset)."),
            _p(
                "render_style",
                "str",
                "Acabado de malla.",
                default="edges",
                choices=("edges", "wireframe", "solid"),
            ),
            _p("color", "str", "Color hexadecimal principal."),
            _p("dot_grid", "bool", "Muestra grilla de puntos 3D.", default=True),
            _p("camera_orbit", "bool", "Órbita continua de cámara.", default=True),
            _p("camera_distance", "float", "Distancia de cámara."),
            _p("camera_elevation", "float", "Elevación de cámara."),
            _p("rotation_turns", "float", "Vueltas completas durante la escena."),
            _p("width", "int", "Ancho del canvas WebGL."),
            _p("height", "int", "Alto del canvas WebGL."),
            _p("title", "str", "Título superpuesto."),
            _p("subtitle", "str", "Subtítulo superpuesto."),
        ),
        example={"model": "shield_3d.glb", "render_style": "solid", "camera_orbit": True},
    ),
    "video_clip": ComponentSchema(
        name="video_clip",
        category="media_3d",
        summary="Incrusta clip de video real (presentador, screencast o B-roll) en storyboard.",
        props=(
            _p("src", "str", "Archivo de video en assets/videos/ o raíz del proyecto."),
            _p(
                "layout_mode",
                "str",
                "Disposición del video.",
                default="card",
                choices=("card", "full", "pip"),
            ),
            _p("muted", "bool", "Silencia pista de audio del clip.", default=True),
            _p("tag", "str", "Etiqueta discreta de contexto."),
            _p("title", "str", "Título de apoyo."),
            _p("subtitle", "str", "Subtítulo de apoyo."),
            _p("items", "list[str]", "Puntos clave opcionales en modo PiP/card."),
            _p(
                "sync_to_scene",
                "bool",
                "Recorta automáticamente el segmento [start, end] del clip maestro para lip-sync exacto.",
                default=False,
            ),
            _p(
                "clip_start",
                "float",
                "Segundo exacto de inicio dentro del video origen (sobrescribe scene.start).",
            ),
            _p(
                "clip_end",
                "float",
                "Segundo exacto de fin dentro del video origen para micro-cortes precisos.",
            ),
            _p(
                "speed",
                "float",
                "Factor de velocidad determinista (ej. 0.5 slow-mo, 1.5 fast-cut).",
                default=1.0,
            ),
            _p(
                "object_position",
                "str",
                "Encuadre CSS object-position del video (ej. 'center top', '50% 30%').",
            ),
            _p(
                "audio_volume",
                "float",
                "Volumen relativo de la pista de audio nativa del clip al mezclar con --mix-clip-audio.",
                default=1.0,
            ),
            _p(
                "impact_frames",
                "list[dict]",
                "Golpes visuales sakuga deterministas [{at|beat, style: bw|invert|flash, duration}].",
            ),
            _p(
                "camera_shakes",
                "list[dict]",
                "Sacudidas de cámara deterministas en impactos [{at|beat, intensity, duration}].",
            ),
            _p(
                "ken_burns",
                "bool",
                "Activa zoom lento sutil en la escena de apertura full-bleed.",
                default=True,
            ),
            _p(
                "rec_hud",
                "bool",
                "Muestra visor de cámara minimalista REC sobre el encuadre.",
                default=False,
            ),
            _p(
                "panel_mode",
                "str",
                "Tipo de panel inferior en layout_mode='pip'.",
                default="list",
                choices=("list", "timeline", "terminal"),
            ),
            _p("command", "str", "Comando escrito en vivo cuando panel_mode='terminal'."),
            _p("terminal_title", "str", "Título de ventana cuando panel_mode='terminal'."),
            _p("track_label", "str", "Etiqueta de pista cuando panel_mode='timeline'."),
            _p(
                "look",
                "str",
                "Tratamiento visual declarativo por escena sobre el clip (no afecta subtítulos).",
                default="none",
                choices=tuple(VIDEO_CLIP_LOOK_FILTERS.keys()),
            ),
        ),
        example={"src": "cut.mp4", "layout_mode": "card", "muted": True},
    ),
    "manim_clip": ComponentSchema(
        name="manim_clip",
        category="media_3d",
        summary="Animación matemática/algorítmica Manim compilada bajo demanda con caché.",
        props=(
            _p("src", "str", "Clip pre-renderizado (.mp4/.webm)."),
            _p("script", "str", "Slug o ruta al script .py de Manim."),
            _p("scene_class", "str", "Nombre de clase Scene dentro del script."),
            _p("slug", "str", "Slug personalizado para el archivo de salida."),
            _p("transparent", "bool", "Renderiza .webm con canal alfa.", default=False),
            _p(
                "quality",
                "str",
                "Calidad de render Manim.",
                default="hd",
                choices=("preview", "hd", "prod"),
            ),
            _p("aspect", "str", "Relación de aspecto (16:9 o 9:16).", choices=("16:9", "9:16")),
            _p("fps", "int", "Fotogramas por segundo."),
            _p("style", "str", "Tema de paleta aplicado a Manim."),
            _p("force_render", "bool", "Ignora caché y fuerza recompilación.", default=False),
            _p(
                "layout_mode",
                "str",
                "Disposición del clip.",
                default="card",
                choices=("card", "full", "pip"),
            ),
            _p("muted", "bool", "Silencia pista de audio.", default=True),
            _p("tag", "str", "Etiqueta discreta."),
            _p("title", "str", "Título de apoyo."),
            _p("subtitle", "str", "Subtítulo de apoyo."),
            _p("items", "list[str]", "Puntos clave opcionales."),
        ),
        example={"script": "fourier_series", "layout_mode": "card", "transparent": True},
    ),
    "blender_clip": ComponentSchema(
        name="blender_clip",
        category="media_3d",
        summary="Plano 3D cinematográfico en Blender EEVEE compilado bajo demanda con caché SHA-256.",
        props=(
            _p("src", "str", "Clip pre-renderizado (.mp4/.webm)."),
            _p(
                "preset",
                "str",
                "Preset oficial de escena 3D Blender.",
                choices=(
                    "crowd_formation",
                    "night_spotlight",
                    "corridor_flythrough",
                    "serpentine_queue",
                ),
            ),
            _p("script", "str", "Slug o ruta al script .py de escena Blender."),
            _p("slug", "str", "Slug personalizado para el archivo de salida."),
            _p(
                "mood",
                "str",
                "Atmósfera e iluminación base.",
                default="sunset",
                choices=("sunset", "night_city", "daylight", "studio_dark", "editorial_warm"),
            ),
            _p("params", "dict", "Parámetros JSON de la escena (ej. rows, cols, count)."),
            _p(
                "quality",
                "str",
                "Calidad EEVEE (draft rápido para iterar, hd, prod final).",
                default="draft",
                choices=("draft", "hd", "prod"),
            ),
            _p("aspect", "str", "Relación de aspecto (9:16 o 16:9).", choices=("9:16", "16:9")),
            _p(
                "duration", "float", "Duración explícita en segundos (por defecto duración escena)."
            ),
            _p("fps", "int", "Fotogramas por segundo."),
            _p("transparent", "bool", "Renderiza .webm VP9 con canal alfa.", default=False),
            _p("force_render", "bool", "Ignora caché SHA-256 y fuerza re-render.", default=False),
            _p(
                "layout_mode",
                "str",
                "Disposición del clip (por defecto full-bleed).",
                default="full",
                choices=("full", "card", "pip"),
            ),
            _p("muted", "bool", "Silencia pista de audio.", default=True),
            _p("tag", "str", "Etiqueta discreta."),
            _p("title", "str", "Título de apoyo."),
            _p("subtitle", "str", "Subtítulo de apoyo."),
            _p("items", "list[str]", "Puntos clave opcionales."),
        ),
        example={
            "preset": "crowd_formation",
            "mood": "sunset",
            "quality": "draft",
            "params": {"rows": 12, "cols": 10, "highlight_count": 12},
            "layout_mode": "full",
        },
    ),
    "custom_scene": ComponentSchema(
        name="custom_scene",
        category="motion_canvas",
        summary="Primitiva abierta con HTML y GSAP propios ({scene_id}, {start}) sin tocar el motor.",
        props=(
            _p("html", "str", "Marcado HTML/SVG con marcador {scene_id}."),
            _p("gsap", "str", "Código GSAP con marcadores {scene_id} y {start}."),
        ),
        example={
            "html": '<div id="{scene_id}-box">Custom</div>',
            "gsap": 'tl.from("#{scene_id}-box", { opacity: 0, duration: 0.4 }, {start});',
        },
    ),
    "counter_hud": ComponentSchema(
        name="counter_hud",
        category="editorial",
        summary="Contador numérico animado determinista (escena o overlay HUD sobre 3D/video).",
        props=(
            _p("from_value", "float", "Valor numérico inicial.", default=0),
            _p("to_value", "float", "Valor numérico objetivo.", default=100),
            _p("prefix", "str", "Prefijo opcional (ej. '$').", default=""),
            _p("suffix", "str", "Sufijo opcional (ej. ' por asiento', '%').", default=""),
            _p("label", "str", "Etiqueta descriptiva inferior.", default=""),
            _p("decimals", "int", "Número de decimales (0..4).", default=0),
            _p("thousands_sep", "str", "Separador de miles (ej. ' ' o ',').", default=" "),
            _p(
                "tone",
                "str",
                "Tono de acento visual.",
                default="primary",
                choices=("primary", "secondary", "warning", "danger"),
            ),
        ),
        example={
            "from_value": 90,
            "to_value": 96,
            "suffix": " relevos",
            "label": "TOTAL CONFIRMADO",
            "tone": "warning",
        },
    ),
    "dossier_stamp": ComponentSchema(
        name="dossier_stamp",
        category="editorial",
        summary="Expediente documental estructurado con sello de tinta animado por impacto.",
        props=(
            _p("title", "str", "Encabezado del expediente.", default="HOJA DE SERVICIO"),
            _p("subtitle", "str", "Subtítulo o código de archivo.", default=""),
            _p("fields", "list[dict]", "Filas {'label': str, 'value': str} del documento."),
            _p(
                "stamp_text",
                "str",
                "Texto del sello (ej. 'SANCIONADO', 'APROBADO').",
                default="VERIFICADO",
            ),
            _p(
                "stamp_tone",
                "str",
                "Tono de tinta del sello.",
                default="danger",
                choices=("danger", "warning", "primary", "secondary"),
            ),
            _p(
                "stamp_delay",
                "float",
                "Fracción de la escena (0.15..0.85) donde cae el sello.",
                default=0.45,
            ),
            _p("notes", "str", "Anotación breve opcional al pie del documento.", default=""),
        ),
        example={
            "title": "HOJA DE SERVICIO",
            "subtitle": "EXPEDIENTE OFICIAL",
            "fields": [
                {"label": "MISIÓN", "value": "OPERACIÓN SUR"},
                {"label": "SERVICIO", "value": "VOLUNTARIO"},
            ],
            "stamp_text": "APROBADO",
            "stamp_tone": "secondary",
        },
    ),
    "code_ide_live": ComponentSchema(
        name="code_ide_live",
        category="live_motion",
        summary="IDE vivo en perspectiva 3D con tipeo carácter a carácter, syntax highlighting, IntelliSense y motion blur.",
        props=(
            _p("filename", "str", "Nombre de archivo en la pestaña activa.", default="main.ts"),
            _p(
                "secondary_tab",
                "str",
                "Pestaña secundaria decorativa opcional.",
                default="styles.css",
            ),
            _p("breadcrumb", "str", "Ruta superior del editor.", default="src > main.ts"),
            _p(
                "theme",
                "str",
                "Paleta interna del IDE.",
                default="neon_dark",
                choices=("neon_dark", "midnight", "editorial_light"),
            ),
            _p("initial_lines", "list[str]", "Líneas iniciales ya visibles al segundo 0."),
            _p(
                "steps",
                "list[dict]",
                "Pasos declarativos ({at, duration, line, text, append?, suggest?, annotation?, diagnostic?, camera_move_duration?}).",
            ),
            _p(
                "follow_camera",
                "bool",
                "Sigue la línea activa en 3D con motion blur.",
                default=True,
            ),
            _p("tilt_x", "float", "Inclinación X inicial en grados.", default=6.0),
            _p("tilt_y", "float", "Inclinación Y inicial en grados.", default=-13.0),
            _p("tilt_z", "float", "Rotación Z inicial en grados.", default=-1.8),
            _p("zoom", "float", "Zoom base del rig 3D.", default=1.08),
            _p("line_height", "int", "Altura por línea en píxeles.", default=62),
            _p(
                "motion_blur",
                "bool",
                "Activa motion blur direccional al desplazar cámara.",
                default=True,
            ),
            _p("motion_blur_strength", "float", "Intensidad del motion blur (0..5).", default=1.25),
        ),
        example={
            "filename": "Darkside.js",
            "secondary_tab": "neon.css",
            "initial_lines": ["// Studio Live IDE"],
            "steps": [
                {
                    "at": 0.3,
                    "duration": 1.4,
                    "line": 2,
                    "text": 'const theme = "dark-neon";',
                }
            ],
        },
    ),
    "kinetic_typo": ComponentSchema(
        name="kinetic_typo",
        category="live_motion",
        summary="Tipografía cinética limpia sincronizada por timestamps o beats (sin cajas ni pastillas).",
        props=(
            _p(
                "items",
                "list[dict|str]",
                "Líneas cinéticas ({text, at?, accent?, italic?, scale?, from_x?, blur?}).",
            ),
            _p(
                "align",
                "str",
                "Alineación horizontal del bloque tipográfico.",
                default="center",
                choices=("left", "center", "right"),
            ),
        ),
        example={
            "align": "center",
            "items": [
                {"text": "CONTROL TOTAL", "at": 0.0, "from_x": -120, "blur": 12},
                {"text": "SIN PARCHES", "at": 0.8, "accent": True, "italic": True, "scale": 1.15},
            ],
        },
    ),
    "segmented_bar": ComponentSchema(
        name="segmented_bar",
        category="editorial",
        summary="Desglose porcentual progresivo con barra segmentada animada, cifra protagonista y leyenda.",
        props=(
            _p("kicker", "str", "Etiqueta superior de contexto."),
            _p("highlight_value", "str", "Cifra protagonista destacada."),
            _p("highlight_label", "str", "Descripción breve de la cifra protagonista."),
            _p(
                "segments",
                "list[dict]",
                "Segmentos proporcionales ({label, value, tone?}).",
            ),
        ),
        example={
            "kicker": "Distribución real",
            "highlight_value": "120",
            "highlight_label": "se quedaron sin activar",
            "segments": [
                {"label": "Regresaron", "value": 41, "tone": "secondary"},
                {"label": "Perdidos", "value": 120, "tone": "danger"},
                {"label": "Inactivos", "value": 90, "tone": "warning"},
            ],
        },
    ),
    "push_notifications": ComponentSchema(
        name="push_notifications",
        category="tech_ui",
        summary="Pantalla de bloqueo móvil con notificaciones push apiladas animadas en cascada.",
        props=(
            _p("clock_time", "str", "Hora mostrada en la pantalla de bloqueo.", default="10:24"),
            _p("date_label", "str", "Fecha mostrada bajo el reloj."),
            _p(
                "notifications",
                "list[dict]",
                "Notificaciones apiladas ({app?, title, body, tone?}).",
            ),
        ),
        example={
            "clock_time": "10:24",
            "date_label": "Jueves, 12 de diciembre",
            "notifications": [
                {
                    "app": "T",
                    "title": "Doble sello activo",
                    "body": "Tu próxima visita suma doble sello hoy.",
                    "tone": "primary",
                }
            ],
        },
    ),
    "subject_depth": ComponentSchema(
        name="subject_depth",
        category="media_3d",
        summary="Composición cinematográfica de 3 capas (video base -> texto/órbita detrás -> sujeto recortado con canal alfa).",
        props=(
            _p(
                "src",
                "str",
                "Video base/fondo en assets/videos/ o raíz del proyecto.",
                default="cut.mp4",
            ),
            _p("fg_src", "str", "Video transparente (.webm) del sujeto en primer plano."),
            _p("slug", "str", "Slug opcional para nombrar el archivo matte generado."),
            _p(
                "auto_matte",
                "bool",
                "Genera automáticamente el video alfa del sujeto vía video_matting con caché SHA-256.",
                default=False,
            ),
            _p(
                "matte_method",
                "str",
                "Método de segmentación cuando auto_matte=True.",
                default="ai",
                choices=("ai", "color"),
            ),
            _p(
                "matte_model",
                "str",
                "Modelo ONNX local cuando auto_matte=True y matte_method='ai'.",
                default="rmbg-1.4",
                choices=("rmbg-1.4", "birefnet-lite", "isnet"),
            ),
            _p(
                "matte_start",
                "float",
                "Instante inicial en segundos del segmento a segmentar.",
                default=0.0,
            ),
            _p(
                "matte_duration",
                "float",
                "Duración del segmento a segmentar (por defecto duración escena).",
            ),
            _p("matte_fps", "float", "FPS de salida opcional para el video alfa."),
            _p("matte_max_width", "int", "Ancho máximo opcional para acelerar el matting."),
            _p(
                "matte_key_color", "str", "Color hexadecimal del fondo cuando matte_method='color'."
            ),
            _p(
                "matte_temporal_smooth",
                "float",
                "Suavizado temporal EMA [0.0..0.95].",
                default=0.30,
            ),
            _p(
                "matte_force",
                "bool",
                "Ignora caché SHA-256 y regenera el video alfa.",
                default=False,
            ),
            _p("text", "str", "Texto protagonista que aparece detrás del sujeto.", default="TEXTO"),
            _p("kicker", "str", "Etiqueta tipográfica limpia sobre el texto principal."),
            _p("subtext", "str", "Texto secundario debajo del texto principal."),
            _p(
                "text_style",
                "str",
                "Acabado tipográfico de la capa intermedia.",
                default="extruded",
                choices=("bold_clean", "extruded", "outline"),
            ),
            _p("text_color", "str", "Color hexadecimal opcional del texto principal."),
            _p("font_size", "int", "Tamaño de fuente en px (48..320).", default=156),
            _p("offset_y", "float", "Desplazamiento vertical porcentual (-40..40).", default=-8.0),
            _p(
                "motion",
                "str",
                "Animación GSAP de entrada del texto detrás del sujeto.",
                default="pop_up",
                choices=("pop_up", "slide_rise", "zoom_punch"),
            ),
            _p(
                "orbit_ring",
                "bool",
                "Añade un anillo orbital SVG animado detrás del sujeto.",
                default=False,
            ),
            _p(
                "layout_mode",
                "str",
                "Disposición del escenario.",
                default="full",
                choices=("full", "card"),
            ),
            _p(
                "aspect_ratio",
                "str",
                "Relación de aspecto del contenedor en modo card.",
                default="auto",
                choices=("auto", "16:9", "9:16", "4:5", "1:1"),
            ),
            _p("muted", "bool", "Silencia el audio del video base.", default=True),
        ),
        example={
            "src": "cut.mp4",
            "fg_src": "assets/videos/cut_matte.webm",
            "text": "IMPACTO",
            "text_style": "extruded",
            "orbit_ring": True,
            "layout_mode": "full",
        },
    ),
    "split_compare": ComponentSchema(
        name="split_compare",
        category="commercial",
        summary="Pantalla dividida comparativa (crudo vs editado) con dos videos sincronizados o video + tarjeta.",
        props=(
            _p(
                "direction",
                "str",
                "Dirección del split.",
                default="vertical",
                choices=("vertical", "horizontal"),
            ),
            _p(
                "top_label",
                "str",
                "Etiqueta tipográfica superior/izquierda.",
                default="VIDEO CRUDO",
            ),
            _p("bottom_label", "str", "Etiqueta tipográfica inferior/derecha.", default="EDITADO"),
            _p("top_src", "str", "Video superior/izquierdo.", default="cut.mp4"),
            _p("bottom_src", "str", "Video inferior/derecho opcional."),
            _p("bottom_title", "str", "Título de tarjeta inferior si no se indica bottom_src."),
            _p("bottom_subtitle", "str", "Subtítulo de tarjeta inferior."),
            _p("muted", "bool", "Silencia pista de audio del video superior.", default=True),
        ),
        example={
            "top_label": "VIDEO CRUDO",
            "bottom_label": "EDITADO",
            "top_src": "cut.mp4",
            "bottom_title": "Postproducción automatizada",
        },
    ),
    "mosaic_tunnel": ComponentSchema(
        name="mosaic_tunnel",
        category="commercial",
        summary="Túnel de rieles laterales con tarjetas geométricas en movimiento y tipografía cinética central.",
        props=(
            _p("kicker", "str", "Etiqueta superior de impacto.", default="IMAGINATE"),
            _p("highlight", "str", "Palabra protagonista 3D extruida.", default="CIENTOS"),
            _p(
                "subtext",
                "str",
                "Texto secundario debajo de highlight.",
                default="DE ANUNCIOS TODOS LOS DÍAS",
            ),
            _p(
                "days",
                "list[str]",
                "Lista de iniciales de días para encender en secuencia (ej. ['L','M','M','J','V','S','D']).",
            ),
            _p("colors", "list[str]", "Paleta hexadecimal opcional para las tarjetas laterales."),
        ),
        example={
            "kicker": "IMAGINATE",
            "highlight": "CIENTOS",
            "subtext": "DE ANUNCIOS TODOS LOS DÍAS",
            "days": ["L", "M", "M", "J", "V", "S", "D"],
        },
    ),
    "chat_prompt": ComponentSchema(
        name="chat_prompt",
        category="commercial",
        summary="Interfaz de chat IA con adjuntos visuales y typing determinista carácter a carácter.",
        props=(
            _p("greeting", "str", "Saludo editorial superior.", default="Buenas noches"),
            _p(
                "prompt",
                "str",
                "Texto del prompt escrito en vivo.",
                default="Genera este reel con estilo editorial moderno.",
            ),
            _p("model_label", "str", "Etiqueta de modelo en el pie.", default="AI Studio"),
            _p(
                "theme",
                "str",
                "Tema de la caja de chat.",
                default="dark",
                choices=("dark", "light"),
            ),
            _p("attachments", "list[dict]", "Adjuntos ({name, thumb?}) mostrados sobre el prompt."),
        ),
        example={
            "greeting": "Buenas noches, Paul",
            "prompt": "Quiero que copies este reel con estilo editorial.",
            "model_label": "Opus 5.5",
            "theme": "dark",
        },
    ),
    "retro_hero": ComponentSchema(
        name="retro_hero",
        category="commercial",
        summary="Hero editorial de agencia con tipografía 3D extruida, cutout opcional y arcoíris retro SVG.",
        props=(
            _p("kicker", "str", "Etiqueta superior tipográfica limpia."),
            _p("title", "str", "Titular principal negro.", default="AUTOMATIZACIÓN"),
            _p("highlight", "str", "Línea protagonista 3D extruida.", default="DE CONTENIDO"),
            _p("subtext", "str", "Línea inferior de cierre."),
            _p("image_src", "str", "Imagen o cutout opcional (assets/images/) encima del titular."),
            _p(
                "show_rainbow",
                "bool",
                "Muestra arcos retro concéntricos animados abajo.",
                default=True,
            ),
        ),
        example={
            "kicker": "PARA MARKETERS",
            "title": "AUTOMATIZACIÓN",
            "highlight": "DE CONTENIDO",
            "show_rainbow": True,
        },
    ),
}


def get_component_schema(name: str) -> ComponentSchema:
    """Devuelve el esquema de un componente o lanza ValueError con sugerencias."""
    if name in COMPONENT_SCHEMAS:
        return COMPONENT_SCHEMAS[name]
    suggestions = difflib.get_close_matches(name, COMPONENT_SCHEMAS.keys(), n=3, cutoff=0.5)
    hint = f" ¿Quisiste decir: {', '.join(suggestions)}?" if suggestions else ""
    raise ValueError(f"Componente desconocido '{name}'.{hint}")


def list_component_summaries() -> list[dict[str, str]]:
    """Lista compacta de los componentes registrados para introspección CLI."""
    return [schema.to_summary_dict() for schema in COMPONENT_SCHEMAS.values()]


def describe_components(names: list[str]) -> list[dict[str, Any]]:
    """Devuelve el esquema detallado únicamente de los componentes solicitados."""
    return [get_component_schema(name).to_detail_dict() for name in names]
