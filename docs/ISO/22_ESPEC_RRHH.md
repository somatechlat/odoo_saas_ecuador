# ISO-EC-22 — Especificación profunda: RRHH EC (`l10n_ec_hr_payroll` + `l10n_ec_hr_talent` + SST)

| Control del documento | |
|---|---|
| **ID** | ISO-EC-22 |
| **Familia** | F — Módulos funcionales |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-09 |
| **Estado** | 📋 DOCUMENTADO — especificación de construcción (FREEZE vigente) |
| **Propietario** | Agente Odoo (MiMo-Odoo) · Aprobación: usuario |
| **Registro maestro** | `docs/ISO/README.md` |

**Historial:** 1.0 · 2026-12-09 — creado. **Relacionados:** ISO-EC-15 Parte A
(benchmark), ISO-EC-17 §3, ISO-EC-18, ISO-EC-19 (SUT/IESS).

## 1. Objetivo
Nómina + talento + SST **en una sola base** (la queja #1 del mercado: hoy se
obliga a elegir entre suites de nómina y suites de talento). Copiar y superar
a Nómina360/TEA/Sinergy (ISO-EC-15 A). Base existente fuerte: 14 módulos de
nómina legal (IESS, décimos, fondos, utilidades, IR/F107/RDEP, préstamos).

## 2. Modelo de datos
| Modelo | Campos clave | Restricción |
|---|---|---|
| `l10n_ec.hr.attendance.device` | marca/modelo (cualquiera: huella/face/palm/RFID/QR-cédula), protocolo, estado | Device-agnostic (nadie más lo es) |
| `l10n_ec.hr.attendance.raw` | punch crudo, device_id, GPS/geocerca, sincronización offline | **Inmutable** (medición jamás reescrita NFR-04) |
| `l10n_ec.hr.work.shift` | turno, jornada (8h/40sem; régimen eficiente 10h×5 MDT-2026-059), autorización inspector para excesos | Clasificación automática |
| `l10n_ec.hr.retroactive` | período reabierto, reliquidación, diferencia, asiento, auditoría | "Prueba de fuego" del mercado |
| `l10n_ec.hr.liquidacion` | causal (13 del CT art. 173), rubros, SUT registration | Calculadora certificable |
| `l10n_ec.hr.pedval` | cuestionario 58 ítems, resultado, plan de acción, registro SUT, vigencia 12 meses | SST ≥10 trabajadores |
| `l10n_ec.hr.training.registry` | horas/año (40h ley), temas, evidencia | Reporte igualdad salarial anual |
| `l10n_ec.hr.filing` | tipo (Salarios en Línea, avisos IESS, Cargas Batch, RDEP/F107, teletrabajo), ventana (por 9° dígito RUC), archivo generado, acuse | Cuadre obligatorio antes de presentar |

## 3. Reglas de negocio
| ID | Regla | Fuente [EC] | Verificación |
|---|---|---|---|
| HR-01 | Auto-clasificación de horas: ordinarias / suplementarias +50% (hasta 24h) / extraordinarias +100% / nocturnas 19h–06h +25% | CT 47/49/55; MDT-2026-059 | test por matriz de turnos |
| HR-02 | Descanso semanal 48h; jornada transporte especial (conducción suma 8h; esperas = tiempo de trabajo) | CT; MDT-2015-0262 | test de chofer |
| HR-03 | Retroactivos: reapertura de período → reliquidación → orden de diferencia → auditoría completa; sin tocar períodos cerrados sin bitácora | benchmark ISO-EC-15 A | test end-to-end de reliquidación |
| HR-04 | Finiquitos masivos, 13 causales, cuadre IESS/décimos/utilidades | CT art. 173 | test por causal |
| HR-05 | Archivos legales nativos con cuadre: Sistema de Salarios CSV (ventanas por 9° dígito), avisos IESS + Cargas Batch, RDEP XML/F107, registro de teletrabajo, formato de inspección MDT | SUT/IESS/SRI | test de formato + cuadre |
| HR-06 | SST: PEDVAL (12 meses), Comité SST, programa de drogas, igualdad salarial + 40h/año | AM MDT-2025-102/186 `[VERIFY]` | test de vigencias y alertas |
| HR-07 | Portal del empleado + flujos WhatsApp (boletas, permisos, aprobaciones) | white space | test de flujo |
| HR-08 | Expediente digital LOPDP (consentimiento, export garantizada de datos) | LOPDP | test de exportación |

## 4. Flujos
Asistencia: punch → raw → clasificación → validación → nómina. Retroactivo:
solicitud → reapertura → reliquidación → diferencia → cierre con bitácora.
Filing: datos → cuadre → archivo → acuse → archivado 7 años.

## 5. Tools MCP
`calculate_payslip`, `generate_filing`, `scan_payroll_anomalies` (IA-06:
alerta, jamás recalcula en silencio), `export_employee_data` (LOPDP).

## 6. Tests / aceptación
Cada HR-xx con test; matrices de turno (diurna/nocturna/fines de semana/
feriados); golden files de filings contra formatos oficiales; suite verde
Docker. **Datos de prueba:** CANNACHAIN S.A.S. (RUC 1793125212001) con
credenciales de Ministerio del Trabajo disponibles (ISO-EC-19 §test) para
ensayos reales de presentación en pruebas.

## 7. Honestidad
Montos SBU/décimo cuarto = datos versionados por año (tabla con vigencia,
nunca hardcode). Umbrales y ventanas verificados de fuentes SUT/IESS antes
de codificar `[VERIFY]`. Sin stubs: cada filing genera el archivo real o
falla ruidosamente.
