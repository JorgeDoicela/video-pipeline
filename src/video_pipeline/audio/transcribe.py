"""
Script de transcripción local con marcas de tiempo a nivel de palabra.
Utiliza faster-whisper (CTranslate2) para ejecución eficiente en CPU/GPU.
"""

import json
import re
from pathlib import Path
from typing import Any

from video_pipeline.audio.align import align_transcript_to_script, load_script_text


def parse_replacements(raw_pairs: list[str] | None) -> dict[str, str]:
    """Convierte pares 'incorrecto=Correcto' en un diccionario de correcciones fonéticas."""
    if not raw_pairs:
        return {}
    mapping: dict[str, str] = {}
    for pair in raw_pairs:
        if "=" not in pair:
            raise ValueError(
                f"Formato inválido en --replace '{pair}'. Use 'termino_erroneo=TerminoCorrecto'."
            )
        src, dst = pair.split("=", 1)
        src_clean = src.strip()
        dst_clean = dst.strip()
        if src_clean and dst_clean:
            mapping[src_clean] = dst_clean
    return mapping


_EDGE_PUNCT_RE = re.compile(r"^([^\w]*)(.*?)([^\w]*)$", flags=re.UNICODE)


def _split_edge_punct(token: str) -> tuple[str, str, str]:
    match = _EDGE_PUNCT_RE.match(token)
    if not match:
        return "", token, ""
    return match.group(1), match.group(2), match.group(3)


def _replace_word_sequence(
    words: list[dict[str, Any]], src_tokens: list[str], dst_tokens: list[str]
) -> list[dict[str, Any]]:
    """Reemplaza secuencias contiguas de 1 o más palabras preservando puntuación y timestamps."""
    n_src = len(src_tokens)
    n_dst = len(dst_tokens)
    if n_src == 0 or n_dst == 0 or len(words) < n_src:
        return words

    src_lower = [t.lower() for t in src_tokens]
    result: list[dict[str, Any]] = []
    idx = 0
    total = len(words)

    while idx < total:
        if idx + n_src <= total:
            window = words[idx : idx + n_src]
            split_win = [_split_edge_punct(str(w.get("word", ""))) for w in window]
            if [core.lower() for _, core, _ in split_win] == src_lower:
                lead_punct = split_win[0][0]
                trail_punct = split_win[-1][2]
                t_start = float(window[0].get("start", 0.0))
                t_end = float(window[-1].get("end", t_start))
                avg_prob = round(sum(float(w.get("probability", 1.0)) for w in window) / n_src, 4)

                if n_dst == n_src:
                    for offset, dst_tok in enumerate(dst_tokens):
                        prefix = lead_punct if offset == 0 else ""
                        suffix = trail_punct if offset == n_dst - 1 else ""
                        result.append(
                            {
                                **window[offset],
                                "word": f"{prefix}{dst_tok}{suffix}",
                            }
                        )
                else:
                    span = max(0.0, t_end - t_start)
                    step = span / n_dst
                    for offset, dst_tok in enumerate(dst_tokens):
                        prefix = lead_punct if offset == 0 else ""
                        suffix = trail_punct if offset == n_dst - 1 else ""
                        w_start = round(t_start + offset * step, 3)
                        w_end = round(
                            t_end if offset == n_dst - 1 else t_start + (offset + 1) * step, 3
                        )
                        result.append(
                            {
                                "word": f"{prefix}{dst_tok}{suffix}",
                                "start": w_start,
                                "end": w_end,
                                "probability": avg_prob,
                            }
                        )
                idx += n_src
                continue

        result.append(words[idx])
        idx += 1

    return result


def apply_vocabulary_replacements(
    data: dict[str, Any], replacements: dict[str, str] | None
) -> dict[str, Any]:
    """
    Reemplaza de forma determinista términos o frases cortas mal transcritas
    (ej. 'lidis' -> 'Redis', 'lo sabrás' -> 'los abras') tanto en el texto de
    cada segmento como en los tokens individuales, preservando puntuación y timestamps.
    """
    if not replacements:
        return data

    ordered_pairs = sorted(
        (
            (src.strip(), dst.strip())
            for src, dst in replacements.items()
            if src.strip() and dst.strip()
        ),
        key=lambda item: len(item[0].split()),
        reverse=True,
    )
    patterns: list[tuple[re.Pattern[str], str]] = [
        (re.compile(rf"(?<!\w){re.escape(src)}(?!\w)", flags=re.IGNORECASE), dst)
        for src, dst in ordered_pairs
    ]
    token_rules: list[tuple[list[str], list[str]]] = [
        (src.split(), dst.split()) for src, dst in ordered_pairs
    ]

    for seg in data.get("segments", []):
        seg_text = str(seg.get("text", ""))
        for pat, dst in patterns:
            seg_text = pat.sub(lambda _, d=dst: d, seg_text)
        seg["text"] = seg_text

        seg_words = seg.get("words")
        if isinstance(seg_words, list) and seg_words:
            updated_words = list(seg_words)
            for src_tokens, dst_tokens in token_rules:
                updated_words = _replace_word_sequence(updated_words, src_tokens, dst_tokens)
            # Reemplazo de respaldo para sub-tokens con guiones/apóstrofes
            for w in updated_words:
                w_text = str(w.get("word", ""))
                for pat, dst in patterns:
                    if " " not in dst:
                        w_text = pat.sub(lambda _, d=dst: d, w_text)
                w["word"] = w_text
            seg["words"] = updated_words

    return data


def transcribe(
    audio_path: str,
    output_path: str,
    model_size: str = "base",
    language: str = "es",
    device: str = "cpu",
    initial_prompt: str | None = None,
    hotwords: str | None = None,
    replacements: dict[str, str] | None = None,
    script_path: str | Path | None = None,
) -> dict[str, Any]:
    input_file = Path(audio_path)
    if not input_file.exists():
        raise FileNotFoundError(f"El archivo de entrada '{audio_path}' no existe.")

    script_text: str | None = None
    if script_path is not None:
        script_text = load_script_text(script_path)

    compute_type = "float16" if device.lower().startswith("cuda") else "int8"
    print(
        f"[Whisper] Cargando modelo '{model_size}' en dispositivo '{device}' (compute_type={compute_type})..."
    )
    from faster_whisper import WhisperModel

    model = WhisperModel(model_size, device=device, compute_type=compute_type)

    print(f"[Whisper] Transcribiendo archivo: {input_file.name} (idioma={language})...")
    transcribe_kwargs: dict[str, Any] = {
        "language": language if language != "auto" else None,
        "word_timestamps": True,
        "vad_filter": True,
    }
    # No inyectar el inicio de `script_text` como `initial_prompt`: en audios con música de fondo
    # hace que Whisper asuma que ese texto ya fue dicho antes de t=0 y salte el primer bloque.
    # La alineación contra `script_text` se aplica de forma determinista tras la transcripción.
    if initial_prompt:
        transcribe_kwargs["initial_prompt"] = initial_prompt
    if hotwords:
        transcribe_kwargs["hotwords"] = hotwords

    segments, info = model.transcribe(str(input_file), **transcribe_kwargs)

    data = {
        "file": str(input_file.resolve()),
        "language": info.language,
        "language_probability": round(info.language_probability, 4),
        "duration": round(info.duration, 3),
        "segments": [],
    }

    word_count = 0
    for segment in segments:
        seg_data = {
            "id": segment.id,
            "start": round(segment.start, 3),
            "end": round(segment.end, 3),
            "text": segment.text.strip(),
            "words": [],
        }
        if segment.words:
            for word in segment.words:
                seg_data["words"].append(
                    {
                        "word": word.word.strip(),
                        "start": round(word.start, 3),
                        "end": round(word.end, 3),
                        "probability": round(word.probability, 4),
                    }
                )
                word_count += 1
        data["segments"].append(seg_data)

    if script_text:
        align_transcript_to_script(data, script_text)

    if replacements:
        apply_vocabulary_replacements(data, replacements)

    word_count = sum(len(seg.get("words", [])) for seg in data["segments"])
    out_file = Path(output_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"[Whisper] Éxito: {len(data['segments'])} segmentos, {word_count} palabras transcritas.")
    print(f"[Whisper] Guardado en: {out_file.resolve()}")
    return data
