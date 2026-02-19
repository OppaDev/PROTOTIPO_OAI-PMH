"""
Servicio de matching publicaciones ↔ docentes.

Estrategia de matching (prioridad):
  1. ORCID (score 1.0) — Si el docente tiene ORCID y coincide con alguno de la publicación.
  2. Nombre exacto (score 1.0) — Nombre normalizado coincide exactamente.
  3. Nombre parcial (score 0.8) — Nombre es substring del autor o viceversa.
  4. < 0.8 — No se vincula.
"""

import re
import unicodedata
import logging
from typing import List, Optional

from sqlalchemy.orm import Session

from src.models.db_models import Docente, PublicacionOAI, DocentePublicacion

logger = logging.getLogger(__name__)

# Patrón ORCID para normalización
ORCID_PATTERN = re.compile(r"(\d{4}-\d{4}-\d{4}-\d{3}[\dX])")


class MatchingService:
    """Vinculación de publicaciones con docentes por ORCID y nombre."""

    SCORE_ORCID = 1.0     # Match por ORCID = confianza total
    SCORE_EXACTO = 1.0    # Match exacto por nombre
    SCORE_PARCIAL = 0.8   # Match parcial por nombre
    UMBRAL_MINIMO = 0.8

    def match_all(self, db: Session) -> int:
        """
        Ejecuta el matching entre todas las publicaciones y todos los docentes.
        Prioriza matching por ORCID, luego por nombre.

        Returns:
            Número total de vinculaciones creadas.
        """
        docentes = db.query(Docente).all()
        publicaciones = db.query(PublicacionOAI).all()

        if not docentes or not publicaciones:
            return 0

        # Pre-procesar docentes: normalizar nombres y extraer ORCIDs
        docentes_info = []
        for d in docentes:
            orcid_clean = self._clean_orcid(d.orcid) if d.orcid else None
            nombre_norm = self._normalize(d.nombre_completo)
            docentes_info.append((d, nombre_norm, orcid_clean))

        total_vinculados = 0

        for pub in publicaciones:
            # Extraer ORCIDs de la publicación
            pub_orcids = set()
            if pub.orcids_raw:
                pub_orcids = set(ORCID_PATTERN.findall(pub.orcids_raw))

            # Separar y normalizar autores
            autores_norm = []
            if pub.autores_crudos:
                autores = self._split_authors(pub.autores_crudos)
                autores_norm = [self._normalize(a) for a in autores]

            for docente, nombre_norm, orcid_docente in docentes_info:
                score = 0.0

                # ── Prioridad 1: Match por ORCID ─────────────────────
                if orcid_docente and pub_orcids:
                    if orcid_docente in pub_orcids:
                        score = self.SCORE_ORCID
                        logger.info(
                            f"ORCID match: {docente.nombre_completo} ↔ "
                            f"'{pub.titulo[:50]}' (ORCID: {orcid_docente})"
                        )

                # ── Prioridad 2: Match por nombre ────────────────────
                if score < self.UMBRAL_MINIMO and autores_norm:
                    score = self._calculate_name_score(nombre_norm, autores_norm)

                # ── Crear vínculo si supera el umbral ────────────────
                if score >= self.UMBRAL_MINIMO:
                    existe = (
                        db.query(DocentePublicacion)
                        .filter(
                            DocentePublicacion.docente_id == docente.id,
                            DocentePublicacion.publicacion_id == pub.id,
                        )
                        .first()
                    )

                    if not existe:
                        vinculo = DocentePublicacion(
                            docente_id=docente.id,
                            publicacion_id=pub.id,
                            score_matching=score,
                        )
                        db.add(vinculo)
                        total_vinculados += 1

        db.commit()
        return total_vinculados

    def _calculate_name_score(
        self, nombre_docente: str, autores_norm: List[str]
    ) -> float:
        """
        Calcula el score de matching por nombre.

        - 1.0: match exacto (nombre completo coincide con algún autor).
        - 0.8: match parcial (substring).
        - 0.0: sin coincidencia.
        """
        for autor in autores_norm:
            # Match exacto
            if nombre_docente == autor:
                return self.SCORE_EXACTO

            # Match parcial
            if nombre_docente in autor or autor in nombre_docente:
                if len(nombre_docente) > 4 and len(autor) > 4:
                    return self.SCORE_PARCIAL

        return 0.0

    @staticmethod
    def _clean_orcid(orcid: str) -> Optional[str]:
        """
        Extrae y normaliza un ORCID.
        'https://orcid.org/0000-0002-4356-4976' → '0000-0002-4356-4976'
        """
        if not orcid:
            return None
        match = ORCID_PATTERN.search(orcid)
        return match.group(1) if match else None

    @staticmethod
    def _normalize(text: str) -> str:
        """
        Normaliza un nombre: minúsculas, sin tildes, sin caracteres especiales.
        'María García López' → 'maria garcia lopez'
        """
        text = text.lower().strip()
        text = unicodedata.normalize("NFKD", text)
        text = "".join(c for c in text if not unicodedata.combining(c))
        text = "".join(c if c.isalnum() or c.isspace() else " " for c in text)
        text = " ".join(text.split())
        return text

    @staticmethod
    def _split_authors(autores_raw: str) -> List[str]:
        """
        Separa la cadena de autores por delimitadores comunes.
        'García, J.; López, M.' → ['García, J.', 'López, M.']
        """
        if ";" in autores_raw:
            authors = autores_raw.split(";")
        elif " and " in autores_raw.lower():
            authors = autores_raw.lower().split(" and ")
        else:
            authors = [autores_raw]

        return [a.strip() for a in authors if a.strip()]
