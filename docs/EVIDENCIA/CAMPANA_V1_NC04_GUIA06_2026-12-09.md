# Evidencia — Campaña V-1 Parte 2: Nota de Crédito 04 y puerta de datos de guía

- **Fecha**: 2026-12-09
- **Ambiente**: pruebas SRI (celcer), ambiente 1 — producción jamás tocada
- **Contribuyente**: CADENA PENA (RUC 1713488185001), firma digital CADENA PENA ADRIAN RAFAEL
- **Ejecutor**: MiMo-Odoo (agente)

## 1. Nota de crédito 04 — AUTORIZADA (re-envío tras corrección bug #4)

| Campo | Valor |
|---|---|
| Documento | NC `FAC 00000003` (id 59, out_refund, doc 04) |
| Motivo | Anulación de FAC 00000002 (reversal) |
| Clave de acceso | `0912202604171348818500110010010000000019059588311` |
| Número de autorización | `0912202604171348818500110010010000000019059588311` |
| Fecha de autorización | 2026-12-09 18:25:27 |
| Estado SRI | **AUTORIZADO** (`l10n_ec_sri_status = authorized`) |

### Historia del defecto (bug #4)

El primer envío fue **Rechazado (35)**: el `campoAdicional` emitía elementos
hijos porque `narration` (Html) se interpolaba sin aplanar. Corrección:
`_plain_from_html()` en `account_edi_format.py` (sin artefactos de
`html2plaintext`), aplicada a `campoAdicional` y `motivo`
(`edi_templates.xml`), con tests de regresión
(`tests/test_campo_adicional.py`, 3 tests).

### Verificación en el artefacto firmado y autorizado

XML autorizado (`l10n_ec_xml_data`), inspección literal:

```
<campoAdicional nombre="Notas">Anulacion de factura emitida en campana de pruebas V-1 (celcer).</campoAdicional>
<motivo>Anulacion de factura emitida en campana de pruebas V-1 (celcer).</motivo>
CLEAN: child-elements: NONE
```

Texto plano puro: cero elementos hijos, cero artefactos `*negrita*`,
entidades correctamente escapadas. Verificado también en FAC 00000001.

## 2. Puerta de datos de guía 06 (servicios de registro, cero tecleo)

Mandato 2026-12-09: los datos de la guía se OBTIENEN de servicios. Estado
medido en vivo:

| Dato | Servicio | Resultado |
|---|---|---|
| Vehículo placa HCE0330 | AMT `vehiculo/getData` → `enrich_vehicle_from_registry` | ✅ BMW, 2003 escritos en `l10n_ec.vehicle` (id 3) automáticamente |
| Chofer PABLO CADENA, cédula 1713423422 | SRI `consultar_cedula` | ❌ **404: no existe en el SRI** — `action_l10n_ec_enrich_guia_data` aborta con error exacto |

**La guía 06 NO puede emitirse legalmente con una cédula inexistente en el
SRI.** El bloqueo es deliberado (fail-loudly): falta confirmar los dígitos
de la cédula del chofer (posible error de captura). Pendiente del usuario.

## 3. Baterías verdes en el mismo lote

| Suite | Resultado |
|---|---|
| `l10n_ec_edi` (Docker, db odooec) | 19/19 |
| `l10n_ec_stock` (Docker, db odooec) | 17/17 |
| `mcp_server/` (pytest) | 272 passed, 3 skipped |
