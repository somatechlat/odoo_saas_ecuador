# ISO-EC-21 — Especificación profunda: Banca EC (`l10n_ec_bank_pay` / `_collect` / `_stmt`)

| Control del documento | |
|---|---|
| **ID** | ISO-EC-21 |
| **Familia** | F — Módulos funcionales |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-09 |
| **Estado** | 📋 DOCUMENTADO — especificación de construcción (FREEZE vigente) |
| **Propietario** | Agente Odoo (MiMo-Odoo) · Aprobación: usuario |
| **Registro maestro** | `docs/ISO/README.md` |

**Historial:** 1.0 · 2026-12-09 — creado. **Relacionados:** ISO-EC-14 §2
(brechas B-01…B-12), ISO-EC-17 §2, ISO-EC-18, ISO-EC-19 (servicios bancarios).

## 1. Objetivo
Reemplazar los 10 generadores hipótesis (`l10n_ec_bank_transfer/file_formats`)
por un **motor parametrizado** con perfiles por banco **certificados**, más
cobranzas, respuestas de banco y conciliación de estados de cuenta.
**Regla de oro:** ningún layout se declara productivo sin certificación del
banco (estado `hypothesis → sample → certified` con evidencia archivada).

## 2. Modelo de datos
| Modelo | Campos clave | Restricción |
|---|---|---|
| `l10n_ec.bank.profile` | bank_id (IFI: BG=0017, Pich=0010, Int=0032, BGR=0042, Pac=0030), layout_family (CM_SHORT/PA, BENEFICIARIO, PACIFIC.BCP, .biz), grammar (TAB/fixed 160/174), amount_decimals=2 implícitos | Perfiles = DATOS versionados |
| `l10n_ec.bank.layout.version` | profile_id, spec_ref, certification_state, sample_file, bank_approval_ref, fecha | Sin `certified` ⇒ export bloqueado con error ruidoso |
| `l10n_ec.bank.payout.batch` | tipo (nómina/proveedores/terceros), archivo generado, control de totales, hash, estado (generado→enviado→cerrado) | Enlazado a `account.payment`/moves/nómina |
| `l10n_ec.bank.payout.line` | beneficiario, ID (C/R/P), cuenta, monto (entero, decimales implícitos), referencia, CTA/CHQ/EFE | Validación de formato por perfil |
| `l10n_ec.bank.retention.line` (BGR `RE`) | retención por línea de pago | Pago+retención en un solo archivo |
| `l10n_ec.bank.collect.mandate` | cliente, cuenta débito, firma/marca, estado (SEPS template) | Mandato firmado requerido para débito |
| `l10n_ec.bank.return.file` | archivo de respuesta, línea→línea aceptado/rechazado, motivo, re-trabajo | Cierre automático del batch |
| `l10n_ec.bank.statement.import` | parser (Excel por banco / MT940), líneas, match_id (factura/pago), diferencia | Conciliación automática + cola de diferencias |

## 3. Reglas de negocio
| ID | Regla | Verificación |
|---|---|---|
| BANK-01 | 1 motor CM SHORT/PA parametrizado cubre Pichincha, Guayaquil, Internacional, BGR, Produbanco (gramática compartida TAB/fija; IFI, C/R/P, CTA/CHQ/EFE, montos decimales implícitos) | golden-file por banco (salida vs archivo real) |
| BANK-02 | Especiales por banco: Guayaquil `BENEFICIARIO_AAAAMMDD_NN.TXT` (20 campos) + guía de nómina; Pacífico `PACIFIC.BCP`; Bolivariano `.biz`; BGR CM SHORT/FULL con `RE` | golden-file por especial |
| BANK-03 | Cobranzas: Pichincha `CO` (base imponible, cuentas virtuales); Guayaquil "Solicitudes de Débito" masivas; registro de mandatos firmados | test de generación + validación de mandato |
| BANK-04 | Respuestas del banco procesan cierre automático por línea (aceptado/rechazado) con re-trabajo de rechazados | test: batch con 2 rechazos → cola de re-trabajo |
| BANK-05 | Estados de cuenta: parsers Excel por banco + MT940 (Pacífico/Produbanco/Citibank) con auto-match | test round-trip con archivo de muestra |
| BANK-06 | Lotificación desacoplada de nómina (puro AP instalable); pago+retención juntos cuando el banco lo soporta | test de instalación aislada |
| BANK-07 | Certificación por versión de layout: sin `certified`, el export falla **ruidosamente** (nunca silencioso) | test de bloqueo |

## 4. Flujos
Payout: selección de docs → batch → perfil banco → generación → hash/totales →
envío (manual/portal/API si existe — ISO-EC-19) → respuesta → cierre.
Cobranza: mandatos → archivo de solicitud → débito → respuesta → aplicación.
Cuenta: import → parse → match → diferencias a revisión.

## 5. Tools MCP
`generate_payout_file`, `import_bank_statement`, `get_batch_status`
(idempotentes; `client_ref` obligatorio).

## 6. Tests / aceptación
Golden files reales por banco (capturados de operación); round-trip parse;
0 diferencias de totales; NFR-05 en generación de archivos grandes (≥50k
líneas sin degradación p95). **Convenios por banco (G-1 ISO-EC-14)** requeridos
para certificación: bloqueante del despliegue productivo.

## 7. Honestidad
Los 10 layouts actuales son **hipótesis** (`TODO: validate against bank spec`);
esta especificación los reemplaza. Hasta certificación, los archivos son
**muestra**, jamás productivos. MT940 solo donde el banco lo contrata.
