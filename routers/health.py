"""
Endpoint de salud del servicio.
Lo usan los equipos de DevOps y QA para verificar que la API está viva.
"""

import logging
import anthropic
from fastapi import APIRouter
from pydantic import BaseModel

logger = logging.getLogger(__name__)

router = APIRouter()

# Versión de la API — actualizar manualmente en cada release
API_VERSION = "1.0"


class HealthResponse(BaseModel):
    """Respuesta del endpoint de salud."""
    success: bool
    estado: str          # "ok" o "degradado"
    llm_estado: str      # "conectado" o "error"
    version: str
    mensaje: str


@router.get(
    "/api/health",
    response_model=HealthResponse,
    summary="Estado del servicio",
    description="Verifica que la API y la conexión con Claude estén funcionando."
)
async def health_check() -> HealthResponse:
    """
    Revisa:
    1. Que la API responda (si llegas aquí, este check ya pasó).
    2. Que la API key de Anthropic esté configurada y sea válida.
    """
    llm_estado = "conectado"
    estado_general = "ok"
    mensaje = "Todos los servicios funcionando correctamente"

    # Intentar crear el cliente de Anthropic para verificar la API key
    try:
        client = anthropic.Anthropic()
        # Hacemos una petición mínima solo para validar la key
        client.messages.create(
            model="claude-sonnet-4-5",
            max_tokens=10,
            messages=[{"role": "user", "content": "ping"}]
        )
        logger.info("Health check: Claude API OK")
    except anthropic.AuthenticationError:
        llm_estado = "error"
        estado_general = "degradado"
        mensaje = "API key de Anthropic inválida o no configurada"
        logger.error("Health check: Anthropic authentication error")
    except anthropic.APIError as e:
        llm_estado = "error"
        estado_general = "degradado"
        mensaje = f"Claude API no disponible: {str(e)}"
        logger.error(f"Health check: Anthropic API error: {e}")

    return HealthResponse(
        success=True,
        estado=estado_general,
        llm_estado=llm_estado,
        version=API_VERSION,
        mensaje=mensaje
    )