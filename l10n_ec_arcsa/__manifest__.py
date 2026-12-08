# -*- coding: utf-8 -*-
{
    "name": "Ecuador — ARCSA (Registro Sanitario)",
    "version": "18.0.1.0.0",
    "category": "Industries",
    "summary": "ARCSA expediente registro sanitario, licencias, notificaciones",
    "description": """
ARCSA — Agencia de Regulación, Control y Vigilancia Sanitaria
=============================================================

Implementa el expediente de registro sanitario:

1. Expediente de registro sanitario:
   - Titular del registro
   - Producto registrado
   - Resolución ARCSA
   - Fechas de vigencia y renovación
   - Alertas de vencimiento

2. Licencia de funcionamiento de establecimientos
   - Almacén, procesamiento, distribución

3. Notificación sanitaria (cosméticos)
   - Régimen de notificación

CRÍTICO para vertical plantas medicinales (RUC 1713488185001).

Base legal: Reglamento Técnico ARCSA, Ley Orgánica de Salud.
""",
    "author": "Somatech.dev",
    "license": "LGPL-3",
    "depends": ["product", "stock", "mail", "l10n_ec_base"],
    "data": [
        "security/ir.model.access.csv",
        "data/arcsa_data.xml",
        "data/arcsa_cron.xml",
        "views/arcsa_views.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
