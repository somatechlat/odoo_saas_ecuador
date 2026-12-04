# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0)

{
    "name": "Ecuador - Control de Calidad",
    "version": "18.0.1.0.0",
    "category": "Manufacturing/Quality",
    "summary": "Control de calidad para Ecuador - Ley Calidad Art. 31-40, ARCSA Res. 067",
    "description": """
Ecuador Quality Control Module
==============================

Control de calidad conforme a la normativa ecuatoriana:

* Ley del Sistema Ecuatoriano de Calidad Art. 31-40
* ARCSA Resolución 067 - BPM obligatorio
* NTE INEN ISO 9001 / ISO 22000

Funcionalidad incluida:

* **Puntos de control de calidad** (l10n_ec.quality.point): definen los
  productos/categorías y tipos de operación sobre los que aplican, el tipo
  de control (visual, medición, muestra, BPM, certificado) y los rangos
  mínimo/máximo de medición. El campo "Disparador" (recepción, entrega,
  inicio/fin de producción) es **declarativo**: documenta dónde debe
  ejecutarse el control. Este módulo no crea controles automáticos al
  confirmar transferencias u órdenes de producción; los controles se
  registran manualmente.
* **Controles de calidad** (l10n_ec.quality.check): referencia automática
  por secuencia (IC/&lt;año&gt;/…), estados aprobado/rechazado con motivo de
  rechazo obligatorio, auto-rechazo cuando la medición queda fuera del
  rango mínimo/máximo del punto de control, verificación BPM y norma INEN
  aplicable, y trazabilidad mediante chatter.
    """,
    "author": "Somatech.dev",
    "website": "https://github.com/somatechlat/odoo_saas_ecuador",
    "license": "LGPL-3",
    "depends": ["mrp", "stock", "mail"],
    "data": [
        "security/ir.model.access.csv",
        "data/quality_sequence.xml",
        "views/quality_views.xml",
    ],
    "installable": True,
    "application": False,
}
