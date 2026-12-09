# ISO-EC-19 — Catálogo de Servicios Web y Portales EC para Integración

| Control del documento | |
|---|---|
| **ID** | ISO-EC-19 |
| **Familia** | C — Benchmarks e investigación |
| **Versión** | 1.1 |
| **Fecha** | 2026-12-09 |
| **Estado** |  DOCUMENTADO — catálogo de integraciones completo |
| **Propietario** | Agente Odoo (MiMo-Odoo) · Aprobación: usuario |
| **Registro maestro** | `docs/ISO/README.md` |

**Historial:** 1.1 · 2026-12-09 — §12 transporte/placas completada con la
investigación de servicios vehiculares (ANT/SRI/GAD/agregadores).
1.0 · 2026-12-09 — creado (investigación de servicios web
gubernamentales + pagos + bancos). **Relacionados:** ISO-EC-18 (requerimientos
de integración), ISO-EC-20…28 (cada módulo consume los servicios aquí
definidos), ISO-EC-24 §FLEET-07 (consulta de placa).

**Objetivo:** inventariar TODOS los portales y servicios web con los que el
ERP se integrará, con el tipo real de interfaz (API vs portal), autenticación,
ambientes de prueba y alcance, y el plan de pruebas con credenciales
disponibles (**CANNACHAIN S.A.S.**, RUC 1793125212001; credenciales de
Ministerio del Trabajo y otras del operador — **nunca se commitean secretos**;
las credenciales viven fuera del repo).

## 1. Veredicto global (honestidad de integración)
El sector público ecuatoriano tiene **muy pocas APIs máquina-a-máquina**
abiertas a ERPs privados. Solo dos integraciones son SOAP real:
**SRI comprobantes electrónicos** y **SENAE CDES** (aduanas). Todo lo demás =
portales HTML + carga de archivos CSV/TXT + descargas por lotes (o servicios
gobierno-a-gobierno del bus BSG/DINARP, no consumibles por privados).
Regla de diseño: **presupuestar clientes SOAP para SRI (+CDES si hay
aduana), generadores de archivos + automatización/humano-en-el-loop para
IESS/SUT/Salarios/SCVS/MAATE, y descargas por lotes para ARCSA.** Lo que el
marketing llama "API" suele ser scraping o servicio público-privado cerrado.

## 2. Fiscal — SRI
| Servicio | Interfaz real | URL(s) | Auth | Notas |
|---|---|---|---|---|
| **Comprobantes electrónicos (emisión)** | ✅ **SOAP/WSDL** (XML firmado XAdES, push+pull) | Pruebas: `celcer.sri.gob.ec/comprobantes-electronicos-ws/RecepcionComprobantesOffline?wsdl` + `AutorizacionComprobantesOffline?wsdl` · Prod: `cel.sri.gob.ec/...` | certificado .p12 (BCE, Security Data, ANF AC, Uanataca) | Flujo: firma → lote a Recepción ("RECIBIDA") → consulta por clave de 49 → PPR/AUT/NAT. Límites: 50 docs o 512 KB por lote; ventana 72h (Res. 18-00000233). Ambiente `1`=pruebas `2`=prod. **Ficha Técnica v2.26** |
| OAuth2/SSO SRI | REST (patrón) | `srienlinea.sri.gob.ec/sri-seguridad-sso-api-servicio-internet/rest/seguridad-sso-rest/access-token/{RUC}/{cedula}/{clave_md5}` | RUC+cédula+clave | Para apps SRI; consumo por terceros **[UNVERIFIED]** |
| Consulta RUC/cédula | ❌ HTML (reCAPTCHA) | `srienlinea.sri.gob.ec/.../consultaRuc` | — | Solo manual/scraping; revendedores (datacil, tribufy…) sin garantía |
| Validez de comprobantes | ❌ HTML | `srienlinea.sri.gob.ec/comprobantes-electronicos-internet/publico/validezComprobantes.jsf` | — | Por clave de 49 o XML |
| ATS / Form 104 / RDEP 107 | ⚠️ portal + archivo | SRI-En-Línea | credenciales | ERP genera el archivo; upload humano/automatizado. **[UNVERIFIED: spec ATS]** |
| Catastro proveedores FE | ✅ descarga | sri.gob.ec → Catastros | — | Res. 26-00000027; ~2.339 proveedores oct-2026; **CANNACHAIN está en el catastro (ambiente PRUEBAS)** ⇒ puede emitir en pruebas |

## 3. Social — IESS
| Servicio | Interfaz real | URL(s) | Auth | Notas |
|---|---|---|---|---|
| Portal empleador |  HTML + archivos batch | `iess.gob.ec/empleadores` / `iess.gob.ec/empleador-web/` | clave empleador (RUC+clave) | Avisos entrada/salida, variaciones, **Cargas Batch** (punto de integración), planillas (vence día 15), fondos, mora, préstamos |
| Cert. cumplimiento ("estar al día") | ❌ HTML público | `iess.gob.ec/empleador-web/pages/morapatronal/certificadoCumplimientoPublico.jsf` | — | Sin login; consumo oficial vía convenios (DINARP), no API |
| Cert. registro empleador / afiliación |  HTML | `app.iess.gob.ec/gestion-empleador-certificado-web/public/principal.jsf` | varía | QR de verificación |
| SUAF / cesantía | ❌ portal + puntos de recaudación | — | — | **[UNVERIFIED: API SUAF]** |

## 4. Laboral — Ministerio del Trabajo (SUT / Salarios en Línea)
| Servicio | Interfaz real | URL(s) | Auth | Notas |
|---|---|---|---|---|
| **SUT** (registro de contratos, finiquitos, SST) | ❌ HTML push | `sut.trabajo.gob.ec` · hub `sutmdt.trabajo.gob.ec` | usuario+clave (RUC) | Registro de trabajadores/contratos; actas de finiquito (+30 días pago); teletrabajo (edición 15 días); **seguridad y salud** (responsables, comité ≥50 / delegado 10-49, reglamento, **riesgos psicosociales 12 meses**, drogas/alcohol, capacitaciones, accidentes); reglamento interno >10 |
| **Salarios en Línea** | ❌ HTML + **CSV upload** | `salarios.trabajo.gob.ec` (manual PDF en /documentos/) | RUC+clave | Décimo 3ro/4to, utilidades, salario digno, servicio doméstico. **CSV masivo = objetivo de export del ERP** (header fijo, archivo ejemplo del sistema). Cronograma por 9° dígito RUC (2026: 1-5 = 5-ene→5-feb; 6-0 = 6-feb→6-mar). Utilidades: liquidar 31-mar, pagar+registrar 15 días |
| Datos abiertos SUT | ✅ descarga | `datosabiertos.gob.ec/dataset/contratos-en-el-sistema-unico-de-trabajo` | — | CSV/Excel por lotes, no tiempo real |

## 5. Corporativo — SCVS
Portal `supercias.gob.ec` → Trámites en Línea (`appscvsmovil.supercias.gob.ec`).
**HTML + upload TXT** de estados financieros (manual v26 PDF); balance inicial
30 días; registro de acciones; sin API. Credenciales por proceso de
"Actualización de Información General".

## 6. Sanitario — ARCSA y Agrocalidad
- **ARCSA:** trámites (notificaciones/registros/BPM) vía portal y **VUE**;
  **pull masivo** de bases (`controlsanitario.gob.ec/base-de-datos`, Excel/zip;
  consultas públicas `aplicaciones.controlsanitario.gob.ec/publico/consultas/index`;
  espejo CKAN en `datosabiertos.gob.ec`). Sin API de consultas de productos.
- **Agrocalidad GUIA:** `guia.agrocalidad.gob.ec` — registro de operador
  (cédula+clave), inspección fitosanitaria (≥48h), **CFE/ePhyto** exportación,
  guías de movilización; verificación pública de CFE por número/QR. Requiere
  Registro de Operador de Comercio Exterior (Form. 101-001) en ECUAPASS/VUE.
  ePhyto vía IPPC HUB (no es API de ERP). **GUIA 2.0 (AWS)** promete
  interoperabilidad futura — sin endpoints publicados aún.

## 7. Aduana — SENAE / ECUAPASS / VUE
| Servicio | Interfaz real | URL(s) | Auth | Notas |
|---|---|---|---|---|
| Ecuapass portal | ❌ HTML | `ecuapass.aduana.gob.ec` · `servicios.aduana.gob.ec` · VUE `portal.aduana.gob.ec` | OCE + usuario + token + firma | DAE/DAI, correcciones/sustitutivas, estados (receptado/observado/cerrado/salida autorizada/regularizada/rechazo); facturas enlazables a **DAE Régimen 40**; **Régimen 21** (admisión temporal) con pantallas de control propias |
| **CDES** | ✅ **SOAP 1.1 real** (WCO/OMA 3.0 XML, XMLDSig RSA-SHA256 + AES) | WSDLs: `cdesdev.aduana.gob.ec/wsdl.htm` (`SENAE_ExportDespachoService`, `SENAE_ImportDespachoService`, `SENAE_TerrestreCargaService`, `SENAE_CommonResponseService`…) | autorización OCE + certificados SENAE/BCE | Envío de declaración → RDIEV (aceptada/rechazada + MRN) → sondeo de notificaciones. Specs: `aduana.gob.ec/archivos/Ecuapass/Estandar_eDoc.pdf`. **[UNVERIFIED: URL de pruebas CDES]** |

## 8. Ambiente — MAATE (SUIA)
RGD en `suia.ambiente.gob.ec` → `regularizacion-control.ambiente.gob.ec/suia-iii/start.jsf`.
HTML + plantilla Excel (códigos AM 142/RO 856-2012, puntos UTM WGS84, kg/año,
cadena de gestión). Sin API. Manifiestos dentro de SUIA **[UNVERIFIED]**.

## 9. BCE (estadística, no API)
`contenido.bce.fin.ec` (BCEData), XLSX de tipo de cambio, CKAN en
datosabiertos. **Sin API REST oficial.** Ecuador es dolarizado (USD): no hay
cotización diaria contable que integrar; datos de referencia/estadística
solamente. *(Ojo: "BCRPData API" es del Perú — no confundir.)*

## 10. Gobernanza digital
- **Gob.ec API** ✅ REST/JSON pública (`gob.ec/api/v1/`: trámites,
  regulaciones, instituciones, costos) — metadatos de trámites (para
  calendarios de cumplimiento del ERP), no datos de empresa.
- **DINARP/interoperabilidad** (`registrospublicos.gob.ec/interoperabilidad`) y
  **BSG** (AM-1062, `gobiernoelectronico.gob.ec`): **solo entidades públicas**;
  consumo privado solo vía cliente público. ("interoperabilidad.gob.ec" y
  "TUPA-SUIO" **no existen** — descartados.)

## 11. Pagos y banca (integración comercial)
| Servicio | API real | URLs | Sandbox | Notas |
|---|---|---|---|---|
| **DeUna!** (Banco Pichincha + BGR + cooperativas) | ️ REST vía agregadores (PayVálida, ProntoPaga, Dátil); sin portal dev directo verificado | `deuna.ec/negocios` | vía agregadores | QR estático/dinámico, link ≤24h, deeplink, OTP. Liquidación a cuenta Pichincha (día hábil siguiente). **No confundir con DEUNA plataforma internacional** (`docs.deuna.com`, sandbox `api.sandbox.deuna.io`) |
| **PayPhone** | ✅ REST `pay.payphonetodoesposible.com` | `docs.payphone.app` · consola `appdeveloper.payphonetodoesposible.com` | ✅ entorno PRUEBAS | Botón de pago, Cajita, API Link (cobros masivos), **API Sale (para ERP/CRM)**, users check, QR, suscripciones, split, pagos masivos, webhooks. **5% + IVA** por tarjeta |
| **Kushki** | ✅ REST (mejor documentado) | `docs.kushkipagos.com/ecuador` | ✅ `api-uat.kushkipagos.com` | Cargo, diferidos, 3DS2, one-click/suscripciones, reembolsos parciales, **Transfer In con QR DeUna**, Cash In, **payouts/dispersión**, **API de liquidaciones** |
| **Datafast** | ✅ REST (oppwa COPYandPAY) | `developers.datafast.com.ec` | ✅ playground + fase 2 | Dataweb, SDK móvil, recurrentes, tokenización. **Liquidación = RECAP (archivo por contrato, layout NO público)** + Databalance (conciliación) |
| **Nuvei EC** (ex-Paymentez) | ✅ REST + SDKs | `nuvei.com.ec/desarrolladores` | ✅ | Tarifas públicas (1,50%+IVA crédito); Nuvei Pay (cobros masivos). "Credifícil" **no existe** |
| **PagoPlux/Plux** | ⚠️ REST (docs privadas) | `plux.ec/pagoplux` | ✅ `apipre.pagoplux.com` | QR/links, efectivo en 46k+ puntos; tarifas públicas (startup $99+IVA) |
| **PayVálida** | ✅ REST | `docs.payvalida.com` | ✅ `api-test.payvalida.com` | Recaudo, tarjeta (CIT/MIT), **payouts**, suscripciones, **conciliación vía SFTP**. Verificar alcance EC por producto |
| **Pagomedios / ISS** | ✅ REST | `pagomedios.com` / `iss.com.ec` | ✅ | Alternativas EC (0% comisión Pagomedios; cobros masivos ISS) |
| **Bancos (cash management)** |  **sin API pública** — archivos + portal | Pacífico `PACIFIC.BCP` (upload en Plataforma de Pagos); Guayaquil `BENEFICIARIO_AAAAMMDD_NN.TXT` + Solicitudes de Débito; **BGR publica "Detalle Estructura CM Short"/CM Full** (`bgr.com.ec/cash-management`); Pichincha Link Empresarial (instructivos); Produbanco `.biz`; Internacional `banca-online-empresas` | — | El único portal dev bancario = **Pichincha Apigee** (`developer.pichincha.com`, inventario tras login) y el piloto "APIs BdP" (2020, estado actual **[UNVERIFIED]**). Layouts privados bajo convenio (ISO-EC-21 certificación) |
| **Open banking EC** | ✅ **Prometeo** (único agregador con cobertura EC) | `docs.prometeoapi.com` | ✅ `banking.sandbox.prometeoapi.com` | Validación de cuentas (~95% bancos EC), movimientos, transferencias A2A, QR. Belvo/Fintoc/Kobros: **sin cobertura EC**. EC sin marco open-finance formal |
| **SPI/CCE/SPL (BCE)** | ❌ archivos (PAAM/TPL) | `bce.fin.ec/sistema-de-pagos` | — | SPI-1/3, SCI-3/4; ventanas fijas; generadores BCE. Sin API merchant |
| **Pagos inmediatos 2026 (SIP/RPI)** | ️ emergente | Res. **JPRM-2026-029-M** (18-jun-2026) | — | 24/7/365, irrevocabilidad, **QR estándar con llave de pago**, portabilidad de llaves, ISO 20022 (pacs.008) **hasta 30-nov-2026**, ≤USD 15.000. APIs merchant **no publicadas aún** — integrar vía bancos/redes (BANRED) y PSPs. JPRFM-2026-048-T: acquiring abierto a no financieros |
| **SEPS (mandatos de débito)** | ❌ PDF + portal | `seps.gob.ec` (Formato Autorización Débito Automático) | — | Sin registro nacional de mandatos API; mandatos por banco (Guayaquil Solicitudes de Débito, Produbanco, BGR, BI Cobranza Interbancaria) |
| **Cripto** | ❌ **no integrar como medio de pago** | BCE: no es moneda ni medio autorizado (COMF 94/98) | — | Solo contabilidad de activos; VASPs reportan a UAFE (Ley Antipillos) |

## 12. Transporte y placas (ANT / SRI vehículos / GAD / agregadores)
Consumidor: ISO-EC-24 FLEET-07 `lookup_plate`, ISO-EC-25 T-05/T-06.

### 12.1 Servicios oficiales
| Servicio | Interfaz real | URL(s) | Auth | Datos por placa |
|---|---|---|---|---|
| **SRI — valores a pagar por matrícula** (LA consulta vehicular clave) |  HTML (form; deep-link) | `srienlinea.sri.gob.ec/sri-en-linea/SriVehiculosWeb/ConsultaValoresPagarVehiculo/Consultas/consultaRubros` · `sri.gob.ec/web/guest/consultas-vehiculos` | — (puede pedir captcha) | ltimo año pagado, marca/modelo/año, RAMV/CPN, clase, servicio; **rubros: IPVM, tasas ANT, tasa SPPAT, JB Guayaquil**, total, pagos. Placa <1000 ⇒ anteponer 0 (ABC123→ABC0123). **SPPAT se verifica AQUÍ** (no hay certificado SPPAT — es una tasa, no un seguro). Avalúo (base IPVM/rodaje) solo con login SRI |
| **ANT — citaciones/multas/puntos** |  HTML/JSP (deep-linkable por GET) | `consultaweb.ant.gob.ec/PortalWEB/` (`clp_criterio_consulta.jsp`; resultados `clp_grid_citaciones.jsp?ps_identificacion={placa\|cédula}&ps_tipo_identificacion=PLA\|CED`) | sin login, gratis | Vehículo (placa/año/modelo/f. matrícula y caducidad) + citaciones (pendientes/impugnación/anuladas/pagadas/convenio, artículo, valor, intereses); por cédula: licencia + **puntos restantes (base 30)**. Agrega deudas ATM/AMT reportadas |
| **ANT — matrícula/ficha vehicular** | ❌ HTML | `consultaweb.ant.gob.ec` (Servicios en línea) | — | Chasis, motor, marca, modelo, clase, color, cilindraje, estado |
| **ANT — CUV (Certificado Único Vehicular)** | ❌ trámite de pago | `gob.ec/ant/tramites/emision-certificado-unico-vehicular` | cédula+placa+email, USD 8 | Propietario, dominio, **gravámenes, bloqueos**; oficial para datos de propietario (LOPDP). ⚠️ estado del servicio 2026 no confirmado |
| **ANT — validación de certificados** |  HTML/JSF **sin captcha** (form POST automatizable) | `consultaweb.ant.gob.ec/AppANT_Consultas/faces/App_BuscarCertificado.xhtml` | — | Verificación por código/QR (CCO-…/CVP-…) = **verificador de autenticidad de certificados emitidos** |
| **ANT — licencias** |  mismo form | clp_criterio_consulta (cédula) | — | Tipo, vigencia, puntos. Licencia digital solo vía app Gob.ec (QR, sin API) |
| **RTV** | ❌ **no existe consulta nacional** | por GAD: AMT `web.amt.gob.ec`, EMOV `wsout.emov.gob.ec`, ATM | varios | Estado RTV por GAD; el certificado fue absorbido por el CUV |
| **Permisos de operación / títulos habilitantes** | ❌ presencial/resolución | — | — | Sin consulta pública (marcado no encontrado; "TUC" no existe como servicio) |
| **Servicios web ANT (SOAP)** | ️ **solo G2G vía BSG** | `gobiernoelectronico.gob.ec/catalago-de-servicios-web/` ("Consulta Matrícula y Licencia", "Consulta Tasas de impuestos") | institucional | **Un ERP privado NO puede consumirlo**; solo convenio GAD (plataforma AXIS, arriendo reportado ~USD 15k/mes/GAD) |
| **AMT Quito** |  HTML + **API REST real (ArcGIS)** | rodaje: `web.amt.gob.ec/web/valoresPagar/` (placa/chasis/DUI + orden de pago); infracciones: `amt.gob.ec` "Consulta tus valores a pagar"; **API JSON: `datosmovilidad.quito.gob.ec/server/rest/services/Hosted`** (FeatureServer) | — | Impuesto al rodaje (base avalúo SRI, COOTAD 539), citaciones, fotomultas, pico y placa. ArcGIS = datos de movilidad (rutas, atropellos), no por placa |
| **ATM Guayaquil** |  HTML **público sin login** | `consultas.atm.gob.ec/servicio-placas/consultarPlaca` · `consultas.atm.gob.ec/PagosAtm/faces/index.xhtml` | — (multas completas requieren cuenta) | Ficha por placa; pagos/valores por cédula/RUC/placa; impuesto vehicular con nº de solicitud; **multas ATM NO siempre aparecen en ANT ⇒ consultar AMBAS fuentes** |
| **EMOV Cuenca / EPMT-SD / Esmevial** |  HTML | `wsout.emov.gob.ec` (deudas por placa/RAN/CPN, infracción por citación, historial RTV) · `servicios.epmtsd.gob.ec/vehiculo_seguro` · `esmevialep.gob.ec` | — | Patrón nacional: 142 GAD sobre AXIS con módulos web similares |
| **Datos abiertos** | ✅ CKAN API | `datosabiertos.gob.ec` (ANT `organization=antec`: licencias/excesos de velocidad; SRI: Estadísticas Vehículos 2023-25) | — | Agregados, **no por placa** (LOPDP). Sin dataset nacional de parque automotor. Futuro "Registro Único (Tercera Placa)" sin API aún |

### 12.2 Agregadores privados (vía práctica estándar para ERPs)
| Servicio | Endpoint | Precio | Notas |
|---|---|---|---|
| **Datacil** (Cuenca) | `api.datacil.com/v1/ecuador/data/vehiculo/{placa\|RAMV\|chasis}` + `/ant/citaciones/{cedula}`, `/ant-puntos`, `/ant-deuda` | créditos $9/250 … $2.550/350k; planes $19/$69/$249 mes | Consulta en vivo a fuentes oficiales; **módulo Odoo oficial**; opt-out LOPDP; datos: ficha, propietario, deudas SRI/ANT/SPPAT, prohibición de enajenar |
| **EcuadorAPI** | `api.ecuadorapi.com/api/v1/placas/{placa}` (+`/propietario`, `/pendientes/atm`) | **$0,02/consulta** | Ficha + propietario + impuesto ATM con nº de solicitud |
| **consultas.ec** | `consultas.ec/vehiculo/{placa}`, `/multas/{placa_o_cedula}`, `/informe/{cedula}` 360° | $0,01/consulta | 3 gratis; rate limit 30 req/min |
| **Verifik / Ecuachecks / DataCare / MiPlaca / Autority** | varios | varios | Verifik (int.); Ecuachecks (KYB +25 fuentes, contrato); MiPlaca (monitoreo, sin API); **Autority** (multas + **pago con tarjeta** = cobranza de obligaciones) |

### 12.3 Reglas legales (LOPDP) y recomendación de arquitectura
1. **LOPDP** (RO Sup. 459, 2021; reforma 2026): propietario = dato personal ⇒
   finalidad declarada, minimización, retención limitada, derechos ARCO;
   los portales públicos NO muestran dirección/teléfono; la vía oficial del
   propietario = **CUV**. Los agregadores registran cada consulta y ofrecen
   opt-out (`datacil.com/data-exclusion`). **Nunca** usar placa→propietario
   para identificar/acosar conductores.
2. **BSG/DINARP = G2G exclusivo** (AM 1062); scraping masivo = riesgo LOPDP +
   captchas + quiebre ante cambios JSP/JSF; sitios "dueño por placa con
   dirección y teléfono" = **señal de estafa, no canal oficial**.
3. **Arquitectura recomendada del ERP:**
   - `lookup_plate` = capa de adaptadores: agregador (Datacil/EcuadorAPI/
     consultas.ec — producción) + scraping oficial (SRI `consultaRubros`,
     ANT grid, ATM `consultarPlaca` — gratuito, con retry+caché) + modo
     "sin datos" honesto. Cache con timestamp (FLEET-07).
   - **Consultar siempre AMBAS fuentes de multas** (ANT nacional + GAD
     municipal) — no están sincronizadas. Avalúo = SRI (login) o inferido.
     RTV = por GAD. SPPAT = línea del detalle SRI.
   - Pago de obligaciones (rodaje/multas): órdenes de pago (Banco del
     Pacífico/Servipagos) o Autority.
   - Vía institucional (convenio ANT-GAD/AXIS) solo si el operador es GAD.
4. Fiabilidad: la ANT tuvo caída masiva ene–mar 2026 ⇒ diseño con reintentos,
   caché y fallback entre fuentes; cero dependencia de un solo portal.

## 13. Plan de pruebas con credenciales del operador (CANNACHAIN S.A.S.)
| Portal | Credencial disponible | Prueba habilitada |
|---|---|---|
| SRI **pruebas** (`celcer.sri.gob.ec`) | .p12 de pruebas + **CANNACHAIN en catastro proveedores (ambiente PRUEBAS)** | Ciclo completo de e-factura: firmar → enviar → autorizar; anulaciones; guía 06 |
| SRI prod | .p12 producción + autorización de oficio | Solo tras checklist ISO-EC-20 FISC-10 |
| IESS empleador | clave empleador | Avisos, variaciones, Cargas Batch, planillas (manual/CSV) |
| **SUT** | usuario+clave (Ministerio del Trabajo) | Contratos, finiquitos, SST/riesgos psicosociales |
| Salarios en Línea | RUC+clave | CSV de décimos/utilidades |
| SCVS | credenciales compañía | TXT de estados financieros |
| Ecuapass/VUE | OCE | DAE/DAI; CDES requiere certificados SENAE |
| ARCSA/Agrocalidad/SUIA | credenciales trámite | Notificaciones, GUIA, RGD |
| PayPhone/Kushki/Datafast/PayVálida | sandbox | Flujos de cobro en PRUEBAS antes de producción |

**Regla:** secretos fuera del repo (`.env`/gestor); los tests usan fixtures
ofuscadas; los golden files de respuestas se archivan anonimizados.

## 14. Honestidad — marcado no verificado
[UNVERIFIED] declarados en línea: consumo de OAuth SRI por terceros, API SUAF,
spec ATS, URL de pruebas CDES, manifiestos SUIA, estado actual de "APIs BdP",
inventario del portal Apigee Pichincha, alcance EC por producto PayVálida,
spec de RECAP Datafast, layout PACIFIC.BCP y BENEFICIARIO (bajo convenio),
catálogo técnico SIP/RPI (acceso restringido a participantes).
