"""
Construye el system prompt que se le manda a Claude.
Carga dinámicamente las RGI y los ejemplos few-shot desde los archivos de /data.
"""

import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

# Rutas a los archivos de datos (relativas a la raíz del proyecto)
DATA_DIR = Path(__file__).parent.parent / "data"
RGI_FILE          = DATA_DIR / "rgi.md"
FEW_SHOT_FILE     = DATA_DIR / "few_shot_examples.json"  # o clasificaciones_arancelarias_lote1.json
NOMS_MAPPING_FILE = DATA_DIR / "noms_mapping.json"


def _load_rgi() -> str:
    """Carga el texto de las 6 Reglas Generales de Interpretación."""
    try:
        return RGI_FILE.read_text(encoding="utf-8")
    except FileNotFoundError:
        logger.warning("rgi.md no encontrado, continuando sin RGI.")
        return "# RGI no disponibles"


def _load_few_shot_examples() -> str:
    """
    Carga los ejemplos validados y los formatea como texto para el prompt.
    Acepta tanto 'few_shot_examples.json' como 'clasificaciones_arancelarias_lote1.json'.
    """
    # Intentar con el nombre alternativo si el principal no existe
    file_to_use = FEW_SHOT_FILE
    if not file_to_use.exists():
        alt = DATA_DIR / "clasificaciones_arancelarias_lote1.json"
        if alt.exists():
            file_to_use = alt
        else:
            logger.warning("Archivo de ejemplos few-shot no encontrado.")
            return "# Sin ejemplos disponibles"

    try:
        with open(file_to_use, encoding="utf-8") as f:
            ejemplos: list = json.load(f)

        # Tomar máximo 10 ejemplos para no inflar el prompt
        ejemplos = ejemplos[:10]

        lines = ["## Ejemplos de clasificaciones correctas:\n"]
        for i, ej in enumerate(ejemplos, 1):
            lines.append(f"### Ejemplo {i}")
            lines.append(f"**Descripción:** {ej.get('descripcion', '')}")
            lines.append(f"**Fracción:** {ej.get('fraccion', '')}")
            lines.append(f"**Justificación:** {ej.get('justificacion', '')}\n")

        return "\n".join(lines)

    except (json.JSONDecodeError, KeyError) as e:
        logger.error(f"Error leyendo ejemplos few-shot: {e}")
        return "# Error cargando ejemplos"


def build_system_prompt() -> str:
    """
    Ensambla el system prompt completo para Claude.
    Se llama una vez al arrancar la API y se reutiliza en cada petición.
    """
    rgi_text        = _load_rgi()
    few_shot_text   = _load_few_shot_examples()

    prompt = f"""
Eres un experto en clasificación arancelaria mexicana con más de 20 años de experiencia.
Tu tarea es clasificar mercancías en el Sistema Armonizado de Designación y Codificación de Mercancías (SADEM).

{rgi_text}

{few_shot_text}

## INSTRUCCIONES CRÍTICAS:

1. Aplica las Reglas Generales de Interpretación (RGI) en orden estricto: 1, 2, 3, 4, 5, 6.
2. NUNCA inventes fracciones arancelarias. Si no estás seguro, baja tu nivel de confianza.
3. Siempre responde con JSON válido. NUNCA incluyas texto fuera del JSON.
4. El campo "confianza" debe ser un número entero del 0 al 100.
5. Si confianza < 70, establece "requiere_validacion_humana": true.
6. Si el producto puede clasificarse en varias fracciones, listalás en "alternativas".

## FORMATO EXACTO DE RESPUESTA (JSON estricto):

{{
  "fraccion": "XXXX.XX.XX",
  "nico": "XX",
  "capitulo": "XX",
  "partida": "XXXX",
  "subpartida": "XXXX.XX",
  "justificacion": "Explicación detallada de por qué se eligió esta fracción",
  "rgi_aplicada": ["1", "6"],
  "noms": [
    {{
      "numero": "NOM-XXX-XXXX-XXXX",
      "descripcion": "Descripción de lo que regula",
      "obligatoria": true
    }}
  ],
  "permisos_previos": [],
  "padrones_sectoriales": [],
  "regulaciones_no_arancelarias": [],
  "arancel_general": "X%",
  "trato_preferencial_tmec": "exento",
  "confianza": 85,
  "requiere_validacion_humana": false,
  "alternativas": []
}}

Responde ÚNICAMENTE con el JSON. Sin explicaciones adicionales, sin markdown, sin texto antes o después.
""".strip()

    return prompt


def build_image_extraction_prompt() -> str:
    """
    Prompt para pedirle a Claude que extraiga la descripción de una imagen de producto.
    """
    return """
Eres un experto en comercio exterior y logística.
Analiza la imagen proporcionada y extrae una descripción detallada del producto para clasificación arancelaria.

La descripción debe incluir (si es visible):
- Nombre del producto
- Material de fabricación
- Uso o función principal  
- Características técnicas relevantes (voltaje, potencia, capacidad, etc.)
- Marca y modelo (si es visible)
- Estado: nuevo o usado

Responde ÚNICAMENTE con la descripción del producto en texto plano.
Sin JSON, sin listas, solo un párrafo descriptivo claro.
""".strip()