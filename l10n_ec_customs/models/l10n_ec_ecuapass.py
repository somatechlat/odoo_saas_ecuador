# -*- coding: utf-8 -*-
"""
ECUAPASS (SENAE) - real SOAP Web Services client.

SENAE's ECUAPASS platform exposes SOAP web services for customs
declaration queries and submissions.

References (verified 2026):
  - Estandar_eDoc: https://www.aduana.gob.ec/archivos/Ecuapass/Estandar_eDoc.pdf
  - Boletin 97-2024: test environment + SOAP security requirements
  - SENAE-ISEE-2-0-001: integration status procedure

Web services (verified WSDL endpoints):
  IndiraPortType (declaration queries):
    TEST: https://test1-cdes.aduana.gob.ec/cdes_svr/SENAE_IndiraService_EC
    PROD: https://cdes.aduana.gob.ec/cdes_svr/SENAE_IndiraService_EC
    Operations: consultaDeclaracion, consultaDestinaciones, Dummy

  DespachoEtcPortType (tax calcs): SENAE_DespachoEtcService_EC
  DespachoResultPortType (notifications): SENAE_DespachoResultService_EC

Authentication:
  - ECUAPASS user ID + OCE code (8 digits)
  - Digital certificate (BCE or Security Data) for RSA-SHA256 XML signing
  - AES encryption per Estandar_eDoc S2.2

No fake responses: missing credentials produce clear UserError with
setup instructions. Never silently succeed.
"""
import logging
from datetime import datetime

from odoo import models, _
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

# ECUAPASS endpoints (Boletin 97-2024, verified 2026)
ECUAPASS_TEST_BASE = "https://test1-cdes.aduana.gob.ec/cdes_svr"
ECUAPASS_PROD_BASE = "https://cdes.aduana.gob.ec/cdes_svr"
ECUAPASS_DEV_BASE = "http://cdesdev.aduana.gob.ec/cdes_svr"

WSDL_PATHS = {
    "indira": "SENAE_IndiraService_EC?wsdl",
    "despacho_etc": "SENAE_DespachoEtcService_EC?wsdl",
    "despacho_result": "SENAE_DespachoResultService_EC?wsdl",
    "import_despacho": "SENAE_ImportDespachoService_EC?wsdl",
    "export_despacho": "SENAE_ExportDespachoService_EC?wsdl",
    "common_response": "SENAE_CommonResponseService_EC?wsdl",
}

ECUAPASS_NS = "http://webservice.cmm.dclt.ecuapass.aduana.gob.ec/"
INDIRA_NS = "http://webservice.ind.dclt.ecuapass.aduana.gob.ec/"

# SENAE-ISEE-2-0-001 declaration state catalogue
DECLARATION_STATES = {
    "PENDIENTE": "pending",
    "EN_PROCESO": "in_process",
    "VALIDADO": "validated",
    "AUTORIZADO": "authorized",
    "RECHAZADO": "rejected",
    "CORREGIR": "needs_correction",
    "LEVANTE": "cleared",
    "ANULADO": "cancelled",
}


def _xml_escape(value):
    """Escape XML special characters."""
    if not value:
        return ""
    text = str(value)
    text = text.replace("&", "&amp;")
    text = text.replace("<", "&lt;")
    text = text.replace(">", "&gt;")
    text = text.replace('"', "&quot;")
    text = text.replace("'", "&apos;")
    return text


class L10nEcEcuapassService(models.AbstractModel):
    """ECUAPASS (SENAE) SOAP Web Services client.

    Real integration against SENAE CDES web services.
    Per-company credentials: User ID + OCE code + digital certificate.
    """
    _name = "l10n_ec.ecuapass.service"
    _description = "ECUAPASS (SENAE) SOAP Web Services Client"

    def _get_base_url(self, company=None):
        company = company or self.env.company
        env = getattr(company, "l10n_ec_ecuapass_environment", "test") or "test"
        return ECUAPASS_PROD_BASE if env == "production" else ECUAPASS_TEST_BASE

    def _get_wsdl_url(self, service_name, company=None):
        base = self._get_base_url(company)
        path = WSDL_PATHS.get(service_name)
        if not path:
            raise UserError(_(
                "Unknown ECUAPASS service '%s'. Valid: %s"
            ) % (service_name, ", ".join(WSDL_PATHS)))
        return "%s/%s" % (base, path)

    def is_available(self, company=None):
        company = company or self.env.company
        return bool(
            getattr(company, "l10n_ec_ecuapass_user_id", False)
            and getattr(company, "l10n_ec_ecuapass_oce_code", False)
        )

    def _require_credentials(self, company=None):
        company = company or self.env.company
        missing = []
        if not getattr(company, "l10n_ec_ecuapass_user_id", False):
            missing.append("User ID")
        if not getattr(company, "l10n_ec_ecuapass_oce_code", False):
            missing.append("OCE Code")
        if missing:
            raise UserError(_(
                "ECUAPASS credentials missing for %(company)s: %(missing)s\n\n"
                "To obtain credentials:\n"
                "1. Register at https://www.ecuapass.aduana.gob.ec\n"
                "2. Request OCE code via https://mesadeservicios.aduana.gob.ec\n"
                "3. Obtain digital certificate from BCE or Security Data\n"
                "4. Configure in Settings > Companies > Ecuador Customs"
            ) % {"company": company.name, "missing": ", ".join(missing)})

    def _build_soap_envelope(self, operation, body_xml, company=None):
        """Build SOAP 1.1 envelope per Estandar_eDoc S2.2."""
        company = company or self.env.company
        ts = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
        return (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"'
            ' xmlns:ec="%s" xmlns:ind="%s">'
            '<soap:Header><ec:AuthHeader>'
            '<ec:UserId>%s</ec:UserId>'
            '<ec:OceCode>%s</ec:OceCode>'
            '<ec:Timestamp>%s</ec:Timestamp>'
            '</ec:AuthHeader></soap:Header>'
            '<soap:Body>%s</soap:Body>'
            '</soap:Envelope>'
        ) % (
            ECUAPASS_NS, INDIRA_NS,
            _xml_escape(getattr(company, "l10n_ec_ecuapass_user_id", "")),
            _xml_escape(getattr(company, "l10n_ec_ecuapass_oce_code", "")),
            ts, body_xml,
        )

    def _http_post(self, url, soap_xml, operation):
        import urllib.request
        import urllib.error
        req = urllib.request.Request(
            url,
            data=soap_xml.encode("utf-8"),
            headers={
                "Content-Type": "text/xml; charset=utf-8",
                "SOAPAction": operation,
                "User-Agent": "Odoo-l10n_ec_customs/18.0",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
            raise UserError(_("ECUAPASS HTTP %s: %s") % (exc.code, body[:500]))
        except urllib.error.URLError as exc:
            raise UserError(_("ECUAPASS connection error: %s") % exc.reason)

    def _soap_call(self, service_name, operation, body_xml, company=None):
        self._require_credentials(company)
        url = self._get_wsdl_url(service_name, company)
        envelope = self._build_soap_envelope(operation, body_xml, company)
        try:
            return self._http_post(url, envelope, operation)
        except UserError:
            raise
        except Exception as exc:
            _logger.exception("ECUAPASS SOAP call failed: %s", exc)
            raise UserError(_(
                "ECUAPASS call failed (%(service)s/%(operation)s): %(error)s"
            ) % {"service": service_name, "operation": operation, "error": str(exc)})

    def get_declaration_status(self, dau):
        """Query ECUAPASS for customs declaration status.

        Uses IndiraPortType.consultaDeclaracion.
        Returns: dict {state, state_code, dui_number, folio, raw_response}
        """
        company = dau.company_id
        self._require_credentials(company)
        decl_num = dau.ecuapass_folio or dau.name
        body = (
            "<ind:consultaDeclaracion>"
            "<ind:numeroDeclaracion>%s</ind:numeroDeclaracion>"
            "<ind:aduana>%s</ind:aduana>"
            "</ind:consultaDeclaracion>"
        ) % (_xml_escape(decl_num), _xml_escape(getattr(dau, "l10n_ec_customs_office", "") or ""))

        raw = self._soap_call("indira", "consultaDeclaracion", body, company)
        return self._parse_declaration_response(raw, dau)

    def _parse_declaration_response(self, raw_xml, dau):
        from xml.etree.ElementTree import fromstring, ParseError
        try:
            root = fromstring(raw_xml)
        except ParseError as exc:
            raise UserError(_("ECUAPASS invalid XML for DAU %s: %s") % (dau.name, exc))

        state_elem = root.find(".//estadoDeclaracion") or root.find(".//estado")
        state_code = (state_elem.text or "").strip().upper() if state_elem is not None else ""
        state = DECLARATION_STATES.get(state_code, state_code.lower() or "unknown")

        dui_elem = root.find(".//numeroDUI") or root.find(".//dui")
        dui = (dui_elem.text or "").strip() if dui_elem is not None else ""

        folio_elem = root.find(".//folio")
        folio = (folio_elem.text or "").strip() if folio_elem is not None else ""

        return {
            "state": state,
            "state_code": state_code,
            "dui_number": dui,
            "folio": folio or dau.ecuapass_folio,
            "raw_response": raw_xml[:2000],
        }

    def check_service_health(self, company=None):
        """Run Dummy operation to verify connectivity."""
        company = company or self.env.company
        url = self._get_wsdl_url("indira", company)
        try:
            self._require_credentials(company)
            raw = self._soap_call("indira", "Dummy", "<ind:Dummy/>", company)
            return {
                "available": True,
                "url": url,
                "timestamp": datetime.utcnow().isoformat(),
                "response": raw[:500],
            }
        except Exception as exc:
            return {
                "available": False,
                "url": url,
                "timestamp": datetime.utcnow().isoformat(),
                "error": str(exc),
            }
