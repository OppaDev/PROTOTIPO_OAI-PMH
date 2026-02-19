"""
CRIS OAI-PMH Harvester — Punto de entrada FastAPI.

Sistema CRIS para cosecha de metadatos científicos vía protocolo OAI-PMH.
Piloto DCCO-ESPE.
"""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.config.settings import API_TITLE, API_VERSION, API_DESCRIPTION
from src.config.database import engine, Base
from src.routes.harvest_routes import router

# ── Logging ──────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

# ── Crear tablas en BD ───────────────────────────────────────────────
# Importar modelos para que SQLAlchemy los registre
from src.models import db_models  # noqa: F401

Base.metadata.create_all(bind=engine)

# ── Instancia FastAPI ────────────────────────────────────────────────
app = FastAPI(
    title=API_TITLE,
    version=API_VERSION,
    description=API_DESCRIPTION,
)

# ── CORS ─────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Registrar rutas ──────────────────────────────────────────────────
app.include_router(router)


# ── Health check ─────────────────────────────────────────────────────
@app.get("/", tags=["Health"])
def root():
    """Endpoint raíz — Health check."""
    return {
        "status": "ok",
        "project": API_TITLE,
        "version": API_VERSION,
        "docs": "/docs",
    }
