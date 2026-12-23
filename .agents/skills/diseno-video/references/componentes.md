# Referencia: Catálogo Completo de 42 Componentes Narrativos (`COMPONENT_REGISTRY`)

Leer este documento cuando se diseñe un `storyboard.json` y se necesiten los `props` exactos de componentes específicos.

1. `phone_mockup`: `mode: "list"` (carpetas con retícula de enfoque y `show_cursor: true`) o `mode: "app_grid"` (reloj gigante, cuadrícula `4x4`, etiqueta superior, arco HUD radial, `capture_flash: true`, `capture_count: 5`).
2. `radar_map`: mapa vectorial + barrido cónico 360° (`svgOrigin: "440 340"`), `map_preset: "korea" | "world" | "europe" | "americas" | "asia"`, `route: true`, `targets`.
3. `xray_scanner`: marco HUD 4 esquinas, láser horizontal y tarjetas laterales (`callouts`).
4. `padlock_denied`: candado vectorial encadenado con sello (`stamp`, `detail`).
5. `keyboard_type`: teclado QWERTY con teclas activas (`active_keys`), texto (`typed_text`) y sugerencias (`suggestions`).
6. `system_alert`: modal de advertencia con revelado `typewriter` y cursor GSAP.
7. `hex_inspector`: volcado hexadecimal con fila activa, puntero inline (`tag`) y hallazgo (`finding`).
8. `desktop_monitor`: monitor panorámico de SO con iconos, barra de tareas y emblema central.
9. `file_cards`: tarjetas de archivos (`FOTO.JPG`, `VIDEO.AVI`, `DOC.DOCX`) con código de serie (`serial_code`) y huella.
10. `network_graph`: grafo de nodos y aristas con trazado progresivo de rutas de alerta.
11. `terminal_grid`: matriz de 6 consolas paralelas con LEDs y vibración de alerta.
12. `connector_flow`: conexión física/lógica entre puerto host y dispositivo externo.
13. `stat_callout`: cifra protagonista (`value` / `primary_text`), subtítulo (`label` / `secondary_text`) y barras comparativas opcionales.
14. `timeline_steps`: pasos secuenciales numerados con ítem destacado.
15. `comparison_split`: comparativa simétrica en dos columnas (`left`, `right`).
16. `quote_focus`: cita, tesis o principio central con autor y contexto.
17. `bar_chart`: gráfico de barras horizontales proporcionales.
18. `code_spotlight`: bloque de código o CLI con numeración y línea activa resaltada.
19. `icon_spotlight`: icono vectorial desnudo de `assets/icons/` (o auto-descargado desde Iconify con `"icon": "lucide:shield-alert"` / `"simple-icons:wireshark"`) dentro de anillo radial.
20. `toggle_alert`: panel con interruptor (`label`, `state_on`, `state_off`), alerta (`alert_title`, `alert_detail`) y apagón CRT (`crt_reboot: true`).
21. `conveyor_factory`: línea de producción industrial con prensa estampadora, emblema y dispositivos en cinta (`caption`, `device_tag`).
22. `cta_card`: cierre interactivo con botón (`cta_text`), marco móvil (`clock`) y mutación de candado (`before_label`) a ojo/alerta (`after_label`).
23. `canvas_fx`: Canvas 2D determinista vía proxy GSAP (`onUpdate`), `effect: "particles" | "matrix" | "radar_waves" | "noise_field"`, `title`, `subtitle`, `color`, o `layers` declarativas de `pipeline-fx.js` (`ambient_glow`, `bokeh`, `glossy_spheres`, `radar_ripples`, `confetti`).
24. `image_cutout`: imagen o recorte transparente (`assets/images/<archivo>.png`/`.webp`), `float_motion: true`, `title`, `subtitle`.
25. `infinite_canvas`: cámara virtual 2D (`world_width`, `world_height`), nodos conectados por curvas Bezier SVG (`stroke-dashoffset` + `MotionPathPlugin`), viaje GSAP (`x`, `y`, `scale`), `zoom_out_end: true`.
26. `svg_draw`: trazos SVG progresivos (`at`, `duration`, `dashed`, `label`), etiquetas cronometradas (`labels`), tachado (`strike_through`) y punta luminosa (`writing_head: true`).
27. `scene_3d`: WebGL 3D determinista Three.js (`onUpdate` GSAP, `preserveDrawingBuffer: true`), 10 primitivos (`cross`, `altar`, `scales`, `gavel`, `bars`, `columns`, `cube`, `torus`, `sphere`, `rubik_burst`), carga `.glb`/`.gltf` (`assets/models/`: `shield_3d.glb`, `gear_3d.glb`, `crown_3d.glb`, `open_book_3d.glb`, `lock_3d.glb`, `globe_3d.glb`), modos `edges` | `wireframe` | `solid`, `dot_grid`, `camera_orbit`.
28. `video_clip`: clip de video real (`cut.mp4`, screencast, B-roll o plano cinematográfico en `assets/videos/`) con `layout_mode: "card" | "full" | "pip"`, `sync_to_scene`, `clip_start`, `clip_end`, `speed` (`0.25..4.0`), `object_position`, `audio_volume`, `ken_burns`, `look: "none"|"bw"|"bw_noir"|"cinema_warm"|"cinema_cool"|"muted"` (tratamiento visual por escena solo sobre el video, preservando subtítulos), `impact_frames: [{at|beat, style: "bw"|"invert"|"flash", duration}]`, `camera_shakes: [{at|beat, intensity, duration}]`, `rec_hud`, `panel_mode: "list"|"timeline"|"terminal"` y contrato `data-start`/`data-duration`.
29. `manim_clip`: clip pre-renderizado (`src`) o script (`script` + `scene_class` opcional) compilado bajo demanda con el tema de `package.json`, caché inteligente, `layout_mode: "card" | "full" | "pip"`, `transparent: true`.
30. `custom_scene`: primitiva abierta con `html` (marcador `{scene_id}`) y `gsap` (marcadores `{scene_id}`, `{start}`) para metáforas SVG/GSAP a medida sin modificar `src/video_pipeline/`.
31. `counter_hud`: contador numérico animado determinista (`from_value`, `to_value`, `prefix`, `suffix`, `label`, `decimals`, `thousands_sep`, `tone: "primary" | "secondary" | "warning" | "danger"`), usable como escena o como `overlay` HUD sobre 3D/video.
32. `dossier_stamp`: expediente documental estructurado (`title`, `subtitle`, `fields: [{"label", "value"}]`, `stamp_text`, `stamp_tone`, `stamp_delay`, `notes`) con sello animado por impacto y sub-evento SFX `boom`.
33. `blender_clip`: plano 3D cinematográfico en Blender EEVEE compilado bajo demanda con caché SHA-256 (`src`, `preset: "crowd_formation" | "night_spotlight" | "corridor_flythrough" | "serpentine_queue"`, `script`, `slug`, `mood: "sunset" | "night_city" | "daylight" | "studio_dark" | "editorial_warm"`, `params`, `quality: "draft" | "hd" | "prod"`, `aspect`, `duration`, `fps`, `transparent`, `force_render`, `layout_mode: "full" | "card" | "pip"`).
34. `code_ide_live`: IDE vivo en perspectiva 3D con tipeo carácter a carácter, syntax highlighting, popup IntelliSense, diagnósticos y seguimiento de cámara con motion blur (`filename`, `secondary_tab`, `breadcrumb`, `theme: "neon_dark" | "midnight" | "editorial_light"`, `initial_lines`, `steps`, `follow_camera`, `tilt_x`, `tilt_y`, `tilt_z`, `zoom`, `line_height`, `motion_blur`, `motion_blur_strength`).
35. `kinetic_typo`: tipografía cinética limpia sin pastillas ni cajas sincronizada por timestamps (`align: "left" | "center" | "right"`, `items: [{"text", "at?", "accent?", "italic?", "scale?", "from_x?", "blur?"}]`).
36. `segmented_bar`: desglose porcentual progresivo con cifra protagonista, barra segmentada animada y leyenda (`kicker`, `highlight_value`, `highlight_label`, `segments: [{"label", "value", "tone?"}]`).
37. `push_notifications`: pantalla de bloqueo móvil con reloj y notificaciones push apiladas animadas en cascada (`clock_time`, `date_label`, `notifications: [{"app?", "title", "body", "tone?"}]`).
38. `subject_depth`: composición cinematográfica de 3 capas sincronizadas (`src` video base -> `text`/`kicker`/`subtext`/`orbit_ring` detrás del sujeto -> `fg_src` video alfa en primer plano, o `auto_matte: true` con caché SHA-256 usando `matte_method: "ai" | "color"`, `matte_model`, `matte_start`, `matte_duration`, `matte_temporal_smooth`, `text_style: "extruded" | "bold_clean" | "outline"`, `motion: "pop_up" | "slide_rise" | "zoom_punch"`, `layout_mode: "full" | "card"`, `aspect_ratio: "auto" | "16:9" | "9:16" | "4:5" | "1:1"`).
39. `split_compare`: pantalla dividida comparativa (`direction: "vertical" | "horizontal"`, `top_label`, `bottom_label`, `top_src`, `bottom_src`, `bottom_title`, `bottom_subtitle`, `muted`).
40. `mosaic_tunnel`: rieles laterales de tarjetas geométricas en movimiento opuesto con tipografía cinética central (`kicker`, `highlight`, `subtext`, `days`, `colors`).
41. `chat_prompt`: interfaz de chat IA con adjuntos visuales y typing determinista (`greeting`, `prompt`, `model_label`, `theme: "dark" | "light"`, `attachments: [{"name", "thumb?"}]`).
42. `retro_hero`: composición editorial de agencia con tipografía 3D extruida, cutout opcional y arcoíris retro SVG (`kicker`, `title`, `highlight`, `subtext`, `image_src`, `show_rainbow`).
