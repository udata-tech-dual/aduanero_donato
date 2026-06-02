"""
Tests básicos de la API con pytest.
Correr con: pytest tests/test_api.py -v
"""

import pytest
from fastapi.testclient import TestClient

# Importar la app — dotenv se carga dentro de main.py
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from main import app

client = TestClient(app)


# ── TESTS DE HEALTH ───────────────────────────────────────────────────────────

def test_health_endpoint_responde():
    """El endpoint /api/health debe responder con status 200."""
    response = client.get("/api/health")
    assert response.status_code == 200


def test_health_tiene_campos_requeridos():
    """La respuesta de health debe tener todos los campos esperados."""
    response = client.get("/api/health")
    data = response.json()
    assert "estado" in data
    assert "llm_estado" in data
    assert "version" in data


# ── TESTS DE LA PÁGINA DE BIENVENIDA ─────────────────────────────────────────

def test_root_responde_html():
    """La ruta raíz debe devolver HTML."""
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]


# ── TESTS DE CLASSIFY ─────────────────────────────────────────────────────────

def test_classify_sin_descripcion_da_error():
    """Sin el campo 'descripcion', debe dar error 422."""
    response = client.post("/api/classify", json={})
    assert response.status_code == 422


def test_classify_descripcion_muy_corta_da_error():
    """Una descripción de solo 1 palabra debe dar error 422."""
    response = client.post("/api/classify", json={"descripcion": "laptop"})
    assert response.status_code == 422


def test_classify_descripcion_muy_larga_da_error():
    """Una descripción de más de 2000 caracteres debe dar error 422."""
    descripcion_larga = "a" * 2001
    response = client.post("/api/classify", json={"descripcion": descripcion_larga})
    assert response.status_code == 422


# ── TESTS DE LEADS ────────────────────────────────────────────────────────────

def test_lead_campos_obligatorios_faltantes():
    """Sin campos obligatorios, debe dar error 422."""
    response = client.post("/api/leads", json={"nombre": "Juan"})
    assert response.status_code == 422


def test_lead_email_invalido():
    """Un email con formato incorrecto debe dar error 422."""
    response = client.post("/api/leads", json={
        "nombre": "Juan Pérez",
        "empresa": "ACME SA",
        "email": "esto-no-es-un-email",
        "rol": "importador",
        "interes": "demo"
    })
    assert response.status_code == 422


def test_lead_completo_exitoso():
    """Un lead con todos los campos válidos debe guardarse correctamente."""
    response = client.post("/api/leads", json={
        "nombre": "María García",
        "empresa": "Importaciones MG SA de CV",
        "email": "maria@importacionesmg.mx",
        "telefono": "+52 55 1234 5678",
        "rol": "importador",
        "operaciones_mensuales": 50,
        "interes": "clasificacion_automatica",
        "origen": "test_automatico"
    })
    assert response.status_code == 201
    data = response.json()
    assert data["success"] is True
    assert "lead_id" in data
    assert "calendly_url" in data