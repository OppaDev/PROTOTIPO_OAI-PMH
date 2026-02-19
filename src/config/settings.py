"""
Configuración centralizada de la aplicación.
"""


# ── Metadatos de la API ──────────────────────────────────────────────
API_TITLE = "CRIS OAI-PMH Harvester"
API_VERSION = "0.1.0"
API_DESCRIPTION = (
    "API para cosecha de metadatos científicos vía protocolo OAI-PMH. "
    "Sistema CRIS – Piloto DCCO-ESPE."
)

# ── Base de datos ────────────────────────────────────────────────────
DATABASE_URL = "sqlite:///./cris_oai.db"

# ── Fuentes OAI-PMH registradas ─────────────────────────────────────
OAI_SOURCES: dict[str, str] = {
    "ARXIV": "https://export.arxiv.org/oai2",
    "SCIELO_EC": "http://scielo.senescyt.gob.ec/oai/scielo-oai.php",
    "DOAJ": "https://doaj.org/oai",
    "ESPE_SEGURIDAD": "https://journal.espe.edu.ec/ojs/index.php/revista-seguridad-defensa/oai",
    "EPN": "https://bibdigital.epn.edu.ec/oai/request",
    "ESPE_REPOSITORIO": "https://repositorio.espe.edu.ec/server/oai/request",
}

# ── Parámetros de cosecha ────────────────────────────────────────────
DEFAULT_METADATA_PREFIX = "oai_dc"
HARVEST_BATCH_SIZE = 100  # Registros por lote antes de commit a BD
