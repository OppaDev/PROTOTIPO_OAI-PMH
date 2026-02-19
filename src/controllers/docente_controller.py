"""
Controlador de docentes y publicaciones — Consultas.
"""

import json
from typing import List, Optional
from pathlib import Path

from sqlalchemy.orm import Session

from src.models.db_models import Docente, PublicacionOAI, DocentePublicacion
from src.dtos.response_dtos import (
    DocenteResponse,
    PublicacionConScore,
    PublicacionPaginada,
    PublicacionResponse,
)


class DocenteController:
    """Consultas de docentes y sus publicaciones vinculadas."""

    def cargar_docentes_json(self, db: Session, json_path: str) -> List[DocenteResponse]:
        """
        Carga docentes desde un archivo JSON.

        Args:
            db: Sesión de BD.
            json_path: Ruta al archivo JSON con los docentes.

        Returns:
            Lista de docentes creados.
        """
        path = Path(json_path)
        if not path.exists():
            raise FileNotFoundError(f"Archivo no encontrado: {json_path}")

        with open(path, "r", encoding="utf-8") as f:
            docentes_data = json.load(f)

        creados = []
        for d in docentes_data:
            # Verificar que no exista ya
            existe = (
                db.query(Docente)
                .filter(Docente.nombre_completo == d["nombre_completo"])
                .first()
            )
            if existe:
                creados.append(DocenteResponse.model_validate(existe))
                continue

            docente = Docente(
                nombre_completo=d["nombre_completo"],
                afiliacion=d.get("afiliacion", "DCCO-ESPE"),
                orcid=d.get("orcid"),
                url_perfil=d.get("url_perfil"),
            )
            db.add(docente)
            db.flush()
            creados.append(DocenteResponse.model_validate(docente))

        db.commit()
        return creados

    def listar_docentes(self, db: Session) -> List[DocenteResponse]:
        """Retorna todos los docentes registrados."""
        docentes = db.query(Docente).all()
        return [DocenteResponse.model_validate(d) for d in docentes]

    def obtener_publicaciones_docente(
        self, db: Session, docente_id: int
    ) -> List[PublicacionConScore]:
        """Retorna publicaciones vinculadas a un docente con su score."""
        vinculos = (
            db.query(DocentePublicacion)
            .filter(DocentePublicacion.docente_id == docente_id)
            .all()
        )

        resultado = []
        for v in vinculos:
            pub = db.query(PublicacionOAI).get(v.publicacion_id)
            if pub:
                resultado.append(
                    PublicacionConScore(
                        titulo=pub.titulo,
                        autores_crudos=pub.autores_crudos,
                        orcids_raw=pub.orcids_raw,
                        anio=pub.anio,
                        fuente=pub.fuente,
                        identificador_externo=pub.identificador_externo,
                        score_matching=float(v.score_matching),
                    )
                )

        return resultado

    def listar_publicaciones(
        self,
        db: Session,
        page: int = 1,
        limit: int = 20,
        docente_id: Optional[int] = None,
        fuente: Optional[str] = None,
    ) -> PublicacionPaginada:
        """Retorna publicaciones con paginación y filtros."""
        query = db.query(PublicacionOAI)

        # Filtrar por docente si se proporciona
        if docente_id:
            pub_ids = (
                db.query(DocentePublicacion.publicacion_id)
                .filter(DocentePublicacion.docente_id == docente_id)
                .subquery()
            )
            query = query.filter(PublicacionOAI.id.in_(pub_ids))

        # Filtrar por fuente si se proporciona
        if fuente:
            query = query.filter(PublicacionOAI.fuente.ilike(f"%{fuente}%"))

        total = query.count()
        offset = (page - 1) * limit
        items = query.offset(offset).limit(limit).all()

        return PublicacionPaginada(
            total=total,
            page=page,
            limit=limit,
            items=[PublicacionResponse.model_validate(p) for p in items],
        )
