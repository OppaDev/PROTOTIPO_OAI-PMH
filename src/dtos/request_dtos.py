"""
DTOs de entrada (request schemas) — Pydantic.
"""

from pydantic import BaseModel, Field
from typing import Optional


class HarvestRequest(BaseModel):
    """
    Cuerpo del POST /harvest.

    Ejemplo:
        {"source": "ARXIV", "from_date": "2023-01-01"}
    """

    source: str = Field(
        ...,
        description="Clave de la fuente OAI-PMH registrada (ARXIV, SCIELO_EC, DOAJ, ESPE_SEGURIDAD)",
        examples=["ARXIV", "SCIELO_EC", "DOAJ", "ESPE_SEGURIDAD"],
    )
    from_date: Optional[str] = Field(
        None,
        description="Fecha inicio de cosecha (YYYY-MM-DD)",
        examples=["2023-01-01"],
    )
    until_date: Optional[str] = Field(
        None,
        description="Fecha fin de cosecha (YYYY-MM-DD)",
        examples=["2024-12-31"],
    )
    set_spec: Optional[str] = Field(
        None,
        description="Set/colección específica a cosechar",
        examples=["cs"],
    )


class DocenteCreate(BaseModel):
    """Esquema para crear un docente."""

    nombre_completo: str = Field(..., max_length=200)
    afiliacion: str = Field(default="DCCO-ESPE", max_length=100)
    orcid: Optional[str] = Field(None, max_length=50, description="ORCID del docente (ej: 0000-0002-4356-4976)")
    url_perfil: Optional[str] = Field(None, max_length=500)
