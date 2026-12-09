# ISO-EC-15 — Benchmark RRHH + revisiones Manufactura y Flotas/Logística (EC)

| Control del documento | |
|---|---|
| **ID** | ISO-EC-15 |
| **Familia** | C — Benchmarks e investigación |
| **Versión** | 1.1 |
| **Fecha** | 2026-12-09 |
| **Estado** | 📋 DOCUMENTADO — benchmark + auditoría de cobertura propia. |
| **Propietario** | Agente Odoo (MiMo-Odoo) · Aprobación: usuario |
| **Registro maestro** | `docs/ISO/README.md` |

**Historial de revisiones:** 1.1 · 2026-12-09 — estado registrado en el Registro Maestro.


**Fecha:** 2026-12-09 · **Versión:** 1.1 (Parte A RRHH + Parte B Manufactura +
Parte C Flotas/Logística completas)
**Objetivo:** benchmark de los sistemas especializados de RRHH/nómina/talento
"best in class" del Ecuador — **copiar y superar** su funcionalidad,
customizada en Odoo — más las revisiones completas de Manufactura y de
Gestión de Flotas/Logística contra la localización ecuatoriana.
**Estado:** 📋 DOCUMENTADO — benchmark + auditoría de cobertura propia.
**FREEZE DE CÓDIGO vigente** (usuario, 2026-12-08). Instrumentos legales
citados: verificar texto de fuente primaria al construir cada law pack.
**Relacionados:** `14_BRECHAS_ERP_BANCA_Y_MERCADO_ECUADOR.md` (misma metodología),
`13_RFP_INPUT_SOMA_NETWORK.md`, `12_SOMALOGISTICS_ERP_CADENA_DE_FRIO.md`.

---

# PARTE A — BENCHMARK DE RRHH / NÓMINA / TALENTO (ECUADOR 2026)

## A.1 Ranking de los mejores en su clase (presencia de mercado EC)

Sin estudio de market-share auditado: ranking inferido de clientes declarados,
longevidad y directorios. Todos los números son auto-reportados por vendors.

| # | Sistema | Tipo | Por qué gana |
|---|---|---|---|
| 1 | **Nómina360** (Samborondón) | SaaS nómina+talento | La funcionalidad EC más documentada (11 áreas Core-HR + 8 módulos), integra a SAP B1/BC/Oracle, liquidación de vacaciones separada, "Verificación de Salarios" vs SBU |
| 2 | **TEA Software / Grupo TEA** (Quito) | Suite legada (40 años) | Parametrización extrema, "Fiscal del Personal", presupuesto de nómina, generador de reportes |
| 3 | **Sinergy & Lowells** | Nómina + HCM + BPO | El talento más amplio local: ATS, evaluaciones 90/180/360, LMS, comunicaciones internas |
| 4 | **e-volution/Evolution** (Quito/Guayaquil) | HCM + nómina | Fórmulas de nómina definidas por usuario, simulación presupuestaria, retroactivos, auditoría |
| 5 | **SquareNet** (24 años) | Nómina + asistencia + RH | 300+ funciones, 90+ reportes, bloqueo de períodos + auditoría por cambio, control de acceso |
| 6 | **ATDI / SIAP** | HCM cloud + outsourcing | Única con **Salud Ocupacional y Seguridad Industrial** + pay variable, viáticos |
| 7 | **SAE Cloud** | Nómina + RH | Casos complejos: destajo, acuerdos de salario neto, recontrataciones |
| 8 | **Runa** (regional) | Plataforma people | UX moderna, asistente IA, biometría facial/palma — nómina EC aún "PRONTO/BETA" |
| 9 | **Humand** | Experiencia del empleado | Comunicación/cultura: expediente, firma-e, workflows, encuestas, canal de denuncias |
| 10 | Contífico/Perseo/ContaWeb/iDrix/IKERP/… | ERPs con add-on de nómina | Baratos, "good enough" para pocos empleados |

**Internacionales** (venden talento, NO cumplimiento EC): Factorial (17k+
empresas, **sin localización de nómina EC**), Sesame HR, Personio, BambooHR,
Rippling ("el punto débil de LATAM es la nómina local"), Workday, SAP SF ECP
(alcance EC "a confirmar"), Deel/ADP/Papaya (EOR). **Softland RRHH: presencia
EC no verificada.**

**Ecosistema Odoo EC (nuestro campo):** Trescloud (Gold #1, autor de la
localización: "12 tipos de rol sobre 10 estructuras salariales, 130+ reglas
de ley", IESS/décimos/fondos/utilidades, F107/RDEP, 4 archivos al Estado,
cash management 7 bancos); INTI Tecnología; Atómico; **NextGen (biometría +
nómina EC Odoo + RFID por tareas en plantas — prueba de que Odoo compite en
nómina compleja)**.

## A.2 Checklist maestra de funcionalidad (copiar y superar)

Grupos (de los líderes): **A** motor de nómina (multi-frecuencia, destajo y
comisiones, **reparto 10% servicio** — solo Nómina360, décimos mensual vs
acumulado por región, fondos, utilidades 10/5%, proyección IR + reliquidación
mensual, **retroactivos** ("la prueba de fuego"), salario neto, multi-RUC,
presupuesto de nómina, bloqueo de períodos con auditoría) · **B** archivos
legales (planilla IESS + cuadre, avisos entrada/salida/modificación/variación,
descuentos BIESS, **RDEP XML + F107 PDF**, **CSV Sistema de Salarios/SUT**
para décimos/utilidades/salario digno, reporte MDT, reporte INEC, **export de
marcaciones en formato de inspección MDT**, certificados automáticos) ·
**C** contratos y ciclo de vida (todos los tipos + registro SUT, prueba,
altas/bajas masivas, **finiquitos individuales y masivos**, expediente digital)
· **D** asistencia (relojes biométricos de cualquier marca — huella/face/palm/
RFID/QR-cédula, tablet/celular como reloj + **offline**, GPS/geocercas,
planificación de turnos rotativos/nocturnos, **auto-clasificación ordinarias/
suplementarias 50%/extraordinarias 100%/nocturnas**, atrasos/almuerzo,
integración a nómina, control de acceso) · **E** permisos (kardex de
vacaciones, **liquidación de vacaciones separada de nómina** — solo N360,
maternidad/incapacidad/no remunerados, aprobaciones multi-nivel) · **F**
préstamos/anticipos (cuotas con auto-descuento, quincena, descuentos a
terceros — seguros/convenios, pensiones alimenticias, viáticos/multas) ·
**G** reclutamiento/onboarding (ATS + portal, CV, workflows, firma-e) ·
**H** desempeño/talento (90/180/360, 9-box + planes de crecimiento, OKR,
perfiles, sucesión, clima/eNPS/**evaluación de riesgo psicosocial**,
reconocimiento, canal de denuncias, **verificación de salarios vs SBU/
sectorial + actualización masiva**) · **I** capacitación (LMS, inducción,
registro con descuentos ligados a nómina; SECAP/IECE = hueco del mercado) ·
**J Salud Ocupacional y Seguridad Industrial (SST) — HUECO ABIERTO** ·
**K** autoservicio/experiencia (portal + apps, boletas, certificados,
solicitudes con aprobación, **notificaciones WhatsApp = nadie las tiene**) ·
**L** organización/documentos (organigrama, puestos, expediente, workflows,
LOPDP débil en todos) · **M** analítica/plataforma (70–100+ reportes,
constructores, Power BI, asiento contable automático, **archivos de cash
management bancario** — misma costura que ISO-EC-14 §2, API REST solo N360) ·
**N** IA (mayormente marketing: asistente RH, turnos automáticos, detección de
anomalías de nómina — verificar en demo).

## A.3 Especificación legal EC (la spec real — 2026)

Valores 2026: **SBU USD 482**; IESS 9,45% personal / 11,15% patronal; total
costo laboral ≈ +38%. Ventanas y obligaciones clave:
1. **Décimo tercero** (1/12, dic 1–nov 30, pago 24-dic o mensual si pidió):
   registro en **Salarios en Línea (SUT)** 5-ene→5-feb (9º dígito 1–5) /
   6-feb→6-mar (6–0). Multas USD 200 no presentar / 100 extemporáneo.
2. **Décimo cuarto** (1 SBU): Costa/Galápagos 15-mar (registro 20-mar→21-may);
   Sierra/Amazonía 15-ago (registro 20-ago→21-oct). También pensionados.
3. **Utilidades 15%** (10% iguales + 5% cargas familiares): liquidar 31-mar,
   pagar 15 días; registro Salarios en Línea (ventana 2026 ampliada).
4. **Salario digno** (AM MDT-2026-087, ejercicio 2025): compensación de
   diferencia vs salario digno; intento de pago a ex-trabajadores.
5. **RDEP + F107 (SRI):** anual; F107 entregada a cada trabajador en enero;
   XML validado por DIMM; RDEP cruza con retenciones mensuales.
6. **IESS:** planilla de aportación, avisos entrada/salida/modificación/
   variación de sueldo, descuentos BIESS, fondos acumulados, cuadre.
7. **SUT/MDT:** registro de contratos + novedades + actas; **teletrabajo**
   (registro 30d/15d, 12h desconexión, equipo provisto/compensado);
   **igualdad salarial** (reporte anual enero — primero hasta 30-nov-2026 —
   + **40h/año de capacitación para todo el personal** + certificación +
   pagos retroactivos de brecha); **Plan de Igualdad** SUT para 50+ trabajadores;
   **riesgos psicosociales + PEDVAL** (10+ trabajadores, registro anual SUT,
   vigencia 12 meses, chequeos aleatorios desde 31-jul-2026); Reglamento de
   Higiene y Seguridad; Comité SST (50+); programa de drogas; **jornada 40h /
   "jornada eficiente"** (hasta 10h/día × 5 días con banco de horas; horas
   extras 50%/100%/recargo nocturno); validación salario vs SBU/sectorial;
   readiness de inspección (marcaciones en formato MDT).
8. Certificados de trabajo, finiquitos con todos los rubros, reporte INEC,
   jubilación patronal.

## A.4 Cobertura propia vs checklist (auditoría del repo)

| Tenemos (profundidad legal) | Nos falta (ciclo de talento y SST) |
|---|---|
| `l10n_ec_hr_payroll` (8 modelos: planilla IESS oficial, décimos, fondos, utilidades, IR), `contract_types`, `work_schedule`, `vacation`, `maternity_leave`, `hr_leaves`, `bonuses`, `disability`, `training`, `employee_loans`, `loans`, `iess_complement`, `bank_loans` | Reloj biométrico / marcaciones (hardware, offline, auto-clasificación de horas) · ATS/reclutamiento · desempeño 90/180/360 · SST/psicosocial (PEDVAL) · portal del empleado + app · finiquitos masivos · retroactivos robustos · simulación presupuestaria de nómina · verificación vs SBU · formato MDT de marcaciones · WhatsApp · igualdad salarial (reporte + 40h capacitación) · exportación completa garantizada |

## A.5 Estrategia para copiar y superar (de las quejas del mercado)

1. **Unificar nómina + talento en UNA base Odoo** (el mercado obliga a elegir
   entre suites de nómina y suites de talento — esa dicotomía es el dolor #1).
2. **Retroactivos de primera clase** ("prueba de fuego" que nadie maneja bien).
3. **SST + riesgo psicosocial/PEDVAL + igualdad salarial** como módulos nativos
   (hueco abierto: solo ATDI/N360 tocan algo).
4. **Archivos legales nativos, no "exporta a Excel":** Salarios en Línea,
   RDEP/F107, avisos IESS, formato MDT de marcaciones — con cuadre automático
   (34% de sanciones 2024 = inconsistencias ATS/comprobantes; mismo principio).
5. **WhatsApp** para flujos de RH (boletas, solicitudes, aprobaciones) — nadie
   lo anuncia.
6. **Exportación completa de datos garantizada en contrato** (rehén de datos =
   queja líder; TEA lo documenta mejor → lo igualamos y lo ponemos en el SLA).
7. **Soporte con perito en nómina + SLA** (soporte de Contífico/Siigo es la
   queja #1 del mercado).
8. **Precio transparente multi-RUC sin storage sorpresivo** (N360 cobra
   USD 20/GB después de 1 GB — diferenciador).

## A.6 Honestidad — no verificado

"AVAL" = buró de crédito, NO es RRHH. "Grupo Asesor/Sistemas Integrales/
Talento Humano" = genéricos no verificables. Softland RRHH: EC no verificada.
Runa nómina EC = "PRONTO/BETA". SAP SF ECP EC = "a confirmar". Conteos de
clientes = auto-reportados. Sitios de comparación = lead-gen/afiliados
(comparasoftware, mejorerpecuador, NominApp con testimonios fabricados).
Cálculo de salario digno 2026, jubilación patronal, SECAP/IECE y fondos de
reserva de construcción: **validar con abogado laboral antes de codificar**.

---

# PARTE C — FLOTAS / LOGÍSTICA TERRESTRE: REVISIÓN COMPLETA (ECUADOR 2026)

## C.0 Dos correcciones de base (importantes)

1. **El SOAT ya NO existe.** Fue reemplazado en 2015 por el **SPPAT**
   (Seguro Privado de Accidentes de Tránsito, Decreto Ejecutivo 805). La
   **tasa SPPAT se paga junto con la matrícula anual** (Norma Técnica
   Res. 001-D-SPPAT-2025, RO 110, 26-ago-2025; ej. USD 26,74 auto 1500–2499cc
   0–9 años; recargo 15%/mes; **EVs exentos**). Tratar como doc habilitante
   de matriculación.
2. **El "impuesto verde" (IACV) está muerto:** derogado definitivamente
   16-ago-2019 (Ley Derogatoria, 2do Sup. RO 19). Solo legacy/planes de pago
   como módulo read-only. **Nunca como impuesto vivo** (coincide con ISO-EC-14
   §3.2).

## C.1 Checklist regulatorio vehicular (calendario de cumplimiento)

| Documento | Periodicidad | Autoridad | Detalle clave |
|---|---|---|---|
| **Matrícula** | Anual (doc válido 5 años) | ANT/GAD | Calendario por **último dígito de placa**: 1→feb … 0→nov (ene=mora/anticipados; dic=con multa) |
| **PAC / tarjeta de circulación** | Anual (tras RTV + pago) | GAD/AMT | — |
| **RTV** | **Anual, todas las categorías** | CRTV licenciadas | Hasta **4 intentos**: 2° dentro de **45 días** (gratis), 3° y 4° en 30 días; vehículos nuevos exentos 3 períodos; >30.000 km/año = uso intensivo (Res. 025-DIR-2019-ANT) |
| **Permiso de operación** (carga comercial) | **10 años** | ANT | Carga pesada ≥3,51t = concesión. **Nuevo Reglamento Res. 011-DIR-2026-ANT (vigente 8-jul-2026):** notificaciones electrónicas, trámites digitales, títulos habilitantes y cupos |
| **COR** (Certificado de Operación Regular) | **2 años** | MIT/ANT | Báscula (peso vacío), dimensiones, fotos, permiso vigente; verificación **SITOP**; COE para cargas indivisibles. **Umbral en disputa: PBV ≥3,5t (AM 032-2020) vs >2t (prensa ASOLOG) — verificar contra el texto** |
| **Licencias** | 5 años (~USD 110 prof.) | ANT | Profesionales: A1, C, C1, D, E, G. **E** = camiones >3,5t, tráiler, tanqueros (incl. peligrosas) |
| **Mercancías peligrosas** | Autorización por envío | ANT/INEN | **Solo personas jurídicas** (LOTTTSV art. 49); NTE INEN 2266/2288 |
| **Guía de remisión (06)** | Por envío | SRI | Remitente/transportista; **placa**, conductor, mercancía, motivo/sustento (Decreto 430 arts. 27-30); **transmisión en tiempo real obligatoria desde 01-ene-2026 → BLOQUEA el despacho** (conductor+placa se deciden en patio) |
| **Guías de movilización Agrocalidad** | Por envío (validez 24h) | Agrocalidad (Sistema GUIA) | Fitosanitarias/cárnicos; registro de operadores; retenes; tránsito internacional (AFTI) |

**Tributos y tasas:** impuesto a los vehículos/rodaje municipal (COOTAD
arts. 538-542, sobre **avalúo SRI**), IPVM, tasa SPPAT, tasas ANT/RTV
(tarifarios por GAD; Quito 2026 livianos USD 31,56), **multas**: USD 25
calendarización, 50 convocatoria, 25 anual por mora de matrícula. **ICE
combustibles:** bandas mensuales (ajuste día 12, techos +5%/−10%; Extra/
Ecopaís ~USD 3,12→3,08 dic-2026; diésel en banda desde dic-2025 tras fin del
subsidio). Peajes/TAG con facturación por placa.

## C.2 Facturación de transporte 2026 (dura, nueva)

**Res. NAC-DGERCGC26-00000024** (13-jul-2026, deroga la 17-00000295) +
**reforma 00000028** (03-ago-2026):

- **Modelo socio→operadora:** el "socio" registra actividad *"Servicio de
  transporte únicamente de socios o accionistas a operadoras"* con CIIU por
  modalidad (H49220101 alternativo, H49220102 turístico, H49220501 escolar,
  H49230101 carga pesada, H49230501 carga liviana, mixto). **Dos niveles de
  facturación:** socios facturan SOLO a la operadora; la operadora factura al
  cliente final. Costos deducibles **solo** con comprobantes de operadoras
  autorizadas.
- **Tag `<placa>` obligatorio en el XML** de las operadoras (formato ABC1234,
  números de 3 dígitos con relleno de ceros).
- **IVA 0%** (LRTI art. 56.1) + **retención 1% IR** según escenario
  (reforma 00000028: **el cliente retiene 1% cuando la operadora usa unidades
  propias**).
- **`codigoAuxiliar` H492001/H492002 obligatorio desde 01-nov-2025** en
  comprobantes de transporte. Plazos de cumplimiento: 30/45/90 días.

## C.3 Régimen laboral de choferes (MDT-2015-0262 + Código del Trabajo)

Régimen especial **opt-in** para el sector transporte (choferes y ayudantes,
todas las modalidades): jornada especial puede exceder 8h/día con turnos
organizados (la **conducción debe sumar 8h** como jornada ordinaria);
**"tiempo de trabajo" = inicio→fin de la operación, incluidas esperas de
carga/descarga y trámites** (¡el tiempo que el trabajador no dispone libre!);
excesos compensables con descanso equivalente en el mes corriente o siguiente,
si no → recargos CT (suplementarias 50%, extraordinarias 100%); **nocturnidad
19h00–06h00 con recargo 25%**; descanso semanal **48h consecutivas**; IESS
9,45%/12,15%; décimos; utilidades 15%; **finiquitos con 13 causales** (art.
173 — calculadora compliance); viáticos = contractual (reembolso ≠ salario;
Trescloud ya soporta "reembolsos de gastos final/viaje/viáticos"). Nota
académica: la regulación de descansos/conducción es **insuficiente vs UE**
(sin tacógrafo equivalente) — riesgo de fatiga a gestionar con nuestros
controles de jornada, no con una norma inexistente.

## C.4 Benchmark de software (copiar y superar)

| Jugador | Qué hace | Qué copiar |
|---|---|---|
| **Vigilo** | GPS + **CANBUS + control de combustible** (163k+ vehículos) | El set de telemetría: litros/costo por km, ingesta GPS/tarjetas de combustible |
| **Drivin** | TMS con IA (rutas, disrupciones) | Optimización/ETA como señal, no como verdad |
| **4transports** | TMS para cargadores/cooperativas: órdenes de carga, asignación camión+chofer, estados hasta entrega — **soporta ANT, SENAE/ECUAPASS, guía 06** | Competidor funcional directo de `l10n_ec_logistics` |
| **Axentra TMS** | **Control documental** (comprobantes, licencias, guías), rutas+GPS, dashboards, **POD automatizado**, liquidaciones | El módulo documental + POD |
| **SAFI Journey** | App de chofer: viajes, GPS auto, **gastos y facturas por viaje**, reportes por viaje/chofer | Captura de gastos/facturas por viaje en la app |
| **Kameleon** | Last-mile LatAm: pedidos+flota+choferes+pagos, IA ETA/riesgo; **pricing EC US$0,05–0,15/pedido** | Modelo de precios por pedido |
| **Jarygom** | Cadena de frío 0°C a −40°C, **telemetría de temperatura por víaje**, flota propia 3,5–30t | El estándar reefer: temperatura por envío + trazabilidad (encaja con ISO-EC-12 `l10n_ec_cold_chain`) |
| Last-mile | PedidosYa (18 ciudades), PIDA, Delivereo, Gacela, FoodTook | Expectativas de tracking en vivo y panel del comercio |

**Dolores del sector (8.000+ empresas de transporte; ~2% concentra ~80% de
la facturación; costo logístico ≈20% del valor del producto):** Excel +
teléfono + papel; guías llenas a mano; **3–5 días para conciliar entregas vs
facturación**; 35 min de respuesta y 20% de respuestas erróneas; asignación de
rutas por intuición. El gremio (CETCL/ASOLOG) pide digitalización, rutas con
IA y gestión de flotas. **Odoo: NO existe módulo de flotas/transporte en la
localización EC** (`l10n_ec_edi_stock` solo cubre la guía 06 electrónica) —
ese espacio es nuestro.

## C.5 Backlog priorizado flotas/logística

**P0 — bloqueantes de cumplimiento 2026:**
1. **Motor de calendario y alertas de cumplimiento por vehículo/conductor:**
   matrícula (por dígito de placa), RTV (4 intentos 45/30/30), SPPAT, permiso
   de operación (10 años), COR (2 años), póliza RC, licencias (5 años), guías
   Agrocalidad. Alertas email/WhatsApp + modelo de multas (25/50/25 USD).
2. **Capa operativa de guía 06** sobre `l10n_ec_edi_stock`: conductor+placa en
   patio, transmisión en tiempo real que **bloquea el despacho**, catálogo
   motivo/sustento, multi-guía por envío, validez 15 días.
3. **Facturación transporte (Res. 26-00000024/28):** tag `<placa>` en XML,
   socio→operadora de dos niveles con CIIU por modalidad, IVA 0%, retención 1%
   IR (escenarios, incl. unidades propias), `codigoAuxiliar` H492001/02,
   validación de deducibilidad, mapeo ATS.
4. **Resiliencia SRI tiempo real:** transmisión al emitir, reintentos/colas,
   ventana de anulación hasta el 7, flujo NC/ND con aceptación 5 días,
   monitoreo de vencimiento .p12.

**P1 — operación de flota:** 5. maestro vehicular/ficha técnica (VIN, avalúo
SRI → rodaje/IPVM, PBV, cc → tier SPPAT); 6. mantenimiento (planes por km/
tiempo, OT, costos/km, inactividad); 7. control de combustible (patrón
Vigilo) + bandas ICE para simulación de costos; 8. multas (CIC conductor/CVI
vehículo) + peajes/TAG conciliados al costo del viaje; 9. choferes: clase y
vencimiento de licencia, jornada con nocturnidad 25%, suplementarias 50%/extra
100%, descanso 48h, viáticos/reembolsos, IESS/décimos/utilidades/finiquitos
(13 causales); 10. seguros: SPPAT + RC por vehículo + carga.

**P2 — logística:** 11. TMS-lite (órdenes de carga, despacho, asignación,
estados, **POD**, gastos/facturas por viaje, tracking para el cliente);
12. telemetría (GPS/temperatura — Jarygom/cadena de frío ISO-EC-12);
13. integración GUIA Agrocalidad; 14. cumplimiento de pesos (COR, báscula,
SITOP, COE); 15. last-mile (rutas con restricciones, app de chofer, costo por
pedido — patrón Kameleon).

**P3 — inteligencia:** 16. costo/km, utilización, puntualidad, KPIs de
chofer, reportes CO₂/flota EV, planificación asistida, APIs abiertas.

**Encaje con el reparto de roles (ISO-EC-12):** el motor de cumplimiento,
finanzas y facturación viven en **Odoo** (nuestro lado); tracking en vivo,
matching y app del chofer viven en **SomaNetworkCore** (lado SFT) — misma
partición S-1…S-3.

## C.6 Honestidad — no verificado

"Clic2Delivery"/"Vitirr": no existen (probable confusión de nombres).
"SafeTrack" = uruguaya. **Taxímetros: competencia municipal** (Manta los
relanza como app digital) — NO codificar reglas de taxímetro sin chequear
GAD por GAD. **Umbral del COR en disputa** (3,5t vs 2t) — verificar AM
032-2020 + Res. 011-DIR-2026-ANT. RTV: frecuencia anual confirmada en todas
las categorías (sin semestral). Montos exactos SBU/décimo cuarto 2026: no
verificados en esta pasada. Números de las resoluciones de tiempo real
(14/2025, 17/2025): de fuente secundaria — confirmar en sri.gob.ec antes de
citar en documentación legal.

---

# PARTE B — MANUFACTURA: REVISIÓN REAL DEL ALCANCE (ECUADOR 2026)

## B.1 Panorama (el mercado a quien servimos)

Agroindustria = **70% de las exportaciones no petroleras** (USD 23.289M en
2025 = 62,7% del total). Manufactura de alimentos VAB +8,5% (2025). Rubros
dinámicos: cacao/chocolate +23,8%, lácteos +17,8%, **camarón +14,6%**
(procesamiento líder: USD 2.994M/mes; exportación camino a ~USD 8.000M),
atún/enlatados (~600.000 TM/año, "hub" internacional), flores +20,8% volumen,
banano +10,9%, textil USD 1.433M. **Lectura:** el grueso del mercado objetivo
es agroindustria exportadora con **trazabilidad, inocuidad y costeo por lote
como requisitos duros**; manufactura no alimentaria (textil, metal, empaques)
es secundaria con necesidad de costos por orden y estándar.

## B.2 Matriz industria × funcionalidad (resumen)

Crítico (●) común a casi todos: **fórmulas/recetas cuali-cuantitativas,
lotes y trazabilidad, órdenes de producción, costos estándar vs real,
rendimiento, subproductos/mermas/desechos, escala/básculas en planta,
etiquetado INEN**. Específicos: HACCP/BPM/BAP/FDA (alimentos, camarón, lácteos,
farmacéutica); cadena de frío (banano, camarón, flores, lácteos); COA por lote
(cacao, camarón, lácteos, farmacéutica); **ICE de bebidas** (cerveza/azucaradas/
alcohol); MRP con estacionalidad de temporadas/cuotas (camarón, lácteos);
maquila/subcontratación (flores = maquila de empaque, industriales).

## B.3 Competidores (el estándar funcional a copiar y superar)

| Proveedor | Qué fija el estándar |
|---|---|
| **AS2 ERP (ASINFO)** | El más detallado: receta por batch, máquinas/tarifas de operación, rutas, **costeo MOD/MOI/CIF con prorrateo por centros de costo**, básculas en planta, **auto-lote**, órdenes con estados, salida de desecho, kardex, **"listo para ARCSA" y BASC**, vertical Florícola (cadena de frío, trazabilidad de flor) |
| **SAP B1 (Ramo/Inforum)** | BOM/rutas/MRP + **costeo real vs estándar con variaciones**, agroindustria |
| **Agrosoft XASS / Aquasoft / ALVISA** | Camarón: costeo **por piscina/ciclo/libra**, IoT, empacadoras, exportación |
| **Odoo partners EC** | Trescloud ("**no sabes tu costo de producción real**" = su gancho), PLM, Calidad, Mantenimiento, costeo de importaciones; INTI (Manufacturing); Ominec (kardex NIC 2) |

**Correcciones honestas del brief:** "SIGME" **no existe** como ERP industrial
EC (omitir). **ProyecPro no es manufactura** (es ERP para contratistas
HVAC/eléctricos). El estándar competitivo real lo fija **AS2** (costeo
MOD/MOI/CIF + balanzas + ARCSA/BASC) y **SAP B1** (variaciones).

## B.4 Checklist regulatorio de manufactura (verificar texto al construir)

| Área | Requisitos clave | Instrumento |
|---|---|---|
| **ARCSA — NSO alimento procesado** | **Fórmula cuali-cuantitativa (% decreciente base 100%)**, **código de lote + interpretación**, proyecto de etiqueta **RTE INEN 022 (2R)**, proceso productivo, envase, **informe de laboratorio acreditado ISO 17025**, estudios de estabilidad/vida útil, autorización de **maquila** | Res. ARCSA-DE-2022-016-AKRG (R.O. Sup. 234, 20-ene-2023) + mod. ARCSA-DE-2025-007-DASP |
| **BPM/HACCP** | Certificación por **OIA** (acreditados SAE), **"código único BPM"**, inscripción por línea certificada, HACCP/APPCC; **liberación de producto solo tras certificación de la persona autorizada** (farmacéutica: guía FE-B.3.4.2-LF-02-02, ago-2025) | ARCSA |
| **Etiquetado** | Sellos grasas/sal/azúcar, información nutricional | AM 5103 (R.O. Sup. 318, 2014) |
| **Camarón/pesca** | Habilitación sanitaria INP, HACCP, BAP/orgánico para exportación | INP/Agrocalidad |
| **Flores/vegetales** | Registro de operadores de exportación, trazabilidad fitosanitaria | ARCFZ/Agrocalidad |
| **Registro productivo** | **NO existe "Registro Industrial":** aplica **RPN vía RUE** (Min. Producción). El ROP del INEN fue **eliminado** (Acuerdo 18-151, 2018) | Min. Producción |
| **Insumos importados** | **Admisión Temporal Perfeccionamiento Activo (Régimen 21, COPCI art. 149):** maquila/instalación industrial, garantía 100%, **matriz Relación Insumo–Producto**; alternativa **Reposición con Franquicia Arancelaria (art. 150)**. **"Drawback" NO confirmado en EC** | SENAE |
| **Costos/contabilidad** | LRTI art. 19 (exportadores obligados siempre); **Estado de Costos de Producción** exigido en verificaciones de incentivos; **PCGE Elemento 9 + NIC 2** (absorción, desperdicio anormal no inventariable, conjuntos por valor de venta, subproductos → otros ingresos) | SRI / PCGE |
| **ICE bebidas** | Tarifas específicas 2026 (cerveza, alcohólicas, azucaradas; precio ex fábrica; cupo de exención) | Res. NAC-DGERCGC25-00000040/41/42 (R.O. Sup. 194, 30-dic-2025) |
| **Energía** | **ARCONEL** regula (NO el "ICE" costarricense): tarifas 2026 punta/valle → control de consumo eléctrico por planta/centro de costo | ARCONEL-029/25, Res. ARCONEL-009/2026 |
| **Labor en planta** | Nocturna 19h–06h **+25%**; suplementarias +50%/+100%; extraordinarias +100%; convenio + autorización de inspector; **MDT-2026-059** (10h/día × 5 días; recargo suplementario solo >40h/sem) | Código del Trabajo 47/49/55 |
| **Residuos** | **Registro de Generador de Residuos (MAE)** + manifiestos y trazabilidad generación→disposición final | MAE |

## B.5 Dolores del mercado (a superar)

1. **"Solo lo usan como contabilidad"** — el módulo de producción nunca se
   implementa bien (brecha #1).
2. **No saben su costo de producción real** por orden/lote (gancho de
   Trescloud — nuestro objetivo es entregarlo de verdad).
3. Fiscalización SRI como "proyecto aparte" en vez de integrada.
4. Sin integración de planta (básculas, código de barras, IoT) — AS2/Aquasoft
   la venden como diferenciador.
5. Sobre-personalización, migraciones sin validación, go-live "Big Bang".

## B.6 Backlog manufactura — Odoo nativo vs personalización EC

**P0:**
1. **Costos por absorción NIC 2 por orden/lote:** Odoo trae Estándar/Promedio/
   FIFO + valoración automática → falta **Estado de Costos de Producción
   (PCGE Elem. 9)**, prorrateo CIF/MOI por centros de costo, **variaciones
   estándar vs real**, kardex valorizado formato EC.
2. **Trazabilidad bidireccional + código de lote ARCSA** (interpretación de
   lote, rastreo atrás/adelante para retiro, vínculo lote↔MO↔etiqueta).
3. **Subproductos/mermas/desechos con rendimiento esperado vs real** (By-
   Products de Odoo + clasificación reaprovechable/desecho, NIC 2, manifiesto
   RGD).
4. **Formulaciones % decreciente base 100%** atadas a la NSO vigente; cambios
   solo por ECO.
5. **HACCP/BPM en planta:** registro de lote BPM, código único BPM, liberación
   certificada (Odoo Quality como base).

**P1:** 6. COA por lote (ISO 17025) · 7. MES con **básculas + código de
barras** · 8. MRP con estacionalidad agro y lead times de importación ·
9. maquila: autorización ARCSA + matriz Insumo–Producto SENAE · 10. kardex
valorizado conectado a contabilidad.

**P2:** 11. etiquetado RTE INEN 022 con versionado y vida útil · 12. ICE de
bebidas · 13. turnos/jornadas conectados a nómina EC · 14. RGD/MAE ·
15. exportación (certificados de origen, habilitaciones, BAP/orgánico) ·
16. consumo energético ARCONEL por centro de costo.

## B.7 Honestidad — no verificado

"SIGME" sin evidencia (omitir). "Drawback" no confirmado (usan Admisión
Temporal + Reposición con Franquicia). "Registro Industrial" no existe (RPN/
RUE; ROP INEN eliminado 2018). El "ICE" eléctrico costarricense **no aplica**
(energía = ARCONEL). ProyecPro no compite en manufactura. No existe norma EC
de "costos de producción obligatorios para todos los fabricantes" más allá de
NIIF/PCGE y el Estado de Costos en verificaciones de incentivos. Cifras BCE
2025 preliminares; 2026 = proyecciones.
