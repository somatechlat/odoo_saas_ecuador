# -*- coding: utf-8 -*-
{
    "name": "Ecuador — MAGAP (Registro Agrícola)",
    "version": "18.0.1.0.0",
    "category": "Industries",
    "summary": "MAGAP registro, certificados fitosanitarios, BPA, trazabilidad",
    "description": """
MAGAP — Ministerio de Agricultura, Ganadería, Acuacultura y Pesca
=================================================================

Implementa las obligaciones ante el MAGAP:

1. Registro de productores agrícolas:
   - RUC + actividad agrícola
   - Predios registrados
   - Cultivos declarados

2. Certificados fitosanitarios (exportación):
   - Solicitud y emisión
   - Vigencia y renovación
   - Inspección previa

3. Buenas Prácticas Agrícolas (BPA):
   - Protocolo de implementación
   - Auditoría de certificación
   - Vigencia del certificado

4. Trazabilidad de productos agrícolas:
   - Lote de producción
   - Cadena de custodia
   - Registro de aplicaciones (fitosanitarios)

CRÍTICO para vertical agro/plantas medicinales (RUC 1713488185001).

Base legal: Reglamento MAGAP, Ley de Defensa Sanitaria Vegetal,
Acuerdo Ministerial BPA.
""",
    "author": "Somatech.dev",
    "license": "LGPL-3",
    "depends": ["product", "stock", "mail", "l10n_ec_base"],
    "data": [
        "security/ir.model.access.csv",
        "data/magap_data.xml",
        "data/magap_cron.xml",
        "views/magap_views.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
