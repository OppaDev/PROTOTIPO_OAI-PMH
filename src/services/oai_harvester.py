"""
Servicio de cosecha OAI-PMH usando la librería Sickle.

Responsabilidades:
  - Conectar a repositorios OAI-PMH registrados.
  - Ejecutar ListRecords con metadataPrefix=oai_dc.
  - Extraer campos Dublin Core (title, creator, date, source, identifier).
  - Extraer ORCIDs desde dc:creator o dc:relation cuando estén disponibles.
  - Almacenar registros en la tabla publicacion_oai.
"""

import re
import logging
from typing import Optional, List

from sickle import Sickle
from sickle.oaiexceptions import NoRecordsMatch
from sqlalchemy.orm import Session

from src.config.settings import OAI_SOURCES, DEFAULT_METADATA_PREFIX, HARVEST_BATCH_SIZE
from src.models.db_models import PublicacionOAI

logger = logging.getLogger(__name__)

# Patrón para detectar ORCIDs en cualquier campo de metadata
ORCID_PATTERN = re.compile(r"(\d{4}-\d{4}-\d{4}-\d{3}[\dX])")


class OAIHarvester:
    """Cliente de cosecha OAI-PMH."""

    def harvest(
        self,
        db: Session,
        source_key: str,
        from_date: Optional[str] = None,
        until_date: Optional[str] = None,
        set_spec: Optional[str] = None,
    ) -> dict:
        """
        Cosecha registros desde una fuente OAI-PMH y los almacena en BD.

        Args:
            db: Sesión de base de datos SQLAlchemy.
            source_key: Clave de la fuente (ARXIV, SCIELO_EC, DOAJ, ESPE_SEGURIDAD).
            from_date: Fecha inicio (YYYY-MM-DD), opcional.
            until_date: Fecha fin (YYYY-MM-DD), opcional.
            set_spec: Conjunto/colección específica, opcional.

        Returns:
            dict con estadísticas de cosecha.
        """
        # ── Validar fuente ───────────────────────────────────────────
        base_url = OAI_SOURCES.get(source_key.upper())
        if not base_url:
            fuentes_validas = ", ".join(OAI_SOURCES.keys())
            raise ValueError(
                f"Fuente '{source_key}' no registrada. "
                f"Fuentes válidas: {fuentes_validas}"
            )

        # ── Preparar parámetros de cosecha ───────────────────────────
        params: dict = {"metadataPrefix": DEFAULT_METADATA_PREFIX}
        if from_date:
            params["from"] = from_date
        if until_date:
            params["until"] = until_date
        if set_spec:
            params["set"] = set_spec

        # ── Estadísticas ─────────────────────────────────────────────
        stats = {
            "source": source_key.upper(),
            "total_cosechados": 0,
            "total_nuevos": 0,
            "total_duplicados": 0,
            "errores": [],
        }

        # ── Conectar y cosechar ──────────────────────────────────────
        try:
            import urllib3
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

            sickle = Sickle(base_url, timeout=60)
            sickle.request_args = {"verify": False}
            records = sickle.ListRecords(**params)
        except NoRecordsMatch:
            stats["errores"].append(
                "No se encontraron registros para los parámetros dados."
            )
            return stats
        except Exception as e:
            stats["errores"].append(f"Error al conectar con {base_url}: {str(e)}")
            return stats

        # ── Procesar registros ───────────────────────────────────────
        batch: list[PublicacionOAI] = []

        try:
            for record in records:
                try:
                    stats["total_cosechados"] += 1
                    pub = self._parse_record(record, source_key.upper())

                    if pub is None:
                        continue

                    # Verificar duplicado por identificador externo
                    if pub.identificador_externo:
                        existe = (
                            db.query(PublicacionOAI)
                            .filter(
                                PublicacionOAI.identificador_externo
                                == pub.identificador_externo
                            )
                            .first()
                        )
                        if existe:
                            stats["total_duplicados"] += 1
                            continue

                    batch.append(pub)
                    stats["total_nuevos"] += 1

                    # Commit por lotes
                    if len(batch) >= HARVEST_BATCH_SIZE:
                        db.add_all(batch)
                        db.commit()
                        batch = []

                except Exception as e:
                    logger.warning(f"Error procesando registro: {e}")
                    stats["errores"].append(str(e))
                    continue

        except Exception as e:
            # Error de paginación (ej: HTTP 500 del servidor remoto)
            logger.warning(
                f"Cosecha interrumpida en registro {stats['total_cosechados']}: {e}"
            )
            stats["errores"].append(
                f"Cosecha parcial: interrumpida en registro "
                f"{stats['total_cosechados']} ({str(e)[:100]})"
            )
        # Commit del último lote
        if batch:
            db.add_all(batch)
            db.commit()

        return stats

    def _parse_record(self, record, source_key: str) -> Optional[PublicacionOAI]:
        """
        Parsea un registro OAI-PMH y extrae los campos Dublin Core + ORCIDs.

        Campos extraídos:
          - dc:title       → titulo
          - dc:creator     → autores_crudos
          - dc:date        → anio
          - dc:source      → fuente
          - dc:identifier  → identificador_externo
          - ORCIDs         → orcids_raw (extraídos de cualquier campo)
        """
        metadata = record.metadata
        if not metadata:
            return None

        # ── Título ───────────────────────────────────────────────────
        titles = metadata.get("title", [])
        titulo = titles[0] if titles else None
        if not titulo:
            return None  # Sin título no se almacena

        # ── Autores ──────────────────────────────────────────────────
        creators = metadata.get("creator", [])
        autores_crudos = "; ".join(creators) if creators else None

        # ── ORCIDs ───────────────────────────────────────────────────
        orcids = self._extract_orcids(metadata)
        orcids_raw = "; ".join(orcids) if orcids else None

        # ── Año ──────────────────────────────────────────────────────
        dates = metadata.get("date", [])
        anio = self._extract_year(dates)

        # ── Fuente ───────────────────────────────────────────────────
        sources = metadata.get("source", [])
        fuente = sources[0] if sources else source_key

        # ── Identificador externo (DOI o handle) ─────────────────────
        identifiers = metadata.get("identifier", [])
        identificador_externo = self._extract_best_identifier(identifiers)

        # ── Metadata raw completa ────────────────────────────────────
        metadata_raw = {k: v for k, v in metadata.items()}

        return PublicacionOAI(
            titulo=titulo,
            autores_crudos=autores_crudos,
            orcids_raw=orcids_raw,
            anio=anio,
            fuente=fuente,
            identificador_externo=identificador_externo,
            metadata_raw=metadata_raw,
        )

    @staticmethod
    def _extract_orcids(metadata: dict) -> List[str]:
        """
        Extrae ORCIDs de toda la metadata del registro.

        Los ORCIDs pueden aparecer en:
          - dc:creator  (ej: "Fuertes, W. (ORCID: 0000-0002-...)")
          - dc:relation (ej: "https://orcid.org/0000-0002-...")
          - dc:identifier (ej: "https://orcid.org/0000-0002-...")
          - dc:contributor

        Formato ORCID: XXXX-XXXX-XXXX-XXXX (16 dígitos en 4 grupos)
        """
        orcids = set()

        # Buscar en todos los campos de metadata
        for key, values in metadata.items():
            if isinstance(values, list):
                for value in values:
                    matches = ORCID_PATTERN.findall(str(value))
                    orcids.update(matches)
            else:
                matches = ORCID_PATTERN.findall(str(values))
                orcids.update(matches)

        return sorted(orcids)

    @staticmethod
    def _extract_year(dates: list) -> Optional[int]:
        """Intenta extraer un año (4 dígitos) de la lista de fechas DC."""
        for date_str in dates:
            match = re.search(r"(\d{4})", str(date_str))
            if match:
                year = int(match.group(1))
                if 1900 <= year <= 2100:
                    return year
        return None

    @staticmethod
    def _extract_best_identifier(identifiers: list) -> Optional[str]:
        """
        Selecciona el mejor identificador externo.
        Prioridad: DOI > Handle/URL > primer identificador.
        """
        doi = None
        url = None

        for ident in identifiers:
            ident_str = str(ident).strip()
            if "doi.org" in ident_str or ident_str.startswith("10."):
                doi = ident_str
            elif ident_str.startswith("http"):
                url = ident_str

        return doi or url or (identifiers[0] if identifiers else None)
