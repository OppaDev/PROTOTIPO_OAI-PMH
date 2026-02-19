"""
Controlador de cosecha — Orquesta harvester + matching.
"""

import logging
from sqlalchemy.orm import Session

from src.services.oai_harvester import OAIHarvester
from src.services.matching_service import MatchingService
from src.dtos.response_dtos import HarvestResult

logger = logging.getLogger(__name__)


class HarvestController:
    """Orquesta el flujo completo: cosecha → matching → resultado."""

    def __init__(self):
        self.harvester = OAIHarvester()
        self.matcher = MatchingService()

    def execute_harvest(
        self,
        db: Session,
        source: str,
        from_date: str | None = None,
        until_date: str | None = None,
        set_spec: str | None = None,
    ) -> HarvestResult:
        """
        Ejecuta cosecha OAI-PMH y luego matching con docentes.

        1. Cosecha registros desde la fuente OAI-PMH.
        2. Ejecuta matching de publicaciones con docentes registrados.
        3. Retorna resumen con estadísticas.
        """
        # ── Paso 1: Cosecha ──────────────────────────────────────────
        logger.info(f"Iniciando cosecha desde {source}...")

        try:
            stats = self.harvester.harvest(
                db=db,
                source_key=source,
                from_date=from_date,
                until_date=until_date,
                set_spec=set_spec,
            )
        except ValueError as e:
            return HarvestResult(
                source=source,
                errores=[str(e)],
                mensaje=f"Error de configuración: {str(e)}",
            )
        except Exception as e:
            logger.error(f"Error en cosecha: {e}")
            return HarvestResult(
                source=source,
                errores=[str(e)],
                mensaje=f"Error inesperado durante la cosecha: {str(e)}",
            )

        # ── Paso 2: Matching ─────────────────────────────────────────
        total_vinculados = 0
        if stats["total_nuevos"] > 0:
            logger.info("Ejecutando matching publicaciones ↔ docentes...")
            try:
                total_vinculados = self.matcher.match_all(db)
            except Exception as e:
                logger.error(f"Error en matching: {e}")
                stats["errores"].append(f"Error en matching: {str(e)}")

        # ── Paso 3: Resultado ────────────────────────────────────────
        return HarvestResult(
            source=stats["source"],
            total_cosechados=stats["total_cosechados"],
            total_nuevos=stats["total_nuevos"],
            total_duplicados=stats["total_duplicados"],
            total_vinculados=total_vinculados,
            errores=stats["errores"],
            mensaje=(
                f"Cosecha completada: {stats['total_nuevos']} nuevos registros de "
                f"{stats['total_cosechados']} cosechados. "
                f"{total_vinculados} vinculaciones creadas."
            ),
        )
