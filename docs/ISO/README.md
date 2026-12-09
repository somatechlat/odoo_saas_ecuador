# ISO-EC — Registro Maestro de Documentos (Control de Información Documentada)

| Control del documento | |
|---|---|
| **ID** | ISO-EC-REGISTER |
| **Familia** | A — Sistema y calidad |
| **Versión** | 2.0 |
| **Fecha** | 2026-12-09 |
| **Estado** | ✅ Vigente — registro maestro del corpus documental |
| **Propietario** | Agente Odoo (MiMo-Odoo) · Aprobación: usuario |
| **Norma de referencia** | ISO 9001:2015 §7.5 (información documentada) · ISO/IEC/IEEE 26514 |

**Historial de revisiones:**
- 2.0 · 2026-12-09 — reorganización a estándares ISO: familias, bloques de
  control normalizados en todo el corpus ISO-EC, registro extendido a TODO el
  repositorio (SRS, revisiones, planes, evidencias), política de
  obsolescencia, cierre de la ola de benchmarks (ISO-EC-14/15/16).
- 1.0 · 2026-12-06 — índice inicial.

**Proyecto:** Odoo 18 Ecuador Localization (`odoo_saas_ecuador`).
**Principio rector:** *Code is source of truth.* Toda afirmación es
verificable contra el código; toda ley, contra fuente primaria citada.

---

## 1. Política de control (aplica a todo el corpus)

1. **Identificación uniforme:** cada documento controlado lleva bloque
   «Control del documento» (ID, familia, versión, fecha, estado, propietario,
   registro) + historial de revisiones.
2. **Estados:** 📋 DOCUMENTADO · 🔍 EN REVISIÓN · ✅ VIGENTE · ⛔ OBSOLETO
   (retenido e identificado, nunca eliminado — ISO 9001 §7.5.3).
3. **Versiones:** semánticas menores para ediciones; el historial se
   registra en el propio documento y en este registro.
4. **Rutas estables:** los documentos citados desde código
   (`legal_audit_2026.md`, `CUMPLIMIENTO_REGULATORIO.md`,
   `EVIDENCIA_CERTIFICACION_SRI_2026-12-04.md`) **no se mueven** — sus rutas
   son contrato con el código. La organización se expresa vía familias + este
   registro.
5. **Sin contenido inventado:** los valores de los bloques de control se
   extraen de los propios documentos; los vacíos se declaran como vacíos.

## 2. Familias y registro

### Familia A — Sistema y calidad
| ID | Documento | Versión | Estado |
|---|---|---|---|
| ISO-EC-00 | `00_ESTADO_REAL_DEL_SISTEMA.md` | 1.0 | ✅ |
| ISO-EC-01 | `01_MATRIZ_DE_CUMPLIMIENTO.md` | 1.0 | ✅ |
| ISO-EC-02 | `02_POLITICA_DE_SEGURIDAD.md` | 1.0 | ✅ |
| ISO-EC-03 | `03_DOCUMENTACION_DE_PRUEBAS.md` | 1.0 | ✅ |
| ISO-EC-04 | `04_CONTROL_DE_CAMBIOS.md` | 1.0 | ✅ |
| ISO-EC-05 | `05_PLAN_DE_MEJORA.md` | 1.0 | ✅ |
| ISO-EC-09 | `09_INFORME_MAESTRO_AUDITORIA.md` | 1.0 | ✅ (FASE 3 en curso) |
| — | `docs/SECURITY_NOTICE_2026-12-06.md` | 1.0 | ✅ |

### Familia B — Especificaciones de requisitos (SRS), `docs/srs/`
| ID | Documento | Estado |
|---|---|---|
| SRS-L10N-EC-2026-001 | `SRS_L10N_EC_2026.md` | ✅ Vigente |
| SRS-L10N-EC-2026-COMPLETE | `SRS_L10N_EC_COMPLETE.md` | ✅ Vigente (referencia completa) |
| SRS-L10N-EC-DEEP-2026-001 | `SRS_L10N_EC_DEEP_IMPLEMENTATION.md` | ✅ Vigente (implementación profunda) |
| — | `SRS_MASTER_MODULES.md` · `SRS_WIZARD_PARAMETERS.md` · `SRS_WIZARD_COMPANY_EC.md` · `SRS_ERP_REGULATION_MATRIX.md` · `SRS_L10N_EC_2026` familia | ✅ |
| — | `SRS_HR_FLOWS.md` · `SRS_INVENTORY_MRP_FLOWS.md` · `SRS_BUSINESS_TEMPLATES.md` · `SRS_DATA_IMPORT_LEGAL.md` · `SRS_LEGAL_TEST_SCENARIOS.md` · `SRS_PARTNER_TYPES.md` · `SRS_SOMATECH_ODOO_BRIDGE.md` · `SRS_VERTICAL_AGRO_TRACEABILITY.md` · `RESEARCH_TRACEABILITY_FEATURE_CATALOG.md` | ✅ |

### Familia C — Benchmarks e investigación (el listón del mercado)
| ID | Documento | Versión | Estado |
|---|---|---|---|
| ISO-EC-08 | `08_CROP_BENCHMARK_SCOPE_OF_WORK.md` | 1.0 | ✅ |
| ISO-EC-14 | `14_BRECHAS_ERP_BANCA_Y_MERCADO_ECUADOR.md` | 1.0 | 📋 (banca + mercado 2026) |
| ISO-EC-15 | `15_BENCHMARK_RRHH_MANUFACTURA_FLOTAS.md` | 1.1 | 📋 (RRHH + manufactura + flotas, completo) |
| ISO-EC-16 | `16_ESTRATEGIA_ERP_IA_MULTI_LEGISLACION.md` | 1.0 |  (IA + law packs) |
| ISO-EC-18 | `18_RFP_MRP_LOGISTICA_MANUFACTURA.md` | 1.1 |  (RFP-EC-001: MRP/manufactura/logística/IA; Anexo A = requisitos de mercado R-MKT) |
| ISO-EC-19 | `19_SERVICIOS_WEB_PORTALES_EC.md` | 1.1 |  (servicios web/portales EC: SRI/IESS/SUT/SCVS/ARCSA/SENAE/MAATE/BCE, ANT+placas, pagos/bancos, agregadores; plan de pruebas CANNACHAIN) |
| ISO-EC-30 | `30_REQUISITOS_MERCADO_EC.md` | 1.0 |  (requisitos de mercado local C-01…C-12 → R-MKT-01…18 con evidencia de código verificada) |
| ISO-EC-20 | `20_ESPEC_NUCLEO_FISCAL.md` | 1.0 | 📋 (espec. profunda — núcleo fiscal) |
| ISO-EC-21 | `21_ESPEC_BANCA.md` | 1.0 |  (espec. profunda — banca) |
| ISO-EC-22 | `22_ESPEC_RRHH.md` | 1.0 |  (espec. profunda — RRHH/SST) |
| ISO-EC-23 | `23_ESPEC_MANUFACTURA_MRP.md` | 1.0 |  (espec. profunda — manufactura/MRP) |
| ISO-EC-24 | `24_ESPEC_FLOTAS.md` | 1.0 |  (espec. profunda — flotas) |
| ISO-EC-25 | `25_ESPEC_LOGISTICA_FRIO.md` | 1.0 | 📋 (espec. profunda — logística/frío) |
| ISO-EC-26 | `26_ESPEC_MERCADO_PAGOS.md` | 1.0 | 📋 (espec. profunda — mercado fiscal/pagos) |
| ISO-EC-27 | `27_ESPEC_PROVISIONING_VERTICALES.md` | 1.0 |  (espec. profunda — provisioning + personalizaciones PV-01…PV-17) |
| ISO-EC-28 | `28_ESPEC_CAPA_IA_MCP.md` | 1.0 | 📋 (espec. profunda — capa IA/MCP) |

### Familia D — Regulación
| ID | Documento | Estado |
|---|---|---|
| ISO-EC-10 | `10_CANNABIS_REGULACION_ECUADOR.md` | ✅ (fuentes THC verificadas) |
| — | `docs/legal_audit_2026.md` (citado por código — ruta estable) | ✅ |
| — | `docs/CUMPLIMIENTO_REGULATORIO.md` (citado por código — ruta estable) | ✅ |

### Familia E — Plataforma Soma Network
| ID | Documento | Versión | Estado |
|---|---|---|---|
| ISO-EC-11 | `11_MERCADO_SOMA_MULTI_VERTICAL.md` | 1.4 | 📋 (decisiones 1–2 abiertas) |
| ISO-EC-12 | `12_SOMALOGISTICS_ERP_CADENA_DE_FRIO.md` | 1.0 | 📋 (paridad InDriver + frío) |
| ISO-EC-13 | `13_RFP_INPUT_SOMA_NETWORK.md` | 1.0 | 📋 (entrada del RFP MiMo-SFT) |

### Familia F — Módulos funcionales
| ID | Documento | Estado |
|---|---|---|
| ISO-EC-06 | `06_CREDITOS_PRESTAMOS_MODULOS.md` | ✅ |

| ISO-EC-29 | `29_PLAN_DE_ACCION.md` | 1.0 |  (plan de acción completo: verificación firma digital + servicios gratuitos + sprints) |

### Familia G — Planificación y revisión (`docs/plans/`, `docs/reviews/`)
| Documento | Estado |
|---|---|
| `docs/ISO/07_PLAN_DESARROLLO_100_CUMPLIMIENTO.md` | ✅ |
| `docs/plans/2026-12-04-plan-100-percent.md` | ✅ |
| `docs/plans/2026-12-08-industry-tenant-wizard-design.md` | 📋 (diseño de tenants por industria) |
| `docs/reviews/2026-12-05-arquitectura.md` · `-audit-codigo.md` · `-seguridad.md` · `-plan-accion-consolidado.md` | ✅ (punto en el tiempo) |
| `docs/plans/a2a/` (CLAIMS · INBOX · OUTBOX · LEDGER) | ✅ canal de coordinación (append-only) |

### Evidencias (rutas estables por cita en código)
| Documento | Estado |
|---|---|
| `docs/EVIDENCIA_CERTIFICACION_SRI_2026-12-04.md` | ✅ |
| `docs/MANUAL_USUARIO.md` · `docs/INSTALACION.md` | ✅ (referenciados por `README.md`) |

## 3. Orden de lectura recomendado

1. `00_ESTADO_REAL_DEL_SISTEMA.md` → qué hay hoy de verdad
2. `01_MATRIZ_DE_CUMPLIMIENTO.md` + Familia D → obligaciones legales
3. Familia C (**benchmarks: ISO-EC-14 → 15 → 16**) → qué exige el mercado
4. Familia E (`11 → 12 → 13`) → plataforma Soma Network y RFP
5. Familia B (SRS) → requisitos verificables por módulo
6. Familia G → planes y coordinación


### Serie de especificaciones por módulo (20-28)
Cada módulo tiene especificación **independiente y profunda** (modelo de
datos, reglas con ID y fuente legal, flujos, tools MCP, tests/aceptación,
honestidad). ISO-EC-19 = catálogo de integraciones (servicios web/portales
EC) consumido por todas. ISO-EC-30 = requisitos de mercado local verificados
contra el código (fuente: `annexes/BM-L10N-EC-MARKET-2026-002.md`).

### Evidencia de campaña (`docs/EVIDENCIA/`)
Artefactos medidos de las campañas de verificación en vivo (SRI celcer,
portales AMT/ATM/ANT), sin datos reescritos:
- `CAMPANA_V1_SERVICIOS_REGISTRO_2026-12-09.md` — verificación en vivo de
  los cuatro servicios de registro vehicular (placa, citaciones, rubros,
  certificado RTV) con estados honestos por fuente.
- `CAMPANA_V1_NC04_GUIA06_2026-12-09.md` — NC 04 AUTORIZADA (clave/autorización,
  XML firmado verificado limpio) y puerta de datos de guía 06 (vehículo
  enriquecido vía AMT; cédula de chofer bloqueada por SRI 404).
