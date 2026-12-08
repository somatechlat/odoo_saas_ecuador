# -*- coding: utf-8 -*-
{
    "name": "Ecuador — Superintendencia de Compañías (SCVS)",
    "version": "18.0.1.0.0",
    "category": "Accounting/Localization",
    "summary": "Anexo estados financieros, auditoría externa, informe gestión (SCVS)",
    "description": """
Superintendencia de Compañías, Valores y Seguros (SCVS) — Ecuador
=================================================================

Implementa las obligaciones ante la SCVS (Ley de Compañías Arts. 20, 23,
318-324 + Reglamento de Información Anual):

1. Anexo de estados financieros (detalle de cuentas)
2. Informe de gestión (Art. 20.a)
3. Nómina de administradores/beneficiarios efectivos
4. Informe de auditoría externa (Arts. 318-324):
   - Contratación hasta 90 días antes del cierre (a más tardar 90 días antes)
   - Notificación a SCVS ≤30 días
   - Presentación del informe
5. Informe de comisario
6. Declaración del representante legal
7. Calendario de obligaciones SCVS (plazo 30 abril)

Base legal: Ley de Compañías, Reglamento de Información Anual SCVS.
""",
    "author": "Somatech.dev",
    "license": "LGPL-3",
    "depends": ["account", "l10n_ec_base"],
    "data": [
        "security/ir.model.access.csv",
        "data/company_financial_data.xml",
        "views/company_financial_views.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
