"""
Cliente de Claude (Anthropic).
Aquí vive TODA la comunicación con la API de IA.
Si mañana cambiamos de modelo, solo tocamos este archivo.
"""

import anthropic
import base64
import logging
from typing import Optional

logger = logging.getLogger(__name__)

# Modelo a usar — definido en un solo lugar para fácil cambio
CLAUDE_MODEL = "claude-sonnet-4-5"


def get_client() -> anthropic.Anthropic:
    """
    Crea y devuelve el cliente de Anthropic.
    La API key se toma automáticamente de la variable de entorno ANTHROPIC_API_KEY.
    """
    return anthropic.Anthropic()  # lee ANTHROPIC_API_KEY del entorno


def classify_text(
    descripcion: str,
    system_prompt: str,
    timeout: float = 30.0
) -> str:
    """
    Manda la descripción a Claude y regresa el JSON como string.

    Args:
        descripcion:   Texto del producto a clasificar.
        system_prompt: El system prompt construido por prompt_builder.
        timeout:       Segundos máximos de espera.

    Returns:
        String con el JSON que devolvió Claude.

    Raises:
        anthropic.APITimeoutError:    Si Claude tardó más de `timeout` segundos.
        anthropic.APIError:           Si Claude devolvió un error.
    """
    client = get_client()

    logger.info(f"Enviando clasificación de texto a Claude | modelo={CLAUDE_MODEL}")

    message = client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=1500,
        system=system_prompt,
        messages=[
            {
                "role": "user",
                "content": f"Clasifica el siguiente producto:\n\n{descripcion}"
            }
        ],
        timeout=timeout,
    )

    # Extraer el texto de la respuesta
    response_text = message.content[0].text
    logger.info("Respuesta recibida de Claude exitosamente")
    return response_text


def extract_description_from_image(
    image_bytes: bytes,
    media_type: str,
    extraction_prompt: str,
    timeout: float = 30.0
) -> str:
    """
    Le manda una imagen a Claude y le pide que describa el producto.

    Args:
        image_bytes:       Los bytes crudos de la imagen.
        media_type:        "image/jpeg" o "image/png"
        extraction_prompt: Instrucciones para describir la imagen.
        timeout:           Segundos máximos de espera.

    Returns:
        String con la descripción del producto extraída de la imagen.
    """
    client = get_client()

    # Convertir la imagen a base64 (formato que acepta Claude)
    image_b64 = base64.standard_b64encode(image_bytes).decode("utf-8")

    logger.info(f"Enviando imagen a Claude para extracción | media_type={media_type}")

    message = client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=500,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": media_type,
                            "data": image_b64,
                        },
                    },
                    {
                        "type": "text",
                        "text": extraction_prompt
                    }
                ],
            }
        ],
        timeout=timeout,
    )

    descripcion = message.content[0].text.strip()
    logger.info("Descripción extraída de la imagen exitosamente")
    return descripcion