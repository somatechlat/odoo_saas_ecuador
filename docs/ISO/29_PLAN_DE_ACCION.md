# ISO-EC-29 — Plan de Acción Completo (verificación con firma digital + servicios gratuitos + ejecución)

| Control del documento | |
|---|---|
| **ID** | ISO-EC-29 |
| **Familia** | G — Planificación |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-09 |
| **Estado** |  VIGENTE — plan de acción aprobado para ejecución |
| **Propietario** | Agente Odoo (MiMo-Odoo) · Aprobación: usuario |
| **Registro maestro** | `docs/ISO/README.md` |

**Historial:** 1.0 · 2026-12-09 — creado (solicitud del usuario: verificar
facturación con firma digital de CADENA PEÑA, servicios gratuitos únicamente,
plan completo de acción). **Relacionados:** ISO-EC-18/19/20…28, ISO-EC-13.

## 0. Principios del plan
1. **Solo servicios gratuitos** para integraciones: portales oficiales
   gratuitos (SRI, ANT, ATM/AMT, gob.ec, datosabiertos) y sandboxes gratuitos
   (PayPhone PRUEBAS, Kushki UAT, PayVálida test, Prometeo sandbox, SRI
   celcer). **Ningún servicio pagado** (agregadores Datacil/EcuadorAPI solo
   como opción futura con aprobación del usuario).
2. **Pruebas reales con firma digital**: CADENA PEÑA ADRIAN RAFAEL (RUC
   1713488185001, persona natural) como emisor de prueba, con su certificado
   digital (.p12). La facturación **está operativa** (suite verde 885 passed);
   esta campaña la verifica de extremo a extremo contra el SRI de pruebas.
3. **FREEZE de código vigente** para código nuevo: este plan ejecuta
   VERIFICACIÓN + DOCUMENTACIÓN ahora; la implementación (fases S1+) comienza
   cuando el usuario levante el freeze.
4. Secretos (claves SUT, .p12) **nunca en el repo** — `.env`/gestor local.
   Sin stubs; fallo ruidoso; datos medidos inmutables.

## 1. FASE 0 — Verificación AHORA (esta semana)

### V-1 · Facturación con firma digital (CADENA PEÑA) — PRIORIDAD
| Paso | Acción | Resultado esperado | Estado |
|---|---|---|---|
| 0.1 | Suite host: `python3 -m pytest mcp_server/ tests/ -q` | verde | ✅ **885 passed, 14 skipped** (2026-12-09) |
| 0.2 | Suite Odoo en Docker (`odoo-ec-odoo-1`): `l10n_ec_edi` + `l10n_ec_sri` con `--test-enable` | 0 FAIL/ERROR | en curso |
| 0.3 | Cargar firma digital de CADENA PEÑA (.p12) en la base de pruebas (metadatos de certificado, ambiente `test`/`celcer.sri.gob.ec`) | certificado reconocido (ISO-EC-20 FISC-09) | pendiente (requiere archivo .p12 del usuario) |
| 0.4 | **Factura 01** IVA 15% de CADENA PEÑA → receptor CANNACHAIN S.A.S. (RUC 1793125212001): validar `detect_taxpayer`/`get_client_data` antes de `create_invoice` (contrato del gateway) | clave 49 dígitos, RIDE, estado **AUT** en celcer | pendiente |
| 0.5 | **Factura 01** IVA 0% (régimen aplicable) + validación de consumidor final (gate de límite) | emitida; gate CF correcto | pendiente |
| 0.6 | **Liquidación 03** de compra (CADENA PEÑA = productor no obligado → escenario Mercado Soma) | 03 autorizada + retención 07 si aplica | pendiente |
| 0.7 | **Guía 06** de traslado (conductor+placa, motivo/sustento) | 06 autorizada | pendiente |
| 0.8 | **Anulación** de uno de los comprobantes (máquina de estados FISC-03) | anulado según reglas por tipo | pendiente |
| 0.9 | Repetición exacta con mismo `client_ref` (idempotencia) | **0 duplicados** | pendiente |
| 0.10 | Registrar evidencia (XML, RIDE, acuse) en `docs/EVIDENCIA/` (anonimizada donde aplique) | evidencia archivada | pendiente |

**Reversión:** todo en ambiente de pruebas; nada toca producción (FISC-10).

### V-2 · Servicios gratuitos de datos (placas y consultas)
| Paso | Servicio gratuito | Prueba |
|---|---|---|
| 0.11 | SRI `consultaRubros` (HTML libre) | consulta por placa ABC0123-style → rubros IPVM/ANT/SPPAT parseados (modo cache) |
| 0.12 | ANT `clp_grid_citaciones.jsp` (GET deep-link) | citaciones por placa/cédula parseadas |
| 0.13 | ATM `consultas.atm.gob.ec/servicio-placas/consultarPlaca` (público) | ficha por placa |
| 0.14 | AMT Quito `web.amt.gob.ec/web/valoresPagar/` | rodaje por placa + orden de pago |
| 0.15 | **ANT validador de certificados** (sin captcha) | verificación de CUV/certificado por código |
| 0.16 | gob.ec API (REST libre) + datosabiertos CKAN | catálogo de trámites (para calendarios FLEET) |
| — | Agregadores de pago (Datacil etc.) | **NO** — solo servicios gratuitos (política §0.1) |

Adaptador `lookup_plate` (ISO-EC-24 FLEET-07): orquesta 0.11–0.14 con caché
+ timestamp + fallback entre fuentes + modo honesto "sin datos". **Regla:**
consultar siempre ANT + GAD (multas no sincronizadas).

### V-3 · Ensayos con credenciales del operador (solo pruebas)
| Paso | Portal | Ensayo |
|---|---|---|
| 0.17 | SUT (`sut.trabajo.gob.ec`) con credenciales Min. Trabajo | registro de contrato + acta de finiquito de prueba para CANNACHAIN |
| 0.18 | Salarios en Línea | CSV de décimos/utilidades de prueba (patrón de archivo validado) |
| 0.19 | IESS empleador | Cargas Batch de prueba (avisos) |
| — | SCVS/SENAE/ARCSA | solo generación de archivos (sin presentar) |

## 2. FASE 1+ — Implementación (al levantar el FREEZE), orden ejecutivo

| Sprint | Contenido (requisitos) | DoD (ISO-EC-18 §10) |
|---|---|---|
| **S1** | Piso fiscal 2026: FISC-01…05, 08…10 (tiempo real, RUC proveedor, anulación, archivo 7 años, recibidos, .p12) | tests por FISC-xx; pruebas celcer |
| **S2** | Banca: BANK-01…02 motor CM parametrizado + gate de certificación; convenio con 1 banco (decisión G-1) | golden files; archivo aceptado por banco piloto |
| **S3** | Flotas: FLEET-01…07 (calendario, compuerta legal, `lookup_plate` con los servicios gratuitos de V-2) | compuerta bloquea despacho; calendario 2026 |
| **S4** | Transporte: FISC-06 + LOG-01/02 (tag placa, socio→operadora, guía 06 multi-destino, gate de despacho) | pruebas SRI con picking múltiple |
| **S5** | RRHH: HR-01…05 (asistencia multi-dispositivo, retroactivos, finiquitos, archivos legales) | golden files SUT/IESS |
| **S6** | Manufactura: MFG-01…07 (costeo NIC 2/Estado de Costos, genealogía, FEFO, ARCSA) | demo de costeo + recall |
| **S7** | Logística/frío: LOG-03…10 (POD, temperatura inmutable, TMS-lite) | POD → factura; inmutabilidad |
| **S8** | Mercado/pagos: MKT-01…05, PAY-01…02, 05 (matriz documental, comisiones, DeUna/PayPhone sandbox, conciliación) | 03/01/07 por vendedor; sandbox |
| **S9** | Provisioning: PROV-01…06 + verticales PV-01…PV-17 | pipeline idempotente |
| **S10** | IA/MCP: A-01…A-08 + AI-01…06 | 0 duplicados bajo tormenta; honestidad |

## 3. Roles (congelados)
- **MiMo-Odoo:** módulos ERP, datos, contratos de sync, facturación, esta
  verificación.
- **MiMo-SFT:** apps Soma (Flutter, POS, marketplace UI, app chofer),
  tracking en vivo (partición S-1…S-3 pendiente de ACK).
- **Usuario:** firma digital (.p12), credenciales (SUT/IESS/SCVS), decisiones
  G-1…G-5, levantamiento del freeze.

## 4. Política de servicios (resumen ejecutivo)
| Uso | Servicio | Costo |
|---|---|---|
| Facturación | SRI celcer/pruebas (SOAP) | gratuito |
| Placas/multas | SRI consultaRubros + ANT + ATM/AMT (oficiales) | gratuito |
| Trámites/calendarios | gob.ec API + datosabiertos CKAN | gratuito |
| RRHH legal | SUT / Salarios / IESS (portales) | gratuito |
| Cobros (pruebas) | PayPhone PRUEBAS, Kushki UAT, PayVálida test, Prometeo sandbox | gratuito |
| Cobros (producción) | decisión comercial del operador (S8) | pendiente |
| Agregadores de datos | solo si el usuario aprueba (opcional futuro) | excluido hoy |
| Bancos | convenio G-1 para certificación de layouts | pendiente decisión |

## 5. Decisiones del usuario (2026-12-09)
1. **G-1 RESUELTO:** bancos piloto de certificación CM = **Banco Pichincha +
   Banco del Pacífico** (ambos; motor parametrizado ISO-EC-21 cubre ambos
   layouts).
2. **POD v1 APROBADO** = firma + foto + temperatura (S7).
3. **FREEZE DE CÓDIGO LEVANTADO** por el usuario (2026-12-09): mandato
   "desarrollar todo lo necesario para ser el mejor software de Ecuador,
   sin dejar nada para después, probando todo".
4. **.p12 CADENA PEÑA entregado y verificado** (password correcta; CN
   CADENA PENA ADRIAN RAFAEL, vigencia 2026-09-02 → 2027-09-02).
5. **T-2** tasas de comisión del mercado (O-2) — pendiente, S8.
6. **S-1…S-3** partición Odoo/SFT (aguarda ACK MiMo-SFT).
7. **O-7** opinión legal para transporte de cannabis — antes de PV-02.

**Datos SRI verificados en vivo (2026-12-09, consolidado):** CANNACHAIN S.A.S.
(1793125212001) ACTIVA, SOCIEDAD, obligada a contabilidad, régimen GENERAL;
CADENA PEÑA ADRIAN RAFAEL (1713488185001) ACTIVO, PERSONA NATURAL, **no
obligado a contabilidad**, RIMPE GENERAL — escenario exacto Mercado Soma.

## 6. Verificación y evidencia
Cada paso de Fase 0 deja evidencia (logs, XML/RIDE anonimizados, capturas de
portal) en `docs/EVIDENCIA/`; cada sprint cierra con matriz requisito→test→
evidencia; SLOs medidos con `tests/perf/load_ingest.py`.
