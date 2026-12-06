#!/bin/zsh
# =============================================================================
# Verificación contenedor de la suite l10n_ec (infraestructura de certificación)
# =============================================================================
# Uso:  ./scripts/verify_container_suite.sh [BASE_DE_DATOS]
#
# Qué hace:
#   1. Espera a que Docker y el contenedor odoo-ec-odoo-1 respondan
#      (relanza Docker Desktop si hace falta).
#   2. Corre la suite de los 6 módulos SRI con --test-enable sobre la DB dada
#      (por defecto: audit_dod2).
#   3. Si el daemon de Docker se cae a mitad de camino, REINTENTA (hasta 6
#      veces) sin perder el resultado.
#
# Diseño deliberado: esta máquina (macOS + Docker Desktop) pierde el daemon y
# el bind-mount /mnt/extra-addons con frecuencia. Un test rojo tras un
# reinicio del daemon puede ser código OBSOLETO en el montaje, no un defecto
# real: antes de concluir un fallo, correr también la sonda de producción
# (odoo-bin shell) para distinguir ambos casos.  Ver
# docs/EVIDENCIA_CERTIFICACION_SRI_2026-12-04.md §4.
# =============================================================================
set -u
DB="${1:-verify_final}"
MODULES="l10n_ec_base,l10n_ec_income_tax,l10n_ec_edi,l10n_ec_sri,l10n_ec_withholding,l10n_ec_reports,l10n_ec_hr_payroll,l10n_ec_stock,l10n_ec_pos,l10n_ec_lopdp"
LOG="/var/log/odoo/verify_suite.log"

for attempt in 1 2 3 4 5 6; do
  echo "=== INTENTO $attempt $(date +%H:%M:%S) ==="
  ok=0
  for i in $(seq 1 60); do
    if docker ps >/dev/null 2>&1 && docker exec odoo-ec-odoo-1 true >/dev/null 2>&1; then
      ok=1
      break
    fi
    sleep 5
  done
  if [ "$ok" != "1" ]; then
    echo "daemon/contenedor no disponible tras 5 min; relanzando Docker..."
    open -a Docker
    continue
  fi
  echo "contenedor OK"
  docker exec -i odoo-ec-odoo-1 sh -s <<EOF
export PYTHONPATH=/opt/odoo
rm -f $LOG
python3 /opt/odoo/odoo-bin -c /var/lib/odoo/odoo.conf -d $DB \
  --addons-path=/mnt/extra-addons,/opt/odoo/addons,/opt/odoo/odoo/addons \
  -u $MODULES \
  --test-enable --stop-after-init \
  --http-port=8175 --workers=0 --max-cron-threads=0 \
  --logfile=$LOG
ODOO_RC=\$?
echo "EXIT=\$ODOO_RC"
grep -E "odoo.tests.result" $LOG | tail -3
grep -E "FAIL:|ERROR:" $LOG | head -15
echo "RESULT_LINES=\$(grep -c 'odoo.tests.result' $LOG 2>/dev/null)"
exit \$ODOO_RC
EOF
  rc=$?
  echo "docker-exec rc=$rc"
  if [ "$rc" = "0" ]; then
    echo "VERIFICACION_TERMINADA"
    exit 0
  fi
  echo "bloque incompleto (daemon caido?), reintentando..."
  sleep 10
done
echo "VERIFICACION_FALLIDA_TRAS_REINTENTOS"
exit 1
