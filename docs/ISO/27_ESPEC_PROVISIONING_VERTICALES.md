# ISO-EC-27 — Especificación profunda: Provisionamiento y Personalizaciones Verticales (`l10n_ec_vertical` + packs)

| Control del documento | |
|---|---|
| **ID** | ISO-EC-27 |
| **Familia** | F — Módulos funcionales |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-09 |
| **Estado** | 📋 DOCUMENTADO — especificación de construcción (FREEZE vigente) |
| **Propietario** | Agente Odoo (MiMo-Odoo) · Aprobación: usuario |
| **Registro maestro** | `docs/ISO/README.md` |

**Historial:** 1.0 · 2026-12-09 — creado. **Relacionados:** ISO-EC-11 §1
(DEC-4 multi-vertical), ISO-EC-13 (RFP input), ISO-EC-16 (law packs),
ISO-EC-17 §9, `docs/plans/2026-12-08-industry-tenant-wizard-design.md`.

## 1. Objetivo
Provisionar tenants **DB-por-tenant desde plantillas por industria** en
minutos, con personalizaciones verticales como **datos + paquetes de
módulos derivados**, multi-vertical por operador (finca + restaurante =
mismo operador, DEC-4), y la arquitectura multi-legislación como marco.

## 2. Modelo de datos
| Modelo | Campos clave | Restricción |
|---|---|---|
| `l10n_ec.vertical.registry` | código de industria (17 códigos), vertical_code, derive_modules (unión multi-vertical), plantilla DB | **Datos-no-código** |
| `l10n_ec.tenant.wizard` | RUC (autofill por consulta — ISO-EC-19), actividades económicas → verticales sugeridas, empresas/establecimientos | Wizard único |
| `l10n_ec.tenant.provision` | pipeline: verify_ruc → create_db → sync → derive → admin → smoke; idempotente, reintentable | Fallo ruidoso, nunca skip |
| `l10n_ec.vertical.pack` (personalización) | industria, módulos derivados, datos semilla, parámetros legales | Cada pack = este documento + registro |

## 3. Personalizaciones verticales (independientes, cada una = alcance propio)
| Pack | Módulos/áreas | Claves de personalización |
|---|---|---|
| PV-01 Agro (cacao/banano/café) | `l10n_ec_agro`, `l10n_ec_crop_protocol` | Trazabilidad de lote, THC gate (cannabis <1%), contratos de cultivo |
| PV-02 Cannabis/CBD | `l10n_ec_cannabis`, ISO-EC-10 | Licencias MAG, certificados THC, shapefiles; **puerta legal O-7 pendiente de opinión legal** |
| PV-03 Camarón/pesca | (futuro `l10n_ec_shrimp`) | Piscinas, alimento, muestreo, costeo por libra/ciclo, BAP/ASC |
| PV-04 Agro-exportación | export docs | UNIBANANO/Form 150, VUE/SIGCO (certificados de origen), DAE, EUDR/GlobalG.A.P. |
| PV-05 Farmacia | (futuro `l10n_ec_pharma`) | FEFO/vencimientos, reporte trimestral ARCSA, recetas en XML, doble línea IVA |
| PV-06 Hotel/turismo | (futuro `l10n_ec_hotel`) | PMS core (folio, night audit), IVA 0/8/10% turismo, calendario LUAF |
| PV-07 Restaurante/retail | POS | POS e-invoicing (ya existe), mesas/tips, multi-establecimiento |
| PV-08 Manufactura alimentos | ISO-EC-23 | NSO/ARCSA, HACCP, etiquetado, costeo NIC 2 |
| PV-09 Flotas/transporte | ISO-EC-24/25 | Cumplimiento ANT, guía 06, facturación transporte |
| PV-10 Construcción/metal/textil | ISO-EC-23 (BOM industrial) | Costos por orden/estándar, maquila |
| PV-11 Servicios profesionales | base | Retenciones IR por servicio, horas/proyectos |
| PV-12 Inmobiliaria | base | Regímenes inmobiliarios, alquileres |
| PV-13 Educación | base | Colegiaturas (exención IVA), matrículas |
| PV-14 Salud/clínicas | base | Historias, exenciones, IVA 0% |
| PV-15 ONG/cooperativas | base | Régimen especial, SCVS |
| PV-16 Retail/distribución | `l10n_ec_wms` | Multi-bodega, reposición, cross-dock |
| PV-17 Multi-vertical | unión | `derive_modules` = unión de los packs del operador |

## 4. Reglas de negocio
| ID | Regla | Verificación |
|---|---|---|
| PROV-01 | Pipeline idempotente por `client_ref`; repetición = mismo tenant (0 duplicados) | test de tormenta de provisioning |
| PROV-02 | Wizard: RUC autofill → actividades → verticales sugeridas → confirmación humana | test de wizard |
| PROV-03 | Multi-vertical: `derive_modules` = unión de packs (DEC-4) | test finca+restaurante |
| PROV-04 | Cada vertical = **datos + módulos derivados**, jamás forks del core | test de arquitectura MIG-01 |
| PROV-05 | Smoke test post-provision (login + módulos instalados + datos semilla) obligatorio | test de smoke |
| PROV-06 | Precios multi-RUC transparentes (superar el cobro por empresa/GB del mercado) | comercial (usuario) |

## 5. Tools MCP
`verify_ruc` (ISO-EC-19), `provision_tenant` (idempotente), `derive_modules`,
`smoke_test_tenant`.

## 6. Tests / aceptación
Pipeline completo end-to-end en Docker; re-ejecución = cero duplicados;
multi-vertical con unión exacta de módulos; fallo de cualquier paso ⇒ error
ruidoso con contexto (NFR-07).

## 7. Honestidad
El catastro SRI de proveedores (Res. 26-00000027) tiene **plazos vencidos**:
la verificación de RUC de proveedor puede requerir acción legal primero
(ISO-EC-14 G-2). Cannabis (PV-02) pendiente de opinión legal (O-7).
