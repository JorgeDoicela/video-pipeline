# Referencia: Conector Opcional Google Gemini API (`integrations/genai/`)

Leer este documento únicamente cuando el usuario solicite explícitamente generar imagen, video, TTS o música mediante Gemini API (extra `.[genai]`).

---

## 1. Reglas de Seguridad y Aislamiento
* Leer `GEMINI_API_KEY` únicamente desde entorno (`.env` local o variable de sesión). Jamás escribir claves en código, `package.json` ni commits.
* Validar restricciones antes de invocar red y usar siempre modelos vigentes.
* Todos los comandos (`image`, `video`, `tts`, `music`) aceptan `-p/--project`, `--channel`, `--output-dir` y `-o/--output` (respetando `VIDEO_PIPELINE_WORKSPACE`).
* **Ahorro en iteración y caché:** Usa `--quality draft` (`gemini-3.1-flash-lite-image` `512`, `gemini-3.8-flash-lite-tts`, `360p` en video) para pruebas y `--quality prod` (defecto) para render final. Las generaciones idénticas se reutilizan vía caché SHA-256 (`.genai_cache.json`); usa `--no-cache`/`--force` para regenerar.

## 2. Modelos Vigentes y Destinos
* **Imagen** (`gemini-nano-banana-2.1`, hasta 14 refs `-i`) -> `assets/images/`
* **Video** (`gemini-omni-1.2-flash`, `3..15s`, `360p..4k`, `--first-frame`, `--last-frame`, `--extend`, `--strip-audio`) -> `assets/videos/` (integrado con `video_clip`)
* **Voz mono/multi-personaje** (`gemini-3.8-flash-tts` en `v1beta`, `--speakers` / `--turns-json`, normalizado WAV 48 kHz) -> `assets/audio/`
* **Música** (`lyria-3.5`) -> `assets/music/`
