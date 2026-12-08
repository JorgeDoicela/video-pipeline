"""Exportación de `assets_brief.json` a una hoja operativa `PROMPTS.md` para Web Studio ($0)."""

from __future__ import annotations

import json
from pathlib import Path

from video_pipeline.brief.models import (
    ALLOWED_INBOX_EXTS,
    INBOX_DIRNAME,
    PROMPTS_FILENAME,
    AssetsBrief,
    BriefAssetSpec,
    BriefStatusReport,
    evaluate_brief_status,
    load_assets_brief,
    resolve_brief_path,
)


def _format_params_table(spec: BriefAssetSpec, index_1: int) -> list[str]:
    exts = ", ".join(ALLOWED_INBOX_EXTS.get(spec.kind, ()))
    expected_name = f"{index_1:02d}_{spec.id}.<ext>"
    rows = [
        "| Parámetro | Valor |",
        "| :--- | :--- |",
        f"| **Tipo** | `{spec.kind}` |",
        f"| **Herramienta sugerida** | {spec.tool_hint} |",
        f"| **Guardar descarga en** | `inbox/{expected_name}` (o `inbox/{spec.id}.<ext>`) |",
        f"| **Formatos aceptados** | `{exts}` |",
        f"| **Destino normalizado** | `{spec.target}` |",
    ]
    if spec.aspect_ratio:
        rows.append(f"| **Relación de aspecto** | `{spec.aspect_ratio}` |")
    if spec.duration is not None:
        rows.append(f"| **Duración** | `{spec.duration}s` |")
    if spec.resolution:
        rows.append(f"| **Resolución** | `{spec.resolution}` |")
    if spec.size:
        rows.append(f"| **Tamaño** | `{spec.size}` |")
    if spec.voice:
        rows.append(f"| **Voz sugerida** | `{spec.voice}` |")
    if spec.style:
        rows.append(f"| **Estilo vocal** | {spec.style} |")
    if spec.turns_file:
        rows.append(f"| **Archivo de turnos** | `{spec.turns_file}` (pausa `{spec.turn_gap}s`) |")
    if spec.references:
        refs = ", ".join(f"`{r}`" for r in spec.references)
        rows.append(f"| **Referencias visuales** | {refs} |")
    return rows


def _extract_turns_preview(project_dir: Path, turns_file: str) -> str | None:
    t_path = (project_dir / turns_file).resolve()
    if not t_path.is_file():
        return None
    try:
        raw = json.loads(t_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(raw, list):
        return None
    lines: list[str] = []
    for item in raw:
        if isinstance(item, dict) and item.get("text"):
            sp = str(item.get("speaker", "Narrador")).strip()
            txt = str(item["text"]).strip()
            lines.append(f"{sp}: {txt}")
    return "\n".join(lines) if lines else None


def render_prompts_markdown(
    brief: AssetsBrief,
    status_report: BriefStatusReport,
) -> str:
    """Genera el contenido Markdown limpio de `PROMPTS.md` listo para copiar/pegar en Web Studio."""
    status_by_id = {e.id: e for e in status_report.entries}
    lines: list[str] = [
        f"# Hoja de Prompts — `{brief.project}`",
        "",
        "Genera cada asset en **Google AI Studio / Gemini Web** (coste $0), descarga los archivos en la carpeta `inbox/` del proyecto con el nombre indicado y ejecuta:",
        "",
        "```bash",
        f"uv run --no-sync video-pipeline brief ingest {brief.project}",
        f"uv run --no-sync video-pipeline brief status {brief.project}",
        "```",
        "",
        f"**Estado actual:** {status_report.ready_count}/{status_report.total} listos (`READY`), "
        f"{status_report.inbox_count} en bandeja (`INBOX`), {status_report.pending_count} pendientes (`PENDING`).",
        "",
    ]
    if brief.notes:
        lines.extend([f"> {brief.notes}", ""])

    lines.append("---")
    lines.append("")

    for idx_1, spec in enumerate(brief.assets, start=1):
        entry = status_by_id.get(spec.id)
        badge = (
            "[x] READY"
            if (entry and entry.status == "READY")
            else (
                f"[~] INBOX ({entry.inbox_match})"
                if (entry and entry.status == "INBOX")
                else "[ ] PENDING"
            )
        )
        lines.append(f"## {idx_1:02d}. `{spec.id}` — {badge}")
        lines.append("")
        lines.extend(_format_params_table(spec, idx_1))
        lines.append("")

        if spec.prompt:
            lines.append("**Prompt listo para copiar:**")
            lines.append("```text")
            lines.append(spec.prompt)
            lines.append("```")
            lines.append("")

        if spec.turns_file:
            turns_text = _extract_turns_preview(status_report.project_dir, spec.turns_file)
            if turns_text:
                lines.append(f"**Guion de locución (`{spec.turns_file}`):**")
                lines.append("```text")
                lines.append(turns_text)
                lines.append("```")
                lines.append("")

        if spec.notes:
            lines.append(f"*Nota:* {spec.notes}")
            lines.append("")

        lines.append("---")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def export_prompts_md(
    project_or_brief: Path | str,
    *,
    output_path: Path | str | None = None,
) -> Path:
    """Compila `assets_brief.json` a `PROMPTS.md` y asegura la carpeta `<proyecto>/inbox/`."""
    project_dir, brief_path = resolve_brief_path(project_or_brief)
    brief = load_assets_brief(brief_path)
    (project_dir / INBOX_DIRNAME).mkdir(parents=True, exist_ok=True)
    status_report = evaluate_brief_status(brief_path)

    dest = Path(output_path) if output_path else (project_dir / PROMPTS_FILENAME)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(render_prompts_markdown(brief, status_report), encoding="utf-8")
    print(
        f"[Brief:Export] Hoja de prompts generada ({status_report.ready_count}/{status_report.total} READY) -> {dest}"
    )
    return dest
