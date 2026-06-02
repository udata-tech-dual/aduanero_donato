"""
Endpoint para captura de prospectos (leads).
Por ahora guarda en archivo JSON local.
Después se conectará a HubSpot.
"""

import json
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, HTTPException
from schemas.leads import LeadRequest, LeadResponse

logger = logging.getLogger(__name__)

router = APIRouter()

# Archivo donde se guardan los leads localmente
LEADS_FILE = Path("data/leads.json")

# URL de Calendly para agendar demo (cambiar por la real)
CALENDLY_URL = "https://calendly.com/aduanero-demo/30min"


def _load_leads() -> list:
    """Lee el archivo de leads. Si no existe, regresa lista vacía."""
    if not LEADS_FILE.exists():
        return []
    try:
        with open(LEADS_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError) as e:
        logger.error(f"Error leyendo leads.json: {e}")
        return []


def _save_leads(leads: list) -> None:
    """Guarda la lista de leads en el archivo JSON."""
    # Asegurarse de que la carpeta data exista
    LEADS_FILE.parent.mkdir(parents=True, exist_ok=True)
    try:
        with open(LEADS_FILE, "w", encoding="utf-8") as f:
            json.dump(leads, f, ensure_ascii=False, indent=2)
    except IOError as e:
        logger.error(f"Error guardando leads.json: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "codigo": "ERROR_INTERNO",
                "mensaje_usuario": "No se pudo guardar tu información. Contacta al equipo.",
                "mensaje_tecnico": f"Failed to write leads.json: {str(e)}"
            }
        )


@router.post(
    "/api/leads",
    response_model=LeadResponse,
    status_code=201,
    summary="Registrar prospecto",
    description="Guarda los datos de un prospecto interesado en Aduanero."
)
async def create_lead(lead_data: LeadRequest) -> LeadResponse:
    """
    Recibe los datos del formulario de contacto,
    les asigna un ID único y los guarda en leads.json.

    NOTA: Aquí eventualmente va la integración con HubSpot.
    """
    # Generar ID único para este lead
    lead_id = str(uuid.uuid4())
    timestamp = datetime.now(timezone.utc).isoformat()

    # Construir el objeto a guardar
    # IMPORTANTE: No logueamos datos personales, solo el ID y la empresa
    lead_record = {
        "lead_id": lead_id,
        "timestamp": timestamp,
        "nombre": lead_data.nombre,
        "empresa": lead_data.empresa,
        "email": lead_data.email,
        "telefono": lead_data.telefono,
        "rol": lead_data.rol,
        "operaciones_mensuales": lead_data.operaciones_mensuales,
        "interes": lead_data.interes,
        "origen": lead_data.origen,
    }

    # Cargar leads existentes, agregar el nuevo y guardar
    leads = _load_leads()
    leads.append(lead_record)
    _save_leads(leads)

    # Log sin datos personales sensibles
    logger.info(
        f"Nuevo lead registrado | lead_id={lead_id} | "
        f"empresa={lead_data.empresa} | origen={lead_data.origen}"
    )

    # TODO: Aquí va la llamada a HubSpot cuando esté disponible:
    # await hubspot_client.create_contact(lead_record)

    return LeadResponse(
        success=True,
        lead_id=lead_id,
        mensaje=(
            f"¡Gracias {lead_data.nombre}! Hemos registrado tu interés. "
            "Te contactaremos pronto para mostrarte Aduanero en acción."
        ),
        calendly_url=CALENDLY_URL
    )