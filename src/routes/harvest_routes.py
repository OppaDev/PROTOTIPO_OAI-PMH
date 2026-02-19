"""
Rutas FastAPI — Endpoints del Sistema CRIS OAI-PMH.
"""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from src.config.database import get_db
from src.config.settings import OAI_SOURCES
from src.controllers.harvest_controller import HarvestController
from src.controllers.docente_controller import DocenteController
from src.dtos.request_dtos import HarvestRequest, DocenteCreate
from src.dtos.response_dtos import (
    DocenteResponse,
    PublicacionConScore,
    PublicacionPaginada,
    HarvestResult,
)

router = APIRouter()

# ── Instancias de controladores ──────────────────────────────────────
harvest_ctrl = HarvestController()
docente_ctrl = DocenteController()


# =====================================================================
# ENDPOINTS DE COSECHA
# =====================================================================


@router.post("/harvest", response_model=HarvestResult, tags=["Cosecha"])
def harvest(request: HarvestRequest, db: Session = Depends(get_db)):
    """
    Lanza una cosecha OAI-PMH desde la fuente indicada.

    - **source**: Clave de la fuente (ARXIV, SCIELO_EC, DOAJ)
    - **from_date**: Fecha inicio (YYYY-MM-DD), opcional
    - **until_date**: Fecha fin (YYYY-MM-DD), opcional
    - **set_spec**: Set/colección específica, opcional

    Ejemplo:
    ```json
    {"source": "SCIELO_EC", "from_date": "2023-01-01"}
    ```
    """
    result = harvest_ctrl.execute_harvest(
        db=db,
        source=request.source,
        from_date=request.from_date,
        until_date=request.until_date,
        set_spec=request.set_spec,
    )

    if result.errores and result.total_cosechados == 0:
        raise HTTPException(status_code=400, detail=result.errores[0])

    return result


@router.get("/sources", tags=["Cosecha"])
def list_sources():
    """Lista las fuentes OAI-PMH registradas y disponibles para cosecha."""
    return {
        "fuentes": [
            {"key": key, "url": url} for key, url in OAI_SOURCES.items()
        ]
    }


# =====================================================================
# ENDPOINTS DE DOCENTES
# =====================================================================


@router.post("/cargar-docentes", response_model=List[DocenteResponse], tags=["Docentes"])
def cargar_docentes(db: Session = Depends(get_db)):
    """
    Carga los docentes de prueba desde el archivo `docentes_dcco.json`.

    Este es un endpoint temporal para facilitar pruebas.
    """
    try:
        docentes = docente_ctrl.cargar_docentes_json(db, "docentes_dcco.json")
        return docentes
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/docentes", response_model=DocenteResponse, tags=["Docentes"])
def crear_docente(docente: DocenteCreate, db: Session = Depends(get_db)):
    """Crea un nuevo docente manualmente."""
    from src.models.db_models import Docente as DocenteModel

    nuevo = DocenteModel(
        nombre_completo=docente.nombre_completo,
        afiliacion=docente.afiliacion,
        orcid=docente.orcid,
        url_perfil=docente.url_perfil,
    )
    db.add(nuevo)
    db.commit()
    db.refresh(nuevo)
    return DocenteResponse.model_validate(nuevo)


@router.get("/docentes", response_model=List[DocenteResponse], tags=["Docentes"])
def listar_docentes(db: Session = Depends(get_db)):
    """Lista todos los docentes registrados."""
    return docente_ctrl.listar_docentes(db)


@router.get(
    "/docentes/{id_docente}/publicaciones",
    response_model=List[PublicacionConScore],
    tags=["Docentes"],
)
def publicaciones_docente(id_docente: int, db: Session = Depends(get_db)):
    """
    Retorna las publicaciones vinculadas a un docente con su score de matching.
    """
    publicaciones = docente_ctrl.obtener_publicaciones_docente(db, id_docente)
    return publicaciones


# =====================================================================
# ENDPOINTS DE PUBLICACIONES
# =====================================================================


@router.get("/publicaciones", response_model=PublicacionPaginada, tags=["Publicaciones"])
def listar_publicaciones(
    page: int = Query(1, ge=1, description="Número de página"),
    limit: int = Query(20, ge=1, le=100, description="Registros por página"),
    docente_id: Optional[int] = Query(None, description="Filtrar por docente"),
    fuente: Optional[str] = Query(None, description="Filtrar por fuente (ej: ESPE_REPOSITORIO, SCIELO_EC)"),
    db: Session = Depends(get_db),
):
    """
    Lista publicaciones cosechadas con paginación.

    - **page**: Número de página (por defecto 1)
    - **limit**: Registros por página (por defecto 20, máximo 100)
    - **docente_id**: Filtrar publicaciones de un docente específico (opcional)
    - **fuente**: Filtrar por fuente OAI-PMH (opcional)
    """
    return docente_ctrl.listar_publicaciones(
        db=db, page=page, limit=limit, docente_id=docente_id, fuente=fuente
    )
