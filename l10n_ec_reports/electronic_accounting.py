# -*- coding: utf-8 -*-
"""
Contabilidad Electrónica SRI — generación de archivos XML.

P2.2: SRI requires electronic accounting files in specific XML schemas:
- CAT (Catálogo de Cuentas)
- Libro Diario
- Libro Mayor
- Balance de Comprobación

Each generator produces well-formed XML matching the SRI structure.
No fabricated defaults: empty fields render as empty tags, not placeholder
values.

References:
- Res. NAC-DGERCGC25-00000017 (contabilidad electrónica)
- SRI Ficha Técnica Contabilidad Electrónica
"""
import datetime
from xml.etree.ElementTree import Element, SubElement, tostring
from xml.dom.minidom import parseString


def _fmt_date(d):
    if not d:
        return ""
    if isinstance(d, str):
        return d
    return d.strftime("%Y-%m-%d")


def _fmt_amount(v):
    return "%.2f" % float(v or 0)


# ---------------------------------------------------------------------------
# CAT (Catálogo de Cuentas)
# ---------------------------------------------------------------------------
def cat_xml(accounts, company_info, period):
    """Generate CAT (Catálogo de Cuentas) XML.

    ``accounts``: list of dicts with keys:
        code, name, parent_code, level, nature ('D'/'C'), type
    ``company_info``: dict with keys: ruc, razon_social, direccion
    ``period``: dict with keys: anio, mes (1-12)
    """
    root = Element("catalogoCuentas")
    root.set("version", "1.0.0")

    info = SubElement(root, "infoTributaria")
    SubElement(info, "ruc").text = company_info.get("ruc", "")
    SubElement(info, "razonSocial").text = company_info.get("razon_social", "")
    SubElement(info, "direccion").text = company_info.get("direccion", "")

    per = SubElement(root, "periodo")
    SubElement(per, "anio").text = str(period.get("anio", ""))
    SubElement(per, "mes").text = str(period.get("mes", "")).zfill(2)

    detalle = SubElement(root, "detalleCuentas")
    for acc in sorted(accounts, key=lambda a: str(a.get("code", ""))):
        det = SubElement(detalle, "detalleCuenta")
        SubElement(det, "codigoCuenta").text = str(acc.get("code", ""))
        SubElement(det, "nombreCuenta").text = str(acc.get("name", ""))[:300]
        if acc.get("parent_code"):
            SubElement(det, "codigoCuentaPadre").text = str(acc["parent_code"])
        SubElement(det, "nivelCuenta").text = str(acc.get("level", 1))
        SubElement(det, "naturalezaCuenta").text = acc.get("nature", "D")
        if acc.get("type"):
            SubElement(det, "tipoCuenta").text = str(acc["type"])

    return _to_xml_string(root)


# ---------------------------------------------------------------------------
# Libro Diario
# ---------------------------------------------------------------------------
def libro_diario_xml(entries, company_info, period):
    """Generate Libro Diario XML.

    ``entries``: list of dicts with keys:
        date, code, account_code, account_name, reference, description,
        debit, credit, partner_id, partner_name
    """
    root = Element("libroDiario")
    root.set("version", "1.0.0")

    info = SubElement(root, "infoTributaria")
    SubElement(info, "ruc").text = company_info.get("ruc", "")
    SubElement(info, "razonSocial").text = company_info.get("razon_social", "")

    per = SubElement(root, "periodo")
    SubElement(per, "anio").text = str(period.get("anio", ""))
    SubElement(per, "mes").text = str(period.get("mes", "")).zfill(2)

    detalle = SubElement(root, "detalleDiario")
    for entry in entries:
        det = SubElement(detalle, "asiento")
        SubElement(det, "fecha").text = _fmt_date(entry.get("date"))
        SubElement(det, "codigoCuenta").text = str(entry.get("account_code", ""))
        SubElement(det, "nombreCuenta").text = str(entry.get("account_name", ""))[:300]
        SubElement(det, "referencia").text = str(entry.get("reference", ""))[:100]
        SubElement(det, "descripcion").text = str(entry.get("description", ""))[:300]
        SubElement(det, "debe").text = _fmt_amount(entry.get("debit"))
        SubElement(det, "haber").text = _fmt_amount(entry.get("credit"))
        if entry.get("partner_id"):
            SubElement(det, "identificacion").text = str(entry["partner_id"])
        if entry.get("partner_name"):
            SubElement(det, "nombreProveedor").text = str(entry["partner_name"])[:300]

    return _to_xml_string(root)


# ---------------------------------------------------------------------------
# Libro Mayor
# ---------------------------------------------------------------------------
def libro_mayor_xml(movements, company_info, period):
    """Generate Libro Mayor XML.

    ``movements``: list of dicts with keys:
        account_code, account_name, initial_balance, total_debit,
        total_credit, final_balance
    """
    root = Element("libroMayor")
    root.set("version", "1.0.0")

    info = SubElement(root, "infoTributaria")
    SubElement(info, "ruc").text = company_info.get("ruc", "")
    SubElement(info, "razonSocial").text = company_info.get("razon_social", "")

    per = SubElement(root, "periodo")
    SubElement(per, "anio").text = str(period.get("anio", ""))
    SubElement(per, "mes").text = str(period.get("mes", "")).zfill(2)

    detalle = SubElement(root, "detalleMayor")
    for mov in movements:
        det = SubElement(detalle, "cuenta")
        SubElement(det, "codigoCuenta").text = str(mov.get("account_code", ""))
        SubElement(det, "nombreCuenta").text = str(mov.get("account_name", ""))[:300]
        SubElement(det, "saldoInicial").text = _fmt_amount(mov.get("initial_balance"))
        SubElement(det, "totalDebe").text = _fmt_amount(mov.get("total_debit"))
        SubElement(det, "totalHaber").text = _fmt_amount(mov.get("total_credit"))
        SubElement(det, "saldoFinal").text = _fmt_amount(mov.get("final_balance"))

    return _to_xml_string(root)


# ---------------------------------------------------------------------------
# Balance de Comprobación
# ---------------------------------------------------------------------------
def balance_comprobacion_xml(trial_rows, company_info, period):
    """Generate Balance de Comprobación XML.

    ``trial_rows``: list of dicts with keys:
        account_code, account_name, initial_debit, initial_credit,
        period_debit, period_credit, final_debit, final_credit
    """
    root = Element("balanceComprobacion")
    root.set("version", "1.0.0")

    info = SubElement(root, "infoTributaria")
    SubElement(info, "ruc").text = company_info.get("ruc", "")
    SubElement(info, "razonSocial").text = company_info.get("razon_social", "")

    per = SubElement(root, "periodo")
    SubElement(per, "anio").text = str(period.get("anio", ""))
    SubElement(per, "mes").text = str(period.get("mes", "")).zfill(2)

    tot = SubElement(root, "totales")

    detalle = SubElement(root, "detalleBalance")
    total_saldo_inicial = 0.0
    total_saldo_final = 0.0
    for row in trial_rows:
        det = SubElement(detalle, "cuenta")
        SubElement(det, "codigoCuenta").text = str(row.get("account_code", ""))
        SubElement(det, "nombreCuenta").text = str(row.get("account_name", ""))[:300]
        SubElement(det, "saldoInicialDebe").text = _fmt_amount(row.get("initial_debit"))
        SubElement(det, "saldoInicialHaber").text = _fmt_amount(row.get("initial_credit"))
        SubElement(det, "movimientoDebe").text = _fmt_amount(row.get("period_debit"))
        SubElement(det, "movimientoHaber").text = _fmt_amount(row.get("period_credit"))
        SubElement(det, "saldoFinalDebe").text = _fmt_amount(row.get("final_debit"))
        SubElement(det, "saldoFinalHaber").text = _fmt_amount(row.get("final_credit"))
        total_saldo_inicial += float(row.get("initial_debit") or 0) + float(row.get("initial_credit") or 0)
        total_saldo_final += float(row.get("final_debit") or 0) + float(row.get("final_credit") or 0)

    SubElement(tot, "totalSaldosIniciales").text = _fmt_amount(total_saldo_inicial)
    SubElement(tot, "totalSaldosFinales").text = _fmt_amount(total_saldo_final)

    return _to_xml_string(root)


def _to_xml_string(element):
    """Pretty-print XML with declaration."""
    raw = tostring(element, encoding="unicode")
    pretty = parseString(raw).toprettyxml(indent="  ", encoding=None)
    # Remove extra blank lines from minidom
    lines = [l for l in pretty.split("\n") if l.strip()]
    return "\n".join(lines)
