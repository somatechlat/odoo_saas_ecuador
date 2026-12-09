# Evidencia — Campaña V-1: servicios de registro vehicular verificados en vivo

- **Fecha**: 2026-12-09
- **Entorno**: pruebas (AMT/ATM/ANT públicos; SRI en línea — solo consulta, sin ambiente de producción)
- **Ejecutor**: MiMo-Odoo (agente), sobre Odoo 18 `odooec` (Docker `odoo-ec-odoo-1`)
- **Objeto**: verificar en vivo los cuatro servicios del mandato 2026-12-09
  (`consultar_placa`, `consultar_citaciones`, `consultar_rubros_matricula`,
  `validar_certificado`) implementados en
  `l10n_ec_stock/models/l10n_ec_vehicle_registry_service.py` y
  `mcp_server/vehicle_client.py`.

## 1. Método

Ejecución desde el shell de Odoo (servicio `l10n_ec.vehicle.registry.service`,
db `odooec`) contra los portales oficiales, placa real de campaña `HCE0330`.
Salida medida literal (no reescrita):

```
PLACA: True | BMW 525I 2003 | RTV: ['NO SE PRESENTÓ', 'NO SE PRESENTÓ', 'NO SE PRESENTÓ']
CERT: True | estado: NO SE PRESENTÓ | vence: 2026-12-31 | cert#: 00000000
RUBROS: True | sri: True | amt_valores: []
CIT: False | ANT HTTP 502 (fuente caída o bloqueada): <html>
```

## 2. Resultado por servicio

| Servicio | Fuente | Resultado real | Estado |
|---|---|---|---|
| `consultar_placa` | AMT rtvHistory `vehiculo/getData` | BMW 525I 2003, tipo LIVIANO, revisiones RTV 2021–2026 = NO SE PRESENTÓ | ✅ datos reales |
| `validar_certificado` | AMT `revision/getCabecera` | estado NO SE PRESENTÓ, vence 2026-12-31, cert# 00000000, defectos 0 | ✅ datos reales |
| `consultar_rubros_matricula` | SRI consultaRubros + AMT paymentOrders | SRI `requiere_auth` (Keycloak/SPA, limitación documentada); AMT `valores: []` (HTTP 203, codRetorno 0011 real) | ✅ honesto |
| `consultar_citaciones` | ANT `clp_grid_citaciones` | HTTP 502 — `fuente_caida: true`, error exacto propagado | ✅ degradación honesta |

## 3. Reglas verificadas

1. **Cero datos inventados**: cada campo proviene de la respuesta HTTP real;
   las fuentes caídas o autenticadas se reportan como tales (`fuente_caida`,
   `requiere_auth`, `sin_datos`), jamás como éxito.
2. **Fallo ruidoso**: `enrich_vehicle_from_registry` lanza `UserError` con el
   error EXACTO de la fuente; no rellena campos a ciegas (test
   `TestEnrichVehicle::test_fuente_falla_lanza_usererror_con_error_exacto`).
3. **Placa normalizada** ISO-EC-19 §12.1 (`HCE330 → HCE0330`, `ABC123 → ABC0123`).
4. **Fixtures golden**: respuestas reales capturadas el mismo día
   (identificadores pseudonimizados por LOPDP) en
   `mcp_server/tests/fixtures/vehicle/` y
   `l10n_ec_stock/tests/fixtures/vehicle_registry/` — 30 tests cliente/MCP +
   17 tests Odoo, todos verdes contra ellas.

## 4. Baterías de test (mismos artefactos)

| Suite | Resultado |
|---|---|
| `mcp_server/` (pytest) | 272 passed, 3 skipped |
| `l10n_ec_stock` (Docker, db odooec) | 17/17, 0 failed |
| `l10n_ec_edi` (Docker, db odooec) | 19/19, 0 failed |
