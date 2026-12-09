# ISO-EC-20 — Especificación profunda: Núcleo Fiscal EC (`l10n_ec_edi` / `l10n_ec_sri`)

| Control del documento | |
|---|---|
| **ID** | ISO-EC-20 |
| **Familia** | F — Módulos funcionales |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-09 |
| **Estado** |  DOCUMENTADO — especificación de construcción (FREEZE vigente) |
| **Propietario** | Agente Odoo (MiMo-Odoo) · Aprobación: usuario |
| **Registro maestro** | `docs/ISO/README.md` |

**Historial:** 1.0 · 2026-12-09 — creado (serie 20: especificaciones por
módulo independientes; entrada RFP-EC-001).
**Relacionados:** ISO-EC-14 §3.1 (piso legal 2026), ISO-EC-15 C.2 (transporte),
ISO-EC-17 §1, ISO-EC-18, BM-L10N T-01…T-04.

## 1. Objetivo y alcance
Motor fiscal SRI completo y en tiempo real: emisión, recepción, anulación y
archivo de comprobantes electrónicos (01 factura, 03 liquidación, 06 guía,
07 retención, 08/09 notas), facturación de transporte 2026 y puente al libro
contable. **Fuera de alcance:** nuevos tipos de documento no listados.

## 2. Modelo de datos (extensiones)
| Modelo | Campos clave | Restricción |
|---|---|---|
| `l10n_ec.sri.transmission.log` | document_id, clave_acceso, ambiente, intento, request/response XML, estado, timestamp | Append-only; jamás reescrito (NFR-04) |
| (estado en `account.move` / retención) | `l10n_ec_sri_state`: borrador→transmitido→autorizado→anulado (máquina §3 FISC-03) | Transiciones validadas; sin salidas ilegales |
| `l10n_ec.sri.xml.archive` | xml (emisor+receptor), hash encadenado, fecha_retención (7 años), storage_ref | Cadena de integridad verificable |
| `l10n_ec.sri.inbound.comprobante` | xml recibido, emisor, validación, match_id (compra), estado ATS | Auto-match explícito, ambigüedad = revisión humana |
| transporte (`account.move` + picking) | `l10n_ec_placa` (ABC1234, números 3 dígitos zero-pad), `l10n_ec_socio_operadora`, `codigoAuxiliar` (H492001/H492002) | Validación de formato al validar el XML |
| `l10n_ec.sri.provider.registry` | ruc_proveedor, catastro_state, fecha_registro | RUC proveedor en todo XML (Res. 26-00000027) |

## 3. Reglas de negocio (ID · requisito · verificación)
| ID | Regla | Fuente [EC] | Verificación |
|---|---|---|---|
| FISC-01 | Transmisión sincrónica al emitir (<60 s); fecha de emisión = fecha corriente (sin retrofechar); cola de reintentos con catálogo de errores | Res. 25-00000014/17 `[VERIFY]` | test: emisión → autorización misma sesión; rechazo de fecha pasada |
| FISC-02 | RUC del proveedor (catastro) incluido en cada XML; estado de catastro registrado | Res. 26-00000027 | test XML contiene campo; alerta si catastro inactivo |
| FISC-03 | Máquina de estados de anulación: 01/03/06 en línea; 07/08/09 con aceptación de contraparte (5 días hábiles; silencio = rechazo); consumidor final no anulable; corte día 7 del mes siguiente (después solo NC) | SRI Res. anulaciones `[VERIFY]` | tests por tipo: cada transición legal/ilegal |
| FISC-04 | Archivo XML legal 7 años emisor+receptor, hash encadenado | LRTI/contabilidad `[VERIFY]` | test: cadena íntegra; detección de alteración |
| FISC-05 | Comprobantes recibidos: descarga masiva, validación, auto-match contra compras, cruce ATS | SRI | test: XML recibido → move de compra vinculado |
| FISC-06 | Facturación transporte: tag `<placa>` obligatorio; socio→operadora dos niveles (CIIU H49220101/H49220102/H49220501/H49230101/H49230501), IVA 0% (LRTI 56.1), retención 1% IR por escenario (unidades propias → retiene cliente), `codigoAuxiliar` H492001/02; costos deducibles solo con comprobantes de operadora | Res. 26-00000024/28 | tests por escenario + validación de deducibilidad |
| FISC-07 | RIDE: PDF con QR + clave de 49 dígitos | SRI | test render |
| FISC-08 | Catálogo de errores SRI → acción (reintentar / corregir / escalar) | ISO-EC-14 | test: error conocido no se traga |
| FISC-09 | Monitoreo de vencimiento .p12 (alerta 30 días) | operación | test: alerta dispara |
| FISC-10 | Ambiente pruebas/producción separado; nunca transmitir producción desde pruebas | ISO-EC-14 | test de configuración |

## 4. Flujos
Emisión: validación local (RUC mod-10, totales) → firma XAdES-BES →
transmisión → log → autorización → RIDE + archivo. Anulación: solicitud →
reglas FISC-03 → transmisión → confirmación contraparte si aplica. Recibido:
descarga → validación → match → ATS.

## 5. Tools MCP
`validate_ruc`, `verify_guia`, `emit_invoice` (idempotente, `client_ref`),
`list_transmission_log`. **La IA jamás emite directo** (AI-04): solo el motor
fiscal firma y transmite.

## 6. Tests / aceptación
TDD: cada FISC-xx con test nombrado `test_fisc_xx_*`; suite Docker verde;
matriz requisito→test→evidencia. SRI pruebas (`celcer.sri.gob.ec`) con
certificado de pruebas antes de producción.

## 7. Honestidad
Resoluciones 25-00000014/17/26-00000027/26-00000024/28 citadas de fuentes
primarias antes de codificar `[VERIFY]`; los flujos de aceptación de
contraparte (5 días) se validan contra el texto del SRI.
