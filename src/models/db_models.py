"""
Modelos SQLAlchemy — Tablas del Sistema CRIS OAI-PMH.

Basado en el esquema del Brief Técnico:
  - docente
  - publicacion_oai
  - docente_publicacion (vínculo N:M)
"""

from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    Numeric,
    ForeignKey,
    UniqueConstraint,
    JSON,
)
from sqlalchemy.orm import relationship

from src.config.database import Base


class Docente(Base):
    """Tabla: docente — Investigadores del DCCO-ESPE."""

    __tablename__ = "docente"

    id = Column(Integer, primary_key=True, autoincrement=True)
    nombre_completo = Column(String(200), nullable=False)
    afiliacion = Column(String(100), default="DCCO-ESPE")
    orcid = Column(String(50), nullable=True, unique=True)
    url_perfil = Column(String(500), nullable=True)

    # Relación con publicaciones a través de la tabla intermedia
    publicaciones = relationship(
        "DocentePublicacion", back_populates="docente", cascade="all, delete-orphan"
    )

    def __repr__(self):
        return f"<Docente(id={self.id}, nombre='{self.nombre_completo}')>"


class PublicacionOAI(Base):
    """Tabla: publicacion_oai — Registros cosechados vía OAI-PMH."""

    __tablename__ = "publicacion_oai"

    id = Column(Integer, primary_key=True, autoincrement=True)
    titulo = Column(Text, nullable=False)
    autores_crudos = Column(Text, nullable=True)
    orcids_raw = Column(Text, nullable=True)  # ORCIDs extraídos, separados por ;
    anio = Column(Integer, nullable=True)
    fuente = Column(String(200), nullable=True)
    identificador_externo = Column(String(500), nullable=True)
    metadata_raw = Column(JSON, nullable=True)

    # Relación con docentes a través de la tabla intermedia
    docentes = relationship(
        "DocentePublicacion",
        back_populates="publicacion",
        cascade="all, delete-orphan",
    )

    def __repr__(self):
        return f"<PublicacionOAI(id={self.id}, titulo='{self.titulo[:50]}...')>"


class DocentePublicacion(Base):
    """Tabla: docente_publicacion — Vínculo N:M con score de matching."""

    __tablename__ = "docente_publicacion"

    id = Column(Integer, primary_key=True, autoincrement=True)
    docente_id = Column(Integer, ForeignKey("docente.id"), nullable=False)
    publicacion_id = Column(Integer, ForeignKey("publicacion_oai.id"), nullable=False)
    score_matching = Column(Numeric(3, 2), default=0.0)

    # Relaciones
    docente = relationship("Docente", back_populates="publicaciones")
    publicacion = relationship("PublicacionOAI", back_populates="docentes")

    __table_args__ = (
        UniqueConstraint("docente_id", "publicacion_id", name="uq_docente_publicacion"),
    )

    def __repr__(self):
        return (
            f"<DocentePublicacion(docente={self.docente_id}, "
            f"pub={self.publicacion_id}, score={self.score_matching})>"
        )
