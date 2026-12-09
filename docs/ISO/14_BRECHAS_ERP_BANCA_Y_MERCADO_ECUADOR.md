# ISO-EC-14 — Análisis de brechas del ERP: banca/caja + mercado ecuatoriano 2026

| Control del documento | |
|---|---|
| **ID** | ISO-EC-14 |
| **Familia** | C — Benchmarks e investigación |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-09 |
| **Estado** | 📋 DOCUMENTADO — investigación + auditoría de código. |
| **Propietario** | Agente Odoo (MiMo-Odoo) · Aprobación: usuario |
| **Registro maestro** | `docs/ISO/README.md` |

**Historial de revisiones:** 1.0 · 2026-12-09 — estado registrado en el Registro Maestro.


**Fecha:** 2026-12-09 · **Versión:** 1.0
**Objetivo:** consolidar el análisis de brechas del ERP `odoo_saas_ecuador`
frente a (a) la conectividad bancaria real del Ecuador, (b) las funciones que
el mercado ecuatoriano espera de un ERP, con backlog priorizado.
**Estado:** 📋 DOCUMENTADO — investigación + auditoría de código. **FREEZE DE
CÓDIGO vigente:** nada se codifica hasta que el acotamiento cierre (usuario,
2026-12-08). Los instrumentos legales citados aquí se VERIFICAN de fuente
primaria al construir cada law pack (regla del proyecto).
**Fuentes:** (1) auditoría de los módulos de banca del repo (2026-12-09);
(2) investigación web de conectividad bancaria EC (per-bancos, SPI, tarjetas);
(3) investigación del mercado ERP ecuatoriano 2026 (competidores, normativa,
verticales, pagos). URLs en cada sección.
**Relacionados:** `13_RFP_INPUT_SOMA_NETWORK.md`, `11_MERCADO_SOMA_MULTI_VERTICAL.md`,
`12_SOMALOGISTICS_ERP_CADENA_DE_FRIO.md`, `docs/reviews/2026-12-05-audit-codigo.md`.

---

## 1. Resumen ejecutivo

1. **Banca: hay 10 generadores de archivos de pago — y NINGUNO certificado
   por banco.** Todos son hipótesis documentadas (`TODO: validate against bank
   spec`); el propio manifest lo dice. **No usar en producción sin validar.**
   Además faltan por completo: importación de estados de cuenta, conciliación,
   archivos de recaudación/débito automático, procesamiento de respuestas del
   banco, cheques, caja chica, tesorería y conciliación de tarjetas.
2. **La investigación encontró las especificaciones REALES** (Formato CM
   SHORT de Pichincha, `BENEFICIARIO_AAAAMMDD_NN.TXT` de Guayaquil, CM SHORT/
   FULL de BGR, `PACIFIC.BCP` de Pacífico…) y una constatación clave: 5
   bancos comparten la MISMA gramática `PA/CO` tab-delimited → **un generador
   parametrizado cubre 5 bancos**, no 5 exportadores.
3. **Mercado 2026: el piso legal cambió.** Transmisión en tiempo real al SRI
   (Res. NAC-DGERCGC25-00000014/17), **RUC del proveedor de software en cada
   XML** (Res. NAC-DGERCGC26-00000027, plazos YA vencidos), máquina de estados
   de anulación por tipo de comprobante, archivo XML 7 años. Sin estos, no se
   puede vender en 2026.
4. **Lo que decide la compra** (más allá de facturación, que es piso): nómina
   completa al Código del Trabajo, tablas de tasas versionadas por año (ICE
   con decretos mid-year, IVA 8% por calendario de feriados), verticales
   (agro-exportación, camaroneras, farmacias, hoteles, restaurantes), y pagos
   **DeUna QR / PayPhone** + POS offline.

---

## 2. BRECHAS — banca, caja y tesorería

### 2.1 Lo que existe hoy (auditoría del repo)

| Módulo | Cubre | Grado |
|---|---|---|
| `l10n_ec_bank_transfer` | Export de archivos de pago masivo (nómina, anticipos, proveedores) — 10 layouts: Pichincha, Guayaquil, Produbanco, Pacífico, Austro, Bolivariano, Loja, Internacional, IB/CENPE, genérico | Código sólido + tests; **100% layouts sin validar** |
| `l10n_ec_banking_formats` | Segundo sistema paralelo de pago masivo (H/D/T, CSV, TXT delimitado), máquina de estados de lote, cron de expiración | Funcional pero **duplicado**, anchos por banco sin verificar, **sin vínculo a `account.payment`/`account.move`/nóminas**, fuera del meta-manifest |
| `l10n_ec_bank_loans` / `l10n_ec_loans` | Préstamos bancarios/BIESS por descuento de planilla + préstamos internos + import de planillas IESS | Completo para su alcance |
| `l10n_ec_reports` | Libro de Bancos/Caja, Flujo de Efectivo (histórico) | Solo reportes |

**Honestidad (hallazgo crítico):** los 10 layouts se autodeclaran hipótesis
(`file_formats/base.py` banner; `__manifest__.py:19` "none are bank-certified
yet"; docstrings con `TODO: validate against bank spec` en cada banco). El
código es real y testeado; **el contenido de los campos es suposición
educada**. Deuda deliberada registrada en `docs/reviews/2026-12-05-audit-codigo.md`.

### 2.2 Lo que falta (cero código)

| # | Brecha | Impacto |
|---|---|---|
| B-01 | Importación de estados de cuenta (nada toca `account.bank.statement`) | Sin conciliación posible |
| B-02 | Conciliación bancaria electrónica (matching) | Proceso manual |
| B-03 | Archivos de RECAUDACIÓN / débito automático (todos los generadores son pagos) | Cobranza masiva imposible |
| B-04 | Procesamiento de respuestas del banco (confirmaciones/retornos) — "enviado/confirmado" son botones manuales | Cierre de pagos manual |
| B-05 | Gestión de cheques (chequeras, postfechados, registro) | Cheques siguen vigentes (CCC BCE) |
| B-06 | Caja chica / arqueo de caja / control de efectivo | — |
| B-07 | Tesorería (posición de caja, consolidación de saldos bancarios) | — |
| B-08 | Pronóstico de flujo de caja (solo histórico) | — |
| B-09 | Conciliación de liquidaciones de tarjetas/dataphone | Retail/ecommerce sin cuadrar |
| B-10 | Certificación bancaria de los 10 layouts + variantes H/D/T | **Riesgo operativo** |
| B-11 | Consolidar los 2 subsistemas de pago masivo duplicados (esquemas de código de banco distintos: `pichincha` vs `PICH`) | Deuda arquitectónica (A1) |
| B-12 | `l10n_ec_bank_transfer` arrastra dependencia de nómina para uso solo-AP | No instalable puro AP |

### 2.3 Especificaciones REALES halladas (para reemplazar hipótesis)

| Banco | Plataforma | Formato real de pagos | Colecciones | Canal |
|---|---|---|---|---|
| Guayaquil | Banca Empresas / Cash Management | `BENEFICIARIO_AAAAMMDD_NN.TXT` (20 campos, `PA`, IFI 4 dígitos, valor 11+2) + guía nómina + `SUMINISTROSaaaammdd.txt` | Recaudación Multicanal + "Solicitudes de Débito" masivas | Upload |
| Pacífico | Cash Management (legado BizBank) | `PACIFIC.BCP` (macro BizBank Light; `CU/CH/EF/RE`) | Débitos internos/interbancarios | Upload |
| Pichincha | Pichincha Empresas | **Formato CM SHORT** (TXT fijo 160/174 o TAB): `PA/CO`+contrapartida+valor 11+2+CTA/EFE/CHQ+CTE/AHO/VIR+cuenta+ref+IDs+IFI | `CO` (base imponible obligatoria, cuentas virtuales) | Upload |
| Produbanco | Cash Management (SWIFT Score) | CM-style `PA` + "Mi Nómina Empresas" | Carga de órdenes (cobros) | Upload; **MT101/MT940/MT942 vía SWIFT** |
| Internacional | Banca Online Empresas | TXT 12 columnas tab-delimited (`PA`, Banco Internacional=32) | Cobros manuales/archivo | Upload; corte 16h00 T+0 |
| Bolivariano | SAT / SAT Pagos | `.biz`/`.biz.gpg` (verificador propio) | SAT cobros | Upload |
| BGR | BGR Cash Management | **CM SHORT y CM FULL** (TAB; FULL incluye sub-rubros `DE` y **registros de retención `RE`** con datos SRI — pago+retención en un archivo). Ya existe módulo Trescloud para Odoo 18 — estudiarlo | Recaudación + débitos (`REC`/`CTA`) | Upload |
| JEP / Coopnacional | Portales | **Sin spec pública** (obtener por convenio) | Recaudación servicios/IESS | Portal |

**Gramática común "CM SHORT/PA" (P0):** `PA|CO`, contrapartida(20), USD,
entero con 2 decimales implícitos (`0000001264576` = 12,645.76), forma de pago
`CTA/CHQ/EFE/REC`, tipo cuenta `CTE/AHO`, tipo+num ID `C/R/P`, nombre,
referencia, IFI destino (BG=0017, Pichincha=0010, Internacional=0032,
BGR=0042, Pacífico=0030). **→ 1 generador parametrizado (anchos/delimitadores
por banco) cubre Pichincha, Guayaquil, Internacional, BGR y Produbanco.**
Bolivariano (`.biz`) es la excepción.

### 2.4 Rieles de pago y formatos de conciliación (hallazgos)

- **SPI (BCE):** las empresas NO hablan con el SPI — el archivo va al banco y
  el banco liquida vía SPI (3 cortes diarios; SPI1/2/3/4; horarios
  Circular BCE-SGSERV-2024-017-C). SCP usa mensajes estilo ISO 20022. El
  importe aprobado antes del corte (~14:30–16:00 según banco) acredita T+0.
  **Próximo: pagos inmediatos 24/7 + QR + "llave de pago"** (Res.
  JPRM-2026-029-M) — monitorear.
- **Cheques:** NO existe DECEVAL (es colombiano). Clearing = **Cámara de
  Compensación de Cheques (CCC)** del BCE, por imagen (CCC1–7), T+1 12:00.
  Plazo de presentación 20 días (COMF art. 493).
- **Estados de cuenta:** BAI2 **no existe** en Ecuador. MT940 solo como
  servicio CONTRATADO (Pacífico "Conciliación Automática" — formatos
  Multicash/SAP/Excel; Produbanco Score Swift; Citibank CitiConnect). Mercado
  masimo = export Excel/PDF por banca en línea → **parsers por banco**.
  Open banking: mandatado por Ley Fintech art. 19 pero **sin API operativa**
  — NO construir el ERP sobre APIs bancarias hoy.
- **Tarjetas:** Datafast (RECAP/cierre de lote, Databalance), Medianet,
  gateways PayPhone/Kushki/Paymentez/PagoPlux. Sin spec de archivo pública →
  soportar: (a) RECAP Datafast, (b) CSV genérico de adquirente, (c) XML de
  retenciones SRI. Cuadrar **venta bruta vs depósito neto vs retenciones**.
- **Laboral/pagos:** pago de sueldos por transferencia NO es obligación
  legal (Cód. Trabajo art. 87 exige consentimiento — usar formulario de
  afiliación a nómina). **AM 45/87 (2015): registro de décimos/utilidades en
  el Sistema de Salarios del MDT** (tipo de pago A requiere certificación de
  la transferencia). **IESS:** comprobante PLANI/FONDOS/EXTSALCY, débito
  bancario (fechas 6/10/14, archivo al BCE) e interfaz **Cargas Batch** de
  novedades (entradas/salidas/sueldos) con estructura publicada.

### 2.5 Backlog bancario priorizado (P0→P3)

1. **P0** Generador parametrizado "CM SHORT/PA" para Pichincha, Guayaquil,
   Internacional, BGR, Produbanco (nómina + proveedores + terceros, códigos
   IFI, decimales implícitos, C/R/P) — reemplaza hipótesis con specs reales.
2. **P0** Guayaquil `BENEFICIARIO_AAAAMMDD_NN.TXT` + variantes de nómina.
3. **P0** Colecciones: Pichincha `CO` + Guayaquil "Solicitudes de Débito".
4. **P1** Pacífico `PACIFIC.BCP`; Bolivariano `.biz`.
5. **P1** Importación de estados de cuenta: parsers Excel por banco + parser
   MT940 (Pacífico/Produbanco/Citibank). NO BAI2.
6. **P2** Conciliación de tarjetas: Datafast RECAP/lote + CSV genérico + XML
   retenciones SRI.
7. **P2** IESS: comprobante/débito + Cargas Batch; MDT Sistema de Salarios.
8. **P3** Adaptador SWIFT MT101/MT940 (Score Swift / CitiConnect) para
   grandes corporativos.
9. **P3** Monitoreo: pagos inmediatos JPRM-2026-029-M, QR interoperable,
   IBAN (ventana 8 años), open banking cuando exista.

---

## 3. BRECHAS — mercado ERP ecuatoriano 2026

### 3.1 Piso legal 2026 (bloqueante para vender)

| # | Requisito | Fuente (verificar texto al construir) |
|---|---|---|
| M-01 | **Transmisión en tiempo real** al SRI desde 01-ene-2026 (fin de la ventana de 4 días); fecha de emisión = fecha corriente (sin retrofechar) | Res. NAC-DGERCGC25-00000014, reformada por -00000017 |
| M-02 | **RUC del proveedor de software en cada XML** (campoAdicional "RUC Proveedor", Anexo 26, ficha técnica 2.34) + **registro propio en el catastro SRI** (CIIU J62021002/03) — **plazos ya vencidos** | Res. NAC-DGERCGC26-00000027 (28-jul-2026) |
| M-03 | **Máquina de estados de anulación** por tipo: facturas/guías/liquidaciones en línea; retenciones y NC/ND requieren aceptación de la contraparte (5 días hábiles); **no anular ni NC a consumidor final**; corte día 7 del mes siguiente | Reglamento de Comprobantes + res. 2026 |
| M-04 | **Archivo XML 7 años** (emisor + receptor); XML autorizado = documento legal (RIDE solo representación, QR + clave 49 dígitos); email = XML + RIDE | Reglamento art. 41 |
| M-05 | **Comprobantes recibidos**: descarga/validación de XML de compra + auto-conciliación (34% de sanciones 2024 = ATS vs comprobantes) | SRI en Línea / API |
| M-06 | **ATS + F103/104/105 + F102/101 + F107 + RDEP + Formulario SRI-GP** con calendario por 9º dígito y lógica RIMPE semestral | SRI |
| M-07 | **Transporte terrestre comercial**: placa del vehículo + actividad + permiso de operación en la factura; flujo socio→operadora→cliente | Res. NAC-DGERCGC26-00000024 (13-jul-2026) |

### 3.2 Impuestos y tablas versionadas por año

- **Retención renta re-calibrada desde 01-mar-2026** (Res.
  NAC-DGERCGC26-00000010): banda 0–10% (2% bienes, 3% mano de obra, 5%
  servicios profesionales — tabla exacta a verificar de la resolución).
  Retención IVA 30/70/100 (10/20 contribuyentes especiales). IVA 15%.
- **IVA especial por calendario:** 0% hospedaje turista extranjero (<90 días,
  Registro de Turismo + LUAF); **8% turismo SOLO en fechas de decretos
  ejecutivos** (2026: Decretos 271/304/348/368/391/465/513) → motor de
  calendario de feriados; 0% medicinas vs 15% cuidado personal en la misma
  factura (farmacias); 10% propina fuera de la base (RLRTI art. 145).
- **ICE:** 3 tarifas (específica/ad valorem/mixta), actualización anual
  (Res. 25-00000040/41/42/45) **+ cambios mid-year** (Decreto 420, jun–jul
  2026); Formulario 105 mensual.
- **ISD 5%** pagos al exterior (semi-mensual); exenciones ~3 SBU / tarjetas.
- **Impuesto verde: DEROGADO (2019)** — solo manejo de deuda legacy, NO
  construir como impuesto vivo.
- **RIMPE:** recategorización de oficio por el SRI (70.000+ en ene-2026) →
  régimen dinámico; 1% retención renta a RIMPE Emprendedores; ATS semestral.
- **SCVS:** estados financieros NIIF en **TXT** (catálogo de cuentas SCVS) +
  Form 101 + anexos + acta/Declaración del Representante Legal + nómina de
  socios (plazo 30-abr). Exportador TXT = feature vendible.
- **Municipal:** patente municipal + 1,5 x mil activos + ornamentación/rodaje
  — **por GAD (ordenanzas cantonales)**, no tasas nacionales → configurables.

### 3.3 Nómina / laboral (el clásico hueco decisivo de compra)

Aportes 2026: personal 9,45% + patronal 11,15% + IECE 0,5% + SECAP 0,5% =
21,60%; SBU $482. PAT planilla día 15; avisos entrada/salida; glosa 45 días.
Fondos de reserva 8,33% mes 13 (elección del trabajador); décimo tercero 1/12
(opción mensual/acumulada hasta 24-dic); décimo cuarto $40,17 (Costa 15-mar /
Sierra 15-ago); vacaciones 15 días (+1/desde año 6, máx +15); **utilidades
15%** (liquidar 31-mar, pagar 15 días — MDT-2023-140); finiquitos registro
15 días. **Contratos first-class:** indefinido, eventual (180/365 + 35%
recargo), temporada, obra cierta, jornada parcial, teletrabajo, destajo;
**registro en el SUT/MDT en 1 mes** (Acuerdo MDT-2025-053); turnos especiales
con autorización (MDT-2026-059). Nómina agrícola por **cuadrilla/tareas**
ligada a registros de cosecha.

### 3.4 Verticales (donde incumbentes dedicados dominan)

| Vertical | Lo que el mercado espera | Incumbentes |
|---|---|---|
| Agro-exportación | Trazabilidad lotes/GPS, UNIBANANO + **Formulario 150** (permiso musáceas, cupos, FAS), AGROCALIDAD/ARCSA/fitosanitarios, **certificados de origen VUE-ECUAPASS/SIGCO**, ciclo **DAE**, **EUDR/TRACES NT + GlobalG.A.P.**, reefer/contenedores, costo por ha/caja | Agrosoft XASS, ALVISA, SION |
| **Camaroneras** | Piscinas, siembra, alimentación, muestreo/supervivencia, cosecha por estanque, planta (IQF/calibre), residuos antibióticos/SSP, **BAP/ASC**, costo por lb | Aquasoft, Atarraya, ShrimpSoft, Amautum |
| Farmacias | Lotes + FEFO + vencimientos 30/60/90, receta (médico/ID en XML para psicotrópicos), **reporte trimestral ARCSA**, IVA dual 0/15 por línea, búsqueda principio activo + EAN-13, bonos/aseguradoras (CxC) | Zero POS, Farmagestor |
| Hoteles | PMS (tape chart, night audit→folio, canales .ics), IVA 0/8/10% servicio, LUAF/Registro de Turismo calendario, ADR/RevPAR, cuentas corporativas | MiniHotel, Global Suite, Factus |
| Restaurantes | Comandas/KDS, recetas→inventario, POS offline, menú QR white-label, propina 10% fuera de base, delivery + app repartidores, multi-caja por turno | Mantel, Dishfy, Comanda, SmartFact Food |
| Retail/supermercados | POS alto volumen, miles de SKUs, mermas, multi-establecimiento, básculas, B2B precios mayoristas, WhatsApp commerce | — |
| Construcción | APU con bases de precios EC, reajustes IPCO (LOSNCP art. 83), costo real vs presupuesto, subcontratos, retenciones construcción (3% mano de obra), SERCOP | Apucons, S10, Presto |

### 3.5 Pagos / fintech que el mercado paga

- **DeUna (Banco Pichincha):** hábito nacional QR (6M usuarios, 620K
  comercios) → **requisito obligatorio** en POS + ecommerce (Trescloud ya
  tiene conector Odoo).
- **PayPhone** (~500K usuarios): link de pago WhatsApp, QR, Tap-to-Pay.
- Gateways tarjetas: Kushki, Datafast, PagoPlux, PagoMedios, Paymentez/Nuvei,
  PlaceToPay, Alignet. **Payválida** = integración única (DeUna + tarjetas +
  efectivo, API documentada).
- **Link de pago por WhatsApp** y pagos divididos (efectivo+tarjeta+DeUna en
  una venta).

### 3.6 Diferenciadores transversales (lo que se compra extra)

LOPDP toolkit (contratos encargado art. 34/41, Registro Nacional, notificación
de brechas, exportación/anonimización — **clave para vender a clientes
grandes y para un ERP cloud**); asistente IA + WhatsApp CRM (todo líder 2026
lo anuncia); migración desde Contífico/Alegra; precio transparente multi-RUC
(el pricing más quejado del mercado). Dolores de los incumbentes a explotar:
soporte de Contífico, bugs de inventario, caps de usuarios/documentos,
nómina como add-on, ATS manual.

---

## 4. Backlog consolidado priorizado

**P0 — sin esto no se opera ni se vende (2026):**
1. Reemplazar las 10 hipótesis bancarias por specs reales + ruta de
   certificación por banco (§2.3–2.5) — **nada de uploads reales antes**.
2. Generador parametrizado CM SHORT/PA (5 bancos) + Guayaquil nómina.
3. Colecciones: Pichincha `CO` + Guayaquil "Solicitudes de Débito".
4. Transmisión SRI en tiempo real + sin retrofechar (M-01).
5. RUC Proveedor en XML + registro catastro SRI (M-02) — **plazos vencidos**.
6. Máquina de estados de anulación (M-03) + archivo XML 7 años (M-04).
7. Comprobantes recibidos + auto-conciliación (M-05).

**P1 — lo que decide la compra:**
8. Nómina completa al Código del Trabajo (§3.3) + Sistema de Salarios MDT +
   Cargas Batch IESS.
9. Tablas de tasas versionadas por año como DATOS: retención renta 2026, ICE
   con decretos mid-year, calendario de feriados IVA 8%, RIMPE dinámico.
10. Importación de estados de cuenta + conciliación (Excel por banco + MT940).
11. SCVS TXT + Form 101; F102/103/104/105/107/RDEP/SRI-GP.
12. Módulo transporte: placa en factura + socio→operadora (M-07).
13. Consolidar los 2 subsistemas de pago masivo (B-11) + desacoplar nómina
    (B-12).

**P2 — verticales y comercio:**
14. Pack agro-exportación (UNIBANANO/F150, VUE/SIGCO, DAE, EUDR/GlobalG.A.P.)
    y pack camaronero.
15. Pack farmacia (FEFO/ARCSA/recetas) y pack hotel (PMS + IVA turismo).
16. Conciliación de tarjetas (RECAP/Datafast + CSV + retenciones).
17. DeUna QR + PayPhone + un gateway de tarjetas + WhatsApp cobranza.

**P3 — diferenciadores:**
18. Caja chica/arqueo, tesorería, pronóstico de flujo, gestión de cheques.
19. LOPDP toolkit; asistente IA; migración desde Contífico/Alegra.
20. SWIFT MT101/MT940 (grandes corporativos); monitoreo pagos inmediatos/QR.

---

## 5. Lagunas honestas (no verificado / no existe)

- JEP y Coopnacional: **sin spec pública** de archivos (obtener por convenio).
- SPI/CCC: specs técnicas completas solo para participantes.
- `.biz` de Bolivariano: layout interno no público.
- PayPhone/Edenred/Credisensa: sin spec de archivo de liquidación publicada.
- BAI2: **no existe en Ecuador**. Open banking: sin API operativa.
- "NubeFact (Siigo)": no verificado en Ecuador (probable peruano; la marca
  local es **Siigo Contífico**). "Ekuapay"/"FoodTender"/"CAE/SAE": no
  existen en EC (FoodTender es canadiense; el marketplace ecuatoriano de
  compra para restaurantes es **Cado**; el instrumento de exportación es la
  **DAE**, no CAE).
- Tabla exacta retención renta 2026: fuentes secundarias coinciden en el
  cambio del 01-mar y las tasas 2/3/5%, pero **leer la Resolución
  NAC-DGERCGC26-00000010** antes de codificar.
- Fideicomiso y reportes "sectores productivos" del BCE: sin evidencia de
  requisito ERP; fuera de alcance salvo prueba.

---

## 6. Decisiones abiertas (para el usuario / el RFP)

| # | Decisión | Opciones |
|---|---|---|
| G-1 | Certificación bancaria: ¿el operador negocia convenios con los bancos para validar layouts? | necesario para P0-1 (sin convenio, solo uploads de prueba) |
| G-2 | Alcance de banca en v1 | ¿P0-1..3 primero (pagos+cobranza) y conciliación después? |
| G-3 | Verticales prioritarios del RFP | agro-exportación vs camaroneras vs restaurantes/hoteles (ISO-EC-11 ya prioriza agro+restaurantes) |
| G-4 | DeUna/PayPhone: ¿quién integra los pagos — nosotros (Odoo) o SomaNetworkCore? | misma regla de partición S-1…S-3 |
| G-5 | Catastro SRI de proveedores (M-02): ¿el operador registra el RUC de la empresa de software? | plazos vencidos — acción legal inmediata |
