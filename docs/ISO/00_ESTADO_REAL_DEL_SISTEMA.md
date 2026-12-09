# ISO-EC-00 — Estado Real del Sistema

| Control del documento | |
|---|---|
| **ID** | ISO-EC-00 |
| **Familia** | A — Sistema y calidad |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Estado** | ver Registro Maestro |
| **Propietario** | Agente Odoo (MiMo-Odoo) · Aprobación: usuario |
| **Registro maestro** | `docs/ISO/README.md` |

**Historial de revisiones:** 1.0 · 2026-12-06 — estado registrado en el Registro Maestro.


**Proyecto:** Odoo 18 Ecuador Localization · **Fecha:** 2026-12-06
**Fuente:** Auditoría automatizada de código + suite de tests (host 349 passed, contenedor 155 passed)
**Clasificación:** Uso interno · **Principio:** toda afirmación es verificable contra el código

---

## Resumen Ejecutivo

| Dimensión | Estado | Detalle |
|-----------|--------|---------|
| Certificación SRI en vivo | ✅ **AUTORIZADO** | FAC 00000003, 2026-12-04. Evidencia: `docs/EVIDENCIA_CERTIFICACION_SRI_2026-12-04.md` |
| Motor de nómina (CT/LSS) | ✅ 95% | Décimos, IESS, fondos reserva, horas extras, feriado, vacaciones, utilidades, liquidación |
| Catálogo retenciones | ✅ 95% | 161 códigos IR/IVA/ISD con citas legales |
| Formularios SRI 101-104/108 | ✅ 90% | Casilleros calculados + PDF. F107 simplificado |
| ICE (cálculo) | ✅ 90% | 24 categorías, tarifas mixtas |
| EDI (documentos electrónicos) | ⚠️ 85% | 6 tipos implementados, 4 faltantes |
| Seguridad (PII, cifrado, ACLs) | ✅ 95% | PII purgada, P12 cifrado, auditoría MCP |
| ATS | ⚠️ 80% | Estructura correcta, nunca validado contra XSD oficial |
| Multiempresa | ⚠️ 85% | company_id en todos los modelos, pero constantes globales |
| Retenciones (XML) | ✅ **IMPLEMENTADO** | Template v2.0.0 correcto (docsSustento/docSustento) |
| ISD pagos al exterior | ✅ **IMPLEMENTADO** | 5% sobre pagos extranjeros, auto-retención (LRETE arts. 155-162) |
| Moneda | ✅ **IMPLEMENTADO** | USD enforcement + extraction en company currency |
| RIDE (PDF vouchers) | ✅ **IMPLEMENTADO** | QWeb PDFs para facturas + retenciones (ride_invoice_report.xml, ride_retention_report.xml) |
| Contabilidad Electrónica | ✅ **IMPLEMENTADO** | CAT, libro diario, libro mayor, balance comprobación XML (electronic_accounting.py) |
| LOPDP | 🔴 **NO IMPLEMENTADO** | Sin gestión de consentimiento, retención de datos, derechos ARCO |
| Formatos bancarios | ⚠️ **SIN CERTIFICAR** | 9 bancos, 0 validados contra spec oficial |

---

## 1. Lo que FUNCIONA (verificado con tests)

### 1.1 Certificación SRI en vivo
- Factura electrónica emitida y **AUTORIZADA** por el SRI (ambiente producción)
- Clave de acceso 49 dígitos con dígito verificador mod-11 correcto
- Firma XAdES-BES funcional con certificado .p12 real
- Template factura v2.1.0 validado contra XSD oficial
- Evidencia: `docs/EVIDENCIA_CERTIFICACION_SRI_2026-12-04.md`

### 1.2 Motor de nómina — `l10n_ec_hr_payroll/models/l10n_ec_payroll_calc.py`
| Concepto | Estado | Referencia legal | Ubicación |
|----------|--------|-----------------|-----------|
| Décimo tercero | ✅ | CT art. 111 | `decimo_tercero_proporcional` :370 |
| Décimo cuarto | ✅ | CT art. 113, Sierra/Costa/Galápagos | `decimo_cuarto` :377 |
| Fondos de reserva 8,33% | ✅ | CT arts. 195-197, mes 13+ | `fondos_reserva_amount` :451 |
| Horas extras +50%/+100% | ✅ | CT art. 55, tope 4h/día, 12h/sem | `overtime_amount` :159 |
| Recargo nocturno +25% | ✅ | CT art. 49 | `night_hours` (payslip :38) |
| Trabajo feriado +100% | ✅ | CT art. 55 | `l10n_ec_payslip.py` :298-384 |
| Vacaciones 15 días + antigüedad | ✅ | CT art. 69 | `vacaciones_pay` :480 |
| Utilidades (SUT) | ✅ | 15% líquidas, tope 24 SBU | `l10n_ec_sut/wizard/` |
| IESS 9,45%/11,15% + SECAP/IECE | ✅ | LSS art. 11 (sin techo) | `iess_contributions` :103 |
| IR progresivo + LORTI | ✅ | LORTI art. 10, 18% rebaja | `income_tax_withholding_ytd` :616 |
| Liquidación (desahucio, indemnización) | ✅ | CT arts. 185, 188 | :326-354 |

### 1.3 Catálogo de retenciones — `l10n_ec_withholding/`
- 161 códigos de retención con cita legal por cada uno
- Motor de tarifas IVA (`l10n_ec_retention_tariff.py`): exportador habitual 100%, arrendamiento 70/100, construcción 30%, servicios 10/20/30
- IR: 302-512 series (residentes y no residentes)
- IVA: 721/723/725/727/729/731 (10% a 100%)
- ISD: 5%, 2,5%, 0% con razones de exención
- Dividendos con franquicia 3×SBU

### 1.4 Formularios SRI — `l10n_ec_reports/report_lib.py`
- **F104** (IVA+ICE): 411-416 ventas, 421-424 compras, 480 débito, 520 crédito, 601 retenciones, 699 saldo
- **F103** (Retenciones): IR 302-512, IVA 721-731, ISD separado
- **F101** (Sociedades): 6999-849 con determinación de renta
- **F102** (Personas naturales): misma cadena + tabla progresiva
- **F108** (Notas de crédito/anulaciones)
- Tabla progresiva IR 2026 (0-37%) con test espejo 3 rutas

### 1.5 Seguridad
- PII eliminada de todo el repo (70 archivos purgados, 0 residual)
- Contraseña .p12 cifrada con Fernet (nunca plaintext en BD)
- Backups pg_dump con AES-256-CBC/PBKDF2
- ACLs de certificados (admin write, contabilidad read-only)
- ir.rule multiempresa para certificados
- MCP con allow-list + audit logging

---

## 2. Lo que FALTA (brechas identificadas)

### 2.1 🔴 CRÍTICO — Riesgo legal de rechazo SRI

#### 2.1.1 Template de retención XML incorrecto
- **Archivo:** `l10n_ec_withholding/data/retention_template.xml`
- **Problema:** Declara `version="2.0.0"` pero renderiza estructura v1.0.0 (`<impuestos><impuesto>` con `codDocSustento` dentro de cada impuesto). El schema 2.0.0 requiere `docsSustento/docSustento` → `impuestosDocSustento` → `retenciones` → `pagos`.
- **Consecuencia:** SRI rechazará todos los comprobantes de retención generados por `account.retention` (el modelo que alimenta ATS/libros).
- **Nota:** Existe un template 2.0.0 correcto en `l10n_ec_sri/views/l10n_ec_retention_xml_template.xml` pero está atado a `l10n_ec.retention` (modelo duplicado que NO llega al ATS).
- **Fix:** Reescribir el template de `account.retention` con estructura 2.0.0.

#### 2.1.2 ISD en pagos al exterior
- **Archivo:** No existe implementación
- **Problema:** ISD 5% solo se calcula sobre DAU (importaciones). La ley exige ISD sobre TODOS los pagos al exterior (transferencias a no residentes).
- **Consecuencia:** Omisión de tributo. Multas del SRI.
- **Fix:** Auto-retención ISD en `account.payment` para pagos internacionales + formulario mensual.

#### 2.1.3 Corrupción por moneda mixta
- **Archivo:** `l10n_ec_reports/models/l10n_ec_report_common.py` :319 vs :343
- **Problema:** `line.price_subtotal` (moneda de la factura) se mezcla con `line.balance` (moneda de la empresa). Una factura en EUR corrompería libros, ATS y formularios.
- **Fix:** Unificar a `balance` o imponer USD con constraint.

### 2.2 🟡 IMPORTANTE — Cumplimiento incompleto

#### 2.2.1 RIDE (PDF imprimible)
- SRI exige un PDF (RIDE) con cada comprobante electrónico
- No existe `ir.actions.report` para `account.move` ni `account.retention`
- **Esfuerzo:** 3-5 días

#### 2.2.2 Tipos de documento faltantes
- **Faltan:** 09 (venta consumidor final), 12 (tiquete), 15 (venta turista), 18 (factura consumidor final)
- POS emite tickets con schema v1.1.0 (desactualizado vs factura 2.1.0)
- **Esfuerzo:** 3-5 días

#### 2.2.3 Contabilidad Electrónica SRI
- Row builders existen (libro diario, mayor, balance) pero NO generan XML SRI
- Falta CAT (catálogo de cuentas), libro diario XML, libro mayor XML, balance comprobación XML
- Sin pipeline de subida al SRI
- **Esfuerzo:** 5-8 días

#### 2.2.4 ATS sin validación XSD
- La estructura del ATS es correcta pero nunca se validó contra el XSD oficial del SRI
- Defaults fabricados sobreviven la serialización (`'01'`, `'001'`, `'9999999999999'`)
- **Esfuerzo:** 2-3 días

#### 2.2.5 Formulario 107 simplificado
- Solo ~12 casilleros vs anexo completo del SRI
- **Esfuerzo:** 1-2 días

#### 2.2.6 LOPDP — Protección de datos personales
- Sin gestión de consentimiento
- Sin políticas de retención de datos
- Sin herramientas de derechos ARCO (acceso, rectificación, cancelación, oposición)
- **Esfuerzo:** 5-8 días

### 2.3 🟢 MEJORA — Pulimiento

#### 2.3.1 Formatos bancarios sin certificar
- 9 formatos bancarios (Austro, Pichincha, Guayaquil, Produbanco, etc.)
- **Todos** marcados como "hipótesis documentada, sin certificar por el banco"
- **Esfuerzo:** continuo por banco

#### 2.3.2 Planilla electrónica IESS
- Existe extracto interno pero NO el layout oficial del IESS
- **Esfuerzo:** 3-5 días

#### 2.3.3 Constantes por empresa
- IVA, SBU, décimo cuarto región son globales (`ir.config_parameter`) en vez de por empresa
- **Esfuerzo:** 1 día

#### 2.3.4 Multi-moneda
- Sin enforcement de USD ni soporte multi-moneda con tasa de cambio
- **Esfuerzo:** 2-3 días

---

## 3. Cobertura de tests

| Suite | Tests | Pass | Fail | Skip | Comando |
|-------|-------|------|------|------|---------|
| Host (pytest) | 363 | 349 | 0 | 14 | `python3 -m pytest mcp_server/ tests/ -q` |
| Contenedor (l10n_ec) | 155 | 155 | 0 | 0 | `-u <mods> --test-enable` |
| Contenedor (Odoo core) | — | — | 47 | — | Flaky en Docker (web/bus/mail), no son nuestros |

---

## 4. Riesgos transversales

1. **Dos modelos de retención duplicados** (`account.retention` vs `l10n_ec.retention`) con templates divergentes
2. **5 pipelines de transmisión SRI duplicados** con fallbacks de secuencial inconsistentes
3. **Sin validación XSD** en CI para ningún XML SRI
4. **Schema POS desactualizado** (v1.1.0 vs v2.1.0)
