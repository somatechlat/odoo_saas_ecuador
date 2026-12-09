# ISO-EC-17 — Funcionalidad por módulo y ventaja competitiva (especificación detallada)

| Control del documento | |
|---|---|
| **ID** | ISO-EC-17 |
| **Familia** | C — Benchmarks e investigación |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-09 |
| **Estado** | 📋 DOCUMENTADO — especificación de features por módulo + argumento competitivo |
| **Propietario** | Agente Odoo (MiMo-Odoo) · Aprobación: usuario |
| **Registro maestro** | `docs/ISO/README.md` |

**Historial de revisiones:** 1.0 · 2026-12-09 — creado (detalle de features por
módulo y ventaja vs competencia; solicita el usuario).

**Objetivo:** detallar, módulo por módulo, las funcionalidades a construir
(extraídas de los benchmarks ISO-EC-14/15/16) y por qué el resultado supera a
la competencia ecuatoriana. **Relacionados:** 14, 15, 16, 11, 12, 13.

---

## 1. Núcleo fiscal — mejoras a `l10n_ec_edi` / `l10n_ec_sri`
Features: transmisión en tiempo real (<60 s, cola de reintentos, sin
retrofechar); máquina de estados de anulación por tipo de documento
(factura/guía/liquidación en línea; retención/NC/ND con aceptación de la
contraparte 5 días; consumidor final intocable; corte día 7); archivo XML
legal 7 años (emisor + receptor, cadena de integridad, RIDE con QR/clave 49);
módulo de comprobantes recibidos (descarga masiva, validación, auto-match con
compras, cruce ATS); facturación de transporte (tag `<placa>`, socio→operadora,
CIIU por modalidad, IVA 0%, retención 1% IR, `codigoAuxiliar` H492001/02);
registro de proveedor (RUC en XML + catastro).
Competencia: Dátil/Ecuafact (facturadores simples); Contífico/Alegra (ATS
manual — 34% de sanciones 2024 por inconsistencias); Trescloud (fuerte, solo
servicios Odoo). **Ventaja:** único con el piso 2026 completo como código de
law pack testeado; auto-reconciliación elimina la fuente #1 de sanciones.

## 2. Banca — `l10n_ec_bank_pay` + `l10n_ec_bank_collect` + `l10n_ec_bank_stmt`
Features: motor parametrizado CM SHORT/PA (1 generador, perfiles por banco:
Pichincha, Guayaquil, Internacional, BGR, Produbanco; decimales implícitos,
IFI, C/R/P, CTA/CHQ/EFE; **estado de certificación por versión de layout**);
especiales por banco (Guayaquil BENEFICIARIO+nómina, PACIFIC.BCP, .biz);
COBRANZAS (Pichincha `CO` con base imponible/cuentas virtuales, Guayaquil
"Solicitudes de Débito", registro de mandatos de débito firmados — plantilla
SEPS); procesamiento de respuestas del banco (cierre automático de lotes,
aceptado/rechazado por línea); importación de estados de cuenta (parsers
Excel por banco + MT940) con conciliación automática; lotes amarrados a
`account.payment`/moves/nóminas (pago+retención en un archivo — BGR `RE`),
desacoplados de nómina.
Competencia: Trescloud (cash mgmt 7 bancos), Sistec WISE (Excel), módulo BGR
(un banco). **Ventaja:** 1 motor vs N exportadores; cobranzas + respuestas de
banco = mercado virgen; lotes con peso fiscal (retenciones en archivo).

## 3. RRHH — `l10n_ec_hr_talent` (nuevo) + mejoras a `l10n_ec_hr_payroll`
Features: asistencia multi-dispositivo (huella/face/palm/RFID/QR-cédula) con
offline y geocercas, **auto-clasificación** ordinarias/suplementarias 50%/
extraordinarias 100%/nocturnas 25%, export formato inspección MDT; **motor de
retroactivos** (reapertura de períodos, reliquidación, órdenes de diferencia,
auditoría); talento (ATS, 90/180/360, 9-box + OKR, riesgo psicosocial PEDVAL
58 ítems con registro SUT, igualdad salarial + registro 40h/año, Comité SST,
programa de drogas); finiquitos (calculadora 13 causales, masivos, SUT);
archivos legales nativos (Salarios en Línea CSV, avisos IESS + Cargas Batch,
RDEP XML/F107, teletrabajo); portal del empleado + WhatsApp; expediente LOPDP.
Competencia: Nómina360 (silo de nómina; USD 20/GB storage; app 3.6★), TEA
(desktop legacy), Sinergy (talento pero BPO-first), Factorial/BambooHR (sin
nómina EC), Trescloud (nómina sin talento/SST). **Ventaja:** nómina + talento
+ SST en UNA base; retroactivos first-class; SST/PEDVAL nativo (nadie);
WhatsApp; exportación garantizada (queja #1 = rehén de datos).

## 4. Manufactura — `l10n_ec_mfg` (sobre Odoo MRP)
Features: costeo NIC 2 por absorción (orden/lote), **Estado de Costos de
Producción** (PCGE Elem. 9 — exigido en verificaciones SRI de incentivos),
prorrateo MOD/MOI/CIF por centros de costo, **variaciones estándar vs real**,
costo por kg/lb/caja; cumplimiento (código de lote ARCSA **con
interpretación**, compuertas HACCP, liberación BPM por persona autorizada,
COA ISO 17025 por lote, vida útil, BASC); formulaciones % decreciente base
100 atadas a NSO vigente + control ECO; rendimiento esperado vs real,
subproductos NIC 2, manifiestos RGD (MAE); planta (básculas, código de
barras/RFID, OEE); MRP con estacionalidad agro + maquila (autorización ARCSA
+ matriz Insumo–Producto SENAE, Régimen 21).
Competencia: AS2 (balanzas+costeo, pero on-prem legacy sin IA ni fiscalidad
integrada), SAP B1 (caro/partner-locked), Aquasoft (solo camarón),
Trescloud ("no sabes tu costo de producción real" = su gancho, sin Estado de
Costos/ARCSA). **Ventaja:** el costo real fluye DIRECTO a la capa fiscal
(Estado de Costos, kardex NIC 2 → PCGE) sin consultores; genealogía ARCSA
nativa sobre Odoo actualizable; IA de anomalías de costo.

## 5. Flotas — `l10n_ec_fleet` (nuevo)
Features: **motor de calendario de cumplimiento por recurso** (matrícula por
dígito de placa, RTV 4 intentos 45/30/30, SPPAT, permiso 10 años, COR 2 años,
licencias 5 años, RC, guías Agrocalidad) con alertas por email/WhatsApp,
modelo de multas (25/50/25 USD) y **compuerta legal: cumplimiento vencido
bloquea despacho y liquidación**; maestro vehicular (VIN, avalúo SRI →
rodaje/IPVM, tier SPPAT por cc, bóveda documental); mantenimiento (planes por
km/tiempo, OT, costos/km, inactividad); combustible (tarjetas/GPS/CANBUS,
bandas ICE para simulación); multas CIC/CVI + peajes/TAG; choferes (clase y
vencimiento de licencia, jornada MDT-2015-0262: descanso 48h, nocturnidad
25%, descansos compensatorios, viáticos, enlace a nómina IESS/décimos).
Competencia: Vigilo (GPS+combustible), Drivin (rutas IA sin ley EC),
4transports/Axentra (TMS con fiscalidad delgada). **Ventaja:** nadie combina
motor de cumplimiento con compuerta legal + ley de facturación 2026 (placa,
socio→operadora) + costos de flota en la misma verdad de costos; la
parametrización legal sigue la arquitectura multi-legislación.

## 6. Logística + cadena de frío — `l10n_ec_logistics` + `l10n_ec_cold_chain`
Features: maestro de envíos (guía 06, compuerta de despacho en tiempo real,
POD firma+foto+**temperatura de entrega**, estados de viaje); finanzas de
logística (costo flete/entrega por orden/ruta, liquidación a transportistas —
contratista con retenciones o empleado por planilla —, tarifa delivery como
ingreso 01+IVA, margen por entrega, conciliación con guía 06); cadena de frío
(temperatura por envío/lote con sensor/calibración, límites HACCP por
producto como datos citados, ruptura = flag + acción correctiva SIN reescribir
el dato, higiene del vehículo NTS 161–163, telemetría reefer); TMS-lite
(órdenes de carga, asignación, gastos/facturas por viaje, tracking al
cliente); economía InDriver registrada al aceptar (wallet, liquidación,
comisión facturada como servicio).
Competencia: Jarygom (telemetría de temperatura standalone), SAFI/Axentra
(gastos+POD), Kameleon (last-mile sin fiscalidad). **Ventaja:** toda entrega
enlaza lote + guía 06 + comprobante + registro térmico con verdad fiscal EC
— nadie más; acoplado al Mercado Soma.

## 7. Fiscalidad del mercado — `l10n_ec_market_fiscal`
Features: automatización documental por tipo de vendedor (03 no obligados /
01 obligados / 06 transporte / 07 retenciones / 08-09 correcciones) — Odoo
emite, el mercado jamás fabrica, todo idempotente; motor de comisiones+fees
(comisión por transacción + suscripción/servicios, **incidencia: lo paga el
usuario**, tasas = configuración del operador, todo fee facturado 01+IVA,
auditable por transacción); documentos inter-compañía partner-to-partner
entre tenants.
Competencia: Cado (marketplace B2B sin automatización fiscal), marketplaces
genéricos (sin fiscalidad EC). **Ventaja:** único mercado donde cada compra
emite la cadena documental EC correcta con retenciones y fees auditables.

## 8. Pagos — `l10n_ec_payments`
Features: DeUna QR (6M usuarios — obligatorio), PayPhone (link/QR/Tap),
un gateway de tarjetas (Kushki/Datafast/PagoPlux/PayVálida), pagos
divididos, conciliación de caja por método, cobranza WhatsApp; conciliación
de liquidaciones de tarjetas (RECAP Datafast → bruto vs neto vs retenciones).
Competencia: Trescloud (DeUna/Nuvei como add-ons, sin motor de conciliación).
**Ventaja:** pagos + liquidación + retenciones fiscales en un solo flujo.

## 9. Provisionamiento y verticales — extensión de `l10n_ec_vertical`
Features: registro multi-vertical (17 códigos, datos-no-código), DB-por-tenant
desde plantillas por industria, wizard (autofill RUC, unión de
`derive_modules` multi-vertical), pipeline idempotente (verify_ruc →
create_db → sync → derive → admin → smoke).
Competencia: cobranza por RUC/empresa y tenants genéricos. **Ventaja:**
provisionamiento SaaS por industria en minutos; multi-vertical por operador
(finca + restaurante).

## 10. Transversales (el multiplicador)
Capa IA (Voyant + asistente MCP + anomalías de nómina + señales logísticas,
con reglas de honestidad); toolkit LOPDP; exportador TXT SCVS; tesorería/caja
chica; herramientas de migración desde Contífico/Alegra; SLOs medidos
(p95 ≤100 ms, ≥500 escrituras/s, 0 duplicados bajo tormenta) — nadie en el
mercado EC publica SLOs.

---

## Por qué ganamos — 6 ventajas estructurales
1. **Una sola base:** nómina+talento+manufactura+flotas+mercado+fiscal en un
   sistema — la competencia obliga a comprar 3-4 productos e integrarlos
   (queja #1 del mercado).
2. **La ley como código de packs verificado:** cada regla 2026 testeada y
   citada de fuente primaria — vs "ERPs genéricos traducidos" y Excel manual.
3. **IA honesta y agentic-ready:** gateway MCP idempotente vs IA de marketing.
4. **Profundidad vertical inigualada:** cannabis/THC, cadena de frío,
   agro-exportación (EUDR/DAE/UNIBANANO), Mercado Soma — atados a la verdad
   fiscal.
5. **Fiabilidad como producto:** SLOs medidos, cero duplicados, exportación
   garantizada, precio transparente multi-RUC (vs USD 20/GB de Nómina360 y
   cobro por empresa de Contífico).
6. **Arquitectura multi-legislación:** el mismo núcleo sirve a cualquier país
   — la localización se vuelve data/law pack.

## Honestidad — condiciones de la ventaja
Certificación bancaria pendiente (convenios por banco); catastro SRI con
plazos vencidos (acción legal inmediata); afirmaciones de paridad = feature
sets publicados, validación final en demos del RFP; nada se despliega hasta
que el usuario levante el FREEZE.
