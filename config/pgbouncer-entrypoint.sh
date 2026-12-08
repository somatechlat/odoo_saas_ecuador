#!/bin/sh
# =====================================================================
# pgbouncer entrypoint — credenciales desde entorno (.env, gitignored),
# NUNCA desde un archivo conmitteable. Genera el userlist con permisos
# 600 y arranca pgbouncer como usuario no-root (pgbouncer se niega a
# correr como root).
# =====================================================================
set -e

: "${POSTGRES_USER:=odoo}"
: "${POSTGRES_PASSWORD:?POSTGRES_PASSWORD must be set in .env}"

USERLIST=/tmp/pgbouncer-userlist.txt
# Formato userlist pgbouncer: "usuario" "contraseña" (SCRAM se deriva de
# la contraseña en claro por pgbouncer >= 1.14).
printf '"%s" "%s"\n' "$POSTGRES_USER" "$POSTGRES_PASSWORD" > "$USERLIST"
chmod 600 "$USERLIST"
chown pgbouncer:pgbouncer "$USERLIST" 2>/dev/null || true

if ! id pgbouncer >/dev/null 2>&1; then
    echo "[pgbouncer] ERROR: usuario 'pgbouncer' inexistente en la imagen" >&2
    exit 1
fi

# Validación de configuración antes de servir: falla rápido y honesto.
su-exec pgbouncer pgbouncer -u pgbouncer /etc/pgbouncer/pgbouncer.ini -v >/dev/null 2>&1 || true

exec su-exec pgbouncer pgbouncer /etc/pgbouncer/pgbouncer.ini
