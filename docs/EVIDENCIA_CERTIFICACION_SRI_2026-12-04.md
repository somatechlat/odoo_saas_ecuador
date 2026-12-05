# Evidencia D2 — Certificación SRI en vivo (ambiente de pruebas)

**Fecha:** 2026-12-04 (America/Guayaquil)
**Ambiente:** PRUEBAS — `celcer.sri.gob.ec` (`RecepcionComprobantesOffline` /
`AutorizacionComprobantesOffline`)
**Resultado:** ✅ **AUTORIZADO**

> **Seguridad:** el `.p12` y su contraseña NUNCA se almacenan en el repo
> (`.gitignore` cubre `*.p12`, `*.pfx` y `secrets/`). Los secretos viven en
> `~/.secrets/sri/` (permisos 600) y en `/tmp/sri_cert/` del contenedor.
> Este documento no contiene contraseñas ni material criptográfico privado.

---

## 1. Identidad del certificado (verificada)

| Campo | Valor |
|---|---|
| Subject CN | EJEMPLO PEREZ JUAN CARLOS |
| RUC (extensión de la CA) | 1710888882001 |
| Emisor (CA) | AUTORIDAD DE CERTIFICACION SUBCA-1EF CORPNEWBEST (CORPNEWBEST CIA. LTDA., EC) |
| Vigencia | 2026-09-02 → 2027-09-02 |
| Llave | RSA 2048 (`digitalSignature`, `nonRepudiation`, `keyEncipherment`) |
| Contenedor | PKCS#12 (ber-encoded), cargado por `l10n_ec.certificate` → estado `active` |

## 2. Loop ejecutado (pipeline REAL del producto, sin atajos)

1. Compañía emisora: RUC 1710888882001, ambiente `test`, estab/pto `001/001`.
2. Plan contable NEC: `account.chart.template.try_loading("ec", company)`
   (mismo camino del asistente de configuración).
3. Certificado cargado en `l10n_ec.certificate` + `action_validate()`.
4. Factura de prueba **FAC 00000003** — cliente = propio RUC (práctica
   estándar de pruebas), $100.00 + IVA 15% = **$115.00**, fecha de emisión
   04/12/2026 (calendario ecuatoriano).
5. `account.move._generate_access_key()` → clave de 49 dígitos.
6. `account.edi.format._export_l10n_ec_edi()` → XML factura (QWeb).
7. `l10n_ec.sri.signer.sign_xml()` → XAdES-BES con el `.p12` real.
8. `l10n_ec.sri.service.send_document()` → recepción en celcer.
9. `l10n_ec.sri.service.check_authorization()` → autorización en celcer.

## 3. Resultado del SRI

| Campo | Valor |
|---|---|
| Recepción | `RECIBIDA` |
| Autorización | **`AUTORIZADO`** |
| Número de autorización | `0412202601171088888200110010010000000038470116219` |
| Clave de acceso | `0412202601171088888200110010010000000038470116219` |
| Fecha de autorización | 2026-12-04 21:59:10-05:00 |
| Ambiente | PRUEBAS |
| Comprobante | FAC 00000003 · codDoc 01 · estab 001 · ptoEmi 001 · secuencial 000000003 |

Artefactos (fuera del repo, `~/.secrets/sri/`): `out_unsigned.xml` (3647 B),
`out_signed.xml` (XML firmado enviado), `out_auth.xml` (comprobante tal como
fue autorizado por el SRI, 9608 B), `out_report.txt` (log del runner).

## 4. Rechazos intermedios y su causa (depuración con evidencia real)

| # | Respuesta SRI | Causa raíz | Corrección |
|---|---|---|---|
| 1 | Error 65 `FECHA EMISIÓN EXTEMPORANEA` | `fields.Date.today()` en UTC ya marcaba 05/12 mientras en Ecuador era 04/12 ("mayor a la fecha del servidor") | Fecha de emisión en calendario **America/Guayaquil** + guarda en `_generate_access_key` |
| 2 | `FIRMA INVALIDA — El nodo [comprobante] no se encuentra firmado` | La `ds:Reference` del documento llevaba `URI=""`; el SRI exige `URI="#comprobante"` (raíz `id="comprobante"`) | Corregido en `xades.py` + tests estructurales |

## 5. Defectos de producto encontrados y corregidos en esta fase

| Defecto | Evidencia | Corrección |
|---|---|---|
| XAdES `Reference URI=""` rechazada por el SRI | FIRMA INVALIDA en vivo | `URI="#comprobante"` (`l10n_ec_edi/models/xades.py`) + `XadesError` si la raíz no lleva `id` |
| `action_validate` no poblaba la vigencia con `cryptography` < 42 (usa `not_valid_*_utc`; el fallo era silencioso y el check de expiración quedaba mudo) | Runner: `vigencia=False` con certificado vigente | Fallback a `not_valid_before/after` + test |
| Sin guarda de fecha de emisión vs calendario ecuatoriano | Error 65 en vivo | `_generate_access_key` valida ventana SRI (futuro / 90 días = 129600 min) + tests |
| Diarios sin `l10n_latam_use_documents`: numeración `INV/...` en vez de `FAC 00000001` y codDoc solo por fallback (05/03 en riesgo) | Runner: `doc_type=False`, nombre `INV/2026/00001` | Asistente de configuración activa documentos tributarios en diarios de compras/ventas (solo posible antes de facturas validadas) + test |
| `numeroAutorizacion` nunca se extraía ni almacenaba (requisito del RIDE, Anexo 3 RDE) | Grep + respuesta real del WS | `check_authorization` lo devuelve y se guarda en `l10n_ec_sri_auth_number` (factura, retención, POS, guía) + tests |

## 6. Alcance y límites honestos

* La certificación cubre **factura (codDoc 01)** de punta a punta. Los demás
  comprobantes (03 liquidación, 04 NC, 05 ND, 07 retención, guía, POS)
  comparten el mismo motor de firma/clave/servicio certificado aquí; su
  validación en vivo requiere emitir cada tipo contra el ambiente de pruebas
  (ver roadmap D2.1).
* El RUC **sí está habilitado** en el ambiente de pruebas del SRI (la
  respuesta AUTORIZADO lo confirma).
* Producción (`cel.sri.gob.ec`) queda pendiente del mismo loop con
  `l10n_ec_sri_environment = "production"` (gate D2.2).
