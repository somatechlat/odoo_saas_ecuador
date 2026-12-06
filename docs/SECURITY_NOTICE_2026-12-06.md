# Security Notice — 2026-12-06

## Incident: Test certificates exposed in git history

**Severity:** MEDIUM (test credentials, not production)

**What happened:**
Commit `49104fb` ("test: Add E2E test suite with real SRI connectivity")
included test certificate files:
- `test_key.pem` — RSA private key
- `test_cert.pem` — X.509 certificate
- `test_certificate.p12` — PKCS#12 bundle

**Impact:**
- These were **test certificates**, not production SRI certificates
- The private key was unprotected (no passphrase)
- Anyone with repo access could extract them via `git log --all`

**Remediation (completed 2026-12-06):**
1. ✅ Files removed from all git history (`git filter-repo`)
2. ✅ Both `main` and `master` branches force-pushed clean
3. ✅ `.gitignore` strengthened (`.p12`, `.pem`, `.key`, `.crt`, `.der`, `id_rsa*`, etc.)
4. ✅ Verified: zero secret files in remote history

**Action required (external):**
- ⚠️ **Treat the test private key as compromised.** If it was ever used
  for real SRI submissions, revoke the certificate with BCE/Security Data.
- ⚠️ If any of these certificates were registered with SRI celcer or
  ECUAPASS, request new credentials.

**Prevention:**
- `.gitignore` blocks all certificate/key patterns
- CI secret scan (`.github/workflows/ci.yml`) checks each push
- P12 passwords are Fernet-encrypted in DB (never plaintext)
- Real certificates live in `~/.secrets/sri/` (600 permissions)

## Policy

NEVER commit:
- `.p12`, `.pem`, `.key`, `.crt`, `.pfx` files
- `.env` (only `.env.example` with placeholders)
- Passwords, API keys, tokens, private keys
- Real customer PII

The CI pipeline will block pushes containing these patterns.
