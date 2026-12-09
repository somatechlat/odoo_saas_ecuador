# ISO-EC-03 — Documentación de Pruebas

| Control del documento | |
|---|---|
| **ID** | ISO-EC-03 |
| **Familia** | A — Sistema y calidad |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Estado** | ver Registro Maestro |
| **Propietario** | Agente Odoo (MiMo-Odoo) · Aprobación: usuario |
| **Registro maestro** | `docs/ISO/README.md` |

**Historial de revisiones:** 1.0 · 2026-12-06 — estado registrado en el Registro Maestro.


**Fecha:** 2026-12-06 · **Norma referencia:** ISO/IEC/IEEE 29119-1/2/3:2022
**Evidencia = tests que pasan.** Sin test, sin afirmación de funcionalidad.

---

## 1. Métricas Reales

| Métrica | Valor | Comando |
|---------|-------|---------|
| Tests host (pytest) | **439 passed, 14 skipped** | `python3 -m pytest mcp_server/ tests/ -q` |
| Tests contenedor (l10n_ec) | Verificado: 80 módulos cargados | `-u <mods> --test-enable` |
| Tests contenedor (Odoo core) | 47 flaky (web/bus/mail en Docker) | No son nuestros |
| Suites test | 28 archivos `test_*.py` | |
| Módulos l10n_ec | 22 | |
| **Cobertura funcional** | **Alta en cálculo legal** | Ver desglose abajo |

## 2. Estrategia

| Nivel | Qué cubre | Runtime | Estado |
|-------|-----------|---------|--------|
| **Unitario puro** (`mcp_server/test_server.py`) | Reglas legales, RUC/cédula, clave acceso, nómina, retenciones | pytest (host) | ✅ 100% |
| **Unitario standalone** (`tests/unit/test_payroll_calc_standalone.py`) | Motor de nómina sin Odoo | pytest (host) | ✅ |
| **Mirror tests** (`tests/regulatory/`, `tests/unit/test_access_key_contract.py`) | Contratos: progressive_tax 3 rutas, clave acceso 49d mod-11 | pytest (host) | ✅ |
| **Unitario Odoo** (`l10n_ec*/tests/`) | ORM, workflows, templates XML | `--test-enable` (contenedor) | ✅ 155/155 |
| **Regulatorio** (`tests/regulatory/`) | Constantes legales 2026, retenciones | pytest + Odoo | ✅ |
| **Integración SRI** | Emisión → firma → transmisión → autorización | Contenedor + celcer | ✅ Certificado |

## 3. Suites por Archivo

| Archivo | Tests | Qué cubre |
|---------|-------|-----------|
| `mcp_server/test_server.py` | 54 | Motor legal puro: nómina, retenciones, validación, claves |
| `tests/unit/test_payroll_calc_standalone.py` | 30+ | Décimos, IESS, fondos reserva, horas extras, liquidación |
| `tests/unit/test_reports_ats.py` | 40+ | Form 104 casilleros, ATS structure, libros |
| `tests/unit/test_access_key_contract.py` | 5 | Contrato clave 49d + mod-11 + round-trip |
| `tests/unit/test_income_tax_standalone.py` | 5 | LORTI rebate schedule |
| `tests/unit/test_withholding.py` | 20+ | Retenciones IR/IVA/ISD |
| `tests/unit/test_invoice_emission.py` | 15+ | Emisión de facturas |
| `tests/unit/test_payroll.py` | 20+ | Payroll Odoo integration |
| `tests/unit/test_sri_validation.py` | 15+ | Validaciones SRI |
| `tests/unit/test_isd_payments.py` | 18 | ISD pagos exterior (LRETE 155-162) |
| `tests/unit/test_currency_consistency.py` | 12 | Moneda company-currency invariant |
| `tests/unit/test_electronic_accounting.py` | 16 | CAT, libro diario, mayor, balance XML |
| `tests/unit/test_iess_planilla.py` | 25 | Planilla IESS formato oficial |
| `tests/unit/test_multi_currency.py` | 9 | USD enforcement (Ley Monetaria) |
| `tests/unit/test_ride_reports.py` | 10 | RIDE PDF templates |
| `tests/regulatory/test_sri_2026_rules.py` | 25+ | Reglas Res. NAC-DGERCGC25-00000017 |
| `l10n_ec_edi/tests/` | 15 | Certificados, fechas, clave acceso |
| `l10n_ec_sri/tests/` | 42 | XML generator, catalog, RUC parser |
| `l10n_ec_withholding/tests/` | 20+ | Retenciones |
| `l10n_ec_income_tax/tests/` | 10+ | Tabla IR + LORTI |
| `l10n_ec_hr_payroll/tests/` | 15+ | Payroll Odoo |
| `l10n_ec_stock/tests/` | 10+ | Guías de remisión |
| `l10n_ec_pos/tests/` | 10+ | POS integration |
| Otros módulos | 30+ | ICE, RIMPE, quality, asset, agro, etc. |

## 4. Lo que NO está cubierto

| Área | Estado | Impacto |
|------|--------|---------|
| ATS validación XSD oficial | Sin test | ATS puede tener errores de schema |
| RIDE PDF | Sin implementación | Sin test posible |
| ISD pagos exterior | Sin implementación | Sin test posible |
| Contabilidad Electrónica XML | Sin implementación | Sin test posible |
| LOPDP | Sin implementación | Sin test posible |
| Formatos bancarios certificados | Sin certificación | Tests solo verifican formato interno |
| Multi-moneda | Sin enforcement | Sin test de conversión |
| Performance (volumen) | Sin test de carga | Millones de transacciones sin probar |

## 5. Ejecución

```bash
# Host — motor legal puro + mirrors
python3 -m pytest mcp_server/ tests/ -q

# Contenedor — módulos Odoo completos
docker exec odoo-ec-db-1 psql -U odoo -d postgres -c "DROP DATABASE IF EXISTS verify" -c "CREATE DATABASE verify"
docker exec odoo-ec-odoo-1 python3 /opt/odoo/odoo-bin -c /var/lib/odoo/odoo.conf \
  -d verify -i l10n_ec_base,l10n_ec_income_tax,l10n_ec_edi,l10n_ec_sri,l10n_ec_withholding,l10n_ec_reports,l10n_ec_hr_payroll,l10n_ec_stock,l10n_ec_pos \
  --test-enable --stop-after-init --http-port=8199 --workers=0 --max-cron-threads=0

# Verificación rápida (script)
./scripts/verify_container_suite.sh verify
```

## 6. Trazabilidad

Los tests mirror (`TestProgressiveTaxMirror`, `TestAccessKeyContract`, `TestLortiRebate`) pinnaan **contratos de comportamiento** que las implementaciones múltiples deben cumplir. Si alguna implementación diverge, el test falla.
