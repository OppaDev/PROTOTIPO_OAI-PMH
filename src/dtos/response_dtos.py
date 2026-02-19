"""
DTOs de salida (response schemas) — Pydantic.
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Any


# ── Docente ──────────────────────────────────────────────────────────

class DocenteResponse(BaseModel):
    """Respuesta para un docente."""

    id: int
    nombre_completo: str
    afiliacion: str
    orcid: Optional[str] = None
    url_perfil: Optional[str] = None

    model_config = {"from_attributes": True}


# ── Publicación ──────────────────────────────────────────────────────

class PublicacionResponse(BaseModel):
    """Respuesta para una publicación OAI-PMH."""

    id: int
    titulo: str
    autores_crudos: Optional[str] = None
    orcids_raw: Optional[str] = None
    anio: Optional[int] = None
    fuente: Optional[str] = None
    identificador_externo: Optional[str] = None

    model_config = {"from_attributes": True}


class PublicacionConScore(BaseModel):
    """Publicación vinculada a un docente con score de matching."""

    titulo: str
    autores_crudos: Optional[str] = None
    orcids_raw: Optional[str] = None
    anio: Optional[int] = None
    fuente: Optional[str] = None
    identificador_externo: Optional[str] = None
    score_matching: float = 0.0


class PublicacionPaginada(BaseModel):
    """Respuesta paginada de publicaciones."""

    total: int
    page: int
    limit: int
    items: List[PublicacionResponse]


# ── Resultados de cosecha ────────────────────────────────────────────

class HarvestResult(BaseModel):
    """Resultado de una operación de cosecha."""

    source: str
    total_cosechados: int = 0
    total_nuevos: int = 0
    total_duplicados: int = 0
    total_vinculados: int = 0
    errores: List[str] = Field(default_factory=list)
    mensaje: str = ""


# ── Errores ──────────────────────────────────────────────────────────

class ErrorResponse(BaseModel):
    """Respuesta de error estándar."""

    detail: str
    source: Optional[str] = None
