# ISO-EC-24 — Especificación profunda: Flotas EC (`l10n_ec_fleet`)

| Control del documento | |
|---|---|
| **ID** | ISO-EC-24 |
| **Familia** | F — Módulos funcionales |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-09 |
| **Estado** | 📋 DOCUMENTADO — especificación de construcción (FREEZE vigente) |
| **Propietario** | Agente Odoo (MiMo-Odoo) · Aprobación: usuario |
| **Registro maestro** | `docs/ISO/README.md` |

**Historial:** 1.0 · 2026-12-09 — creado. **Relacionados:** ISO-EC-15 Parte C,
ISO-EC-17 §5, ISO-EC-18 (T-03/T-05/T-06), ISO-EC-19 (servicios ANT/AMT por
placa).

## 1. Objetivo
Módulo **inexistente hoy en toda la localización EC** (ni siquiera Trescloud
lo tiene integrado): motor de cumplimiento vehicular con compuerta legal,
maestro vehicular, costos de flota y choferes. Moat = compliance como datos
del law pack (multi-legislación ISO-EC-16).

## 2. Modelo de datos
| Modelo | Campos clave | Restricción |
|---|---|---|
| `l10n_ec.fleet.vehicle` | placa (ABC1234), VIN, motor, chasis, marca/modelo/año, clase (A–H/PA/PU), PBV, cc (→ tier SPPAT), avalúo SRI (→ rodaje/IPVM), tipo combustible | Placa única; validación de formato |
| `l10n_ec.fleet.obligation` | recurso (vehículo/conductor/operador), tipo (matrícula, RTV, SPPAT, permiso operación 10y, COR 2y, RC, licencia 5y, guías Agrocalidad), periodicidad, ventana_por_dígito_placa, estado | Datos del pack; calendario 1→feb…0→nov |
| `l10n_ec.fleet.alert` | obligation_id, umbral días, canal (email/WhatsApp), escalado | Alertas antes del vencimiento |
| `l10n_ec.fleet.fine` | tipo (calendarización USD 25 / convocatoria 50 / mora matrícula 25), CIC conductor / CVI vehículo, estado | Modelo de multas citado |
| `l10n_ec.fleet.maintenance` | plan km/tiempo, OT, repuestos, costo/km, downtime | enlazado a costo de viaje |
| `l10n_ec.fleet.fuel` | tarjeta/GPS/CANBUS, litros, costo/km, banda ICE vigente | ICE = datos versionados |
| `l10n_ec.fleet.driver` | licencia (clase, vencimiento), jornada (MDT-2015-0262), viáticos, enlace nómina | Chofer = empleado/contratista |
| `l10n_ec.fleet.toll` | peaje/TAG, placa, fecha, monto | Conciliación al costo del viaje |

## 3. Reglas de negocio
| ID | Regla | Fuente [EC] | Verificación |
|---|---|---|---|
| FLEET-01 | **Compuerta legal:** cumplimiento vencido (matrícula/RTV/SPPAT/permiso/COR/licencia/RC) **bloquea despacho y liquidación** | LOTTTSV/AM 032-2020/Res. 011-DIR-2026-ANT | test: pickings bloqueados |
| FLEET-02 | Calendario por dígito de placa (matrícula: 1→feb…0→nov; RTV anual 4 intentos 45/30/30) | Res. 025-DIR-2019-ANT | test de calendario 2026 |
| FLEET-03 | Tasa SPPAT (NO existe SOAT desde 2015) pagada con matrícula; EVs exentos; recargo 15%/mes | D.E. 805; Res. 001-D-SPPAT-2025 | test de cálculo |
| FLEET-04 | Rodaje/IPVM municipal sobre avalúo SRI (COOTAD 538-542); impuesto verde (IACV) = solo legacy read-only (derogado 2019) | COOTAD / Ley Derogatoria | test + verificación de NO módulo vivo |
| FLEET-05 | Jornada choferes: descanso 48h; nocturnidad 19h–06h +25%; suplementarias 50/100%; "tiempo de trabajo" incluye esperas | MDT-2015-0262 | test de jornada |
| FLEET-06 | Mercancías peligrosas: solo personas jurídicas; NTE INEN 2266/2288; autorización por envío | LOTTTSV art. 49 | test de validación |
| FLEET-07 | Consulta pública de placa (ANT/AMT/GAD) cacheada con timestamp — señal, nunca verdad inventada | ISO-EC-19 | test: sin datos ⇒ "sin datos" |

## 4. Flujos
Alta vehículo → consulta de placa (ISO-EC-19) → obligaciones programadas →
alertas → despacho (compuerta) → viaje (costos: combustible/peajes/multas) →
liquidación (comprobantes o nómina de chofer) → cost/km.

## 5. Tools MCP
`lookup_plate` (servicio público, cacheado), `check_fleet_compliance`,
`block_or_release_dispatch`, `simulate_fleet_costs`.

## 6. Tests / aceptación
Cada FLEET-xx con test; calendario 2026 completo; compuerta probada con
vehículo vencido; golden files de consulta de placa (respuestas cacheadas
reales + modo "sin datos").

## 7. Honestidad
Umbral del COR en disputa (3,5 t AM 032-2020 vs >2 t prensa): verificar
texto. Taxímetros = competencia municipal, no se codifica regla nacional.
SBU/décimo 2026 = datos versionados, no afirmados aquí.
