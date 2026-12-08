# -*- coding: utf-8 -*-
"""
Ecuadorian rule engine for the MCP gateway.

PURE PYTHON STDLIB ONLY.  This module must be importable and unit-testable
WITHOUT Odoo (no `odoo` imports here, ever).  Every mutating MCP tool runs
its inputs through these rules before touching the ERP.

Regulatory references:
  * SRI Res. NAC-DGERCGC25-00000017 — electrónica, anulación día 7, CF $50.
  * SRI Res. NAC-DGERCGC25-00000014 — anulación comprobantes electrónicos,
    aceptación receptor 5 días hábiles, NC/ND plazo 12 meses ELIMINADO.
  * Reglamento de Comprobantes de Venta (D.E. 430) —
    Art. 15 NC (anular/devoluciones/descuentos), Art. 16 ND (mora/costos),
    Art. 25 requisitos de llenado NC/ND.
  * Ley Orgánica de Defensa del Consumidor (Ley 21, RO Supl. 116,
    última reforma 11-feb-2022) —
    Art. 11 garantía, Art. 20 vicios ocultos, Art. 22 reparación defectuosa,
    Art. 45 derecho devolución/cambio 15 días, Art. 71 indemnización.
  * SRI Tabla 19 (Res. NAC-DGERCGC26-00000009, RO 233, 27-feb-2026) —
    códigos de retención IR; F.104 / Res. NAC-DGERCGC20-00000061 —
    retención IVA (casilleros 721-731).
  * LRTI Art. 50 — la retención se aplica dentro de los 5 días hábiles
    de recibido el comprobante de pago (días hábiles: Código
    Tributario Art. 12; no se cuenta desde la fecha de la factura
    sino desde la recepción del comprobante).
  * Código del Trabajo — décimo tercero (art. 111), décimo cuarto
    (art. 113), fondos de reserva 8.33% (art. 195).
"""
import datetime
import re
import secrets

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
CF_RUC_DEFAULT = "9999999999999"        # SRI Consumidor Final RUC
CF_LIMIT_DEFAULT = 50.0                 # USD, Res. NAC-DGERCGC25-00000017
ANNULMENT_DAY_DEFAULT = 7               # día del mes siguiente a la emisión
RETENTION_BUSINESS_DAYS = 5             # LRTI Art. 50 (hábiles, CT Art. 12)

# SRI Res. NAC-DGERCGC25-00000017 (RO 92, 30-jul-2025), vigente 01-ene-2026:
#   * TODOS los comprobantes electrónicos (facturas, notas, retenciones)
#     deben TRANSMITIRSE al SRI en el MISMO momento de su generación.
#     Se eliminó la antigua ventanilla de 4 días hábiles de emisión.
#   * Anulación: hasta el día 7 del mes siguiente (no día 10).
#   * NC / ND / retención: requieren aceptación del receptor (5 días hábiles).
#   * Facturas a consumidor final: NO anulables.
TRANSMISSION_SAME_DAY = True            # Res. ...25-00000017, art. transitorio
TRANSMISSION_GRACE_DAYS_LEGACY = 4      # derogado desde 01-ene-2026

# IVA rates in force 2026 per Ficha Técnica SRI v2.33 Tabla 17:
#   15% = tarifa general (DE 198, vigente desde 01-abr-2024) → código "4"
#   5%  = materiales de construcción                          → código "5"
#   0%  = exentos / tarifa cero                               → código "0"
#   8%  = sector turístico, solo por decreto ejecutivo        → código "8"
#   12% = histórica (operaciones hasta 31-mar-2024; NC sobre facturas
#         antiguas)                                           → código "2"
#   14% = histórica (2011)                                     → código "3"
# (El 13% → código "10" quedó superado desde abril 2024.)
IVA_RATES = (0.0, 5.0, 8.0, 12.0, 14.0, 15.0)

# Withholding (SRI Tabla 19 – Renta / F.104 721-731 – IVA)
VALID_IR_SERVICIOS = (1.0, 1.75, 2.0, 3.0, 5.0, 10.0, 12.0, 14.0, 15.0,
                      25.0, 37.0)
VALID_IR_BIENES = (0.0, 1.0, 2.0, 3.0, 10.0)
DEFAULT_IR_SERVICIOS = 10.0             # honorarios (cod. 303, Tabla 19)
DEFAULT_IR_BIENES = 2.0                 # transferencia bienes muebles (cod. 312)
DEFAULT_IR_SERVICIOS_GENERALES = 3.0    # servicios mano de obra (cod. 307)
VALID_IVA_RETENTION = (10.0, 20.0, 30.0, 50.0, 70.0, 100.0)  # F.104 721-731

# IESS rates (MinTrabajo/IESS; configurable via ir.config_parameter on Odoo
# side, these are the statutory defaults used for offline computation).
# Tasas oficiales sector privado 2026 (iess.gob.ec "Tasas de aportación"):
#   personal 9.45% / patronal 11.15% / total 20.60%.
# SECAP 0.5% y IECE 0.5% son aportes patronales adicionales recaudados vía
# IESS (costo empleador total 12.15%); en abril-2026 existen proyectos de
# ley (en trámite) para redirigir el 0.5% del SECAP — vigentes mientras no
# se publiquen en el Registro Oficial.
IESS_PERSONAL_RATE = 9.45
IESS_PATRONAL_RATE = 11.15
IESS_SECAP_RATE = 0.5
IESS_IECE_RATE = 0.5
SBU_2026 = 482.0
# SBU (Salario Básico Unificado) — Acuerdo MDT-2025-195 (2026: $482) y
# Decreto 538 (2027 en adelante: $500 desde 2027-01-01).  El SBU cambia por
# año calendario; use ``sbu_for_date()`` para resolver el valor correcto en
# lugar de leer una constante fija (evita pagar décimos/utilidades con un
# SBU vencido tras el cambio de año).
SBU_BY_YEAR = {
    2026: 482.0,   # Acuerdo MDT-2025-195 (RO Supl. 187)
    2027: 500.0,   # Decreto 538 — vigente desde 2027-01-01
}
SBU_DEFAULT = SBU_BY_YEAR[2026]


def sbu_for_date(date_value):
    """Return the SBU in force on ``date_value`` (Decreto 538 rollover).

    * 2026 → 482.00 (Acuerdo MDT-2025-195)
    * 2027-01-01 onwards → 500.00 (Decreto 538)

    Falls back to the latest known year for dates beyond the table and to
    ``SBU_DEFAULT`` when the year is before the first table entry.  Accepts a
    ``datetime.date``/``datetime.datetime`` or an ISO ``YYYY-MM-DD`` string.
    """
    if isinstance(date_value, str):
        date_value = datetime.date.fromisoformat(date_value[:10])
    year = getattr(date_value, "year", None)
    if year is None:
        return SBU_DEFAULT
    if year in SBU_BY_YEAR:
        return SBU_BY_YEAR[year]
    if year > max(SBU_BY_YEAR):
        return SBU_BY_YEAR[max(SBU_BY_YEAR)]
    return SBU_DEFAULT
# Fondos de reserva (CT arts. 195-197, RO Supl. 906, 20-dic-2016; verificado
# contra l10n_ec_hr_payroll/data/l10n_ec_payroll_data.xml):
#   * provisión mensual del 8,33% de la remuneración TOTAL (LSS art. 11:
#     sin techo) — tasa legal EXACTA, no confundir con 1/12 = 8,3333...%;
#   * el derecho nace después del primer año de servicios continuos: la
#     provisión empieza en el mes 13 (art. 197 / l10n_ec.fondos_reserva_meses);
#   * dos modalidades (art. 195): mensualizado (se deposita en la cuenta
#     individual del IESS o se entrega cada mes al trabajador) y acumulado
#     (retenido por el empleador).  Solo el acumulado genera saldo al
#     terminar el contrato (KB_IESS_2026 §3.2).
FONDOS_RESERVA_RATE = 8.33
FONDOS_RESERVA_ELIGIBILITY_MONTHS = 13
# NOTA LEGAL (verificado 2026-12-04, fuentes oficiales): para el trabajo en
# relación de dependencia NO existe techo de aportación — la materia de
# aportación es el ingreso TOTAL del afiliado (Ley de Seguridad Social
# art. 11; iess.gob.ec "Tasas de aportación": 9.45% personal / 11.15%
# patronal sobre toda la remuneración).  El "techo 25×SBU" que este módulo
# llegó a declarar NO se localiza en norma ecuatoriana alguna
# (docs/legal_audit_2026.md §9.3: la "Resolución CD 655" citada históricamente
# es NO_VERIFICADO): 25 SBU es un umbral de mora del IESS (cobranza) y los
# únicos topes en SBU son de afiliación voluntaria (300-600% SBU, IESS 2023).
# La constante y el tope se eliminaron por incorrectos.

DOC_TYPES = {
    "01": "Factura",
    "03": "Liquidación de Compra",
    "04": "Nota de Crédito",
    "05": "Nota de Débito",
    "06": "Guía de Remisión",
    "07": "Comprobante de Retención",
}

_EC_ID_RE = re.compile(r"^\d{10,13}$")


# ---------------------------------------------------------------------------
# Identification: cédula (mod-10) and RUC — official SRI validation formula
#
# The SRI publishes ONE formula, implemented canonically by the `stdnum`
# library (stdnum.ec.ci / stdnum.ec.ruc). stdnum is not installed on the MCP
# host, so the exact algorithm is replicated here in pure stdlib — NO new
# dependencies. It is proven byte-equivalent to stdnum by the cross-check in
# mcp_server/test_server.py (TestStdnumEquivalence).
# ---------------------------------------------------------------------------

_EC_SPECIAL_PROVINCES = ("30", "50")   # non-geographic codes stdnum accepts


def _province_ok(first2):
    """Province code 01..24 plus the special 30/50 stdnum accepts."""
    return "01" <= first2 <= "24" or first2 in _EC_SPECIAL_PROVINCES


def _ci_ok(number):
    """stdnum.ec.ci: 10 digits, valid province, third digit <= 6, mod-10 == 0."""
    if not (isinstance(number, str) and number.isdigit() and len(number) == 10):
        return False
    if not _province_ok(number[:2]):
        return False
    if number[2] > "6":
        return False  # third digit wrong
    total = 0
    for i, n in enumerate(number):
        p = (2, 1)[i % 2] * int(n)   # alternating weights 2,1,2,1,...
        total += p - 9 if p > 9 else p
    return total % 10 == 0


def _sum_mod11(number, weights):
    """stdnum.ec.ruc._checksum: weighted sum modulo 11 (valid when == 0)."""
    return sum(w * int(n) for w, n in zip(weights, number)) % 11


def cedula_check_digit_ok(cedula):
    """True when `cedula` is a valid Ecuadorian cédula (stdnum.ec.ci)."""
    return _ci_ok(cedula)


def ruc_check_digit_ok(ruc):
    """True when `ruc` is a valid Ecuadorian RUC (stdnum.ec.ruc).

    Official dispatch on the 3rd digit:
      0-5 -> persona natural : cedula(first10) and establecimiento != '000'
      6   -> sector publico  : mod-11 checksum, else natural fallback
      9   -> persona juridica: mod-11 checksum
      7,8 -> invalid
    """
    if not (isinstance(ruc, str) and ruc.isdigit() and len(ruc) == 13):
        return False
    if not _province_ok(ruc[:2]):
        return False
    third = ruc[2]
    if third < "6":                                    # natural
        return ruc[-3:] != "000" and _ci_ok(ruc[:10])
    if third == "6":                                   # publico (or natural)
        if (ruc[-4:] != "0000"
                and _sum_mod11(ruc[:9], (3, 2, 7, 6, 5, 4, 3, 2, 1)) == 0):
            return True
        return ruc[-3:] != "000" and _ci_ok(ruc[:10])   # stdnum fallback
    if third == "9":                                   # juridica
        return (ruc[-3:] != "000"
                and _sum_mod11(ruc[:10], (4, 3, 2, 7, 6, 5, 4, 3, 2, 1)) == 0)
    return False                                       # third digit 7 or 8


def validate_vat(vat):
    """
    Structural + checksum validation of an Ecuadorian identification.
    Returns: {input, id_type ('ruc'|'cedula'|'pasaporte'|None), valid,
              checksum_ok, errors:[...]}
    """
    raw = (vat or "").strip()
    errors = []
    if not raw:
        return {"input": vat, "id_type": None, "valid": False,
                "checksum_ok": False, "errors": ["identificación vacía"]}
    digits = raw.replace(" ", "")
    if not _EC_ID_RE.match(digits):
        if digits.isdigit():
            return {"input": raw, "id_type": None, "valid": False,
                    "checksum_ok": False,
                    "errors": ["debe ser cédula (10 dígitos) o RUC (13 dígitos)"]}
        if re.match(r"^[A-Za-z0-9\-]{1,20}$", raw):
            return {"input": raw, "id_type": "pasaporte", "valid": True,
                    "checksum_ok": None, "errors": []}
        return {"input": raw, "id_type": None, "valid": False,
                "checksum_ok": False,
                "errors": ["formato de identificación inválido"]}
    if len(digits) == 10:
        ok = cedula_check_digit_ok(digits)
        return {"input": digits, "id_type": "cedula", "valid": ok,
                "checksum_ok": ok,
                "errors": [] if ok else ["dígito verificador mod-10 inválido"]}
    ok = ruc_check_digit_ok(digits)
    return {"input": digits, "id_type": "ruc", "valid": ok,
            "checksum_ok": ok,
            "errors": [] if ok else ["dígito verificador RUC inválido "
                                     "(mod-11 jurídica / mod-10 cédula)"]}


def classify_ruc(ruc):
    """
    Persona natural vs jurídica vs sector público from the 3rd RUC digit.
    Returns: {third_digit, person_type ('natural'|'juridica'|'publico'|None)}
    """
    if not (isinstance(ruc, str) and ruc.isdigit() and len(ruc) == 13):
        return {"third_digit": None, "person_type": None}
    d = int(ruc[2])
    if d <= 5:
        pt = "natural"
    elif d == 6:
        pt = "publico"
    elif d == 9:
        pt = "juridica"
    else:
        pt = None
    return {"third_digit": ruc[2], "person_type": pt}


def taxpayer_profile(vat, sri_data=None):
    """
    Full taxpayer profile used by detect_taxpayer / create_invoice.
    `sri_data` is the (optional) payload returned by
    l10n_ec.sri.ruc.service.consultar_ruc -> ['data'].
    """
    v = validate_vat(vat)
    profile = {
        "vat": v["input"],
        "id_type": v["id_type"],
        "valid_checksum": v["valid"],
        "checksum_errors": v["errors"],
        "person_type": None,
        "obligado_contabilidad": None,
        "contribuyente_especial": False,
        "agente_retencion": False,
        "regimen_rimpe": None,
        "sri_estado": None,
        "sri_available": False,
        "razon_social": None,
        "direccion": None,
        "errors": list(v["errors"]),
    }
    if v["id_type"] == "ruc":
        profile.update(classify_ruc(v["input"]))
    elif v["id_type"] == "cedula":
        profile["person_type"] = "natural"

    if isinstance(sri_data, dict) and sri_data:
        profile["sri_available"] = True
        profile["sri_estado"] = (sri_data.get("estado") or "").upper() or None
        profile["razon_social"] = sri_data.get("razon_social") or None
        profile["direccion"] = sri_data.get("direccion") or None
        ob = sri_data.get("obligado_contabilidad")
        profile["obligado_contabilidad"] = bool(ob) if ob is not None else None
        ce = str(sri_data.get("contribuyente_especial") or "")
        profile["contribuyente_especial"] = ce.strip().upper() not in ("", "NO", "FALSE", "NONE")
        ar = str(sri_data.get("agente_retencion") or "")
        profile["agente_retencion"] = ar.strip().upper() not in ("", "NO", "FALSE", "NONE")
        rimpe = sri_data.get("regimen_rimpe")
        profile["regimen_rimpe"] = rimpe or None
        if profile["sri_estado"] and profile["sri_estado"] != "ACTIVO":
            profile["errors"].append(
                "contribuyente SRI en estado %s (no activo)" % profile["sri_estado"])
    if profile["id_type"] == "ruc" and not profile["valid_checksum"]:
        # A RUC with a broken checksum must never be invoiced (P2-8).
        profile["errors"].append(
            "RUC con dígito verificador inválido — no facturable")
    return profile


# ---------------------------------------------------------------------------
# Access key (49 digits) — mirrors l10n_ec_edi AccessKey
# ---------------------------------------------------------------------------
def compute_check_digit_48(key_48):
    """Mod-11 check digit (weights 2..7) for the 48-digit access-key base."""
    if len(key_48) != 48 or not key_48.isdigit():
        return None
    weights = [2, 3, 4, 5, 6, 7]
    total = 0
    for i, ch in enumerate(reversed(key_48)):
        total += int(ch) * weights[i % 6]
    remainder = total % 11
    check = 11 - remainder
    if check == 11:
        check = 0
    elif check == 10:
        check = 1
    return str(check)


def generate_access_key(invoice_date, doc_type, ruc, environment,
                        establishment, emission_point, sequential,
                        numeric_code=None):
    """Generate the 49-digit SRI clave de acceso (doc types 01/03/04/05/07)."""
    if invoice_date is None:
        invoice_date = datetime.date.today()
    date_str = invoice_date.strftime("%d%m%Y")
    doc_type = str(doc_type).zfill(2)
    ruc = str(ruc).zfill(13)
    env = "2" if str(environment) in ("production", "prod", "2") else "1"
    estab = str(establishment).zfill(3)
    pto = str(emission_point).zfill(3)
    seq = str(sequential).zfill(9)
    num = (str(numeric_code).zfill(8) if numeric_code
           else "%08d" % (secrets.randbelow(99999999) + 1))
    emission_type = "1"
    base = f"{date_str}{doc_type}{ruc}{env}{estab}{pto}{seq}{num}{emission_type}"
    check = compute_check_digit_48(base)
    if check is None:
        raise ValueError("no se pudo generar la clave: base inválida")
    return base + check


def validate_access_key(key):
    """Validate a 49-digit clave de acceso (structure + mod-11 + real date)."""
    errors = []
    if not key or not str(key).isdigit() or len(str(key)) != 49:
        return {"valid": False, "errors": ["la clave debe tener 49 dígitos"]}
    key = str(key)
    dd, mm, yyyy = key[0:2], key[2:4], key[4:8]
    try:
        datetime.date(int(yyyy), int(mm), int(dd))
    except ValueError:
        errors.append("fecha de emisión inválida en la clave")
    doc = key[8:10]
    if doc not in DOC_TYPES:
        errors.append("código de documento inválido: %s" % doc)
    if key[23] not in ("1", "2"):
        errors.append("ambiente inválido (debe ser 1=test, 2=producción)")
    check = compute_check_digit_48(key[:48])
    if check is None or check != key[48]:
        errors.append("dígito verificador mod-11 de la clave inválido")
    return {"valid": not errors, "errors": errors, "doc_type": doc,
            "doc_name": DOC_TYPES.get(doc), "emission_date": f"{yyyy}-{mm}-{dd}",
            "ruc_emisor": key[10:23], "ambiente": key[23] if len(key) > 23 else None}


# ---------------------------------------------------------------------------
# Consumidor Final / anulación rules
# ---------------------------------------------------------------------------
def is_consumidor_final(vat, cf_ruc=CF_RUC_DEFAULT):
    return (vat or "").strip() == cf_ruc


def cf_limit_check(total, cf_limit=CF_LIMIT_DEFAULT):
    ok = float(total) <= float(cf_limit) + 1e-9
    return {"ok": ok, "total": round(float(total), 2),
            "limit": round(float(cf_limit), 2),
            "error": None if ok else
            ("Factura a Consumidor Final no puede superar $%.2f (total $%.2f). "
             "Emita a un contribuyente identificado." % (cf_limit, total))}


def annulment_deadline(invoice_date, day=ANNULMENT_DAY_DEFAULT):
    """Authorized documents can only be annulled until `day` of the next month."""
    y, m = invoice_date.year, invoice_date.month
    if m == 12:
        y, m = y + 1, 1
    else:
        m += 1
    return datetime.date(y, m, day)


# ---------------------------------------------------------------------------
# Ecuadorian holidays & business days
# ---------------------------------------------------------------------------
def easter_sunday(year):
    """Gregorian computus (Meeus/Jones/Butcher) — no dependencies."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return datetime.date(year, month, day)


def ec_holidays(year):
    """Ecuadorian national holidays for `year` (fixed + Carnaval + Viernes
    Santo). Returns a set of datetime.date.

    Base legal: art. 65 del Código del Trabajo (RO Supl. 906, 20-dic-2016):
    1 de enero, lunes y martes de Carnaval, viernes santo, 1 de mayo,
    24 de mayo, 10 de agosto, 9 de octubre, 2 y 3 de noviembre y
    25 de diciembre.  (El 27 de febrero "Día del Civismo" — DE 324 de
    1948 — y el 3 de mayo "Fiesta de la Santa Cruz" NO son feriados
    nacionales.)"""
    fixed = [(1, 1), (5, 1), (5, 24), (8, 10), (10, 9),
             (11, 2), (11, 3), (12, 25)]
    days = {datetime.date(year, m, d) for m, d in fixed}
    easter = easter_sunday(year)
    days.add(easter - datetime.timedelta(days=48))  # Carnaval lunes
    days.add(easter - datetime.timedelta(days=47))  # Carnaval martes
    days.add(easter - datetime.timedelta(days=2))   # Viernes Santo
    return days


def is_business_day(day, holidays=None):
    if day.weekday() >= 5:
        return False
    if holidays is None:
        holidays = ec_holidays(day.year)
    return day not in holidays


def add_months(start, months):
    """Return the date `months` calendar months after `start`.

    Clamped to the end of the month when the target month is shorter
    (e.g. 31-jan + 1m -> 28/29-feb).  Used for Ley 21 prescription and
    warranty deadlines, which are stated in CALENDAR months — never in
    30-day blocks (12×30 = 360 days would wrongly expire a claim a few
    days early).
    """
    year = start.year + (start.month - 1 + months) // 12
    month = (start.month - 1 + months) % 12 + 1
    day = start.day
    while True:
        try:
            return datetime.date(year, month, day)
        except ValueError:
            day -= 1  # clamp to month end


def add_business_days(start, n, holidays=None):
    """Return the date `n` business days after `start` (start excluded).
    Weekends and Ecuadorian holidays are skipped."""
    if holidays is None:
        holidays = set()
        for y in (start.year, start.year + 1):
            holidays |= ec_holidays(y)
    current = start
    added = 0
    while added < n:
        current += datetime.timedelta(days=1)
        if is_business_day(current, holidays):
            added += 1
    return current


def retention_deadline(invoice_date, today=None, days=RETENTION_BUSINESS_DAYS,
                       receipt_date=None):
    """LRTI Art. 50: the agent must DELIVER the retention voucher within
    5 business days (Código Tributario Art. 12) of RECEIPT of the sales
    voucher (the retention itself is due at payment or credit, whichever
    comes first).

    `receipt_date` is the legal trigger (fecha de recepción del comprobante
    de venta).  When the receipt date is unknown, the invoice date is used
    as a conservative proxy — the emission is never later than the receipt,
    so the computed deadline is never looser than the legal one.  Returns
    due date + overdue flag + the trigger actually used."""
    today = today or datetime.date.today()
    trigger = receipt_date or invoice_date
    if trigger is None:
        return {"due_date": None, "overdue": False,
                "warning": "factura sin fecha; no se puede calcular el plazo"}
    due = add_business_days(trigger, days)
    overdue = today > due
    warning = None
    if overdue:
        origin = ("recepción del comprobante" if receipt_date
                  else "emisión; recepción no documentada")
        warning = ("Retención fuera de plazo: vencía el %s (%s días hábiles "
                   "desde %s, %s; excluyendo fines de semana y feriados). "
                   "Hoy %s. Emítala igualmente e indique la fecha real; la "
                   "mora es objeto de sanción."
                   % (due.isoformat(), days, trigger.isoformat(), origin,
                      today.isoformat()))
    return {"due_date": due.isoformat(), "overdue": overdue, "warning": warning,
            "business_days": days, "trigger_date": trigger.isoformat()}


def transmission_deadline(issue_date, today=None, doc_type="retention"):
    """SRI Res. NAC-DGERCGC25-00000017 (RO 92, 30-jul-2025), in force
    2026-01-01: EVERY electronic voucher (invoice, credit note, debit note,
    retention) must be TRANSMITTED to the SRI in the SAME moment it is
    generated.  The legacy 4-business-day transmission window was repealed.

    This is distinct from `retention_deadline` above, which is the 5-day
    window to DELIVER the retention voucher to the counterparty (LRTI Art.
    50).  Transmission to the SRI is immediate; delivery to the client keeps
    its 5-day window.

    Returns same_day_required flag, whether it is late, and a warning."""
    today = today or datetime.date.today()
    if issue_date is None:
        return {"same_day_required": TRANSMISSION_SAME_DAY, "late": False,
                "warning": "comprobante sin fecha; no se puede evaluar"}
    late = today > issue_date
    warning = None
    if late:
        warning = ("Comprobante %s emitido el %s aún NO transmitido al SRI "
                   "(hoy %s). La Res. NAC-DGERCGC25-00000017 exige transmisión "
                   "en el mismo momento de la generación desde 01-ene-2026; no "
                   "existe ventanilla de días hábiles. Transmita de inmediato: "
                   "la mora es falta sancionable (Tipo A)."
                   % (doc_type, issue_date.isoformat(), today.isoformat()))
    return {"same_day_required": TRANSMISSION_SAME_DAY, "late": late,
            "warning": warning, "issue_date": issue_date.isoformat()}


def annulment_ok(doc_type, issued_date, today=None):
    """SRI Res. NAC-DGERCGC25-00000017: electronic vouchers may be annulled
    up to DAY 7 of the month following emission (was day 10).  Invoices to
    consumidor final are NOT annulable.  Credit/debit notes and retention
    vouchers additionally require receptor acceptance (5 business days).
    Returns allowed flag + reason.

    REGLA ÚNICA de anulación: la ruta de acción (tool_create_credit_note)
    debe pasar por aquí antes de crear/modificar comprobante alguno."""
    today = today or datetime.date.today()
    if doc_type == "consumidor_final":
        return {"allowed": False,
                "reason": "Las facturas a consumidor final no son anulables "
                          "ni admiten nota de crédito (Res. ...25-00000017, "
                          "vigente 01-ene-2026)."}
    if issued_date is None:
        return {"allowed": False, "reason": "comprobante sin fecha"}
    deadline = annulment_deadline(issued_date)
    allowed = today <= deadline
    reason = None
    if not allowed:
        reason = ("Fuera de plazo de anulación: el día 7 del mes siguiente "
                  "fue el %s. Hoy %s." % (deadline.isoformat(),
                                          today.isoformat()))
    return {"allowed": allowed, "deadline": deadline.isoformat(),
            "reason": reason}


# ---------------------------------------------------------------------------
# Notas de Crédito / Débito — Reglamento de Comprobantes de Venta (D.E. 430)
# ---------------------------------------------------------------------------
# Art. 15: NC solo para (a) anular operaciones, (b) aceptar devoluciones,
#          (c) conceder descuentos o bonificaciones.
# Art. 16: ND solo para (a) intereses de mora, (b) recuperar costos/gastos,
#          (c) cobro de tributos/recargos.
# Art. 25: 9 requisitos de llenado para NC y ND.
# Res. NAC-DGERCGC25-00000014 Art. 4: NC/ND anulables solo con aceptación
#          del receptor (5 días hábiles).
# Res. NAC-DGERCGC25-00000017: plazo 12 meses para NC ELIMINADO (ago-2025).
#          CF facturas: NO anulables, NO NC (ene-2026).

NC_LEGAL_REASONS = {
    "annulment": "Anulación de operación",
    "return": "Aceptación de devolución",
    "discount": "Descuento o bonificación",
}

ND_LEGAL_REASONS = {
    "late_interest": "Cobro de intereses de mora",
    "cost_recovery": "Recuperación de costos y gastos",
    "tax_charge": "Cobro de tributos o recargos",
}


def credit_note_ok(doc_type, issued_date, nc_reason, partner_vat=None,
                   is_negotiated=False, sustains_tax_refund=False,
                   today=None):
    """Validate whether a nota de crédito (codDoc 04) is legally valid.

    Rules enforced (2026):
    1. NC only for 3 legal reasons (RCV Art. 15): annulment, return,
       discount.  Anything else is REJECTED.
    2. CF facturas (consumidor final): NO credit notes at all
       (NAC-DGERCGC25-00000017, effective 01-ene-2026).
    3. Facturas comerciales negociables that HAVE been negotiated: NO NC
       (RCV Art. 15).
    4. Comprobantes sustaining tax refunds (devolución de impuestos):
       NO NC (NAC-DGERCGC25-00000014).
    5. No 12-month limit (ELIMINATED by NAC-DGERCGC25-00000017, ago-2025).
       NC can be issued at any time for the 3 legal cases.

    Returns {allowed: bool, reason: str|None, nc_legal_reason: str|None}.
    """
    today = today or datetime.date.today()
    # Rule 1: legal reason
    if nc_reason not in NC_LEGAL_REASONS:
        return {
            "allowed": False,
            "nc_legal_reason": None,
            "reason": (
                "El motivo '%s' no es válido para nota de crédito. "
                "Solo se permiten 3 casos (Reglamento de Comprobantes de "
                "Venta, Art. 15): (a) anular operación, (b) aceptar "
                "devolución, (c) conceder descuento o bonificación."
                % nc_reason),
        }
    # Rule 2: CF facturas — NO NC ever
    if doc_type == "consumidor_final" or (
        partner_vat and is_consumidor_final(partner_vat)
    ):
        return {
            "allowed": False,
            "nc_legal_reason": None,
            "reason": (
                "Las facturas a consumidor final NO admiten nota de crédito "
                "(Res. NAC-DGERCGC25-00000017, vigente 01-ene-2026). "
                "No hay mecanismo de corrección para CF."),
        }
    # Rule 3: comercial negociable
    if is_negotiated:
        return {
            "allowed": False,
            "nc_legal_reason": None,
            "reason": (
                "Las facturas comerciales negociables que han sido "
                "negociadas NO admiten nota de crédito (Reglamento de "
                "Comprobantes de Venta, Art. 15)."),
        }
    # Rule 4: tax refund sustenance
    if sustains_tax_refund:
        return {
            "allowed": False,
            "nc_legal_reason": None,
            "reason": (
                "Los comprobantes que sustentan devolución de impuestos NO "
                "admiten nota de crédito (Res. NAC-DGERCGC25-00000014)."),
        }
    # Rule 5: no time limit (12-month rule ELIMINATED)
    return {
        "allowed": True,
        "nc_legal_reason": NC_LEGAL_REASONS[nc_reason],
        "reason": None,
    }


def debit_note_ok(doc_type, nd_reason, partner_vat=None,
                  is_negotiated=False, today=None):
    """Validate whether a nota de débito (codDoc 05) is legally valid.

    Rules enforced (2026):
    1. ND only for 3 legal reasons (RCV Art. 16): late_interest,
       cost_recovery, tax_charge.  Anything else is REJECTED.
    2. CF facturas: NO debit notes (same as NC).
    3. Comercial negociable negociadas: NO ND (RCV Art. 16).
    4. ND anulable only with receptor acceptance (5 business days).

    Returns {allowed: bool, reason: str|None, nd_legal_reason: str|None}.
    """
    today = today or datetime.date.today()
    if nd_reason not in ND_LEGAL_REASONS:
        return {
            "allowed": False,
            "nd_legal_reason": None,
            "reason": (
                "El motivo '%s' no es válido para nota de débito. "
                "Solo se permiten 3 casos (Reglamento de Comprobantes de "
                "Venta, Art. 16): (a) intereses de mora, (b) recuperar "
                "costos y gastos, (c) cobro de tributos o recargos."
                % nd_reason),
        }
    if doc_type == "consumidor_final" or (
        partner_vat and is_consumidor_final(partner_vat)
    ):
        return {
            "allowed": False,
            "nd_legal_reason": None,
            "reason": (
                "Las facturas a consumidor final NO admiten nota de débito."),
        }
    if is_negotiated:
        return {
            "allowed": False,
            "nd_legal_reason": None,
            "reason": (
                "Las facturas comerciales negociables negociadas NO admiten "
                "nota de débito (Reglamento de Comprobantes de Venta, "
                "Art. 16)."),
        }
    return {
        "allowed": True,
        "nd_legal_reason": ND_LEGAL_REASONS[nd_reason],
        "reason": None,
    }


# Art. 25 — 9 requisitos de llenado para NC/ND
NC_ND_REQUIRED_FIELDS = [
    "buyer_name",          # 1. Apellidos y nombres / razón social
    "buyer_identification", # 2. RUC / cédula / pasaporte
    "modified_doc",        # 3. Denominación y número del comprobante modificado
    "reason",              # 4. Razón de la modificación
    "modified_value",      # 5. Valor por el que se modifica
    "ice_amount",          # 6. ICE (si procede)
    "vat_amount",          # 7. IVA
    "total_amount",        # 8. Valor total incluido impuestos
    "emission_date",       # 9. Fecha de emisión
]


def validate_nc_nd_fields(fields_dict):
    """Validate the 9 required fields of RCV Art. 25 for NC/ND.

    Returns {valid: bool, missing: list[str]}.
    """
    missing = [
        f for f in NC_ND_REQUIRED_FIELDS
        if not fields_dict.get(f) and fields_dict.get(f) != 0.0
    ]
    return {"valid": not missing, "missing": missing}


# ---------------------------------------------------------------------------
# Consumer Law — Ley Orgánica de Defensa del Consumidor (Ley 21)
# ---------------------------------------------------------------------------
# Art. 45: derecho de devolución o cambio en 15 días (bien en mismo estado).
# Art. 11: garantía obligatoria para bienes duraderos.
# Art. 20: vicios ocultos → rescisión, reposición o reducción de precio.
# Art. 22: reparación defectuosa → 90 días para reclamar, 30 para reponer.
# Art. 71: reparación gratuita → reposición → devolución en 30 días.

CONSUMER_RETURN_WINDOW_DAYS = 15    # Art. 45
CONSUMER_WARRANTY_CLAIM_DAYS = 90   # Art. 22
CONSUMER_REPAIR_MAX_DAYS = 30       # Art. 22 / Art. 71
CONSUMER_PRESCRIPTION_MONTHS = 12   # Art. 31


def consumer_return_ok(purchase_date, return_date=None, product_state="same",
                       product_type="general", today=None):
    """Ley 21 Art. 45: consumer return/exchange right.

    * 15 calendar days from receipt.
    * Product must be in the SAME state as received.
    * Nature must allow return (perishables excluded).
    * NO credit notes or store credit — must refund the money paid.

    Returns {allowed, reason, days_elapsed, deadline}.
    """
    return_date = return_date or today or datetime.date.today()
    if isinstance(purchase_date, str):
        purchase_date = _parse_iso(purchase_date)
    if isinstance(return_date, str):
        return_date = _parse_iso(return_date)
    if purchase_date is None:
        return {"allowed": False, "reason": "fecha de compra no válida"}
    deadline = purchase_date + datetime.timedelta(
        days=CONSUMER_RETURN_WINDOW_DAYS
    )
    days_elapsed = (return_date - purchase_date).days
    if return_date > deadline:
        return {
            "allowed": False,
            "days_elapsed": days_elapsed,
            "deadline": deadline.isoformat(),
            "reason": (
                "Fuera del plazo de devolución de %d días (Ley 21, Art. 45). "
                "Pasaron %d días desde la compra. Fecha límite: %s."
                % (CONSUMER_RETURN_WINDOW_DAYS, days_elapsed,
                   deadline.isoformat())),
        }
    if product_state != "same":
        return {
            "allowed": False,
            "days_elapsed": days_elapsed,
            "deadline": deadline.isoformat(),
            "reason": (
                "El bien debe estar en el mismo estado en que se recibió "
                "(Ley 21, Art. 45).  Estado actual: '%s'." % product_state),
        }
    if product_type == "perishable":
        return {
            "allowed": False,
            "days_elapsed": days_elapsed,
            "deadline": deadline.isoformat(),
            "reason": (
                "Los bienes perecederos no admiten devolución por "
                "naturaleza (Ley 21, Art. 45: 'siempre y cuando lo permita "
                "su naturaleza')."),
        }
    return {
        "allowed": True,
        "days_elapsed": days_elapsed,
        "deadline": deadline.isoformat(),
        "reason": None,
    }


def warranty_claim_ok(purchase_date, claim_date=None, warranty_months=None,
                      today=None):
    """Ley 21 Art. 11/22/31: warranty claim validity.

    * Art. 11: durable goods MUST be warranted (terms must be clear).
    * Art. 22: claim within 90 days of receiving repaired item.
    * Art. 31: prescription is 12 months OR the warranty period, whichever
      is longer.
    * Art. 71: repair free → replacement → refund, max 30 days.

    Returns {allowed, prescription_deadline, warranty_deadline, reason}.
    """
    claim_date = claim_date or today or datetime.date.today()
    if isinstance(purchase_date, str):
        purchase_date = _parse_iso(purchase_date)
    if isinstance(claim_date, str):
        claim_date = _parse_iso(claim_date)
    if purchase_date is None:
        return {"allowed": False, "reason": "fecha de compra no válida"}
    # Prescription: 12 months or warranty, whichever is longer.
    # Ley 21 Art. 31: CALENDAR months from receipt (not 30-day blocks).
    prescription = add_months(purchase_date, CONSUMER_PRESCRIPTION_MONTHS)
    warranty_deadline = None
    if warranty_months:
        warranty_deadline = add_months(purchase_date, warranty_months)
    effective_deadline = max(
        prescription,
        warranty_deadline or prescription,
    )
    if claim_date > effective_deadline:
        return {
            "allowed": False,
            "prescription_deadline": prescription.isoformat(),
            "warranty_deadline": (
                warranty_deadline.isoformat() if warranty_deadline else None),
            "reason": (
                "Acción prescrita (Ley 21, Art. 31): plazo de %d meses "
                "desde la recepción.  Fecha límite: %s."
                % (CONSUMER_PRESCRIPTION_MONTHS,
                   effective_deadline.isoformat())),
        }
    return {
        "allowed": True,
        "prescription_deadline": prescription.isoformat(),
        "warranty_deadline": (
            warranty_deadline.isoformat() if warranty_deadline else None),
        "reason": None,
    }


def repair_replacement_ok(repair_date, claim_date=None, today=None):
    """Ley 21 Art. 22: defective repair → free re-repair or replacement.

    * 90 days from receiving the repaired item to claim.
    * Replacement within 30 days.
    """
    claim_date = claim_date or today or datetime.date.today()
    if isinstance(repair_date, str):
        repair_date = _parse_iso(repair_date)
    if isinstance(claim_date, str):
        claim_date = _parse_iso(claim_date)
    if repair_date is None:
        return {"allowed": False, "reason": "fecha de reparación no válida"}
    deadline = repair_date + datetime.timedelta(
        days=CONSUMER_WARRANTY_CLAIM_DAYS
    )
    days_elapsed = (claim_date - repair_date).days
    if claim_date > deadline:
        return {
            "allowed": False,
            "days_elapsed": days_elapsed,
            "deadline": deadline.isoformat(),
            "reason": (
                "Fuera del plazo de %d días para reclamo por reparación "
                "defectuosa (Ley 21, Art. 22).  Pasaron %d días."
                % (CONSUMER_WARRANTY_CLAIM_DAYS, days_elapsed)),
        }
    return {
        "allowed": True,
        "days_elapsed": days_elapsed,
        "deadline": deadline.isoformat(),
        "replacement_max_days": CONSUMER_REPAIR_MAX_DAYS,
        "reason": None,
    }


def _parse_iso(value):
    if not value:
        return None
    try:
        return datetime.datetime.strptime(str(value)[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# Withholding computation
# ---------------------------------------------------------------------------
def ir_retention_pct(base, category="servicios", override=None):
    """IR retention percentage; validates against the SRI table."""
    if override is not None:
        pct = round(float(override), 2)
        valid = VALID_IR_SERVICIOS if category == "servicios" else VALID_IR_BIENES
        if pct not in valid:
            return {"percentage": pct, "valid": False,
                    "warning": ("%.2f%% no está en la Tabla 19 para %s "
                                "(valores típicos: %s)"
                                % (pct, category, ", ".join("%.2f" % v for v in valid)))}
        return {"percentage": pct, "valid": True, "warning": None}
    if category == "servicios":
        pct = DEFAULT_IR_SERVICIOS
    elif category == "bienes":
        pct = DEFAULT_IR_BIENES
    else:
        pct = DEFAULT_IR_SERVICIOS_GENERALES
    return {"percentage": pct, "valid": True, "warning": None}


def iva_retention_amount(iva_amount, pct=30.0):
    """Compute the IVA withholding for a given IVA amount and percentage.

    The retained amount goes ENTIRELY to the SRI under the matching
    Formulario 104 casillero (721=10%, 723=20%, 725=30%, 727=50%,
    729=70%, 731=100%).  There is NO SENAE/IESS split of the IVA
    retention; the `iess_share` key is kept for backward compatibility
    and is always 0.0.

    `pct` must be a legal rate (VALID_IVA_RETENTION); any other value
    raises ValueError — a non-legal rate is NEVER silently coerced."""
    pct = float(pct)
    if pct not in VALID_IVA_RETENTION:
        raise ValueError(
            "porcentaje de retención IVA inválido: %s%% (tasas legales F.104 "
            "721-731: %s)"
            % (pct, "/".join("%.0f" % v for v in VALID_IVA_RETENTION)))
    retained = round(float(iva_amount) * pct / 100.0, 2)
    return {"base_iva": round(float(iva_amount), 2),
            "percentage": pct,
            "retained": retained,
            "sri_share": retained,
            "iess_share": 0.0,
            "warning": None}


# Map IVA retention percentage -> Formulario 104 casillero.
IVA_CASILLERO = {10.0: "721", 20.0: "723", 30.0: "725",
                 50.0: "727", 70.0: "729", 100.0: "731"}


def iva_retention_bucket(category="bienes", agent_especial=False,
                         counterparty_especial=False,
                         counterparty_obligated=False,
                         is_exportador=False):
    """Select the IVA withholding percentage + Formulario 104 casillero.

    Implements the DUAL SCALE of Resolución NAC-DGERCGC20-00000061 (RO
    473, 29-sep-2020) and its reforms (NAC-DGERCGC21-00000037,
    NAC-DGERCGC23-00000026), still in force in 2026 (the March-2026
    reform only touched Impuesto a la Renta).

    `category` (nature of the acquisition):
      * "bienes"             transferencia de bienes muebles gravados
      * "servicios"          adquisición de servicios, comisiones
      * "consultoria"        contratos de consultoría (treated as servicios)
      * "construccion"       contratos de construcción (ALWAYS 30%)
      * "honorarios"         servicios profesionales de personas naturales
                             (excepto consultoría), dietas, directorios
                             (ALWAYS 100%)
      * "arrendamiento"      arrendamiento de inmuebles (100% a personas
                             NO obligadas a llevar contabilidad; 70% a
                             obligadas)
      * "liquidacion_compra" / "importacion_servicios" / "combustibles"
                             ALWAYS 100%

    Selection order (Art. 11 > Art. 5 > Art. 3):
      1. Exportador habitual (agente/especial): 100% on EVERYTHING.
      2. Absolute-100% operations (honorarios, importación de servicios,
         liquidación de compra, combustibles, arrendamiento a no
         obligados).
      3. Contratos de construcción: 30% (general y entre especiales).
      4. Entre contribuyentes ESPECIALES (agente especial → especial):
         10% bienes, 20% servicios/consultoría.
      5. Escala general: 30% bienes, 70% servicios/consultoría/arrendamiento.

    Returns {casillero, percentage, scale, reason}."""
    cat = (category or "bienes").strip().lower()

    # 1) Exportador habitual -> 100% SIEMPRE (Art. 11).
    if is_exportador:
        pct = 100.0
        return {"casillero": IVA_CASILLERO[pct], "percentage": pct,
                "scale": "exportador",
                "reason": ("Exportador habitual agente de retención: "
                           "retiene 100% del IVA en todas sus "
                           "adquisiciones (Res. 61 Art. 11).")}

    # 2) Operaciones de retención absoluta al 100% (Art. 3.c / 3.d).
    absolute_100 = ("honorarios", "liquidacion_compra",
                    "importacion_servicios", "combustibles")
    if cat in absolute_100 or cat == "arrendamiento" and not counterparty_obligated:
        pct = 100.0
        return {"casillero": IVA_CASILLERO[pct], "percentage": pct,
                "scale": "absoluta",
                "reason": ("Retención del 100%% del IVA causado: "
                           "%s (Res. 61, Art. 3)." % cat)}

    # 3) Arrendamiento a persona obligada a llevar contabilidad -> 70%.
    if cat == "arrendamiento" and counterparty_obligated:
        pct = 70.0
        return {"casillero": IVA_CASILLERO[pct], "percentage": pct,
                "scale": "general",
                "reason": ("Arrendamiento a persona obligada a llevar "
                           "contabilidad: 70% del IVA (Res. 61, Art. 3.b).")}

    # 4) Contratos de construcción -> 30% SIEMPRE (general y especiales).
    if cat == "construccion":
        pct = 30.0
        return {"casillero": IVA_CASILLERO[pct], "percentage": pct,
                "scale": "construccion",
                "reason": ("Contrato de construcción: 30% del IVA causado, "
                           "tanto en escala general como entre "
                           "contribuyentes especiales (Res. 61).")}

    # 5) Escala ENTRE CONTRIBUYENTES ESPECIALES (agente especial -> especial).
    if agent_especial and counterparty_especial:
        if cat in ("bienes",):
            pct = 10.0
            why = "bienes (Res. 61 Art. 5.a)"
        else:  # servicios / consultoria
            pct = 20.0
            why = "servicios y consultoría (Res. 61 Art. 5.b)"
        return {"casillero": IVA_CASILLERO[pct], "percentage": pct,
                "scale": "especial",
                "reason": ("Contribuyente especial retiene a otro "
                           "contribuyente especial: %s." % why)}

    # 6) Escala GENERAL (todo lo demás).
    if cat in ("bienes",):
        pct = 30.0
        why = "bienes (Res. 61 Art. 3.a)"
    else:  # servicios / consultoria
        pct = 70.0
        why = "servicios y consultoría (Res. 61 Art. 3.b)"
    return {"casillero": IVA_CASILLERO[pct], "percentage": pct,
            "scale": "general",
            "reason": "Escala general: %s." % why}


# ---------------------------------------------------------------------------
# Missing legally-required data for a valid e-invoice
# ---------------------------------------------------------------------------
def missing_invoice_data(partner, company):
    """
    `partner`/`company` are plain dicts (may be None or partially filled).
    Returns a list of missing items: {field, label, question, severity}
    severity: 'blocker' stops the operation, 'warning' degrades quality.
    """
    missing = []
    cf = False
    if partner:
        cf = is_consumidor_final(partner.get("vat"))

    if not partner:
        missing.append({"field": "partner", "label": "Cliente",
                        "question": "¿Para qué cliente es la factura? Necesito "
                                    "nombre o RUC/cédula para identificarlo.",
                        "severity": "blocker"})
        return missing
    if not cf:
        if not partner.get("vat"):
            missing.append({"field": "vat", "label": "Identificación (RUC/Cédula)",
                            "question": "¿Cuál es el RUC o cédula del cliente? "
                                        "Sin identificación no se puede emitir "
                                        "una factura electrónica válida.",
                            "severity": "blocker"})
        elif partner.get("id_type") in ("ruc", "cedula") and \
                partner.get("valid_checksum") is False:
            missing.append({"field": "vat", "label": "Identificación (RUC/Cédula)",
                            "question": "El número %s no pasa la validación del "
                                        "SRI (dígito verificador). ¿Puede "
                                        "confirmarlo?" % partner.get("vat"),
                            "severity": "blocker"})
    if not partner.get("name") and not partner.get("razon_social"):
        missing.append({"field": "name", "label": "Nombre / Razón social",
                        "question": "¿Cuál es el nombre o razón social que "
                                    "debe aparecer en la factura?",
                        "severity": "blocker" if not cf else "warning"})
    if not partner.get("street") and not partner.get("direccion"):
        missing.append({"field": "street", "label": "Dirección",
                        "question": "¿Cuál es la dirección del cliente? Es "
                                    "obligatoria en la factura electrónica.",
                        "severity": "blocker" if not cf else "warning"})

    # Company (emisor) side
    if not company:
        missing.append({"field": "company", "label": "Empresa emisora",
                        "question": "No hay empresa configurada en Odoo; "
                                    "configure la compañía antes de facturar.",
                        "severity": "blocker"})
    else:
        if not company.get("vat"):
            missing.append({"field": "company_vat", "label": "RUC de la empresa",
                            "question": "La empresa emisora no tiene RUC "
                                        "configurado (Configuración > "
                                        "Compañías).",
                            "severity": "blocker"})
        if not company.get("ambiente"):
            missing.append({"field": "ambiente", "label": "Ambiente SRI",
                            "question": "Defina el ambiente SRI (test/"
                                        "producción) de la compañía.",
                            "severity": "blocker"})
        if not company.get("establishment"):
            missing.append({"field": "establishment", "label": "Establecimiento",
                            "question": "¿Cuál es el código de establecimiento "
                                        "(ej. 001)?",
                            "severity": "warning"})
        if not company.get("emission_point"):
            missing.append({"field": "emission_point", "label": "Punto de emisión",
                            "question": "¿Cuál es el punto de emisión (ej. 001)?",
                            "severity": "warning"})
        if company.get("certificate_active") is False:
            missing.append({"field": "certificate", "label": "Certificado firmador",
                            "question": "No hay certificado P12 activo: la "
                                        "factura se guardará en borrador pero "
                                        "NO podrá firmarse ni enviarse al SRI.",
                            "severity": "warning"})
    return missing


def build_question(missing):
    """Compose a single human question to send back to the agent/user."""
    blockers = [m for m in missing if m["severity"] == "blocker"]
    asked = blockers or missing
    if not asked:
        return None
    return " ".join(m["question"] for m in asked)


# ---------------------------------------------------------------------------
# Payroll / liquidation (pure math; parameters come from Odoo config)
# ---------------------------------------------------------------------------
def progressive_tax(taxable_base, rows):
    """
    Impuesto a la Renta from bracket rows:
    rows = [{'basic_fraction','excess_until','basic_tax','marginal_rate'}, ...]
    (the shape of l10n_ec.tax.table).  No embedded fake table.
    """
    if not rows:
        return None  # caller must surface "no table configured"
    rows = sorted(rows, key=lambda r: r["basic_fraction"])
    for row in rows:
        if row["basic_fraction"] <= taxable_base <= row["excess_until"]:
            excess = taxable_base - row["basic_fraction"]
            return round(row["basic_tax"] + excess * row["marginal_rate"] / 100.0, 2)
    last = rows[-1]
    if taxable_base > last["excess_until"]:
        excess = taxable_base - last["basic_fraction"]
        return round(last["basic_tax"] + excess * last["marginal_rate"] / 100.0, 2)
    return 0.0


def iess_amounts(gross, personal_rate=IESS_PERSONAL_RATE,
                 patronal_rate=IESS_PATRONAL_RATE,
                 secap_rate=IESS_SECAP_RATE, iece_rate=IESS_IECE_RATE):
    """IESS personal/patronal sobre la TOTALIDAD de la remuneración.

    Sin techo de aportación para relación de dependencia: la materia de
    aportación es todo ingreso regular del afiliado (Ley de Seguridad Social
    art. 11).  Ver la nota legal sobre la eliminación del supuesto
    "techo 25×SBU" junto a las tasas IESS_*."""
    gross = float(gross)
    personal = round(gross * personal_rate / 100.0, 2)
    patronal = round(gross * patronal_rate / 100.0, 2)
    secap = round(gross * secap_rate / 100.0, 2)
    iece = round(gross * iece_rate / 100.0, 2)
    return {"base": round(gross, 2),
            "personal": personal, "patronal": patronal,
            "secap": secap, "iece": iece,
            "total_empleador": round(patronal + secap + iece, 2),
            "warnings": []}


def months_of_service(start_date, end_date):
    """Completed months between two dates (0 when end <= start).

    Mirror de l10n_ec_payroll_calc.months_of_service (mismo contrato:
    meses cumplidos, descontando días no cumplidos del mes final).
    """
    if not start_date or not end_date or end_date <= start_date:
        return 0
    months = (end_date.year - start_date.year) * 12 + (
        end_date.month - start_date.month
    )
    if end_date.day < start_date.day:
        months -= 1
    return max(0, months)


def fondos_reserva_amount(total_income, months_of_service=None,
                          reserve_mode="mensualizado", pending_months=1,
                          rate=None, eligibility_months=None):
    """Fondos de reserva pendientes de pago al liquidar (CT arts. 195-197).

    * Tasa legal: 8,33% (art. 196) sobre la TOTALIDAD de la remuneración
      (LSS art. 11 — sin techo).  NO 1/12 (8,3333...%).
    * Elegibilidad: el derecho nace tras el primer año de servicios
      continuos — provisión solo desde el mes 13 (art. 197).
    * Modalidad: 'mensualizado' (depósito/entrega mensual, art. 195) NO
      genera saldo al terminar el contrato; solo 'acumulado' (retenido por
      el empleador) se paga al liquidar (KB_IESS_2026 §3.2; mismo criterio
      que l10n_ec_liquidacion_wizard._compute_fondos_reserva).
    * ``pending_months``: mensualidades retenidas aún no pagadas (el wizard
      toma las del año en curso: desde max(contrato, 1-ene) hasta el fin).
    * ``rate`` / ``eligibility_months``: override from Odoo config (P2-7).
    """
    if reserve_mode != "acumulado":
        return 0.0
    effective_rate = rate if rate is not None else FONDOS_RESERVA_RATE
    effective_months = (eligibility_months if eligibility_months is not None
                        else FONDOS_RESERVA_ELIGIBILITY_MONTHS)
    if (months_of_service is None
            or months_of_service < effective_months):
        return 0.0
    months = max(0, int(pending_months or 0))
    base = max(0.0, float(total_income))
    return round(base * effective_rate / 100.0 * months, 2)


def calculate_liquidation(wage, days_worked=30, sbu=SBU_2026,
                          personal_rate=IESS_PERSONAL_RATE,
                          patronal_rate=IESS_PATRONAL_RATE,
                          extra_income=0.0, advances=0.0, income_tax=0.0,
                          months_of_service=None, reserve_mode="mensualizado",
                          pending_months=1, fondos_rate=None,
                          fondos_eligibility_months=None):
    """
    Décimo tercero / décimo cuarto / fondos de reserva + neto.
    Mirrors l10n_ec.payslip computes. Base legal: Código del Trabajo —
    décimo tercero art. 111 (1/12), décimo cuarto art. 113 (SBU/360 ×
    días), fondos de reserva arts. 195-197 (8,33% desde el mes 13; solo
    saldo en modo 'acumulado' — ver fondos_reserva_amount).
    """
    days_worked = min(max(float(days_worked), 0.0), 30.0)
    total_income = float(wage) + float(extra_income)
    decimo_tercero = round(total_income / 12.0, 2)
    decimo_cuarto = round(float(sbu) / 360.0 * days_worked, 2)
    fondos = fondos_reserva_amount(total_income, months_of_service,
                                   reserve_mode, pending_months,
                                   rate=fondos_rate,
                                   eligibility_months=fondos_eligibility_months)
    iess = iess_amounts(total_income,
                        personal_rate=personal_rate, patronal_rate=patronal_rate)
    warnings = list(iess["warnings"])
    if months_of_service is None:
        warnings.append(
            "fondos de reserva no calculados: se requiere el tiempo de "
            "servicio (>=13 meses de servicios continuos, CT art. 197)")
    net = round(total_income + decimo_tercero + decimo_cuarto + fondos
                - iess["personal"] - float(income_tax) - float(advances), 2)
    return {"wage": round(float(wage), 2), "extra_income": round(float(extra_income), 2),
            "days_worked": days_worked, "total_income": round(total_income, 2),
            "decimo_tercero": decimo_tercero, "decimo_cuarto": decimo_cuarto,
            "fondos_reserva": fondos,
            "fondos_reserva_rate": FONDOS_RESERVA_RATE,
            "fondos_reserva_mode": reserve_mode,
            "months_of_service": months_of_service,
            "iess_personal": iess["personal"],
            "iess_patronal": iess["patronal"],
            "income_tax": round(float(income_tax), 2),
            "advances": round(float(advances), 2),
            "net": net, "warnings": warnings}


def estimate_lines_total(lines):
    """Pre-flight total of [{quantity, unit_price}] without Odoo compute."""
    total = 0.0
    for line in lines or []:
        qty = float(line.get("quantity", 1) or 1)
        price = float(line.get("unit_price", 0) or 0)
        total += qty * price
    return round(total, 2)
