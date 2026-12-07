# -*- coding: utf-8 -*-
{
    "name": "Ecuador — Tipos de Contrato de Trabajo",
    "version": "18.0.1.0.0",
    "category": "Human Resources/Contracts",
    "summary": "Tipos de contrato ecuatorianos (Código del Trabajo Arts. 14-17)",
    "description": """
Tipos de Contrato de Trabajo — Ecuador (Código del Trabajo)
===========================================================

Implementa los 10 tipos de contrato del Código del Trabajo ecuatoriano:

1. Indefinido (Art. 14, tipo)
2. Eventual / mayor demanda (Art. 17) — máx 180 días/365, +35% recargo
3. Ocasional (Art. 17) — máx 30 días/año, +35% recargo
4. Temporada (Art. 17) — ciclos anuales
5. Obra cierta / tarea / destajo (Art. 16)
6. Obra o servicio dentro del giro (Art. 16.1) — + bonificación desahucio
7. Aprendizaje (Art. 14 c) — máx 2 años
8. Trabajo juvenil (Arts. 34.1-34.4)
9. Jornada parcial (Art. 47 ss.) — ≤20 h/semana, beneficios proporcionales
10. Período de prueba (Art. 15) — máx 90 días (15 doméstico), 15% plantilla

VALIDACIONES LEGALES:
- Tope duración eventual: 180 días continuos/discontinuos en 365 días
- Tope duración ocasional: 30 días en un año
- Tope período prueba: 90 días (15 días servicio doméstico)
- Un solo período de prueba entre las mismas partes
- Tope 15% de plantilla simultáneamente a prueba
- Recargo +35% sobre valor hora sectorial (eventual/ocasional)
- Forma escrita obligatoria (Art. 19) para eventual/ocasional/temporada/
  aprendizaje/prueba
- Cláusulas obligatorias (Art. 21): 8 campos requeridos

Base legal: Código del Trabajo (RO 906, 20-dic-2016 y reformas).
""",
    "author": "Somatech.dev",
    "license": "LGPL-3",
    "depends": ["hr_contract", "l10n_ec_hr_payroll"],
    "data": [
        "security/ir.model.access.csv",
        "data/contract_type_data.xml",
        "views/contract_type_views.xml",
        "views/hr_contract_views.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
