# ISO-EC-02 — Política de Seguridad

| Control del documento | |
|---|---|
| **ID** | ISO-EC-02 |
| **Familia** | A — Sistema y calidad |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Estado** | Vigente, verificable contra código |
| **Propietario** | Agente Odoo (MiMo-Odoo) · Aprobación: usuario |
| **Registro maestro** | `docs/ISO/README.md` |

**Historial de revisiones:** 1.0 · 2026-12-06 — estado registrado en el Registro Maestro.


**Fecha:** 2026-12-06 · **Estado:** Vigente, verificable contra código

---

## 1. Gestión de Secretos

| Secreto | Ubicación | Cifrado | Nunca en |
|---------|-----------|---------|----------|
| Certificado .p12 | `~/.secrets/sri/` (600) / `/tmp/sri_cert/` (contenedor) | N/A (binario) | git, logs, BD plaintext |
| Contraseña .p12 | Fernet cifrada en BD (`password_encrypted=True`) | AES-128-CBC (Fernet) | git, logs, plaintext |
| `ODOO_L10N_EC_SECRET_KEY` | Env var o derivada de `database.secret` | N/A (clave de cifrado) | git, logs |
| `BACKUP_ENCRYPTION_KEY` | Env var | AES-256-CBC/PBKDF2 | git, logs |
| `BRIDGE_TOKEN_SECRET` | Env var | HMAC-SHA256 | git, logs |
| `POSTGRES_PASSWORD`, `ODOO_PASSWORD`, `ODOO_ADMIN_PASSWD` | `.env` (no commiteado) | N/A | git (fail-fast si no definidos) |

**Verificación:** `secrets/` eliminado del árbol git. `.env` en `.gitignore`. docker-compose usa `${VAR:?msg}` (fail-fast).

## 2. Cifrado

- **Contraseñas .p12:** Fernet (AES-128-CBC + HMAC-SHA256). `get_decrypted_password()` es el único punto de descifrado. 6 call-sites migrados.
- **Backups:** `pg_dump` cifrado con AES-256-CBC + PBKDF2 (100k iteraciones).
- **Transmisión:** HTTPS a SRI (celcer.sri.gob.ec).

## 3. Control de Acceso (ACLs)

| Modelo | Lectura | Escritura | Borrado | Grupo |
|--------|---------|-----------|---------|-------|
| `l10n_ec.certificate` | accounting, invoicing | admin | admin | `ir.model.access.csv` + `ir_rule_certificate.xml` |
| `l10n_ec.payslip` | hr_user, accounting (RO) | hr_manager | hr_manager | `l10n_ec_hr_payroll/security/ir.model.access.csv` |
| `account.retention` | accounting | accounting | admin | heredado de Odoo |
| Multiempresa (certificados) | ir.rule por company_id | — | — | `ir_rule_certificate.xml` |

## 4. Auditoría MCP

- **Allow-list:** `MCP_ALLOWED_TOOLS` env var (vacío = todas permitidas)
- **Audit log:** `odoo-ecuador-mcp.audit` registra cada `tools/call` con nombre de tool, argument keys (nunca values), y status del resultado
- **Transporte:** stdio local. Exposición por red requiere `bridge_http.py` con Bearer token HMAC.

## 5. PII (Datos Personales)

- **Política:** Solo identidades sintéticas en datos demo (D-04 revocada por P0-6/LOPDP)
- **Identidades sintéticas validadas:** cédula `1710888882`, RUC `1792088887001` (con mod-10/11 verificado)
- **Purga:** 70 archivos limpiados, 0 residual verificado con grep
- **Historial git:** aún contiene PII antigua (evaluar purga con force-push)

## 6. Endurecimiento XML

- `xml_huge_tree=False` + `resolve_entities=False` en parser de SRI WSDL
- `resolve_entities=False` en firma XAdES (`xades.py`)
- Protección contra billion-laughs / entity expansion

## 7. Randomness Criptográfico

- `secrets.randbelow()` para numeric_code de claves de acceso (reemplazado `random.randint`)
- 4 call-sites migrados

## 8. CI/CD Security

- GitHub Actions: secret scan en cada push (`.p12`, `.pem`, `.key`, `ghp_*`, `PRIVATE KEY`)
- pyflakes lint
- Tests unitarios
