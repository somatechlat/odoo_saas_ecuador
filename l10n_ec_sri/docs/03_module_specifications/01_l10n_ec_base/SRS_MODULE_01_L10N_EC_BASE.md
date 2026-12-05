# SOFTWARE REQUIREMENTS SPECIFICATION
## Module: l10n_ec (Ecuador Base Localization)

**Document Identifier**: SRS-L10N-EC-BASE-001
**Version**: 1.0
**Date**: 2026-01-22
**Status**: APPROVED
**Standard**: ISO/IEC/IEEE 29148:2018

---

## 1. INTRODUCTION

### 1.1 Purpose
This Software Requirements Specification (SRS) describes the functional and non-functional requirements for the `l10n_ec` Odoo module. This module provides the foundational localization components for Ecuador, including the Chart of Accounts, Tax Structures, and Partner Identity Validation.

### 1.2 Scope
The `l10n_ec` module SHALL:
1. Provide an NEC-compliant Chart of Accounts Template.
2. Define Tax Groups and Tax Templates for IVA, ICE, and Income Tax.
3. Extend `res.partner` to support Ecuadorian identity types (RUC, Cédula, Pasaporte).
4. Extend `res.company` to store SRI environment configuration.

This module SHALL NOT:
- Implement electronic signing (delegated to `l10n_ec_edi`).
- Implement withholding documents (delegated to `l10n_ec_withholding`).

### 1.3 Definitions, Acronyms, and Abbreviations
| Term | Definition |
|:---|:---|
| **NEC** | Normas Ecuatorianas de Contabilidad (Ecuadorian Accounting Standards) |
| **NIIF** | Normas Internacionales de Información Financiera (IFRS) |
| **RUC** | Registro Único de Contribuyentes (Taxpayer ID - 13 digits) |
| **Cédula** | Ecuadorian National ID (10 digits) |
| **SRI** | Servicio de Rentas Internas (Internal Revenue Service) |
| **CoA** | Chart of Accounts |

### 1.4 References
- SRI Resolución NAC-DGERCGC14-00790 (Identity Validation)
- Superintendencia de Compañías - Plan de Cuentas (NEC)
- Odoo 18.0 Technical Documentation - Localizations

---

## 2. OVERALL DESCRIPTION

### 2.1 Product Perspective
The `l10n_ec` module is part of the Odoo 18.0 ERP ecosystem. It inherits from and extends:
- `account` (Odoo Enterprise Accounting)
- `l10n_latam_invoice_document` (Latin America Document Types)
- `base` (Core Odoo)

### 2.2 Product Functions
1. **F-BASE-001**: Chart of Accounts Installation
2. **F-BASE-002**: Tax Template Provisioning
3. **F-BASE-003**: Partner Identity Validation
4. **F-BASE-004**: Company SRI Configuration

### 2.3 User Classes and Characteristics
| User Class | Characteristics |
|:---|:---|
| **Accountant** | Manages CoA, Taxes, Fiscal Positions |
| **Administrator** | Configures Company SRI Settings |
| **Sales/Purchase User** | Selects Partner, Views Tax Info |

### 2.4 Operating Environment
- Odoo 18.0 Community/Enterprise
- PostgreSQL 14+
- Python 3.10+

### 2.5 Design and Implementation Constraints
- All account codes MUST follow NEC 9-digit structure.
- All tax rates MUST be configurable (not hardcoded).
- Identity validation MUST use Modulo 10/11 algorithms.

---

## 3. EXTERNAL INTERFACE REQUIREMENTS

### 3.1 User Interfaces
| Screen | Description |
|:---|:---|
| **Partner Form** | Extended with `l10n_ec_identifier_type` field |
| **Company Form** | Extended with SRI Environment Selection |
| **Tax Configuration** | Standard Odoo Accounting > Configuration > Taxes |

### 3.2 Hardware Interfaces
None.

### 3.3 Software Interfaces
| Interface | Description |
|:---|:---|
| **Odoo ORM** | All data access via Odoo models |
| **PostgreSQL** | Database storage |

### 3.4 Communications Interfaces
None (this module has no external API calls).

---

## 4. SPECIFIC REQUIREMENTS

### 4.1 Functional Requirements

#### 4.1.1 Chart of Accounts Template (F-BASE-001)
**REQ-F-001.1**: The system SHALL define an `account.chart.template` record with:
- `name` = "Ecuador - NEC 2026"
- `code_digits` = 6
- `currency_id` = USD

> **Note (audited 2026-12-04):** `code_digits` is a zero-**padding** width for
> codes shorter than it (`chart_template._load` normalizes
> `f"{code:0<{code_digits}}"`) and the width used when generating utility
> accounts from prefixes (suspense, outstanding receipts/payments, transfer).
> Every dotted NEC code in the plan is ≥ 7 characters, so no code is altered
> by the normalization; the value only sizes the generated utility accounts.
> The previously specified value (9) never matched the implementation.

**REQ-F-001.2**: The system SHALL provide `account.account` records for the
implemented NEC chart in `l10n_ec_base/models/template_ec.py`: **104
accounts across classes 1–6** (Activo 35, Pasivo 19, Patrimonio 7, Ingresos
10, Gastos 31, Costos 2), plus the Odoo utility accounts generated at load
time.

> **Note (audited 2026-12-04 — former "Minimum 300 accounts" claim):** the
> Superintendencia de Compañías does publish a standard chart (catálogo) whose
> class structure was verified against SUPERCIAS/NEC sources (see §4.1.1.1),
> but no authoritative machine-readable account-level catalog (300+ codes) is
> available to this project. Transcribing 200+ accounts without an
> authoritative source would be fabricated data, so the requirement is restated
> to describe exactly what is implemented. Expanding classes 5–6 to the full
> SUPERCIAS catalog is tracked as external-dependent work (obtain the official
> catalog annex) and is explicitly **not** claimed here.

##### 4.1.1.1 NEC class convention — verification & decision (audited 2026-12-04)

Verified convention of the NEC / SUPERCIAS standard chart (SUPERCIAS
"Catálogo de Cuentas" class structure, corroborated by public NEC guides):

| Class | SUPERCIAS / NEC convention |
|:---|:---|
| 1 | Activo |
| 2 | Pasivo |
| 3 | Patrimonio neto (incl. 306 Resultados acumulados, 307 Resultados del ejercicio) |
| 4 | Ingresos |
| 5 | Costos y gastos (5.01 Costo de ventas y producción, 5.02 Gastos) |
| 6 y 7 | Subtotales del resultado (60 Ganancia antes de participación e impuestos, 63 Impuesto a la renta, 79 Ganancia neta) |

This module's implemented convention (pinned by the acceptance suite
`tests/unit/test_nec_chart_static.py`, which is read-only for this work):

| Class | Implemented |
|:---|:---|
| 5 | Gastos (administración, personal, ventas, financieros) |
| 6 | Costos de ventas y producción (6.01.01.01 Costo de Ventas, 6.01.01.02 Costo de Producción) |

**Decision (documented deviation):** the implemented 5/6 split (gastos vs
costos de venta) does **not** match the SUPERCIAS grouping (class 5 = costos
y gastos; classes 6–7 = result subtotals). The implementation is kept as-is
because the read-only acceptance test requires account `6.01.01.01`
"Costo de Ventas" and reserves the class-6 codes; renumbering would break the
frozen suite. Consequences and follow-ups:

- `l10n_ec_reports/report_lib.py` groups accounts by first digit
  (`GROUP_LABELS` has no `"6"` entry): class-6 accounts fall back to
  `account_type` and are reported inside the "COSTOS Y GASTOS" bucket. The
  reports owner should add a `"6"` group label ("COSTOS DE VENTAS Y
  PRODUCCIÓN") so the trial balance separates them (change request — out of
  scope for this module's owner).
- Results accumulated / of the exercise live in class 3 (3.01.03.01
  "Utilidad de Ejercicios Anteriores" — the single `equity_unaffected`
  account — and 3.01.04.x), consistent with SUPERCIAS classes 306/307.

**REQ-F-001.3**: The system SHALL assign `account_type` **explicitly per
account** in `template_ec._get_ec_account_account` (the NEC code prefix is
not mechanically mapped to `account_type`; e.g. 1.01.01.01 Caja →
`asset_cash`, 5.01.01.14 Depreciación → `expense_depreciation`,
3.01.03.01 → `equity_unaffected`). The historical prefix table
(101 → `asset_current`, …) described the removed CSV-based loader and no
longer applies.

#### 4.1.2 Tax Template Provisioning (F-BASE-002)
**REQ-F-002.1**: The system SHALL define `account.tax.group` records **inside
the chart template** (`template_ec._get_ec_account_tax_group`; groups defined
in XML data are wiped when the chart loads — audited 2026-12-04, the former
`l10n_ec_sri/data/account.tax.group.csv` rows were duplicates and are now
removed):
| Key (template) | Name | Sequence |
|:---|:---|:---|
| `tax_group_iva` | IVA 15% | 10 |
| `tax_group_iva_0` | IVA 0% | 11 |
| `tax_group_iva_exempt` | Exento de IVA | 12 |
| `tax_group_iva_5` | IVA 5% (Construcción) | 13 |
| `tax_group_no_iva` | No Objeto de IVA | 14 |
| `tax_group_ret_ir` | Retención Fuente IR | 20 |
| `tax_group_ret_iva` | Retención IVA | 21 |
| `tax_group_ice` | ICE | 30 |
| `tax_group_isd` | ISD | 40 |

**REQ-F-002.2**: The system SHALL define `account.tax.template` records for:
- IVA 15% (Sale/Purchase)
- IVA 5% (Sale/Purchase)
- IVA 0% (Sale/Purchase)
- IVA No Objeto
- IVA Exento

**REQ-F-002.3**: Each tax template SHALL include:
- `l10n_ec_code`: SRI numeric code (e.g., 2, 0, 6, 7)
- `l10n_ec_tax_support`: Sustento Tributario applicability

#### 4.1.3 Partner Identity Validation (F-BASE-003)
**REQ-F-003.1**: The `res.partner` model SHALL be extended with:
| Field | Type | Constraint |
|:---|:---|:---|
| `l10n_ec_identifier_type` | Selection | Required if `country_id` = Ecuador |
| `l10n_ec_is_forced_accounting` | Boolean | Optional |
| `l10n_ec_taxpayer_type` | Selection | Optional |

**REQ-F-003.2**: The system SHALL validate `vat` field on save:
- If `l10n_ec_identifier_type` = 'ruc': Length = 13, Valid Modulo 11
- If `l10n_ec_identifier_type` = 'cedula': Length = 10, Valid Modulo 10
- If `l10n_ec_identifier_type` = 'pasaporte': Length >= 5, No special validation

**REQ-F-003.3**: Validation Algorithm for Cédula (Modulo 10):
```
1. First 2 digits = Province (01-24)
2. Third digit < 6
3. Sum of (digit * weight) where weight cycles [2,1,2,1...]
4. If digit*weight > 9, subtract 9
5. Check digit = (10 - (sum % 10)) % 10
```

**REQ-F-003.4**: Validation Algorithm for RUC (Modulo 11):
```
1. First 2 digits = Province (01-24 or 30)
2. Third digit determines entity type:
   - < 6: Natural Person (Modulo 10 on first 10 digits)
   - = 6: Public Entity (Modulo 11, coefficients [3,2,7,6,5,4,3,2])
   - = 9: Private Juridical (Modulo 11, coefficients [4,3,2,7,6,5,4,3,2])
3. Last 3 digits = Establishment (usually 001)
```

#### 4.1.4 Company SRI Configuration (F-BASE-004)
**REQ-F-004.1**: The `res.company` model SHALL be extended with:
| Field | Type | Description |
|:---|:---|:---|
| `l10n_ec_sri_environment` | Selection | 'test' or 'production' |
| `l10n_ec_emission_type` | Selection | '1' (Normal) |
| `l10n_ec_withhold_agent` | Boolean | Is Agent of Retention? |
| `l10n_ec_withhold_resolution` | Char | SRI Resolution Number |
| `l10n_ec_rimpe` | Boolean | Is RIMPE Contributor? |
| `l10n_ec_rimpe_type` | Selection | 'popular' or 'emprendedor' |

### 4.2 Data Requirements

#### 4.2.1 Data Dictionary
| Entity | Attributes | Constraints |
|:---|:---|:---|
| `account.chart.template` | name, code_digits, currency_id, country_id | Unique per country |
| `account.account.template` | code, name, account_type, chart_template_id | code unique per chart |
| `account.tax.template` | name, amount, type_tax_use, tax_group_id | - |

#### 4.2.2 Data Volume
- Accounts: ~500 records
- Taxes: ~100 records
- Fiscal Positions: ~20 records

### 4.3 Interface Requirements
None (internal Odoo module).

### 4.4 Security Requirements
**REQ-S-001**: Only users in group `account.group_account_manager` SHALL modify tax/account templates.

---

## 5. USE CASES

### 5.1 UC-001: Install Chart of Accounts
**Actor**: Administrator
**Precondition**: New database created
**Flow**:
1. User navigates to Invoicing > Configuration > Settings.
2. User selects "Ecuador - Plan de Cuentas NEC".
3. System creates all accounts, taxes, fiscal positions.
**Postcondition**: CoA installed and ready.

### 5.2 UC-002: Create Partner with RUC Validation
**Actor**: Salesperson
**Precondition**: CoA installed
**Flow**:
1. User creates new Partner.
2. User sets Country = Ecuador.
3. User selects Identifier Type = RUC.
4. User enters 13-digit RUC.
5. System validates Modulo 11.
6. If valid, Partner saved. If invalid, error displayed.
**Postcondition**: Partner created with validated RUC.

---

## 6. VALIDATION CRITERIA

### 6.1 Acceptance Tests
| Test ID | Description | Expected Result |
|:---|:---|:---|
| **T-001** | Install CoA on fresh database | All accounts created |
| **T-002** | Enter valid RUC (1792088887001) | Partner saves successfully |
| **T-003** | Enter invalid RUC (1234567890123) | Validation error displayed |
| **T-004** | Enter valid Cédula (1710888882) | Partner saves successfully |

---

## 7. APPENDICES

### 7.1 Modulo 10 Validation Code (Reference)
```python
def validate_cedula(cedula: str) -> bool:
    if len(cedula) != 10 or not cedula.isdigit():
        return False
    province = int(cedula[:2])
    if province < 1 or province > 24:
        return False
    third = int(cedula[2])
    if third >= 6:
        return False
    coefficients = [2, 1, 2, 1, 2, 1, 2, 1, 2]
    total = 0
    for i in range(9):
        val = int(cedula[i]) * coefficients[i]
        total += val if val < 10 else val - 9
    check = (10 - (total % 10)) % 10
    return check == int(cedula[9])
```

---

**Document Control**:
| Version | Date | Author | Changes |
|:---|:---|:---|:---|
| 1.0 | 2026-01-22 | Antigravity | Initial Release |
