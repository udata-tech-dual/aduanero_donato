"""
Modelos de datos para el endpoint de captura de prospectos (leads).
"""

from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from enum import Enum


class RolEnum(str, Enum):
    """Roles posibles del prospecto en su empresa."""
    agente_aduanal    = "agente_aduanal"
    importador        = "importador"
    exportador        = "exportador"
    director          = "director"
    gerente_logistica = "gerente_logistica"
    otro              = "otro"


class InteresEnum(str, Enum):
    """En qué le interesa Aduanero al prospecto."""
    clasificacion_automatica = "clasificacion_automatica"
    validacion_fracciones    = "validacion_fracciones"
    integracion_api          = "integracion_api"
    demo                     = "demo"
    otro                     = "otro"


# ── REQUEST ──────────────────────────────────────────────────────────────────

class LeadRequest(BaseModel):
    """Datos del prospecto que se capturan en el formulario."""
    nombre: str = Field(..., min_length=2, max_length=100)
    empresa: str = Field(..., min_length=2, max_length=200)
    email: EmailStr                          # Pydantic valida que sea un email válido
    telefono: Optional[str] = Field(None, max_length=20)
    rol: RolEnum
    operaciones_mensuales: Optional[int] = Field(
        None, ge=0, le=100000,
        description="Número aproximado de operaciones de importación/exportación al mes"
    )
    interes: InteresEnum
    origen: Optional[str] = Field(
        None, max_length=100,
        description="De dónde viene el lead: feria, LinkedIn, referido, etc.",
        examples=["Feria de emprendimiento ITAM 2025"]
    )


# ── RESPONSE ─────────────────────────────────────────────────────────────────

class LeadResponse(BaseModel):
    """Confirmación de que el lead fue guardado correctamente."""
    success: bool = True
    lead_id: str                 # UUID generado para este lead
    mensaje: str                 # Mensaje amigable de confirmación
    calendly_url: str            # Link para agendar demo