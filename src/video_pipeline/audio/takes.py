"""Detección y corte determinista de tomas repetidas y falsas partidas en grabaciones a cámara."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Any

from video_pipeline.audio.silence import cut_and_concat, get_media_duration
from video_pipeline.captions.sync import extract_word_list


@dataclass(frozen=True)
class TakeUnit:
    """Unidad continua de habla (cláusula o toma) extraída de la transcripción."""

    start: float
    end: float
    text: str
    tokens: tuple[str, ...]


@dataclass(frozen=True)
class TakeDecision:
    """Registro de una toma descartada por ser repetición o falsa partida de la siguiente."""

    dropped: TakeUnit
    kept: TakeUnit
    similarity: float
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "dropped_start": round(self.dropped.start, 3),
            "dropped_end": round(self.dropped.end, 3),
            "dropped_text": self.dropped.text,
            "kept_start": round(self.kept.start, 3),
            "kept_end": round(self.kept.end, 3),
            "kept_text": self.kept.text,
            "similarity": round(self.similarity, 3),
            "reason": self.reason,
        }


@dataclass(frozen=True)
class DedupeResult:
    """Resultado completo de la detección de tomas repetidas."""

    keep_intervals: list[tuple[float, float]]
    dropped_takes: list[TakeDecision]
    original_duration: float
    kept_duration: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "keep_intervals": [(round(a, 3), round(b, 3)) for a, b in self.keep_intervals],
            "dropped_count": len(self.dropped_takes),
            "dropped_takes": [d.to_dict() for d in self.dropped_takes],
            "original_duration": round(self.original_duration, 3),
            "kept_duration": round(self.kept_duration, 3),
        }


def _normalize_token(raw: str) -> str:
    nfkd = unicodedata.normalize("NFKD", raw.lower())
    no_accents = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", "", no_accents)


def _find_inline_restart_boundaries(
    words: list[dict[str, Any]],
    *,
    ngram_size: int = 3,
    max_window_tokens: int = 16,
) -> set[int]:
    """Detecta índices donde el hablante reinicia una frase sin pausa larga (trigrama repetido)."""
    norm_tokens = [_normalize_token(str(w.get("word", ""))) for w in words]
    n = len(norm_tokens)
    boundaries: set[int] = set()
    i = 0
    while i <= n - ngram_size * 2:
        gram = norm_tokens[i : i + ngram_size]
        if not all(gram):
            i += 1
            continue
        found_j: int | None = None
        upper = min(n - ngram_size + 1, i + max_window_tokens + 1)
        for j in range(i + ngram_size, upper):
            if norm_tokens[j : j + ngram_size] == gram:
                found_j = j
                break
        if found_j is not None:
            if i > 0:
                boundaries.add(i)
            boundaries.add(found_j)
            i = found_j
        else:
            i += 1
    return boundaries


def _segment_words_into_takes(
    words: list[dict[str, Any]],
    *,
    pause_threshold: float = 0.45,
) -> list[TakeUnit]:
    """Agrupa palabras con timestamps en unidades de habla separadas por pausas, fin de frase o reinicios."""
    if not words:
        return []

    restart_splits = _find_inline_restart_boundaries(words)
    units: list[TakeUnit] = []
    buf: list[dict[str, Any]] = [words[0]]

    def _flush(items: list[dict[str, Any]]) -> None:
        raw_words = [
            str(w.get("word", "")).strip() for w in items if str(w.get("word", "")).strip()
        ]
        tokens = tuple(t for t in (_normalize_token(rw) for rw in raw_words) if t)
        if not tokens:
            return
        start = max(0.0, float(items[0].get("start", 0.0)))
        end = max(start + 0.05, float(items[-1].get("end", start + 0.05)))
        units.append(TakeUnit(start=start, end=end, text=" ".join(raw_words), tokens=tokens))

    for idx in range(1, len(words)):
        prev_w = words[idx - 1]
        curr_w = words[idx]
        gap = float(curr_w.get("start", 0.0)) - float(prev_w.get("end", 0.0))
        prev_txt = str(prev_w.get("word", "")).strip()
        ends_sentence = prev_txt.endswith((".", "?", "!", "…"))
        if idx in restart_splits or gap >= pause_threshold or (ends_sentence and gap >= 0.18):
            _flush(buf)
            buf = [curr_w]
        else:
            buf.append(curr_w)
    _flush(buf)
    return units


def _evaluate_repetition(
    prev: TakeUnit,
    curr: TakeUnit,
    *,
    min_similarity: float = 0.55,
) -> tuple[bool, float, str]:
    """Evalúa si `prev` es una falsa partida o repetición de `curr`."""
    p_toks = prev.tokens
    c_toks = curr.tokens
    if len(p_toks) < 2 or len(c_toks) < 2:
        return False, 0.0, ""

    # 1. Falsa partida por prefijo: el hablante arranca una frase, se detiene y la vuelve a decir más larga
    prefix_len = min(len(p_toks), len(c_toks))
    if len(p_toks) < len(c_toks) and prefix_len >= 2:
        prefix_ratio = SequenceMatcher(None, p_toks, c_toks[: len(p_toks)]).ratio()
        if prefix_ratio >= 0.72:
            return True, prefix_ratio, "false_start_prefix"

    # 2. Toma completa repetida (similitud de secuencia o solapamiento léxico)
    if len(p_toks) >= 3 and len(c_toks) >= 3:
        seq_ratio = SequenceMatcher(None, p_toks, c_toks).ratio()
        p_set, c_set = set(p_toks), set(c_toks)
        overlap = len(p_set & c_set) / max(1, min(len(p_set), len(c_set)))
        score = max(seq_ratio, overlap * 0.92)
        if score >= min_similarity:
            return True, score, "repeated_take"

    return False, 0.0, ""


def detect_repeated_takes(
    transcript_data: dict[str, Any],
    *,
    total_duration: float | None = None,
    pause_threshold: float = 0.45,
    max_gap_s: float = 3.0,
    min_similarity: float = 0.55,
    padding: float = 0.08,
) -> DedupeResult:
    """Detecta tomas repetidas consecutivas en `transcript_data` y conserva siempre la última toma."""
    words = extract_word_list(transcript_data)
    dur = float(
        total_duration
        if total_duration is not None and total_duration > 0
        else transcript_data.get("duration") or (words[-1]["end"] if words else 0.0)
    )
    if not words:
        intervals = [(0.0, dur)] if dur > 0 else []
        return DedupeResult(
            keep_intervals=intervals,
            dropped_takes=[],
            original_duration=dur,
            kept_duration=dur,
        )

    units = _segment_words_into_takes(words, pause_threshold=pause_threshold)
    if len(units) <= 1:
        intervals = [(0.0, dur)] if dur > 0 else []
        return DedupeResult(
            keep_intervals=intervals,
            dropped_takes=[],
            original_duration=dur,
            kept_duration=dur,
        )

    dropped_indices: set[int] = set()
    decisions: list[TakeDecision] = []

    for i in range(len(units) - 1):
        prev = units[i]
        curr = units[i + 1]
        if (curr.start - prev.end) > max_gap_s:
            continue
        is_rep, score, reason = _evaluate_repetition(prev, curr, min_similarity=min_similarity)
        if is_rep:
            dropped_indices.add(i)
            decisions.append(TakeDecision(dropped=prev, kept=curr, similarity=score, reason=reason))

    if not dropped_indices:
        intervals = [(0.0, dur)] if dur > 0 else []
        return DedupeResult(
            keep_intervals=intervals,
            dropped_takes=[],
            original_duration=dur,
            kept_duration=dur,
        )

    raw_keep: list[tuple[float, float]] = []
    for idx, unit in enumerate(units):
        if idx in dropped_indices:
            continue
        seg_start = max(0.0, unit.start - padding)
        seg_end = min(dur, unit.end + padding) if dur > 0 else (unit.end + padding)
        if seg_end > seg_start:
            raw_keep.append((seg_start, seg_end))

    # Fusionar intervalos contiguos o muy cercanos (< 0.12s) para evitar microcortes bruscos
    merged: list[tuple[float, float]] = []
    for start, end in raw_keep:
        if merged and start - merged[-1][1] <= 0.12:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))

    kept_dur = sum(b - a for a, b in merged)
    return DedupeResult(
        keep_intervals=merged,
        dropped_takes=decisions,
        original_duration=dur,
        kept_duration=kept_dur,
    )


def dedupe_media_takes(
    input_file: str,
    output_file: str,
    transcript_data: dict[str, Any],
    *,
    pause_threshold: float = 0.45,
    max_gap_s: float = 3.0,
    min_similarity: float = 0.55,
    padding: float = 0.08,
) -> DedupeResult:
    """Elimina físicamente las tomas repetidas de `input_file` y exporta el corte limpio a `output_file`."""
    total_dur = get_media_duration(input_file)
    result = detect_repeated_takes(
        transcript_data,
        total_duration=total_dur,
        pause_threshold=pause_threshold,
        max_gap_s=max_gap_s,
        min_similarity=min_similarity,
        padding=padding,
    )
    if result.dropped_takes:
        cut_and_concat(input_file, output_file, result.keep_intervals)
    else:
        cut_and_concat(input_file, output_file, [])
    return result
