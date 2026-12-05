# Revisión Arquitectónica — Localización Ecuador (Odoo 18)

**Fecha:** 2026-12-05
**Alcance:** `/Users/macbookpro201916i964gb1tb/Documents/GitHub/odoo_saas_ecuador` — 22 módulos `l10n_ec_*`, `mcp_server/`, `tests/`, `scripts/`, `infra/`, `docker-compose.yml` (~45.500 líneas Python en 282 archivos).
**Método:** revisión estática de solo lectura (manifiestos, modelos, wizards, datos, tests, infraestructura). No se ejecutó Docker ni la suite. Todas las afirmaciones llevan referencia `archivo:línea`.
**Contexto de partida:** suite contenedor 140/140 verde sobre `audit_dod2`; pipeline SRI certificado en vivo (clave → XML QWeb → XAdES-BES → recepción/autorización zeep).

---

## 1. Resumen ejecutivo

La arquitectura tiene un **núcleo sólido y moderno**: motores "pure python" testeables standalone (`l10n_ec_edi/models/xades.py`, `sri_catalog.py`, `access_key.py`, `l10n_ec_reports/report_lib.py`, `l10n_ec_hr_payroll/models/l10n_ec_payroll_calc.py`, `l10n_ec_sut/wizard/sut_utilidades_calc.py`), un pipeline SRI que ya fue certificado en vivo y decisiones deliberadas de "sin datos fabricados" (bloqueos explícitos ante datos faltantes, p.ej. `l10n_ec_edi/models/account_edi_format.py:246-288`). La separación por dominios (base → edi → sri/withholding/stock/pos) es legible y no hay dependencias circulares.

El problema estructural dominante es la **duplicación del loop de transmisión SRI y de la generación de clave de acceso**: existen **5 copias del pipeline** "render → firmar → enviar → clasificar" y **4 copias independientes del algoritmo clave/mod-11**, con semánticas divergentes (estrategias de secuencial distintas, fallbacks fabricados `"001"/record.id`, estados de error distintos). Un segundo foco es el **modelo de retenciones duplicado**: `account.retention` (`l10n_ec_withholding`) y `l10n_ec.retention` (`l10n_ec_sri`) conviven con flujos, vistas y plantillas XML propios, pero solo el primero alimenta el ATS (`l10n_ec_reports/models/l10n_ec_report_common.py:162-198`) — una retención emitida por el segundo camino **desaparece de los reportes legales**.

En multiempresa, el diseño de datos está bien resuelto (configuración migrada a `res.company`, certificado y ambiente por empresa, secuencias por empresa/estab/pto/tipo), pero la **política operativa sigue en `ir.config_parameter` global** (`l10n_ec.auto_send_sri`, `l10n_ec.annulment_day_limit`, `l10n_ec.consumidor_final_*`) y la **consulta de autorización resuelve el ambiente desde `self.env.company`** en vez de la empresa del documento (`l10n_ec_edi/models/sri_service.py:116-117`), lo que atasca comprobantes en "sent" cuando el cron corre en otra empresa.

En infraestructura: `scripts/verify_container_suite.sh` **no puede reportar una suite roja por código de salida** (el `EXIT` del runner no se propaga y el último comando del bloque es un `echo`, `scripts/verify_container_suite.sh:52-57`), corre sobre una DB larga `audit_dod2` (no scratch) y no invoca `tests/run_odoo_tests.py`. No hay CI (no existe `.github/`). El "140/140 verde" es hoy una lectura humana del log, no una señal automatizable.

**Veredicto:** la suite es funcionalmente creíble y certificada, pero el coste de cambio está concentrado en exactamente los puntos donde el negocio evoluciona (nuevos tipos de comprobante, nuevas retenciones, multiempresa). Las mejoras P1-P3 de la §9 reducen el riesgo de regresión sin tocar la lógica fiscal probada.

---

## 2. Mapa de módulos y dependencias

### 2.1 Diagrama textual (grafo de `__manifest__.py`)

```
                              ┌──────────────────────────┐
                              │  Odoo core: base account  │
                              │  purchase stock mail hr…  │
                              └────────────┬─────────────┘
                                           │
                    ┌──────────────────────┼──────────────────────────┐
                    │                      │                          │
             l10n_latam_invoice_document   │                     l10n_ec_income_tax
                    │                      │                     (base,l10n_ec_base)
                    ▼                      │                          ▲
             ┌─────────────┐               │                          │
             │ l10n_ec_base│◄──────────────┤                 l10n_ec_hr_payroll
             │ (identidad, │               │        (hr,hr_contract,account,
             │ catálogos,  │               │         l10n_ec_base,l10n_ec_income_tax,
             │ partners,   │               │         hr_attendance)
             │ wizard)     │               │              │
             └──────┬──────┘               │    ┌─────────┼──────────┬─────────┐
                    │                      │    │         │          │         │
        ┌───────────┼───────────┬──────────┘    ▼         ▼          ▼         ▼
        ▼           ▼           ▼          l10n_ec_loans l10n_ec_  l10n_ec_  l10n_ec_
  l10n_ec_edi  l10n_ec_     l10n_ec_                vacation   sut      bank_transfer
  (base,      vertical     ice                       │         │     (…, l10n_ec_hr_payroll,
   account_edi)(l10n_ec_base)(account,                └────┬────┘      category "Payroll")
        │                │      product)                  ▼
        │                │                          l10n_ec_portal (portal, …, l10n_ec_loans)
   ┌────┼──────────┬─────┴───┐
   ▼    ▼          ▼         ▼
l10n_ec_sri  l10n_ec_   l10n_ec_stock  l10n_ec_pos
(base,       withholding (…,stock)     (point_of_sale)
 account,    (…,account,
 l10n_ec_    mail)
 edi,mail)       │
   │             ├──────────────► l10n_ec_rimpe (account, l10n_ec_base, l10n_ec_withholding)
   │             └──────────────► l10n_ec_reports (l10n_ec_base, l10n_ec_edi, l10n_ec_withholding)
   └───► l10n_ec_customs (stock, account, purchase, mail, l10n_ec_edi, l10n_ec_base)

l10n_ec_agro (l10n_ec_base, l10n_ec_stock, l10n_ec_quality, l10n_ec_vertical, stock, mrp, sale)
l10n_ec_quality (mrp, stock, mail)          l10n_ec_asset (account, mail)

l10n_ec (agregador "un clic"): 27 dependencias — todo lo anterior +
  sale_management, pos_restaurant, crm, project, maintenance, fleet,
  hr_holidays, hr_timesheet, hr_expense  (l10n_ec/__manifest__.py:56-100)
```

**No hay ciclos** (verificado: ningún `l10n_ec_*` depende de `l10n_ec`, y `l10n_ec/__manifest__.py:90-92` lo documenta explícitamente). El grafo es un DAG con `l10n_ec_base` como raíz y `l10n_ec_edi` como segundo nivel — una topología correcta.

### 2.2 Acoplamientos indebidos y frágiles

| # | Acoplamiento | Evidencia | Problema |
|---|---|---|---|
| A1 | `l10n_ec_bank_transfer` → `l10n_ec_hr_payroll` | `l10n_ec_bank_transfer/__manifest__.py:38` | Un módulo de archivos bancarios (nómina, adelantos **y pago a proveedores**) arrastra toda la cadena de nómina (`hr`, `hr_contract`, `hr_attendance`, `l10n_ec_income_tax`). El caso "pago a proveedores" no necesita nómina: hoy es imposible instalarlo sin HR. |
| A2 | Colisión de nombres con módulos oficiales de Odoo | `infra/official_shadows/README.md:1-25`, `docker-compose.yml:108-113` | `l10n_ec` y `l10n_ec_stock` se llaman igual que los módulos oficiales de Odoo 18. Se neutralizan montando directorios vacíos sobre `/opt/odoo/addons` — un hack de filesystem que depende del orden de escaneo de `odoo.addons.__path__`. Cualquier despliegue que no use este compose (OCA, SaaS multi-tenant, un cliente que instale por UI) puede cargar el manifest oficial y descartar la cadena entera. |
| A3 | `account_edi` como dependencia "de integración" no materializada | `l10n_ec_edi/__manifest__.py:41-44`; ausencia total de registros `account.edi.format` (grep en `*.xml` = 0 resultados) | El formato EDI nunca se registra en `account.edi.format`, por lo que el hook `_post_invoice_edi` (`l10n_ec_edi/models/account_edi_format.py:426`) no se invoca en el flujo real. Ver H3. |
| A4 | Override de un `compute` de terceros | `l10n_ec_edi/models/account_move.py:352-393` (`_compute_l10n_latam_document_type`) | Sobrescribe el cómputo de `l10n_latam_invoice_document` para auto-seleccionar codDoc 03. Es el punto más frágil del grafo: un cambio upstream del módulo latam rompe la selección de tipo de documento sin que ningún test lo detecte (los tests usan el campo, no la cadena de `@api.depends`). |
| A5 | Frontera difusa `l10n_ec_edi` ↔ `l10n_ec_sri` | `l10n_ec_sri/models/l10n_ec_retention.py`, `l10n_ec_sri_retention_xml.py`, `l10n_ec_sri_xml.py` | `l10n_ec_sri` debía ser "autorización/cron" (`l10n_ec_sri/models/account_move.py:1-10` lo declara así), pero contiene además un modelo de retención completo y generadores XML propios. La frontera "emisión vs. autorización" está violada por el propio módulo. |
| A6 | Herencia compartida de `account.move` en 4 módulos | `l10n_ec_base/models/account_move.py:19`, `l10n_ec_edi/models/account_move.py:19`, `l10n_ec_sri/models/account_move.py:23`, `l10n_ec_withholding/models/account_move.py:8` | No hay shadowing activo hoy (el comentario de `l10n_ec_withholding/models/account_move.py:9-11` documenta un bug pasado de redefinición de `l10n_ec_sustento_code`), pero el patrón es frágil: campos, `create()` y constraints se reparten entre 4 módulos sin contrato explícito de propiedad. |

---

## 3. Flujo de datos del pipeline SRI

### 3.1 Traza real (camino vivo certificado)

```
account.move.action_post()                       l10n_ec_edi/models/account_move.py:482
  └─ auto-send si l10n_ec.auto_send_sri           account_move.py:492-498  (parámetro GLOBAL)
     └─ action_send_sri()                         account_move.py:395
        1. Certificado activo por empresa          account_move.py:404-411
        2. _generate_access_key()                 account_move.py:249
             · validación fecha ecuatoriana (-90d) account_move.py:269-304
             · estab/pto: diario > compañía        account_move.py:218-247
             · secuencial ir.sequence real          l10n_ec_edi/models/res_company.py:35-73
             · AccessKey.generate (mod-11)          l10n_ec_edi/models/access_key.py:45-82
        3. _export_l10n_ec_edi → QWeb               account_edi_format.py:416-424
             · impuestos → códigos SRI 16/17        account_edi_format.py:54-227
             · modificado (NC/ND) bloqueante        account_edi_format.py:229-318
        4. l10n_ec.sri.signer.sign_xml → xades.py   sri_signer.py:24-45, xades.py:171-333
        5. l10n_ec.sri.service.send_document (zeep) sri_service.py:58-99
        6. classify_reception → estado             account_move.py:451-476
             · RECIBIDA/error43 → "sent" + XML b64
             · DEVUELTA → "rejected" + mensajes
  [posterior] cron 15 min → _cron_check_sri_authorizations   l10n_ec_sri/data/sri_cron.xml:9-18
        └─ action_check_sri → check_authorization  l10n_ec_sri/models/account_move.py:38-78
             · AUTORIZADO → authorized + XML autorizado + numeroAutorizacion
             · EN PROCESO / PENDING → reintento
```

### 3.2 Responsabilidades mal ubicadas y duplicación

| # | Hallazgo | Evidencia | Impacto |
|---|---|---|---|
| H1 | **5 loops de transmisión paralelos**: facturas (`account_edi_format.py:426-515` y `account_move.py:395-476` — ¡dos solo para facturas!), retención `account.retention` (`l10n_ec_withholding/models/account_retention.py:647-693`), retención `l10n_ec.retention` (`l10n_ec_sri/models/l10n_ec_retention.py:119-170`), guía (`l10n_ec_stock/models/stock_picking.py:260-322`), POS (`l10n_ec_pos/models/pos_order.py:310-374`). | Los 5 archivos citados | Cada copia re-implementa: obtención de certificado, `env_code`, manejo de `RECIBIDA`, persistencia del XML y semántica de error (unas retornan dict, otras `raise UserError`, `account_retention.py:690-693` traga excepciones y solo escribe texto). Un cambio en la semántica del SRI (p.ej. un nuevo estado) debe replicarse 5 veces. |
| H2 | **4 generadores de clave de acceso**: `l10n_ec_edi/models/access_key.py:11-82` (canónico), `l10n_ec_withholding/models/account_retention.py:542-568`, `l10n_ec_stock/models/stock_picking.py:218-255`, `l10n_ec_pos/models/pos_order.py:170-195`, más un 5.º implementado a mano en `l10n_ec_sri/models/l10n_ec_sri_xml.py:15-94` con su propio `_get_modulo_11` (`:106-127`) y una 6.ª copia del mod-11 en `mcp_server/rules.py:275-330`. | archivos citados | Estrategias de **secuencial incompatibles**: facturas usan `ir.sequence` real (`l10n_ec_edi/models/res_company.py:35-73`); retenciones parsean `record.name` y fabrican `"001","001", record.id` si falla (`account_retention.py:554-558`); guías extraen dígitos del nombre del picking y **fijan `emission_point="001"`** (`stock_picking.py:233-252`); POS extrae los últimos 9 dígitos de `pos_reference` (`pos_order.py:182-184`). Riesgo de claves duplicadas (error 43 del SRI), numeración no auditable y divergencia futura del mod-11. |
| H3 | **`_post_invoice_edi` es probablemente código muerto** (duplicado del loop vivo `action_send_sri`). | `account_edi_format.py:426-515`; ningún registro `account.edi.format` en datos (grep `account.edi` en `*.xml` = 0) | La "integración con account_edi" es cosmética: sin registro del formato EDI ni overrides de `_get_compatible_edi_formats`/`_needs_web_services`, el framework EDI nunca invoca `_post_invoice_edi`. Hay dos implementaciones de la emisión de facturas que divergen en semántica (una retorna `{error: …}`, otra lanza `UserError`) y solo una está probada en vivo. |
| H4 | **`check_authorization` resuelve el ambiente desde `self.env.company`, no desde el documento.** | `l10n_ec_edi/models/sri_service.py:116-117`; llamadas sin `environment`: `l10n_ec_sri/models/account_move.py:50-52`, `l10n_ec_sri/models/l10n_ec_retention.py:183-185`, `l10n_ec_withholding/models/account_retention.py:706`, `l10n_ec_stock/models/stock_picking.py:330`, `l10n_ec_pos/models/pos_order.py:382` | En multiempresa o en cron (superusuario, `env.company` = compañía principal) se consulta el WSDL **equivocado** (celcer vs cel): la clave existe en el otro ambiente → respuesta "no encontrado" → `PENDING` para siempre → comprobantes eternamente en "sent". El envío (`send_document`) sí usa la empresa correcta, lo que hace el bug más sutil: se emite en prod y se consulta en test. |
| H5 | **Clave de acceso generada en `create()` del POS** y consumo de secuencial aunque el ticket nunca se transmita. | `l10n_ec_pos/models/pos_order.py:540-546`, `:170-195` | A diferencia de facturas (`account_move.py:255-258`, generación única y perezosa), el POS quema posición de numeración al crear el ticket. Combinado con H2 (secuencial derivado de texto), la correlación ticket↔clave es frágil. |
| H6 | Los generadores "no fabrican datos" en facturas, pero sí en retención/guía/POS. | `account_retention.py:558` (`"001","001", record.id`), `stock_picking.py:246-252` (`getattr(..., "001")`, `emission_point="001"`), `pos_order.py:191-192` (`or "001"`), `pos_order.py:239-241` (forma de pago fallback `"20"` + `TODO: validate against SRI Table 01`) | Contradice la política "sin datos fabricados" del propio repo y puede producir claves con establecimiento/punto de emisión falsos — exactamente el dato que el SRI cruza con la matriculación del punto de emisión. |
| H7 | **Punto de fallo único: el certificado por empresa.** | `l10n_ec_edi/models/res_company.py:15-20` (un solo `l10n_ec_certificate_id` por compañía) | Sin failover ni rotación: si el `.p12` expira a las 18:00 del viernes, todo el pipeline (facturas, retenciones, guías, POS) se detiene con el mismo `UserError` genérico (`account_edi_format.py:443-447`). `action_check_expiry` (`l10n_ec_certificate.py:213-241`) está documentado como cron pero **no está registrado en ningún `ir.cron`** (solo existen 2 crons: `l10n_ec_sri/data/sri_cron.xml:9`, `l10n_ec_pos/data/pos_sri_data.xml:81`): nadie avisa antes del vencimiento. |
| H8 | Cobertura de polling inconsistente: solo `account.move` y POS tienen cron de autorización. | `l10n_ec_sri/data/sri_cron.xml:9-18`, `l10n_ec_pos/data/pos_sri_data.xml:81-88`; sin cron para `account_retention.action_check_sri` (`account_retention.py:695`), `l10n_ec.retention.action_check_sri` (`l10n_ec_retention.py:172`) ni `stock_picking.action_check_guia_authorization` (`stock_picking.py:324`) | Retenciones y guías quedan en "sent" hasta que un humano pulsa botón; el ATS/104 puede cerrarse con documentos nunca autorizados. |

---

## 4. Modelo de datos

### 4.1 Lo bien resuelto

- **Multiempresa**: configuración tributaria migrada de `ir.config_parameter` global a `res.company` (`l10n_ec_base/models/res_company.py:10-13`, `l10n_ec_edi/models/res_company.py:8-26`), certificado y ambiente por empresa, secuencias por `(company, estab, pto, docType)` (`l10n_ec_edi/models/res_company.py:45-55` con `company_id` en la búsqueda). Es el patrón correcto.
- **Adjuntos sensibles en filestore**: XML firmado con `attachment=True` (`l10n_ec_edi/models/account_move.py:38`, `l10n_ec_withholding/models/account_retention.py:108`, `l10n_ec_stock/models/stock_picking.py:90`), `.p12` en filestore (`l10n_ec_edi/models/l10n_ec_certificate.py:51-56`).
- **Índices y constraints razonables** en los modelos "nuevos": `account.retention` (`account_retention.py:56,60,64,104`), agro (`l10n_ec_agro/models/*.py` con `index=True` y `_sql_constraints`), `l10n_ec.vertical.param` (`l10n_ec_vertical/models/l10n_ec_vertical_param.py:36-42`), certificado (`l10n_ec_certificate.py:243-249`).

### 4.2 Problemático

| # | Hallazgo | Evidencia | Recomendación |
|---|---|---|---|
| D1 | **Dos modelos de retención compitiendo**: `account.retention` (completo, con asiento contable `account_retention.py:67-77`, líneas `:113`, regla 5 días `:186-276`) y `l10n_ec.retention` (con `portal.mixin`, sus propias líneas y XML) — este último con un `action_post` que solo pone el estado en "draft" (`l10n_ec_retention.py:116-117`) y un creador "scaffold" con comentarios de prototipo (`l10n_ec_sri/models/account_move_purchase.py:33-56`). | `l10n_ec_withholding/models/account_retention.py:46` vs `l10n_ec_sri/models/l10n_ec_retention.py:11`; ATS solo lee `account.retention` (`l10n_ec_reports/models/l10n_ec_report_common.py:162-198`) | Elegir UN modelo. Dado que el ATS, el wizard (`l10n_ec_withholding/wizard/retention_wizard.py:6-58`) y el MCP (`mcp_server/tools.py:943`) usan `account.retention`, migrar/eliminar `l10n_ec.retention` (o degradarlo a alias con `_inherit = "account.retention"`). Hoy una retención emitida por `l10n_ec.retention` **no aparece en ATS ni en libros**. |
| D2 | Binarios grandes **sin `attachment=True`** quedan en la base: `l10n_ec_signed_xml` / `l10n_ec_authorized_xml` de `l10n_ec.retention` (`l10n_ec_sri/models/l10n_ec_retention.py:61-66`). Wizards con binarios en tabla transitoria sin límite (`l10n_ec_reports/wizard/ats_wizard.py:61`, `libro_wizard.py:55-57`, `l10n_ec_sut/wizard/sut_report_wizard.py:134`). | archivos citados | `attachment=True` en los persistentes; en wizards, descargar/adjuntar y limpiar el binario al cerrar. |
| D3 | **Tres almacenes de configuración simultáneos**: `ir.config_parameter` (27 usos en los módulos núcleo; `l10n_ec_edi/models/account_move.py:60-106` incluso lanza `ValidationError` si falta el parámetro), campos `res.company` (`l10n_ec_base/models/res_company.py:20-110`) y el modelo `l10n_ec.config` por año (`l10n_ec_base/models/l10n_ec_config.py:27-40`) que **solo lee `l10n_ec_reports`** (`l10n_ec_reports/models/l10n_ec_report_common.py:73-74,150-151`). | archivos citados | Un único contrato de configuración. Si `l10n_ec.config` es el modelo "por año fiscal", que nómina y retenciones lo consuman (hoy leen `l10n_ec.sbu`, `l10n_ec.iess_*` de ICP, ver `l10n_ec_hr_payroll/__manifest__.py:56-60`) y declarar ICP solo para lo verdaderamente global (URLs SRI). |
| D4 | Multiempresa: política global que debería ser por empresa: `l10n_ec.auto_send_sri` (`account_move.py:492-498`), `l10n_ec.annulment_day_limit` (`account_move.py:92-106`), `l10n_ec.consumidor_final_limit/_ruc` (`account_move.py:60-90`), `l10n_ec.withholding_auto_detect` (`l10n_ec_withholding/models/account_move.py:48-52`), tasas de penalidad DE 045-2025 (`l10n_ec_base/models/purchase_order.py:24-33`). | archivos citados | Mover a `res.company` (el repo ya tiene el patrón y el hook de migración: `l10n_ec_base/hooks.py`). Una empresa no puede emitir en automático y la otra manual sin trampa. |
| D5 | Contratos de campos inconsistentes entre modelos hermanos: `l10n_ec_sri_status` tiene 5 estados en `account.retention` (`account_retention.py:89-97`) y 4 en `l10n_ec.retention` (`l10n_ec_retention.py:42-52`) y POS añade `annul_requested/annulled` (`pos_order.py:148`); el establecimiento se llama `l10n_ec_establishment` en journal/compañía (`l10n_ec_edi/models/account_journal.py:9-22`, `l10n_ec_base/models/res_company.py:139-146`) pero `l10n_ec_entity` en `pos.config` (`l10n_ec_pos/models/pos_config.py:11-17`). | archivos citados | Un mixin `l10n_ec.sri.document` (campos + helper de estado + firma de `action_send_sri`/`action_check_sri`) que todos los documentos hereden; renombrar `l10n_ec_entity` con alias. |
| D6 | Contraint de anulación duplicado y divergente: `@api.constrains("state")` con día 7 **hardcodeado** (`l10n_ec_edi/models/account_move.py:133-164`) vs `_check_cancellation_allowed` con el día configurable (`:187-216`) — y el botón real `button_cancel_sri` (`:167-185`) **no está enganchado a ninguna vista** (grep en `*.xml`: 0 referencias; solo lo toca un test con `hasattr`, `tests/unit/test_consumidor_final.py:181-183`). | archivos citados | Un único método de política de anulación (configurable) invocado desde `button_cancel`, y eliminar `button_cancel_sri` muerto. |
| D7 | Detección automática de retención dentro del `create/post` de `account.move` (`l10n_ec_withholding/models/account_move.py:38-66` + `l10n_ec_should_auto_withhold`) | archivo citado | Funciona, pero acopla contabilidad a un submódulo opcional dentro del ORM core: prefiera un `post` hook/`_l10n_ec_after_post` invocado desde el flujo, para poder desactivar el auto-detect sin tocar `account.move`. |

---

## 5. Deuda arquitectónica

### 5.1 Capas

Lo mejor del repo es la disciplina "core puro + adaptador Odoo": `xades.py` (docstring `l10n_ec_edi/models/xades.py:1-34`), `sri_catalog.py:1-19`, `sri_endpoints.py:1-9`, `report_lib.py` (`tests/unit/test_reports_ats.py:7`), `sut_utilidades_calc.py` (`tests/unit/test_payroll_calc_standalone.py:7`) — todos testeables sin runtime Odoo. Las violaciones de capa son puntuales:

- **Lógica fiscal dentro de wizards congelada en TransientModels**: los wizards de reportes delegan bien en `report_lib` (`l10n_ec_reports/wizard/form_wizard.py:112`, `libro_wizard.py:61`), pero el wizard de configuración es un monolito de 878 líneas (`l10n_ec/wizard/l10n_ec_company_setup_wizard.py`) que crea registros, migra datos y configura empresa: lógica transaccional que debería vivir en modelos servicios (re-ejecutable, testeable, idempotente por API).
- **Dentro de modelos, lógica de presentación/formato mezclada con dominio**: el mapeo identificador→código SRI está reimplementado 3 veces (catálogo canónico `sri_catalog.py:70-88`, en `account_edi_format.py:30-52` con fallback por longitud de VAT, y en `account_retention.py:573-579`), con resultados distintos ante tipos desconocidos ("08" vs "04").
- **MCP server (separación de capas aceptable pero con duplicación de dominio)**: `mcp_server/server.py` (transporte JSON-RPC, 221 líneas) / `tools.py` (handlers, 1793 líneas) / `odoo_client.py` (XML-RPC) / `rules.py` (reglas puras) está bien separado en capas, pero `rules.py` **reescribe el dominio fiscal** fuera de Odoo: mod-11 (`rules.py:275-330`), feriados (`rules.py:367-399`), límites CF/anulación y tasas IVA/IR/IESS (`rules.py:25-50`) con constantes propias (`CF_LIMIT_DEFAULT = 50.0`) que **no leen la configuración real de Odoo** (donde el límite es `l10n_ec.consumidor_final_limit`, `l10n_ec_edi/models/account_move.py:76-90`). Si un cliente cambia el límite en Odoo, el MCP valida con el valor viejo. Además `tools.py` conoce la API interna de módulos (`tools.py:8-16`): cada refactor de `account.retention` rompe el gateway.

### 5.2 Código muerto / prototipo

| Pieza | Evidencia | Estado |
|---|---|---|
| `_post_invoice_edi` completo | `l10n_ec_edi/models/account_edi_format.py:426-515` | No invocable sin registro `account.edi.format` (H3) |
| `button_cancel_sri` | `l10n_ec_edi/models/account_move.py:167-185` | Sin botón/vista que lo llame (D6) |
| `l10n_ec.sri.xml.generate_access_key` + `_get_modulo_11` | `l10n_ec_sri/models/l10n_ec_sri_xml.py:15-127` | Implementación paralela; solo `render_xml` (`:131-141`) se usa y ahora delega en `_export_l10n_ec_edi` |
| `l10n_ec.retention` + `account_move_purchase.action_create_retention` | `l10n_ec_sri/models/l10n_ec_retention.py:10-256`, `account_move_purchase.py:23-75` | Scaffold ("For simplicity in this scaffold…", `account_move_purchase.py:41-53`) — ver D1 |
| `l10n_ec.config` | `l10n_ec_base/models/l10n_ec_config.py:27-40` | Leído solo por reportes (D3) |
| `action_check_expiry` | `l10n_ec_edi/models/l10n_ec_certificate.py:213-241` | "Cron job" no registrado (H7) |
| Datos de plantilla Odoo<18 excluidos a mano | `tests/unit/test_manifest_data.py:31-37` | Archivos incompatibles siguen en el repo y se excluyen con una lista hardcodeada ("Migration/deletion is tracked as a remaining blocker (S1.4)") |

### 5.3 Patrones inconsistentes entre módulos parecidos

- Resolución de códigos de impuesto SRI: catálogo + fallback por tasa en facturas (`account_edi_format.py:54-150`, con `UserError` si no resuelve) vs. **heurística por nombre de impuesto** en POS (`pos_order.py:216-221`: `if "15%" in tax.name: "4"`) — un impuesto "IVA 15% Productos" pasa, "IVA tasa general 15" no.
- Semántica de error de recepción: `classify_reception` (error 43 → "registered") en facturas y `l10n_ec.retention` (`account_edi_format.py:469-487`, `l10n_ec_retention.py:147-162`), pero no en guías ni POS ni `account.retention` (`stock_picking.py:310-319`, `pos_order.py:353-368`, `account_retention.py:596-614`): el mismo error 43 deja la guía "rejected" y la factura "sent".
- Persistencia de XML autorizado: facturas sobrescriben `l10n_ec_xml_data` con el XML autorizado (`l10n_ec_sri/models/account_move.py:66-70`), `l10n_ec.retention` guarda firmado y autorizado por separado (`l10n_ec_retention.py:61-66`), `account.retention` solo uno (`account_retention.py:108`).
- Feriados/negocio-implementados 2 veces (cálculo idéntico de Pascua): `l10n_ec_withholding/models/account_retention.py:14-34,190-231` vs `mcp_server/rules.py:367-399`, más datos de feriados en nómina (`l10n_ec_hr_payroll/__manifest__.py:76` `data/l10n_ec_holiday_data.xml`). La regla de "5 días hábiles" de la retención depende de una de estas copias; si divergen, la fecha legal cambia según el módulo que la calcule.

---

## 6. Escalabilidad / mantenibilidad

### 6.1 Coste de extensión hoy

| Tarea | Ruta de extensión | Dureza |
|---|---|---|
| **Nuevo tipo de comprobante** (p.ej. codDoc 08/09) | 1) plantilla QWeb nueva; 2) añadir la entrada al mapa hardcodeado `_get_l10n_ec_edi_template` (`account_edi_format.py:400-414`); 3) si no es un `account.move`, crear TODO un modelo con su propio loop H1 (como hizo `l10n_ec_stock`); 4) su propio generador de clave (H2); 5) su propio cron de polling (H8). | **Dura**: 5 puntos de contacto, 3 de ellos copiar-pegar de un loop existente. El mapa diccionario de plantillas y la ausencia de un registro "tipo de documento → renderer → estrategia de secuencial" son el cuello de botella. |
| **Nuevo banco** (layout de pago) | 1 clase generadora en `l10n_ec_bank_transfer/file_formats/` registrada en `LAYOUTS` + 1 registro `l10n_ec.bank.layout` (`l10n_ec_bank_transfer/models/l10n_ec_bank_layout.py:1-60`) | **Blanda (patrón ejemplar)**: registro data-driven, selección dinámica, unique por empresa (`:54-60`). Salvedad: ninguno de los 10 layouts está validado contra especificación bancaria (`l10n_ec_bank_transfer/__manifest__.py:22-24`, "TODO: validate against bank spec"). |
| **Nueva retención** (código SRI / tarifa) | registros `l10n_ec.retention.code` + `l10n_ec.retention.tariff` (`l10n_ec_withholding/data/retention_codes_2026.xml`, `retention_tariff_data.xml`) con auto-detección por naturaleza de línea | **Blanda**: catálogo data-driven con tests unitarios (`tests/unit/test_withholding.py`). Salvedad D1: si se emite por el modelo equivocado, no llega al ATS. |
| **Nuevo vertical** (como agro) | heredar `l10n_ec_vertical` + catálogos genéricos (`l10n_ec_agro/__manifest__.py:22-42`) | **Blanda**: diseño explícito "nuevo cultivo = entrada de catálogo, cero cambio de esquema". |

### 6.2 Riesgos de mantenibilidad (síntesis)

1. **Deriva del pipeline**: cada corrección al flujo SRI debe replicarse en 5 loops (H1) — probabilidad alta de que al menos uno quede desactualizado (ya ocurre: error 43 y manejo de `EN PROCESO` solo en 2 de 5).
2. **Deriva del mod-11 / clave**: 4 implementaciones (H2); una corrección regulatoria del dígito verificador toca 4 archivos y 3 suites de tests.
3. **Configuración invisible**: mezcla ICP/res.company/`l10n_ec.config` (D3-D4) hace que "¿qué valor se está aplicando en esta empresa?" sea una pregunta no respondible sin leer código.
4. **Señal de calidad no automatizable**: el script de verificación no falla por tests rojos (§7) y no hay CI: la regresión se detecta tarde.
5. **Acoplamiento de nombres con Odoo oficial** (A2): riesgo latente en cada despliegue nuevo.
6. **Conocimiento crítico concentrado en `mcp_server/rules.py`** (840 líneas de reglas fiscales duplicadas): dos fuentes de verdad para normativa tributaria.

---

## 7. Infraestructura y CI

### 7.1 `scripts/verify_container_suite.sh`

| # | Hallazgo | Evidencia | Recomendación |
|---|---|---|---|
| I1 | **El script no puede reportar fallo de tests**: dentro del heredoc el código de salida de `odoo-bin` solo se *imprime* (`echo "EXIT=\$?"`, línea 52) y el bloque termina en `echo "RESULT_LINES=…"` (línea 55), por lo que `rc=$?` (línea 57) captura el `echo` y siempre vale 0 → se imprime `VERIFICACION_TERMINADA` aunque la suite esté roja. La única detección es la lectura humana de `grep FAIL:\|ERROR:` (línea 54). | `scripts/verify_container_suite.sh:43-62` | Propagar el exit code real (p.ej. `EXIT=$?` como última sentencia con `exit $EXIT`, y comprobar `RESULT_LINES` contra lo esperado). Sin esto, "140/140 verde" no es una señal verificable. |
| I2 | La suite corre sobre la DB larga `audit_dod2` (default), no sobre una DB scratch por corrida; los módulos son fijos (`l10n_ec_edi,l10n_ec_sri,l10n_ec,l10n_ec_withholding,l10n_ec_pos,l10n_ec_stock`) y el resto cubre solo por el grafo de dependencias de `l10n_ec` | `verify_container_suite.sh:23-24` | DB efímera por corrida (`createdb` + drop, o `--database` nuevo con restore de un template) y lista de módulos derivada del repo; el estado acumulado oculta tests dependientes de orden. |
| I3 | `verify_container_suite.sh` **no ejecuta** `tests/run_odoo_tests.py` ni el pytest standalone: los 10 módulos `TransactionCase` de `tests/unit/` (incl. `test_withholding.py`, 1238 líneas) y `tests/regulatory/` corren por un runner separado que nadie automatiza | `scripts/verify_container_suite.sh:43-56` vs `tests/run_odoo_tests.py:33-35`, `tests/__init__.py:24-37` | Un único entrypoint que ejecute: pytest standalone + `run_odoo_tests.py` + `--test-enable` de módulos, con resumen final agregado. |
| I4 | No hay CI: no existe `.github/` (ni workflow de lint/tests) | `ls .github` = vacío | CI mínimo: job 1 pytest standalone (sin Odoo, ya soportado por `tests/conftest.py:28-40`); job 2 contenedor con DB scratch que corra el entrypoint de I3 y propague exit code. El diseño actual ya lo permite. |
| I5 | Fragilidad conocida del entorno (daemon Docker caído, bind-mount `/mnt/extra-addons` obsoleto) mitigada con 6 reintentos + relanzamiento de Docker Desktop | `verify_container_suite.sh:15-21,27-65` | Aceptable como workaround local, pero en CI debe suprimirse: un bind-mount stale debe ser error, no reintento (el propio script admite que un rojo puede ser "código obsoleto en el montaje", línea 17-18 — exactamente el caso que I1 dejaría pasar). |
| I6 | `tests/conftest.py` mantiene una lista manual de módulos que necesitan runtime Odoo ("Keep this list in sync") | `tests/conftest.py:28-40` | Derivarla del import del módulo (marcar con `try: import odoo` por archivo) para eliminar la sincronización manual. |

### 7.2 Contenedor

- El compose es sólido en operación (healthchecks, límites de memoria, logs rotados, filestore en volumen nombrado — `docker-compose.yml:50-130`), y el bloque `official_shadows` (`docker-compose.yml:108-113`) resuelve un problema real pero de la forma más frágil disponible (A2): documentar en el README de instalación y considerar renombrado de módulos (p.ej. `somatech_l10n_ec`) como alternativa estructural.

---

## 8. Hallazgos por severidad

### Críticos (bloquean corrección futura / pueden producir datos legales incorrectos)

| ID | Hallazgo | Referencias | Recomendación accionable |
|---|---|---|---|
| C1 | Modelo de retención duplicado; el usado por ATS (`account.retention`) no es el único camino de emisión: `l10n_ec.retention` emite, firma y autoriza por su cuenta y **no alimenta ATS/libros** | `l10n_ec_sri/models/l10n_ec_retention.py:10-256`; `l10n_ec_withholding/models/account_retention.py:46`; `l10n_ec_reports/models/l10n_ec_report_common.py:162-198`; `l10n_ec_sri/models/account_move_purchase.py:23-75` | Decidir la fuente única (`account.retention`) y eliminar/aliasar `l10n_ec.retention`; migrar vistas y el action de `account_move_purchase`. Añadir test de coherencia: "toda retención emitida aparece en `ats_retenciones`". |
| C2 | 5 loops de transmisión SRI duplicados con semánticas divergentes (error 43, EN PROCESO, manejo de excepciones) | `l10n_ec_edi/models/account_edi_format.py:426-515`; `l10n_ec_edi/models/account_move.py:395-476`; `l10n_ec_withholding/models/account_retention.py:647-707`; `l10n_ec_sri/models/l10n_ec_retention.py:119-209`; `l10n_ec_stock/models/stock_picking.py:260-339`; `l10n_ec_pos/models/pos_order.py:310-396` | Extraer un servicio único (p.ej. `l10n_ec.sri.document` mixin o `l10n_ec.sri.transmitter` AbstractModel con `transmit(record)` / `poll(record)`) que reciba "renderizador XML + registro destino" y viva en `l10n_ec_edi`; los módulos solo aportan plantilla y campos. Preservar la API pública (`action_send_sri`/`action_check_sri`) para no romper vistas ni el MCP. |
| C3 | 4+ generadores de clave de acceso con estrategias de secuencial incompatibles y fallbacks fabricados (`"001","001",id`, `emission_point="001"`, dígitos de texto) | `l10n_ec_edi/models/access_key.py:45-82` (canónico) vs `l10n_ec_withholding/models/account_retention.py:542-568` (fallback `:558`), `l10n_ec_stock/models/stock_picking.py:218-255` (`:252`), `l10n_ec_pos/models/pos_order.py:170-195`, `l10n_ec_sri/models/l10n_ec_sri_xml.py:15-127`, `mcp_server/rules.py:275-330` | Un solo generador (el de `access_key.py`) + un único proveedor de secuencial (`_l10n_ec_sri_next_sequential` de `l10n_ec_edi/models/res_company.py:35-73`, extensible a codDoc 06/07). Eliminar fallbacks fabricados: bloquear con error como ya hace facturas (`account_move.py:218-247`). Convertir el mod-11 en import compartido (MCP incluido, con su test de equivalencia actual). |

### Altos

| ID | Hallazgo | Referencias | Recomendación accionable |
|---|---|---|---|
| A-1 | `check_authorization` resuelve el ambiente con `self.env.company` en vez del documento → polling contra el WSDL equivocado en multiempresa/cron → documentos eternamente "sent" | `l10n_ec_edi/models/sri_service.py:116-117`; llamadas sin ambiente: `l10n_ec_sri/models/account_move.py:50-52`, `l10n_ec_sri/models/l10n_ec_retention.py:183-185`, `l10n_ec_withholding/models/account_retention.py:706`, `l10n_ec_stock/models/stock_picking.py:330`, `l10n_ec_pos/models/pos_order.py:382` | Pasar siempre `environment=<record>.company_id.l10n_ec_sri_environment` (o resolver por la empresa del registro dentro del servicio). Test: cruce empresa/ambiente. |
| A-2 | `_post_invoice_edi` es duplicado y probablemente inalcanzable (sin registro `account.edi.format`); dos implementaciones de la emisión de facturas conviven | `l10n_ec_edi/models/account_edi_format.py:426-515`; ausencia de datos `account.edi.format`; camino vivo `l10n_ec_edi/models/account_move.py:482-529` | Decidir: o se registra el formato EDI y `_post_invoice_edi` es el único camino (iéndo `action_send_sri` a delegar en él), o se elimina el bloque y se queda `action_send_sri` + `_export_l10n_ec_edi`. Documentar cuál es el entrypoint oficial. |
| A-3 | Multiempresa: política operativa en `ir.config_parameter` global (auto-envío, día de anulación, límite/RUC CF, auto-retención) | `l10n_ec_edi/models/account_move.py:60-106,492-498`; `l10n_ec_withholding/models/account_move.py:48-52`; `l10n_ec_base/models/purchase_order.py:24-33` | Mover a `res.company` reutilizando el hook de migración de `l10n_ec_base/hooks.py`; dejar ICP solo para URLs SRI (`l10n_ec_edi/models/sri_endpoints.py:21-26`). |
| A-4 | El script de verificación nunca reporta suite roja por exit code (y no ejecuta los runners de `tests/`) | `scripts/verify_container_suite.sh:43-62`; `tests/run_odoo_tests.py:33-35` | Ver I1-I3: exit code propagado, runner único, DB scratch. |
| A-5 | Cobertura de polling de autorización solo para `account.move` y POS; retenciones y guías dependen de botón manual; chequeo de vencimiento de certificado no registrado como cron | `l10n_ec_sri/data/sri_cron.xml:9-18`; `l10n_ec_pos/data/pos_sri_data.xml:81-88`; sin cron en `account_retention.py:695`, `l10n_ec_retention.py:172`, `stock_picking.py:324`; `l10n_ec_edi/models/l10n_ec_certificate.py:213-241` | Un cron genérico de polling por documento (ver C2) y registrar `action_check_expiry` (con alerta de 30 días al responsible de cada compañía). |

### Medios

| ID | Hallazgo | Referencias | Recomendación accionable |
|---|---|---|---|
| M1 | POS resuelve códigos SRI de impuestos por heurística de nombre ("15%" en `tax.name`), no por catálogo | `l10n_ec_pos/models/pos_order.py:200-231` (`:216-221`) | Reutilizar `_get_sri_tax_codes` de `account_edi_format.py:54-150` (extraído a `l10n_ec.tax.code` service compartido). |
| M2 | Semántica de recepción inconsistente: `classify_reception` (error 43) solo en facturas y `l10n_ec.retention` | `account_edi_format.py:469-487` vs `stock_picking.py:310-319`, `pos_order.py:353-368`, `account_retention.py:596-614` | Resuelto por C2 (clasificación única en el transmisor). |
| M3 | Regla de anulación duplicada: día 7 hardcodeado en un constrains vs día configurable en el método de cancelación; `button_cancel_sri` muerto | `l10n_ec_edi/models/account_move.py:133-164` vs `:187-216`; `:167-185` sin uso en vistas | Una sola función de política; engancharla a `button_cancel`; borrar el muerto. |
| M4 | Duplicación de feriados/cálculo de Pascua (3 sitios) que alimenta la regla legal de 5 días hábiles | `l10n_ec_withholding/models/account_retention.py:14-34,190-231`; `mcp_server/rules.py:367-399`; `l10n_ec_hr_payroll/data/l10n_ec_holiday_data.xml` (vía `l10n_ec_hr_payroll/__manifest__.py:76`) | Módulo/función pura única (`l10n_ec_base`), consumida por retenciones, MCP y nómina; test cruzado de equivalencia (ya existe el estilo en `mcp_server/test_server.py:163-167`). |
| M5 | `mcp_server/rules.py` duplica límites y tasas fiscales sin leer la configuración de Odoo | `mcp_server/rules.py:25-50,275-330`; contraparte Odoo `l10n_ec_edi/models/account_move.py:60-90` | El MCP debe leer los parámetros (tool `get_fiscal_config`) y usar `rules.py` solo como fallback offline documentado; test de paridad Odoo↔MCP. |
| M6 | Contraseña del `.p12` como `fields.Char` en claro (restringido a `group_system` pero almacenado en texto) y binarios de `l10n_ec.retention` sin `attachment=True` | `l10n_ec_edi/models/l10n_ec_certificate.py:57-62`; `l10n_ec_sri/models/l10n_ec_retention.py:61-66` | Cifrar con `fields.Char` + `keychain`/cifrado de aplicación, o al menos marcar el campo como secreto en auditoría de accesos; `attachment=True` en los binarios. |
| M7 | Colisión de nombres de módulo con la localización oficial de Odoo, mitigada con bind-mounts de directorios vacíos | `infra/official_shadows/README.md:1-25`; `docker-compose.yml:108-113`; `l10n_ec/__manifest__.py:56-100` | Documentar como requisito de despliegue y evaluar prefijado de nombres de módulo en el próximo salto mayor. |
| M8 | Tres almacenes de configuración (`ir.config_parameter`, `res.company`, `l10n_ec.config`) con política de "falta parámetro" inconsistente (error bloqueante en `account_move.py:67-73` vs default silencioso en `account_edi_format.py:36-39`) | `l10n_ec_base/models/l10n_ec_config.py:27-40`; `l10n_ec_reports/models/l10n_ec_report_common.py:73-74,150-151` | Un contrato único (ver D3); política uniforme ante configuración ausente. |
| M9 | `_cron_check_sri_authorizations` hace `commit()` por registro dentro del cron y no expresa alcance multiempresa | `l10n_ec_sri/models/account_move.py:80-101` (`:94-99`) | Patrón "savepoint + commit por lote" o `ir.cron` con `commit` explícito documentado; añadir dominio por compañías activas y un contador de progreso en el chatter/`ir.logging`. |

### Bajos

| ID | Hallazgo | Referencias | Recomendación |
|---|---|---|---|
| B1 | `numeric_code` aleatorio con `random` no semillado (3 estrategias distintas: `randint(10000000,99999999)`, `randint(1,99999999)`, fijo `"99999999"`) | `l10n_ec_edi/models/access_key.py:71-72`; `l10n_ec_sri/models/l10n_ec_sri_xml.py:86-87`; `mcp_server/rules.py:307` | Unificar en C3; inyectar el código para tests deterministas. |
| B2 | Naming inconsistente `l10n_ec_entity` (POS) vs `l10n_ec_establishment` | `l10n_ec_pos/models/pos_config.py:11-17` vs `l10n_ec_edi/models/account_journal.py:9-22` | Renombrar con alias de compatibilidad. |
| B3 | Mapa de plantillas hardcodeado para nuevos `codDoc` | `l10n_ec_edi/models/account_edi_format.py:400-414` | Registro `l10n_ec.sri.document.type` (codDoc → template xmlid → estrategia). |
| B4 | Archivos de datos incompatibles con Odoo 18 siguen en el repo y se excluyen con lista manual | `tests/unit/test_manifest_data.py:31-37` | Migrar o borrar (el propio test lo trackea como blocker S1.4). |
| B5 | Wizard de configuración de 878 líneas con lógica transaccional | `l10n_ec/wizard/l10n_ec_company_setup_wizard.py` (completo) | Extraer servicios en modelos (idempotente, re-ejecutable). |
| B6 | `account_move.action_post` auto-send traga excepciones y solo escribe en `l10n_ec_sri_response` (sin cola de reintento) | `l10n_ec_edi/models/account_move.py:518-527` | Encolar reintentos (ver A-5: el cron de transmitir pendientes solo existe para POS, `pos_order.py:490-535`). |

---

## 9. Propuesta priorizada de mejoras (sin implementar)

**P1 — Corrección de riesgo inmediato (días, bajo riesgo de regresión)**
1. A-1: pasar la empresa/ambiente correcto en las 5 llamadas de `check_authorization` + test cruce.
2. A-4/I1: hacer que `verify_container_suite.sh` propague el exit code real y verifique `RESULT_LINES`; añadir la ejecución de `tests/run_odoo_tests.py`.
3. A-5: registrar el cron de vencimiento de certificados y un cron de polling para retenciones y guías.
4. M3: unificar la política de anulación y retirar `button_cancel_sri` muerto.

**P2 — Consolidación estructural (semanas, el grueso de la deuda)**
5. C1: eliminar el modelo de retención duplicado (decisión + migración de vistas/actions + test de coherencia ATS).
6. C2: extraer el transmisor/poller único SRI y re-implementar los 5 loops como clientes delgados (preservando `action_send_sri`/`action_check_sri` y la API del MCP).
7. C3: unificar generación de clave + secuencial (eliminar fallbacks fabricados) y compartir el mod-11 con `mcp_server`.
8. A-2: decidir el destino de `_post_invoice_edi` (registrar `account.edi.format` o retirarlo).

**P3 — Multiempresa y configuración (paralelizable con P2)**
9. A-3/M8: migrar la política operativa a `res.company`; unificar `l10n_ec.config`/ICP con un contrato documentado; política uniforme ante parámetros faltantes.
10. M1/M2: catálogo de impuestos SRI compartido (POS incluido) y semántica de recepción única.

**P4 — Plataforma y CI**
11. I2/I4: DB scratch por corrida, CI con dos jobs (standalone + contenedor), lista de módulos derivada (I6).
12. M5: paridad Odoo↔MCP (el MCP lee configuración real; test de paridad) y M4 (feriados compartidos).
13. M7: evaluar prefijado de nombres de módulo; documentar `official_shadows` como requisito.
14. P3 de extensibilidad: registro `codDoc → template` (B3) para que "nuevo comprobante" sea data-driven como ya lo son los bancos y las retenciones.

---

## 10. Nota de método

Revisión de solo lectura: no se modificó código, tests ni configuración; este informe es el único archivo creado. No se ejecutó Docker ni la suite (las referencias a "140/140 verde" provienen del contexto de la petición y de `docs/EVIDENCIA_CERTIFICACION_SRI_2026-12-04.md`, no de una re-ejecución). Las líneas citadas corresponden al estado del árbol en la fecha del informe.
