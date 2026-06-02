"""
Lógica central de clasificación.
Orquesta el prompt_builder y el llm_client para producir el resultado final.
"""

import json
import logging
import re
from fastapi import HTTPException

from .llm_client import classify_text, extract_description_from_image
from .prompt_builder import build_system_prompt, build_image_extraction_prompt
from schemas.classify import ClassifyData

logger = logging.getLogger(__name__)

# Cargar el system prompt una sola vez al arrancar (no en cada petición)
_SYSTEM_PROMPT: str | None = None


def get_system_prompt() -> str:
    """Devuelve el system prompt, construyéndolo solo la primera vez."""
    global _SYSTEM_PROMPT
    if _SYSTEM_PROMPT is None:
        logger.info("Construyendo system prompt por primera vez...")
        _SYSTEM_PROMPT = build_system_prompt()
    return _SYSTEM_PROMPT


def _normalizar_lista(items: list) -> list[str]:
    """
    Convierte una lista mixta (strings u objetos) a lista de strings.
    Claude a veces devuelve objetos en lugar de strings en estos campos,
    esta función los convierte a texto legible.

    Ejemplos:
        "Etiquetado en español"  →  "Etiquetado en español"  (ya es string, se deja igual)
        {"tipo": "Etiquetado", "descripcion": "..."}  →  "tipo: Etiquetado, descripcion: ..."
    """
    resultado = []
    for item in items:
        if isinstance(item, str):
            resultado.append(item)
        elif isinstance(item, dict):
            # Convertir el dict a texto legible: "clave: valor, clave: valor"
            texto = ", ".join(f"{k}: {v}" for k, v in item.items())
            resultado.append(texto)
        else:
            resultado.append(str(item))
    return resultado


def _parse_claude_response(raw_text: str) -> dict:
    """
    Convierte el texto que devolvió Claude a un diccionario Python.
    Claude a veces rodea el JSON con ```json ... ```, así que los quitamos.

    Args:
        raw_text: Texto crudo de la respuesta de Claude.

    Returns:
        Diccionario con los datos de clasificación.

    Raises:
        HTTPException 502: Si el JSON no se puede parsear.
    """
    # Quitar bloques de código markdown si Claude los incluyó
    cleaned = re.sub(r"```(?:json)?\s*", "", raw_text).strip()
    cleaned = cleaned.rstrip("`").strip()

    try:
        data = json.loads(cleaned)
        return data
    except json.JSONDecodeError as e:
        logger.error(f"No se pudo parsear JSON de Claude: {e} | raw={raw_text[:200]}")
        raise HTTPException(
            status_code=502,
            detail={
                "codigo": "LLM_ERROR",
                "mensaje_usuario": "El servicio de clasificación devolvió una respuesta inválida. Intenta de nuevo.",
                "mensaje_tecnico": f"Claude returned invalid JSON: {str(e)}"
            }
        )


def classify_description(descripcion: str) -> ClassifyData:
    """
    Clasifica un producto a partir de su descripción de texto.

    Args:
        descripcion: Descripción del producto.

    Returns:
        ClassifyData con todos los campos de clasificación.

    Raises:
        HTTPException 422: Si la descripción es insuficiente.
        HTTPException 504: Si Claude tardó demasiado.
        HTTPException 502: Si Claude devolvió un error o JSON inválido.
    """
    import anthropic  # Import aquí para manejar errores específicos

    system_prompt = get_system_prompt()

    try:
        raw_response = classify_text(descripcion, system_prompt)
    except anthropic.APITimeoutError:
        logger.error("Claude timeout en classify_description")
        raise HTTPException(
            status_code=504,
            detail={
                "codigo": "LLM_TIMEOUT",
                "mensaje_usuario": "El servicio tardó demasiado en responder. Por favor intenta de nuevo.",
                "mensaje_tecnico": "Anthropic API timeout exceeded"
            }
        )
    except anthropic.APIError as e:
        logger.error(f"Error de Claude API: {e}")
        raise HTTPException(
            status_code=502,
            detail={
                "codigo": "LLM_ERROR",
                "mensaje_usuario": "Ocurrió un error al procesar tu clasificación. Intenta de nuevo.",
                "mensaje_tecnico": f"Anthropic API error: {str(e)}"
            }
        )

    # Parsear el JSON que regresó Claude
    data_dict = _parse_claude_response(raw_response)

    # Asegurarse de que requiere_validacion_humana sea correcto según la confianza
    confianza = data_dict.get("confianza", 0)
    data_dict["requiere_validacion_humana"] = confianza < 70

    # ── Normalizar campos que Claude a veces devuelve como objetos en lugar de strings ──
    # Esto evita errores de validación de Pydantic cuando Claude no sigue el formato exacto
    campos_a_normalizar = [
        "permisos_previos",
        "padrones_sectoriales",
        "regulaciones_no_arancelarias",
        "rgi_aplicada",
        "alternativas",
    ]
    for campo in campos_a_normalizar:
        if campo in data_dict and isinstance(data_dict[campo], list):
            data_dict[campo] = _normalizar_lista(data_dict[campo])

    # Validar y construir el objeto de respuesta con Pydantic
    try:
        return ClassifyData(**data_dict)
    except Exception as e:
        logger.error(f"Error validando respuesta de Claude con Pydantic: {e}")
        raise HTTPException(
            status_code=502,
            detail={
                "codigo": "LLM_ERROR",
                "mensaje_usuario": "La respuesta del clasificador tuvo un formato inesperado.",
                "mensaje_tecnico": f"Pydantic validation error: {str(e)}"
            }
        )


def classify_image_bytes(image_bytes: bytes, media_type: str) -> tuple[str, ClassifyData]:
    """
    Clasifica un producto a partir de una imagen.

    1. Extrae la descripción de la imagen con Claude Vision.
    2. Clasifica esa descripción con el flujo normal de texto.

    Args:
        image_bytes: Bytes crudos de la imagen.
        media_type:  "image/jpeg" o "image/png"

    Returns:
        Tupla (descripcion_extraida, ClassifyData)
    """
    import anthropic

    extraction_prompt = build_image_extraction_prompt()

    try:
        descripcion_extraida = extract_description_from_image(
            image_bytes, media_type, extraction_prompt
        )
    except anthropic.APITimeoutError:
        raise HTTPException(
            status_code=504,
            detail={
                "codigo": "LLM_TIMEOUT",
                "mensaje_usuario": "El análisis de la imagen tardó demasiado. Intenta de nuevo.",
                "mensaje_tecnico": "Anthropic Vision API timeout"
            }
        )
    except anthropic.APIError as e:
        raise HTTPException(
            status_code=502,
            detail={
                "codigo": "LLM_ERROR",
                "mensaje_usuario": "No se pudo analizar la imagen. Verifica que sea una foto clara del producto.",
                "mensaje_tecnico": f"Anthropic Vision API error: {str(e)}"
            }
        )

    # Clasificar la descripción extraída usando el flujo normal de texto
    classify_result = classify_description(descripcion_extraida)
    classify_result.descripcion_extraida = descripcion_extraida

    return descripcion_extraida, classify_result