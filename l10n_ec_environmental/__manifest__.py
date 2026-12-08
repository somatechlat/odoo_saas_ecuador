# -*- coding: utf-8 -*-
{
    "name": "Ecuador — MAATE (Ambiente y Agua)",
    "version": "18.0.1.0.0",
    "category": "Industries",
    "summary": "MAATE registro ambiental, uso de agua, huella de carbono, residuos",
    "description": """
MAATE — Ministerio del Ambiente, Agua y Transición Ecológica
=============================================================

Implementa las obligaciones ambientales:

1. Registro ambiental de actividades:
   - Clasificación de la actividad
   - Certificado de registro ambiental
   - Plan de manejo ambiental

2. Uso de agua (ANHA):
   - Registro de vertidos y efluentes
   - Calidad de agua
   - Monitoreo y reportes

3. Huella de carbono:
   - Cálculo de emisiones GEI (Alcance 1, 2, 3)
   - Reporte anual de huella de carbono
   - Plan de reducción

4. Gestión de residuos:
   - Manifiesto de residuos peligrosos
   - Registro de generadores
   - Plan de manejo de residuos

CRÍTICO para vertical agro/plantas medicinales (RUC 1713488185001).

Base legal: LOABRM, Reglamento de Gestión Ambiental,
Acuerdos Ministeriales MAATE.
""",
    "author": "Somatech.dev",
    "license": "LGPL-3",
    "depends": ["product", "stock", "mail", "l10n_ec_base"],
    "data": [
        "security/ir.model.access.csv",
        "data/environmental_data.xml",
        "data/environmental_cron.xml",
        "views/environmental_views.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
