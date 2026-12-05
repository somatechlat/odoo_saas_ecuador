# Revisión de Seguridad — odoo_saas_ecuador

**Fecha:** 2026-12-05
**Alcance:** localización ecuatoriana Odoo 18 (22 módulos `l10n_ec_*`), `mcp_server/`, `tests/`, `scripts/`, `config/`, `docker-compose.yml`, `Dockerfile`, historial de git.
**Metodología:** revisión estática de solo lectura (no se ejecutó Docker, tests ni se modificó ningún archivo salvo este informe). Toda afirmación lleva referencia `archivo:línea`. Ningún secreto real se reproduce en este documento: los hallazgos de secretos se describen por ubicación y tipo.

---

## 1. Resumen ejecutivo

La implementación criptográfica central (XAdES-BES en `l10n_ec_edi/models/xades.py`) es **sólida y conforme a la Ficha Técnica SRI**: RSA-SHA1/SHA-1 por mandato normativo, parser XML a prueba de XXE, canonicalización C14N correcta y escaping RFC 2253. Las consultas SQL son parametrizadas, los XML SRI se generan con QWeb auto-escapeado (sin `t-raw`) y la validación de identificaciones (mod-10/mod-11) es robusta.

El riesgo se concentra en tres frentes:

1. **Custodia de la clave de firma (CRÍTICO):** el `.p12` vive en el filestore (`attachment=True`), su contraseña en texto plano en la BD, y los backups `pg_dump` no se cifran. Quien obtenga BD + filestore (backup, DBA, compromiso del host) reconstruye la clave privada completa y puede emitir comprobantes válidos a nombre del cliente.
2. **Control de acceso (ALTO):** `l10n_ec.certificate` y `l10n_ec.payslip` tienen CRUD para **todos** los usuarios internos (`base.group_user`) sin reglas de registro multiempresa; el MCP server no tiene autenticación propia y opera con la cuenta de servicio; el material real del cliente (cédula/RUC) está commiteado en demo/tests.
3. **Higiene de secretos (verificada, §6):** el token de push GitHub (`ghp_`) **no** aparece en ningún commit del historial; no hay `.p12`/`.pem`/`.key` rastreados en el árbol actual. Persisten dos notas: una clave privada **de prueba** autofirmada quedó en el historial remoto (M-03) y el `.p12` + contraseña **reales** del cliente están dentro del árbol de trabajo bajo `secrets/` (gitignored, permisos 600, pero fuera de la política declarada `~/.secrets/sri/`) (A-05).

Se identificaron **1** hallazgo crítico, **6** altos, **9** medios y **8** bajos.

---

## 2. Hallazgos por severidad

### 🔴 CRÍTICO

**C-01 — La clave privada de firma completa se reconstruye con acceso a BD o backups**
- `.p12` almacenado como binario en filestore: `l10n_ec_edi/models/l10n_ec_certificate.py:51-56` (`content`, `attachment=True`).
- Contraseña del `.p12` en texto plano en la BD (campo `Char` sin cifrar; solo restringido por grupo): `l10n_ec_edi/models/l10n_ec_certificate.py:57-62`.
- Backups `pg_dump -Fc` sin cifrar, con retención en volumen Docker: `docker-compose.yml:153-165` (servicio `backup`), volumen `dbbackups` en `docker-compose.yml:205`.
- Impacto: cualquier fuga de BD + filestore/backups = capacidad de firmar comprobantes fiscales válidos a nombre del titular del certificado (fraude tributario atribuible al cliente).
- **Recomendación:** no almacenar la contraseña como `Char` plano; derivar una clave de envoltura (KMS/`ir.config_parameter` restringido/`vault`) y cifrar el secreto con `cryptography` (Fernet AES-256-GCM) antes de persistir; cifrar los dumps (`pg_dump | age/gpg` con clave fuera del contenedor) y restringir los volúmenes `dbbackups`/`odoo-filestore`. Rotar la contraseña del `.p12` tras cualquier exposición.

### 🟠 ALTO

**A-01 — `l10n_ec.certificate`: CRUD para cualquier usuario interno y sin regla multiempresa**
- `l10n_ec_edi/security/ir.model.access.csv:2`: `base.group_user,1,1,1,1` sobre `l10n_ec.certificate` — cualquier usuario interno puede leer el binario `.p12` (`content`), crear, modificar y **borrar** certificados. La contraseña está protegida por `groups="base.group_system"` (`l10n_ec_edi/models/l10n_ec_certificate.py:60`), pero el propio archivo `.p12` no.
- No existe ningún `ir.rule` para `l10n_ec.certificate` en los XML de seguridad (solo hay reglas en `l10n_ec_base/security/l10n_ec_groups.xml`, `l10n_ec_portal/security/portal_rules.xml:5-25` y `l10n_ec/security/l10n_ec_security.xml`): en una BD multiempresa, un usuario de la empresa A puede leer el `.p12` de la empresa B.
- **Recomendación:** reducir ACL a `account.group_account_manager`/`base.group_system` (lectura/escritura; `unlink` solo `group_system`), añadir `ir.rule` `['|',('company_id','=',False),('company_id','in',company_ids)]` y considerar `groups` también sobre `content`.

**A-02 — Nómina abierta a todos los usuarios internos**
- `l10n_ec_hr_payroll/security/ir.model.access.csv:2`: `l10n_ec.payslip` con `base.group_user,1,1,1,1` (lectura, escritura, creación y borrado de roles de pago de **cualquier** empleado). El wizard de liquidación y las líneas de planilla también son CRUD para todos (`l10n_ec_hr_payroll/security/ir.model.access.csv:3-5`).
- El acceso del portal está correctamente acotado al propio empleado (`l10n_ec_portal/security/portal_rules.xml:5-25`), lo que contrasta con el exceso interno.
- Impacto: cualquier usuario interno (ventas, bodega…) lee sueldos, IESS y datos personales de nómina; puede alterar o borrar roles de pago.
- **Recomendación:** ACL solo para `hr.group_hr_user`/`hr.group_hr_manager` (o `l10n_ec_base` grupo `group_l10n_ec_payroll_user`, `l10n_ec_base/security/l10n_ec_groups.xml:34`), `unlink` solo manager, más `ir.rule` por compañía.

**A-03 — Datos personales reales del cliente commiteados en demo y tests (LOPDP)**
- Nombre completo + cédula + RUC natural real del titular en:
  - `l10n_ec_base/demo/l10n_ec_demo_partners.xml:14,56-57,74-75` (comentario y registros `demo_customer_cadena_pena` / `demo_supplier_cadena_pena`; los valores numéricos no se reproducen aquí),
  - `l10n_ec_base/tests/test_identity.py:8`, `l10n_ec_base/tests/test_sri_ruc_parser.py:57`,
  - `l10n_ec_bank_transfer/file_formats/base.py:24` (nombre + cédula como fixture).
- Impacto: difusión de datos personales identificables en el historial del repo (Ley Orgánica de Protección de Datos Personales — LOPDP; el consentimiento del titular no cubre publicación en un repositorio).
- **Recomendación:** pseudonimizar fixtures (p. ej. `CLIENTE DEMO`, cédula sintética con dígito verificador válido generado), purgar los datos reales del árbol y del historial si el repo es o fue visible, y registrar el tratamiento en el registro de actividades de datos.

**A-04 — `mcp_server`: sin autenticación ni autorización propia; toda la potencia de la cuenta de servicio**
- El transporte es stdio y no implementa credenciales por llamada: `mcp_server/server.py:159-171` (`tools/call` despacha sin más control que el nombre de la tool).
- Todas las operaciones se ejecutan con `ODOO_USER`/`ODOO_PASSWORD` del entorno: `mcp_server/odoo_client.py:55-71,164-187`; incluye mutaciones financieras: `create_invoice` (`mcp_server/tools.py:440`), `post_invoice` (`mcp_server/tools.py:617`), `create_credit_note` (`mcp_server/tools.py:685`), `create_withholding` (`mcp_server/tools.py:886`), `record_payment` (`mcp_server/tools.py:1267`).
- El plan de despliegue contempla exponerlo por red en el futuro (`docker-compose.yml:143-147`, mención `MCP_TRANSPORT=http`), lo que convertiría esto en RCE funcional sobre el ERP sin capa de auth.
- **Recomendación:** mantener stdio local; si se expone por red, exigir MCP auth (bearer/MTLS) + allow-list de tools por rol + cuenta de servicio con permisos mínimos (hoy probablemente admin); registrar auditoría de cada `tools/call` con uid de origen.

**A-05 — El `.p12` real del cliente y su contraseña están dentro del árbol del repo**
- `secrets/cert-<TITULAR>.p12` (8237 B) y `secrets/p12_password.txt` (21 B), permisos `600`, propietario del workstation. Contenido **no** reproducido.
- Están excluidos de git (`.gitignore:129-132` cubre `secrets/`, `*.p12`, `*.pfx`; verificado con `git ls-files`: no rastreados) pero contradicen la política declarada de que el material vive fuera del repo (`~/.secrets/sri/`, `/tmp/sri_cert/` del contenedor; ver `docs/EVIDENCIA_CERTIFICACION_SRI_2026-12-04.md:53-55`).
- Riesgo: `git add -f`, herramientas que respetan mal `.gitignore`, copias del workspace, o exfiltración del directorio.
- **Recomendación:** mover el material fuera del árbol (p. ej. `~/.secrets/sri/` con `700`), borrar la copia del workspace, y añadir un pre-commit hook que bloquee `*.p12`/`*.pfx`/`*password*` por ruta.

**A-06 — Credenciales por defecto predecibles en compose/entrypoint**
- Fallbacks explícitos: `docker-compose.yml:14-18` (`POSTGRES_PASSWORD:-change-me-pg`, `ODOO_PASSWORD:-change-me-admin`, `ODOO_ADMIN_PASSWD:-change-me-master`), `docker-compose.yml:43`, `docker-compose.yml:153`; `config/entrypoint.sh:20` (`change-me-master`) y `config/entrypoint.sh:24-25` (`USER:=odoo`, `PASSWORD:=odoo`).
- Un despliegue sin `.env` (o con variables parciales) arranca con credenciales públicas conocidas: acceso total a la BD y al master password de Odoo.
- **Recomendación:** *fail-fast*: abortar el arranque si alguna variable secreta es vacía o coincide con el placeholder; exigir `.env` (gitignored, `.gitignore:81`) en producción.

### 🟡 MEDIO

**M-01 — zeep con `xml_huge_tree=True` y `strict=False`, y WSDL URL configurable**
- `l10n_ec_edi/models/sri_service.py:32`: `Settings(strict=False, xml_huge_tree=True)` elimina las protecciones de libxml2 contra expansiones de entidades y árboles gigantes (billion laughs / DoS cuadrático) sobre la respuesta SOAP o el WSDL.
- La URL del WSDL se toma de `ir.config_parameter` con fallback oficial (`l10n_ec_edi/models/sri_service.py:50-60`; `l10n_ec_edi/models/sri_endpoints.py:24-45`): un admin puede apuntar la descarga de WSDL a una URL interna (SSRF) o a un WSDL malicioso.
- **Recomendación:** retirar `xml_huge_tree` (el límite por defecto de libxml2 es suficiente para comprobantes SRI) y validar por allow-list que la URL configurada sea `https://celcer.sri.gob.ec/...` o `https://cel.sri.gob.ec/...` (host fijado en `sri_endpoints.py:37-40`).

**M-02 — Riesgo en el fallback de fechas del certificado: la expiración puede no verificarse**
- `l10n_ec_edi/models/l10n_ec_certificate.py:185-189`: si faltan `not_valid_*_utc` (cryptography < 42) se usan los atributos naive; `.date()` se trunca en UTC mientras la comparación usa la fecha local (`l10n_ec_certificate.py:196-198`), con ventana de ~±5 h de error (Ecuador UTC-5).
- Peor: si la extracción de metadatos falla, la excepción se traga con un warning (`l10n_ec_edi/models/l10n_ec_certificate.py:193-194`) y, como `expiration_date` queda vacío, la comprobación de expiración se **salta** (`l10n_ec_certificate.py:197-198`, condición `if record.expiration_date and ...`) y el certificado queda `state="active"` (`l10n_ec_certificate.py:206`) sin vigencia validada.
- **Recomendación:** exigir `not_valid_before_utc`/`not_valid_after_utc` (cryptography ≥ 42 fijado en requirements) o convertir explícitamente a UTC; si los metadatos no se extraen, marcar `invalid` en lugar de `active`.

**M-03 — Clave privada y PKCS#12 de prueba sin cifrar en el historial remoto**
- Commit `49104fb` ("test: Add E2E test suite with real SRI connectivity", 2026-01-21) añadió `odoo_custom_addons/l10n_ec_sri/tests/certificates/test_key.pem` (clave privada **sin cifrar**, formato PKCS#8), `test_certificate.p12` y `test_cert.pem`. El commit es alcanzable desde `origin/master` (el archivo ya no está en el árbol actual).
- Verificado el certificado histórico: autofirmado por `O=SomaTech Test, CN=test.somatech.ec` (vigencia 2026-01-22 → 2027-01-22, SHA-256 `F2:22:…:C9:F8`), **no** es el certificado acreditado del cliente (el del cliente emite una CA autorizada SRI). Impacto acotado, pero es material criptográfico comprometido en un repo remoto.
- **Recomendación:** tratar la clave como comprometida (no reutilizarla jamás), generar claves de test en runtime (como ya hace `l10n_ec_sri/tests/test_sri_signer.py:67-90` con `demo-pass` efímero) y, si el repo es privado y la política lo exige, purgar el historial (`git filter-repo`).

**M-04 — PII (cédula, RUC, nombre) en logs de aplicación**
- `l10n_ec_base/models/l10n_ec_sri_ruc_service.py:78` (`Consultando RUC {ruc}`), `:163` (`Consultando Cédula {cedula}`), `:333` (búsqueda por nombre); `l10n_ec_base/models/res_partner.py:434` (warning con RUC). El logfile se persiste en volumen (`config/odoo.conf:44`, `docker-compose.yml:117`).
- **Recomendación:** enmascarar identificaciones en logs (p. ej. `171***185`) y acotar retención del volumen `odoo-logs`; revisar que los XML autorizados (`l10n_ec_edi/models/account_move.py:38` `l10n_ec_xml_data`) solo se sirvan por ACL de `account.move`.

**M-05 — Caché del cliente SRI con PII en disco y clave de caché sin sanitizar**
- `mcp_server/sri_client.py:67` (`~/.cache/ec-sri/`), `mcp_server/sri_client.py:116-139`: cada consulta escribe JSON con datos del contribuyente (incl. `representantes_legales`, `sri_client.py:207`) en ficheros con el RUC/cédula en el nombre y permisos por umask.
- `mcp_server/sri_client.py:322-326` (`consultar_por_nombre`): la clave de caché es el nombre crudo; `_cache_path` (`sri_client.py:116-117`) la incrusta en la ruta → path traversal latente si esa función recibe entrada no validada (los callers actuales de RUC/cédula sí validan dígitos: `sri_client.py:308-319`).
- **Recomendación:** crear el directorio con `0700`, enmascarar identificadores en nombres de fichero (hash), y sanitizar la clave (`re.sub(r'[^A-Za-z0-9_-]', '', key)`) o derivar nombre de fichero con `hashlib.sha256`.

**M-06 — Segmento aleatorio de la clave de acceso generado con PRNG no criptográfico**
- `l10n_ec_edi/models/access_key.py:7,72`, `l10n_ec_sri/models/l10n_ec_sri_xml.py:87`, `l10n_ec_sri/models/l10n_ec_sri_retention_xml.py:76` usan `random.randint` (Mersenne Twister) para el código numérico de la clave de acceso de 49 dígitos. La clave no es un secreto, pero es predecible y el SRI permite consultar autorizaciones por clave → enumeración de comprobantes de terceros simplificada.
- **Recomendación:** `secrets.randbelow(10**8)` (o `random.SystemRandom`).

**M-07 — Bridge HTTP: login sin rate-limit/lockout, tokens sin revocación y consultas con cuenta de servicio**
- `mcp_server/bridge_http.py:192-198` (`POST /auth/login`) delega en `common.login` de Odoo sin control de fuerza bruta ni registro de intentos; Odoo no trae lockout por defecto.
- Tokens HMAC-SHA256 correctos (`mcp_server/bridge.py:216-240`, comparación constante `bridge.py:231`, secreto solo por env `bridge.py:253-257`) pero con TTL 8 h sin revocación (`mcp_server/bridge.py:36`) y rol congelado en el token (`bridge.py:220-224`).
- Las lecturas se ejecutan como la cuenta de servicio (`mcp_server/bridge_http.py:77-90`), no como el usuario final: las record rules de Odoo por usuario no se aplican; todo depende del RBAC de entidades del bridge (`mcp_server/bridge.py:87-99`, deny-by-default).
- **Recomendación:** lockout/backoff en login, TTL menor + lista de revocación o `jti`, y ejecutar las lecturas con el uid del usuario final (o reglas por compañía firmadas en el token).

**M-08 — Dependencias sin fijar y no instaladas por el build**
- `requirements.txt:5,8,11,14`: `zeep>=4.2.0`, `cryptography>=41.0.0`, `lxml>=4.9.0`, `requests>=2.31.0` — rangos abiertos (riesgo de cadena de suministro: una versión mayor publicada se instala sin revisión; ver nota de compatibilidad en `l10n_ec_edi/models/l10n_ec_certificate.py:182-184` sobre `cryptography < 42`).
- `Dockerfile:53-55` solo instala el `requirements.txt` de Odoo core; el del repo **no** se instala en la imagen → el entorno real depende de instalaciones manuales (no reproducible).
- **Recomendación:** fijar versiones exactas (`==`) con hash (`pip install --require-hashes`), añadir `COPY requirements.txt` + `pip install` en el `Dockerfile`, y mantener un renovador de dependencias con CI de pruebas.

**M-09 — Superficie de red y copias de seguridad**
- `docker-compose.yml:80-81`: puertos `8069`/`8072` publicados en todas las interfaces; `config/odoo.conf:28` `list_db = True` (enumera BDs/tenants en `/web/database/list`); `config/odoo.conf:32` `proxy_mode = True` confía en cabeceras `X-Forwarded-*` sin que conste un proxy inverso que las filtre.
- Backups de la BD (PII completas) sin cifrar en volumen Docker con retención 14 días (`docker-compose.yml:153-165`).
- **Recomendación:** publicar puertos en `127.0.0.1` o exponer solo vía reverse proxy con TLS; `list_db = False` + `dbfilter` (o filtrado en el proxy); cifrar backups y controlar quién monta `dbbackups`.

### 🟢 BAJO

**B-01** — `eval()` sobre atributos `eval` de XML de demo: `l10n_ec/wizard/l10n_ec_company_setup_wizard.py:768` (`vals[fname] = eval(feval)`). El XML es del repo y hoy no contiene atributos `eval` (`l10n_ec_base/demo/l10n_ec_demo_partners.xml`), pero el patrón es ejecución de código arbitrario si el fichero se poblara con datos no confiables. → usar `ast.literal_eval` o un mapeo de constantes.

**B-02** — Fugas de detalle interno en errores: `mcp_server/server.py:213` devuelve `str(exc)` al cliente MCP; `l10n_ec_edi/models/sri_signer.py:39-45` propaga `str(exc)` del motor de firma. → mensajes genéricos + detalle solo en log.

**B-03** — Ambigüedad multiempresa en MCP: `mcp_server/tools.py:100-103` cae a "primera compañía" (`search_read res.company limit 1`) si el usuario no tiene compañía; las tools no aceptan `company_id` explícito. → exigir compañía explícita o derivarla siempre del usuario.

**B-04** — RBAC vs datos cruzados en el bridge: `mcp_server/bridge.py:461-525` (`trace`) autoriza solo la entidad `lotes` pero expone `account.move` (nombres y `amount_total` de facturas) al rol `bodega` (`bridge.py:514-523`). → exigir rol adicional para el bloque `recall`.

**B-05** — Sin validación local de cadena de certificados, key-usage ni OCSP/CRL: `l10n_ec_edi/models/l10n_ec_certificate.py:136-203` solo verifica carga del PKCS#12 y expiración (el SRI valida al autorizar). → verificar `digitalSignature` en keyUsage y cadena contra la CA emisora.

**B-06** — `scripts/verify_container_suite.sh:37-52` interpola `$DB` (argumento de CLI) dentro del heredoc enviado a `docker exec`; herramienta local de administrador, pero el nombre de BD no se valida. → validar `^[A-Za-z0-9_]+$` al inicio.

**B-07** — El chat del bridge refleja la identificación tecleada en la respuesta (`mcp_server/bridge.py:588-599`), eco de PII en pantalla/logs de UI. → enmascarar.

**B-08** — Clave privada en memoria sin borrado explícito (`l10n_ec_edi/models/xades.py:110-124,180`); limitación del runtime Python, y los `.pyc` de módulos compilan en disco (`__pycache__`). → minimizar vida del objeto y deshabilitar `PYTHONDONTWRITEBYTECODE` en producción si se exige.

---

## 3. Evaluación de la criptografía (XAdES) — resultado: CONFORME con observaciones

- **Algoritmos:** RSA-SHA1 + digests SHA-1 (`l10n_ec_edi/models/xades.py:56-57,222,235,247`) — **exigidos por la Ficha Técnica SRI**; no es un debilitamiento elegido por el código (documentado en `xades.py:32-33`). No hay degradación posible: los algoritmos están fijados.
- **Estructura XAdES-BES correcta:** 2 `ds:Reference` (documento `#comprobante` enveloped + C14N, y SignedProperties con `Type` ETSI) (`xades.py:224-248`), `xades:SigningCertificate` con CertDigest SHA-1 del DER + IssuerSerial RFC 2253 (`xades.py:276-289`), `SigningTime` UTC (`xades.py:154-164,273-274`).
- **Canonicalización y digest:** C14N sin comentarios sobre el árbol con el Signature insertado para reproducir el contexto de namespaces del verificador (`xades.py:301-318`) — detalle cuidado y correcto.
- **XXE/inyección en el firmado:** parser con `resolve_entities=False` (`xades.py:185-188`); escaping RFC 2253 de RDN (`xades.py:127-151`).
- **Contraseñas:** nunca se loguea el password (búsqueda negativa en todo el repo); las excepciones de `load_pkcs12` no incluyen el secreto (`xades.py:117-119`). El flujo de firma exige, en la práctica, `base.group_system` para leer `certificate.password` (`account_edi_format.py:459`, `account_move.py:437`, `l10n_ec_sri/models/l10n_ec_retention.py:138` leen el campo sin `sudo`) — coherente con A-01/A-05 para endurecer, no para relajar.
- **Observación:** no se valida que `SigningTime` caiga dentro de la vigencia del certificado (se asume que la firma ocurre con certificado `active`; ver M-02).

## 4. Inyección y entrada de datos — resultado: SIN hallazgos explotables

- **SQL:** todas las consultas crudas usan placeholders parametrizados: `l10n_ec_hr_payroll/wizard/l10n_ec_liquidacion_wizard.py:376-389`, `l10n_ec_sut/wizard/sut_report_wizard.py:162-176`, `l10n_ec_asset/migrations/18.0.1.1.0/post-migrate.py:27-37`. No hay concatenación de entrada en SQL.
- **XML/QWeb:** los comprobantes y el ATS se renderizan con `t-out` auto-escapeado (`l10n_ec_sri/views/l10n_ec_retention_xml_template.xml:25-57`; `l10n_ec_sri/models/l10n_ec_sri_retention_xml.py:331`; `l10n_ec_reports/wizard/ats_wizard.py:155`); búsqueda negativa de `t-raw` en todo el repo. Los parsers lxml de entrada usan `resolve_entities=False` (`xades.py:186`); `etree.parse` del XML de demo (`l10n_ec_company_setup_wizard.py:740`) es fichero local del repo (ver B-01).
- **Zeep/SOAP:** ver M-01 (`xml_huge_tree`). El transporte TLS usa CA bundle verificado en el cliente SRI (`mcp_server/sri_client.py:212-226`).
- **Identificaciones:** validación mod-10/mod-11 con constraints en `l10n_ec_base/models/res_partner.py:209-345` (cédula, RUC natural/público/jurídico, provincia, exención de Consumidor Final configurable) — correcta.
- **Búsquedas del bridge/MCP:** dominios estructurados de Odoo (`mcp_server/bridge.py:427-434`; `mcp_server/tools.py:218-253`), sin evaluación de expresiones.

---

## 5. Checklist OWASP (compacto)

| Categoría | Estado | Referencia |
|---|---|---|
| A01 Broken Access Control | ❌ Hallazgos | A-01, A-02, A-04, B-03, B-04, M-07 |
| A02 Cryptographic Failures | ⚠️ Parcial | C-01 (custodia); XAdES conforme (§3) |
| A03 Injection | ✅ OK | §4 (SQL parametrizado, QWeb escapeado, sin `t-raw`) |
| A04 Insecure Design | ⚠️ Parcial | A-04 (MCP sin auth), A-06 (defaults) |
| A05 Security Misconfiguration | ❌ Hallazgos | A-06, M-09, M-08 |
| A06 Vulnerable Components | ⚠️ Parcial | M-08 (sin fijar, build incompleto) |
| A07 Auth Failures | ⚠️ Parcial | M-07 (sin lockout ni revocación); Odoo login delegado |
| A08 Data Integrity Failures | ✅ OK | Firma XAdES verificable; backups sin integridad/MAC → M-09 |
| A09 Logging & Monitoring | ⚠️ Parcial | M-04 (PII en logs), B-07; sin auditoría de `tools/call` (A-04) |
| A10 SSRF/XXE | ⚠️ Parcial | M-01 (WSDL configurable, `xml_huge_tree`); XXE contenido (`xades.py:186`) |

---

## 6. Higiene de secretos — estado verificado (sin reproducir material)

| Verificación | Resultado |
|---|---|
| `git log --all -S 'ghp_'` (y `gho_`, `github_pat_`) sobre **todo** el historial — token de push GitHub efímero | ✅ **0 ocurrencias** — no quedó en el repo ni en el historial |
| `git ls-files` de `*.p12/*.pfx/*.pem/*.key` | ✅ ninguno rastreado en el árbol actual |
| `.gitignore` cubre secretos (`secrets/`, `*.p12`, `*.pfx`) | ✅ `.gitignore:118-119,129-132`; `.env` ignorado en `.gitignore:81` |
| `git log -S 'AKIA'` (patrón AWS) | ⚠️ 2 coincidencias en `e2e_tests/node_modules/playwright-core/...` (bundle de terceros commiteado por error y eliminado en `a03ef6c`) — no es secreto del proyecto; sin acción más allá de vigilancia |
| `git log -S 'BEGIN PRIVATE KEY'` | ⚠️ 1 commit (`49104fb`) con `test_key.pem` **autofirmado de prueba** + `test_certificate.p12` en historial remoto → **M-03** |
| Material real del cliente en `secrets/` del workspace | ⚠️ presente pero **untracked + gitignored + permisos 600**; fuera de la política declarada → **A-05** |
| `.env` local | ✅ gitignored; `.env.example` solo contiene placeholders (`change-me-*`), ningún secreto real |
| Artefactos `out_*.xml` (XML firmados con datos personales) | ✅ fuera del repo (`~/.secrets/sri/` según `docs/EVIDENCIA_CERTIFICACION_SRI_2026-12-04.md:53-55`); ninguno presente en el árbol; proteger su repositorio y su retención |
| Contraseñas/certificados en código o tests | ✅ tests generan PKCS#12 efímeros autofirmados (`l10n_ec_sri/tests/test_sri_signer.py:67-106`); sin secretos reales incrustados |
| PII real en ficheros commiteados | ❌ ver **A-03** (cédula/RUC/nombre del titular en demo/tests) |

---

## 7. Priorización de remediación

1. **C-01** (cifrar contraseña del `.p12`, cifrar backups) y **A-05** (sacar `secrets/` del árbol) — esta semana.
2. **A-01 / A-02** (ACLs + record rules multiempresa de certificados y nómina) — antes de dar de alta usuarios reales.
3. **A-03** (seudonimizar PII en demo/tests) y **A-06** (fail-fast de credenciales) — mismo sprint.
4. **A-04 / M-07** (modelo de acceso MCP/bridge) antes de cualquier exposición por red del MCP (`MCP_TRANSPORT=http` debe permanecer bloqueado hasta entonces).
5. **M-01, M-02, M-05, M-06, M-08, M-09** — backlog de endurecimiento con verificación en CI.

---

*Informe generado por revisión de seguridad estática (solo lectura) el 2026-12-05. No se ejecutaron tests, Docker ni se modificó código, configuración o historial.*
