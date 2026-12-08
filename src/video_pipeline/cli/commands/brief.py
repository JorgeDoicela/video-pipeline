"""Subcomandos CLI para el flujo híbrido de assets (`brief init`, `export`, `status`)."""

from __future__ import annotations

import argparse
import contextlib
import io
import json

from video_pipeline.brief import (
    evaluate_brief_status,
    export_prompts_md,
    fulfill_brief_with_api,
    ingest_brief_inbox,
    init_assets_brief,
)
from video_pipeline.domain.runtime import resolve_project_dir


def register_brief_subparsers(
    parser: argparse.ArgumentParser,
    dest: str = "brief_action",
) -> None:
    """Registra los subcomandos del flujo híbrido `brief` en el parser indicado."""
    sub = parser.add_subparsers(
        dest=dest,
        help="Gestión híbrida de assets externos (Web Studio gratis + API selectiva)",
    )

    p_init = sub.add_parser(
        "init",
        help="Crear plantilla assets_brief.json y carpeta inbox/ en el proyecto",
    )
    p_init.add_argument("project", help="Ruta o slug del proyecto")
    p_init.add_argument(
        "-f", "--force", action="store_true", help="Sobrescribir assets_brief.json si ya existe"
    )

    p_exp = sub.add_parser(
        "export",
        help="Generar hoja PROMPTS.md lista para copiar/pegar en Google AI Studio o Gemini Web",
    )
    p_exp.add_argument("project", help="Ruta o slug del proyecto (o archivo assets_brief.json)")
    p_exp.add_argument(
        "-o", "--output", help="Ruta de salida opcional (defecto: <proyecto>/PROMPTS.md)"
    )

    p_st = sub.add_parser(
        "status",
        help="Mostrar estado READY / INBOX / PENDING de los assets del proyecto",
    )
    p_st.add_argument("project", help="Ruta o slug del proyecto (o archivo assets_brief.json)")
    p_st.add_argument("--json", action="store_true", help="Emitir reporte en formato JSON")

    p_ing = sub.add_parser(
        "ingest",
        help="Emparejar y normalizar automáticamente descargas desde <proyecto>/inbox/ hacia assets/",
    )
    p_ing.add_argument("project", help="Ruta o slug del proyecto (o archivo assets_brief.json)")
    p_ing.add_argument(
        "--dry-run",
        action="store_true",
        help="Simular la ingesta mostrando emparejamientos sin modificar archivos",
    )
    p_ing.add_argument(
        "--overwrite",
        action="store_true",
        help="Re-ingestar incluso assets que ya existan en destino",
    )
    p_ing.add_argument(
        "--keep-inbox",
        action="store_true",
        help="Conservar los archivos originales en inbox/ en lugar de moverlos a inbox/.processed/",
    )
    p_ing.add_argument("--json", action="store_true", help="Emitir reporte en formato JSON")

    p_ful = sub.add_parser(
        "fulfill",
        help="Generar vía Google Gemini API únicamente los assets PENDING (omite los READY de inbox/)",
    )
    p_ful.add_argument("project", help="Ruta o slug del proyecto (o archivo assets_brief.json)")
    p_ful.add_argument(
        "--only",
        default="",
        help="Lista opcional de IDs separados por coma a generar (ej. 'dani_call,bg_music')",
    )
    p_ful.add_argument(
        "--kind",
        default="",
        help="Filtrar por tipo(s) separados por coma (video,image,tts,music)",
    )
    p_ful.add_argument(
        "--quality",
        choices=["draft", "prod"],
        default="prod",
        help="Preset de coste/calidad para Gemini API (defecto: prod)",
    )
    p_ful.add_argument(
        "--dry-run",
        action="store_true",
        help="Previsualizar qué assets se generarían por API sin realizar llamadas de red",
    )
    p_ful.add_argument(
        "-f",
        "--force",
        action="store_true",
        help="Regenerar incluso assets que ya existan en assets/",
    )
    p_ful.add_argument("--json", action="store_true", help="Emitir reporte en formato JSON")


def dispatch_brief_action(
    args: argparse.Namespace,
    parser: argparse.ArgumentParser | None = None,
    action_attr: str = "brief_action",
) -> None:
    """Despacha la acción seleccionada bajo `video-pipeline brief`."""
    action = getattr(args, action_attr, None)
    if not action:
        if parser is not None:
            parser.print_help()
        return

    target = resolve_project_dir(args.project).resolve()

    if action == "init":
        brief_path = init_assets_brief(target, force=bool(getattr(args, "force", False)))
        print(f"[Brief:Init] Manifiesto creado en {brief_path} (bandeja: {target / 'inbox'})")
        return

    if action == "export":
        export_prompts_md(target, output_path=getattr(args, "output", None))
        return

    if action == "status":
        report = evaluate_brief_status(target)
        as_json = bool(getattr(args, "json", False) or getattr(args, "global_json", False))
        if as_json:
            print(json.dumps(report.to_dict(), ensure_ascii=False, separators=(",", ":")))
            return
        print(
            f"\n=== ESTADO DE ASSETS ({report.project_dir.name}) — "
            f"{report.ready_count}/{report.total} READY | "
            f"{report.inbox_count} INBOX | {report.pending_count} PENDING ==="
        )
        for entry in report.entries:
            extra = f" <- inbox/{entry.inbox_match}" if entry.inbox_match else ""
            print(
                f"  {entry.index:02d}. [{entry.status:<7}] {entry.id:<18} ({entry.kind:<5}) -> {entry.target}{extra}"
            )
        print()
        return

    if action == "ingest":
        as_json = bool(getattr(args, "json", False) or getattr(args, "global_json", False))
        if as_json:
            with contextlib.redirect_stdout(io.StringIO()):
                report = ingest_brief_inbox(
                    target,
                    dry_run=bool(getattr(args, "dry_run", False)),
                    overwrite=bool(getattr(args, "overwrite", False)),
                    keep_inbox=bool(getattr(args, "keep_inbox", False)),
                )
            print(json.dumps(report.to_dict(), ensure_ascii=False, separators=(",", ":")))
            return
        report = ingest_brief_inbox(
            target,
            dry_run=bool(getattr(args, "dry_run", False)),
            overwrite=bool(getattr(args, "overwrite", False)),
            keep_inbox=bool(getattr(args, "keep_inbox", False)),
        )
        mode_tag = "DRY-RUN" if report.dry_run else "INGEST"
        print(
            f"[Brief:{mode_tag}] {len(report.ingested)} procesado(s), "
            f"{len(report.skipped)} omitido(s), {len(report.pending)} pendiente(s), "
            f"{len(report.unmatched)} sin emparejar"
        )
        for rec in report.ingested:
            print(f"  + {rec.id} ({rec.kind}): inbox/{rec.source} -> {rec.target}")
        if report.unmatched:
            print(f"  ! Archivos sin emparejar en inbox/: {', '.join(report.unmatched)}")
        return

    if action == "fulfill":
        only_ids = [x.strip() for x in (getattr(args, "only", "") or "").split(",") if x.strip()]
        kinds = [x.strip() for x in (getattr(args, "kind", "") or "").split(",") if x.strip()]
        as_json = bool(getattr(args, "json", False) or getattr(args, "global_json", False))
        if as_json:
            with contextlib.redirect_stdout(io.StringIO()):
                report = fulfill_brief_with_api(
                    target,
                    only_ids=only_ids or None,
                    kinds=kinds or None,
                    quality=getattr(args, "quality", "prod"),
                    dry_run=bool(getattr(args, "dry_run", False)),
                    force=bool(getattr(args, "force", False)),
                )
            print(json.dumps(report.to_dict(), ensure_ascii=False, separators=(",", ":")))
            return
        report = fulfill_brief_with_api(
            target,
            only_ids=only_ids or None,
            kinds=kinds or None,
            quality=getattr(args, "quality", "prod"),
            dry_run=bool(getattr(args, "dry_run", False)),
            force=bool(getattr(args, "force", False)),
        )
        mode_tag = "DRY-RUN" if report.dry_run else "FULFILL"
        print(
            f"[Brief:{mode_tag}] {report.generated_count} a generar/generado(s), "
            f"{report.skipped_count} omitido(s) (quality={report.quality})"
        )
        for rec in report.records:
            print(f"  - [{rec.action:<19}] {rec.id:<18} ({rec.kind:<5}) {rec.detail}")


def register(subparsers: argparse._SubParsersAction) -> None:
    p_brief = subparsers.add_parser(
        "brief",
        help="Flujo híbrido de assets externos (PROMPTS.md para Web Studio gratis + ingesta/API)",
    )
    register_brief_subparsers(p_brief, dest="brief_action")
    p_brief.set_defaults(
        _handler=lambda a, p=p_brief: dispatch_brief_action(a, parser=p, action_attr="brief_action")
    )
