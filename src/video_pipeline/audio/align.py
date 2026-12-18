"""
Alineación determinista de transcripciones Whisper contra un guion de referencia.

Proyecta los timestamps a nivel de palabra generados por faster-whisper sobre el
texto exacto del guion (archivo .txt o .json de turnos TTS), corrigiendo tildes,
puntuación, nombres propios y precios sin alterar el ritmo real de la locución.
"""

from __future__ import annotations

import json
import re
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")


def _normalize_token(token: str) -> str:
    """Normaliza un token eliminando tildes, mayúsculas y puntuación para comparación fonética/léxica."""
    decomposed = unicodedata.normalize("NFKD", token)
    without_accents = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return _NON_ALNUM_RE.sub("", without_accents.lower())


def load_script_text(script_path: str | Path) -> str:
    """
    Carga el texto del guion desde un archivo plano (.txt/.md) o JSON de turnos TTS
    ([{"speaker": ..., "text": ...}] o {"text": ...} / {"turns": [...]}).
    """
    src = Path(script_path)
    if not src.is_file():
        raise FileNotFoundError(f"No se encontró el archivo de guion: '{src}'.")

    raw = src.read_text(encoding="utf-8").strip()
    if not raw:
        return ""

    if src.suffix.lower() == ".json":
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            parts = [
                str(item["text"]).strip()
                for item in parsed
                if isinstance(item, dict) and item.get("text")
            ]
            return " ".join(parts).strip()
        if isinstance(parsed, dict):
            if isinstance(parsed.get("text"), str):
                return parsed["text"].strip()
            if isinstance(parsed.get("turns"), list):
                parts = [
                    str(item["text"]).strip()
                    for item in parsed["turns"]
                    if isinstance(item, dict) and item.get("text")
                ]
                return " ".join(parts).strip()
        raise ValueError(
            f"Formato JSON no reconocido en guion '{src}'. "
            "Usa una lista de turnos [{speaker, text}] o un objeto con clave 'text'."
        )

    return " ".join(raw.split())


def _distribute_span(
    tokens: list[str],
    t_start: float,
    t_end: float,
    probability: float,
) -> list[dict[str, Any]]:
    """Distribuye un intervalo [t_start, t_end] proporcionalmente al peso en caracteres de cada token."""
    if not tokens:
        return []
    safe_start = max(0.0, float(t_start))
    safe_end = max(safe_start, float(t_end))
    span = safe_end - safe_start

    weights = [max(1, len(_normalize_token(tok)) or len(tok)) for tok in tokens]
    total_w = sum(weights)

    out: list[dict[str, Any]] = []
    cursor = safe_start
    for idx, (tok, w) in enumerate(zip(tokens, weights, strict=True)):
        w_end = safe_end if idx == len(tokens) - 1 else cursor + (span * (w / total_w))
        out.append(
            {
                "word": tok,
                "start": round(cursor, 3),
                "end": round(w_end, 3),
                "probability": round(probability, 4),
            }
        )
        cursor = w_end
    return out


def _char_similarity(a: str, b: str) -> float:
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a, b, autojunk=False).ratio()


def _align_replace_block(
    win: list[dict[str, Any]],
    target_tokens: list[str],
) -> list[dict[str, Any]]:
    """
    Alinea un bloque 'replace' dividiéndolo en sub-bloques monótonos óptimos por similitud
    de caracteres (permite agrupar '13' + ',75' -> '$3.75,' separado de ',obicitanos' -> 'o' + 'visítanos').
    """
    n = len(win)
    m = len(target_tokens)
    if n == 1 or m == 1 or n * m > 144:
        t_start = float(win[0].get("start", 0.0))
        t_end = float(win[-1].get("end", t_start))
        avg_prob = sum(float(w.get("probability", 1.0)) for w in win) / n
        return _distribute_span(target_tokens, t_start, t_end, avg_prob)

    norm_w = [_normalize_token(str(w.get("word", ""))) for w in win]
    norm_s = [_normalize_token(tok) for tok in target_tokens]

    # Programación dinámica: dp[i][j] = (mejor_score, prev_i, prev_j)
    # Transiciones válidas: bloques de (1..3) tokens Whisper contra (1..3) tokens de guion
    neg_inf = -1e9
    dp: list[list[float]] = [[neg_inf] * (m + 1) for _ in range(n + 1)]
    parent: list[list[tuple[int, int] | None]] = [[None] * (m + 1) for _ in range(n + 1)]
    dp[0][0] = 0.0

    for i in range(n):
        for j in range(m):
            if dp[i][j] <= neg_inf / 2:
                continue
            for di in range(1, min(4, n - i) + 1):
                w_concat = "".join(norm_w[i : i + di])
                for dj in range(1, min(4, m - j) + 1):
                    s_concat = "".join(norm_s[j : j + dj])
                    weight = max(1, len(w_concat) + len(s_concat))
                    merge_penalty = 0.05 * (di + dj - 2)
                    score = dp[i][j] + _char_similarity(w_concat, s_concat) * weight - merge_penalty
                    if score > dp[i + di][j + dj]:
                        dp[i + di][j + dj] = score
                        parent[i + di][j + dj] = (i, j)

    if parent[n][m] is None:
        t_start = float(win[0].get("start", 0.0))
        t_end = float(win[-1].get("end", t_start))
        avg_prob = sum(float(w.get("probability", 1.0)) for w in win) / n
        return _distribute_span(target_tokens, t_start, t_end, avg_prob)

    spans: list[tuple[int, int, int, int]] = []
    ci, cj = n, m
    while ci > 0 and cj > 0:
        prev = parent[ci][cj]
        assert prev is not None
        pi, pj = prev
        spans.append((pi, ci, pj, cj))
        ci, cj = pi, pj
    spans.reverse()

    out: list[dict[str, Any]] = []
    for wi0, wi1, sj0, sj1 in spans:
        sub_win = win[wi0:wi1]
        t_start = float(sub_win[0].get("start", 0.0))
        t_end = float(sub_win[-1].get("end", t_start))
        avg_prob = sum(float(w.get("probability", 1.0)) for w in sub_win) / len(sub_win)
        out.extend(_distribute_span(target_tokens[sj0:sj1], t_start, t_end, avg_prob))
    return out


def align_transcript_to_script(
    data: dict[str, Any],
    script_text: str,
) -> dict[str, Any]:
    """
    Alinea las palabras transcritas de `data["segments"]` contra `script_text`,
    preservando los timestamps reales de Whisper y el texto exacto del guion.
    """
    script_tokens = [tok for tok in script_text.split() if tok.strip()]
    if not script_tokens:
        return data

    segments = data.get("segments")
    if not isinstance(segments, list) or not segments:
        return data

    whisper_words: list[dict[str, Any]] = []
    seg_boundaries: list[float] = []
    for seg in segments:
        seg_words = seg.get("words") or []
        for w in seg_words:
            text = str(w.get("word", "")).strip()
            if text:
                whisper_words.append(w)
        if seg_words:
            seg_boundaries.append(float(seg.get("end", seg_words[-1].get("end", 0.0))))

    if not whisper_words:
        return data

    norm_whisper = [_normalize_token(str(w.get("word", ""))) for w in whisper_words]
    norm_script = [_normalize_token(tok) for tok in script_tokens]

    matcher = SequenceMatcher(None, norm_whisper, norm_script, autojunk=False)
    aligned: list[dict[str, Any]] = []

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            for offset in range(i2 - i1):
                src_w = whisper_words[i1 + offset]
                aligned.append(
                    {
                        **src_w,
                        "word": script_tokens[j1 + offset],
                        "start": round(float(src_w.get("start", 0.0)), 3),
                        "end": round(float(src_w.get("end", src_w.get("start", 0.0))), 3),
                        "probability": round(float(src_w.get("probability", 1.0)), 4),
                    }
                )
        elif tag == "replace":
            win = whisper_words[i1:i2]
            aligned.extend(_align_replace_block(win, script_tokens[j1:j2]))
        elif tag == "insert":
            # Palabras del guion omitidas por Whisper: anclar suavemente en la frontera temporal vecina.
            # Si ocurren antes de la primera palabra reconocida (`not aligned`), distribuir desde 0.0
            # hasta el inicio de la primera ancla para evitar colapsar el bloque a duración 0.
            next_start = (
                float(whisper_words[i1].get("start", 0.0))
                if i1 < len(whisper_words)
                else (float(aligned[-1]["end"]) if aligned else 0.0)
            )
            prev_end = float(aligned[-1]["end"]) if aligned else 0.0
            span_end = max(prev_end, next_start)
            aligned.extend(_distribute_span(script_tokens[j1:j2], prev_end, span_end, 1.0))
        elif tag == "delete":
            # Tokens sobrantes o duplicados de Whisper no presentes en el guion oficial
            continue

    if not aligned:
        return data

    # Garantizar monotonicidad temporal estricta
    prev_t = 0.0
    for w in aligned:
        w_start = max(prev_t, float(w["start"]))
        w_end = max(w_start, float(w["end"]))
        w["start"] = round(w_start, 3)
        w["end"] = round(w_end, 3)
        prev_t = w_end

    # Reconstruir segmentos respetando los límites temporales originales de Whisper
    new_segments: list[dict[str, Any]] = []
    boundary_idx = 0
    current_words: list[dict[str, Any]] = []

    for w in aligned:
        while (
            boundary_idx < len(seg_boundaries) - 1
            and float(w["start"]) >= seg_boundaries[boundary_idx] - 0.02
            and current_words
        ):
            new_segments.append(
                {
                    "id": len(new_segments) + 1,
                    "start": current_words[0]["start"],
                    "end": current_words[-1]["end"],
                    "text": " ".join(item["word"] for item in current_words),
                    "words": current_words,
                }
            )
            current_words = []
            boundary_idx += 1
        current_words.append(w)

    if current_words:
        new_segments.append(
            {
                "id": len(new_segments) + 1,
                "start": current_words[0]["start"],
                "end": current_words[-1]["end"],
                "text": " ".join(item["word"] for item in current_words),
                "words": current_words,
            }
        )

    data["segments"] = new_segments
    return data
