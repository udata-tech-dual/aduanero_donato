"""
Punto de entrada de la API Aduanero.
Aquí se configura la app FastAPI, el CORS, el logging y se registran los routers.
"""
import sys
import os

# Asegura que Python encuentre los módulos desde la raíz del proyecto
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import logging
from contextlib import asynccontextmanager
from datetime import datetime

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse

# Cargar variables de entorno desde .env ANTES de importar cualquier otra cosa
load_dotenv()

# Importar los routers
from routers import classify, leads, health

# ── LOGGING ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


# ── VALIDACIÓN DE VARIABLES DE ENTORNO ───────────────────────────────────────
def validate_env() -> None:
    """Verifica que las variables de entorno obligatorias estén presentes."""
    required_vars = ["ANTHROPIC_API_KEY"]
    missing = [var for var in required_vars if not os.getenv(var)]
    if missing:
        raise RuntimeError(
            f"Variables de entorno faltantes: {', '.join(missing)}. "
            "Revisa tu archivo .env"
        )


# ── LIFESPAN (acciones al arrancar y apagar) ──────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Código que corre UNA VEZ al arrancar la API (antes de recibir peticiones)
    y UNA VEZ al apagarla.
    """
    # ── Arranque ──────────────────────────────────────────────────────────────
    logger.info("=" * 60)
    logger.info("  Aduanero API arrancando...")
    logger.info("=" * 60)

    validate_env()
    logger.info("Variables de entorno: OK")

    # Pre-cargar el system prompt para que la primera petición no tarde más
    from services.classifier import get_system_prompt
    get_system_prompt()
    logger.info("System prompt: cargado")

    logger.info("API lista para recibir peticiones en http://0.0.0.0:8000")
    logger.info("Documentación disponible en http://localhost:8000/docs")

    yield  # La API corre aquí

    # ── Apagado ───────────────────────────────────────────────────────────────
    logger.info("Aduanero API apagándose...")


# ── APP FASTAPI ────────────────────────────────────────────────────────────────
app = FastAPI(
    title="Aduanero API",
    description=(
        "Plataforma de IA para clasificación arancelaria mexicana. "
        "Clasifica mercancías en el SADEM usando Claude de Anthropic."
    ),
    version="1.0",
    docs_url="/docs",       # Swagger UI
    redoc_url="/redoc",     # ReDoc (documentación alternativa)
    lifespan=lifespan,
)


# ── CORS ──────────────────────────────────────────────────────────────────────
# TODO (producción): cambiar allow_origins por el dominio real del frontend
# Ejemplo: allow_origins=["https://aduanero.mx", "https://app.aduanero.mx"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],        # Permitir todos los orígenes en desarrollo
    allow_credentials=True,
    allow_methods=["*"],        # GET, POST, PUT, DELETE, OPTIONS
    allow_headers=["*"],
)


# ── MIDDLEWARE DE LOGGING POR PETICIÓN ────────────────────────────────────────
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """
    Intercepta TODAS las peticiones para loguear:
    - Método y ruta
    - Tiempo de respuesta
    - Status code
    """
    start = datetime.now()
    response = await call_next(request)
    elapsed_ms = int((datetime.now() - start).total_seconds() * 1000)

    logger.info(
        f"{request.method} {request.url.path} | "
        f"status={response.status_code} | "
        f"tiempo={elapsed_ms}ms | "
        f"ip={request.client.host if request.client else 'unknown'}"
    )
    return response


# ── MANEJADOR GLOBAL DE ERRORES ───────────────────────────────────────────────
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """
    Captura cualquier error no manejado y lo devuelve como JSON consistente.
    Así el frontend siempre recibe el mismo formato, aunque algo explote.
    """
    logger.error(f"Error no manejado en {request.url.path}: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": {
                "codigo": "ERROR_INTERNO",
                "mensaje_usuario": "Ocurrió un error inesperado. El equipo ya fue notificado.",
                "mensaje_tecnico": str(exc)
            }
        }
    )


# ── REGISTRAR ROUTERS ─────────────────────────────────────────────────────────
app.include_router(classify.router, tags=["Clasificación"])
app.include_router(leads.router,   tags=["Leads"])
app.include_router(health.router,  tags=["Sistema"])


# ── PÁGINA DE BIENVENIDA ──────────────────────────────────────────────────────
@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def root():
    """Página de bienvenida simple con links útiles."""
    return HTMLResponse(content="""
    <!DOCTYPE html>
    <html lang="es">
    <head>
        <meta charset="UTF-8">
        <title>Aduanero API</title>
        <style>
            body {
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
                max-width: 700px;
                margin: 60px auto;
                padding: 0 20px;
                background: #f8fafc;
                color: #1e293b;
            }
            h1  { color: #0f172a; }
            a   { color: #2563eb; }
            .tag {
                display: inline-block;
                background: #dbeafe;
                color: #1d4ed8;
                padding: 2px 10px;
                border-radius: 999px;
                font-size: 0.8rem;
                font-weight: 600;
                margin-bottom: 16px;
            }
            .card {
                background: white;
                border: 1px solid #e2e8f0;
                border-radius: 12px;
                padding: 20px 28px;
                margin: 16px 0;
            }
            code {
                background: #f1f5f9;
                padding: 2px 6px;
                border-radius: 4px;
                font-size: 0.9em;
            }
        </style>
    </head>
    <body>
        <span class="tag">v1.0</span>
        <h1>🛃 Aduanero API</h1>
        <p>Plataforma de IA para clasificación arancelaria mexicana.</p>

        <div class="card">
            <h3>📚 Documentación interactiva</h3>
            <p><a href="/docs">→ Swagger UI</a> — prueba los endpoints desde el navegador</p>
            <p><a href="/redoc">→ ReDoc</a> — documentación de referencia</p>
        </div>

        <div class="card">
            <h3>🔌 Endpoints disponibles</h3>
            <p><code>POST /api/classify</code> — Clasificar por descripción de texto</p>
            <p><code>POST /api/classify-image</code> — Clasificar por imagen</p>
            <p><code>POST /api/leads</code> — Registrar prospecto</p>
            <p><code>GET  /api/health</code> — Estado del servicio</p>
        </div>

        <div class="card">
            <h3>⚡ Estado del servicio</h3>
            <p><a href="/api/health">→ Verificar estado ahora</a></p>
        </div>
    </body>
    </html>
    """)


# ── ARRANQUE DIRECTO ──────────────────────────────────────────────────────────
if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",   # Escuchar en toda la red, no solo localhost
        port=8000,
        reload=True,       # Auto-recargar cuando cambies el código (solo desarrollo)
        log_level="info",
    )