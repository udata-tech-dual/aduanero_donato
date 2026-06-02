"""
Endpoints de clasificación arancelaria.
- POST /api/classify       → clasificación por texto
- POST /api/classify-image → clasificación por imagen
"""

import logging
import time
import uuid

from fastapi import APIRouter, HTTPException, UploadFile, File
from schemas.classify import (
    ClassifyRequest,
    ClassifyResponse,
    ClassifyData,
    ClassifyMetadata,
)
from services.classifier import classify_description, classify_image_bytes

logger = logging.getLogger(__name__)

router = APIRouter()

# Tamaño máximo de imagen: 5 MB
MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024

# Tipos de imagen permitidos y su media_type para Claude
ALLOWED_CONTENT_TYPES = {
    "image/jpeg": "image/jpeg",
    "image/jpg":  "image/jpeg",
    "image/png":  "image/png",
}

API_VERSION = "1.0"
MODEL_USED  = "claude-sonnet-4-5"


@router.post(
    "/api/classify",
    response_model=ClassifyResponse,
    summary="Clasificar producto por descripción",
    description=(
        "Recibe la descripción textual de un producto y devuelve "
        "su fracción arancelaria mexicana con todos los detalles regulatorios."
    )
)
async def classify_by_text(request: ClassifyRequest) -> ClassifyResponse:
    """
    Flujo:
    1. Validar la descripción (Pydantic lo hace automático).
    2. Mandar a Claude para clasificar.
    3. Regresar el resultado estructurado.
    """
    request_id = str(uuid.uuid4())
    start_time = time.monotonic()

    # Log de entrada (sin loguear el contenido de la descripción por privacidad)
    logger.info(f"POST /api/classify | request_id={request_id}")

    # Validación adicional: descripción mínimamente útil
    if len(request.descripcion.split()) < 3:
        raise HTTPException(
            status_code=422,
            detail={
                "codigo": "DESCRIPCION_INSUFICIENTE",
                "mensaje_usuario": (
                    "La descripción es demasiado corta. "
                    "Incluye nombre del producto, material y uso principal."
                ),
                "mensaje_tecnico": "Description must contain at least 3 words"
            }
        )

    # Llamar al servicio de clasificación
    classify_result: ClassifyData = classify_description(request.descripcion)

    # Calcular tiempo de procesamiento
    elapsed_ms = int((time.monotonic() - start_time) * 1000)

    logger.info(
        f"Clasificación exitosa | request_id={request_id} | "
        f"fraccion={classify_result.fraccion} | "
        f"confianza={classify_result.confianza} | "
        f"tiempo={elapsed_ms}ms"
    )

    return ClassifyResponse(
        success=True,
        data=classify_result,
        metadata=ClassifyMetadata(
            tiempo_procesamiento_ms=elapsed_ms,
            modelo_usado=MODEL_USED,
            version_api=API_VERSION,
            request_id=request_id,
        )
    )


@router.post(
    "/api/classify-image",
    response_model=ClassifyResponse,
    summary="Clasificar producto por imagen",
    description=(
        "Recibe una foto del producto (JPG o PNG, máx 5MB), "
        "extrae su descripción con visión IA y lo clasifica arancelariamente."
    )
)
async def classify_by_image(
    file: UploadFile = File(..., description="Imagen del producto (JPG o PNG, máx 5MB)")
) -> ClassifyResponse:
    """
    Flujo:
    1. Validar tipo y tamaño de imagen.
    2. Claude Vision extrae la descripción del producto.
    3. Clasificar esa descripción.
    4. Regresar el resultado + la descripción extraída.
    """
    request_id = str(uuid.uuid4())
    start_time = time.monotonic()

    logger.info(
        f"POST /api/classify-image | request_id={request_id} | "
        f"filename={file.filename} | content_type={file.content_type}"
    )

    # ── Validar tipo de archivo ───────────────────────────────────────────────
    content_type = file.content_type or ""
    if content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=422,
            detail={
                "codigo": "IMAGEN_INVALIDA",
                "mensaje_usuario": "Solo se aceptan imágenes en formato JPG o PNG.",
                "mensaje_tecnico": f"Invalid content type: {content_type}"
            }
        )

    # ── Leer y validar tamaño ─────────────────────────────────────────────────
    image_bytes = await file.read()

    if len(image_bytes) > MAX_IMAGE_SIZE_BYTES:
        raise HTTPException(
            status_code=413,
            detail={
                "codigo": "ARCHIVO_MUY_GRANDE",
                "mensaje_usuario": (
                    f"La imagen es muy grande ({len(image_bytes) // 1024 // 1024}MB). "
                    "El máximo permitido es 5MB."
                ),
                "mensaje_tecnico": f"Image size {len(image_bytes)} bytes exceeds 5MB limit"
            }
        )

    if len(image_bytes) == 0:
        raise HTTPException(
            status_code=422,
            detail={
                "codigo": "IMAGEN_INVALIDA",
                "mensaje_usuario": "La imagen está vacía o no se pudo leer.",
                "mensaje_tecnico": "Empty image file received"
            }
        )

    # ── Clasificar a partir de la imagen ─────────────────────────────────────
    media_type = ALLOWED_CONTENT_TYPES[content_type]
    descripcion_extraida, classify_result = classify_image_bytes(image_bytes, media_type)

    elapsed_ms = int((time.monotonic() - start_time) * 1000)

    logger.info(
        f"Clasificación por imagen exitosa | request_id={request_id} | "
        f"fraccion={classify_result.fraccion} | "
        f"confianza={classify_result.confianza} | "
        f"tiempo={elapsed_ms}ms"
    )

    return ClassifyResponse(
        success=True,
        data=classify_result,
        metadata=ClassifyMetadata(
            tiempo_procesamiento_ms=elapsed_ms,
            modelo_usado=MODEL_USED,
            version_api=API_VERSION,
            request_id=request_id,
        )
    )