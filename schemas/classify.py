"""
Modelos de datos para los endpoints de clasificación arancelaria.
Pydantic valida automáticamente que los datos tengan el formato correcto.
"""

from pydantic import BaseModel, Field
from typing import Optional
from uuid import UUID


# ── REQUEST ──────────────────────────────────────────────────────────────────

class ClassifyRequest(BaseModel):
    """Lo que el frontend nos manda para clasificar por texto."""
    descripcion: str = Field(
        ...,                          # "..." significa que es obligatorio
        min_length=10,
        max_length=2000,
        description="Descripción del producto a clasificar arancelariamente",
        examples=["Laptop Dell XPS 15 con procesador Intel i7, 16GB RAM, 512GB SSD"]
    )


# ── SUB-MODELOS DEL RESPONSE ──────────────────────────────────────────────────

class NOM(BaseModel):
    """Una Norma Oficial Mexicana que aplica al producto."""
    numero: str         # e.g. "NOM-019-SCFI-1998"
    descripcion: str    # Qué regula esta norma
    obligatoria: bool   # Si es obligatoria o referencial


class ClassifyData(BaseModel):
    """El resultado completo de la clasificación arancelaria."""
    fraccion: str                           # e.g. "8471.30.01"
    nico: str                               # Número de Identificación Comercial
    capitulo: str                           # Primeros 2 dígitos
    partida: str                            # Primeros 4 dígitos
    subpartida: str                         # Primeros 6 dígitos
    justificacion: str                      # Por qué se eligió esta fracción
    rgi_aplicada: list[str]                 # Qué Reglas Generales se usaron
    noms: list[NOM]                         # Normas Oficiales Mexicanas
    permisos_previos: list[str]             # Permisos que se necesitan antes de importar
    padrones_sectoriales: list[str]         # Padrones en los que hay que estar inscrito
    regulaciones_no_arancelarias: list[str] # Otras regulaciones
    arancel_general: str                    # Porcentaje de arancel o "exento"
    trato_preferencial_tmec: str            # Arancel bajo T-MEC
    confianza: int = Field(ge=0, le=100)    # Nivel de confianza del 0 al 100
    requiere_validacion_humana: bool        # True si confianza < 70
    alternativas: list[str]                 # Otras fracciones posibles
    # Solo aparece en classify-image:
    descripcion_extraida: Optional[str] = None


class ClassifyMetadata(BaseModel):
    """Info técnica sobre cómo se procesó la petición."""
    tiempo_procesamiento_ms: int
    modelo_usado: str
    version_api: str
    request_id: str


class ClassifyResponse(BaseModel):
    """Respuesta completa del endpoint /api/classify."""
    success: bool = True
    data: ClassifyData
    metadata: ClassifyMetadata


# ── MODELOS DE ERROR ─────────────────────────────────────────────────────────

class ErrorDetail(BaseModel):
    codigo: str
    mensaje_usuario: str   # En español, para el usuario final
    mensaje_tecnico: str   # En inglés, para los developers


class ErrorResponse(BaseModel):
    success: bool = False
    error: ErrorDetail