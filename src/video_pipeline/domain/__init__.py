"""Capa de dominio compartido: runtime, paths, profiles e history.

Los consumidores deben importar desde el submódulo específico
(`video_pipeline.domain.runtime`, `.paths`, `.profiles`, `.history`)
para mantener el grafo de dependencias estrictamente acíclico y liviano.
"""

from __future__ import annotations
