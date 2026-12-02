# Referencia: Exportación Modular a Editores NLE (`export-nle` / FCPXML v1.10)

Leer este documento únicamente cuando se exporten proyectos para DaVinci Resolve, Premiere Pro o Final Cut Pro (`src/video_pipeline/export/`).

---

## 1. Convención de Capas Compatibles con `--split-layers`
En composiciones full-bleed a medida, mantener:
* **Fondo / atmósfera / 3D** bajo selectores estándar: `#webgl-canvas`, `#atmo-warm`, `#atmo-glow`, `#atmo-vignette`, `.atmosphere-bg`, `#atmosphere-rays`, `#atmosphere-grid`, `video`.
* **Tipografía / HUD** dentro de: `.act`, `#brand-bar`, `#timeline-bar`, `#progress-bar` o `#scenes-stage`.

De este modo `export-nle --split-layers` separa limpiamente la capa `bg` (`.mp4`) de la capa `overlay` con canal alfa (`.mov` ProRes 4444 o `.webm` VP9) sin modificar el `index.html` original.

## 2. Comandos de Exportación
```bash
# Segmentación automática por storyboard.json o marcas manuales --cuts
uv run --no-sync video-pipeline export-nle mi-proyecto --cuts 0,3.7,7.5,11.4

# Separación en capas (fondo/3D limpio + overlay transparente ProRes 4444)
uv run --no-sync video-pipeline export-nle mi-proyecto --split-layers --alpha-format mov
```

## 3. Garantías Técnicas
* Alineación 1:1 de fotogramas (`-frames:v` sincronizado con FCPXML).
* Soporte nativo `16:9` y `9:16` (`FFVideoFormatRateUndefined`).
* Inserción automática de `<gap>` si existen huecos entre escenas.
* Stems WAV 48 kHz 16-bit (`stem_voz`, `stem_musica`, `stem_sfx` o `stem_master`) anclados en `t=0s`.
