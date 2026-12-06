# -*- coding: utf-8 -*-
"""
Unit Tests: RIDE reports (static checks, no Odoo runtime)
=========================================================

Run directly:
    python3 tests/unit/test_ride_reports.py

The SRI (RDE Anexo 3) requires a printable "Representación Impresa del
Documento Electrónico" for every electronic document.  These tests pin
the static contract of the RIDE QWeb reports without an Odoo runtime:

* the QWeb templates exist with the expected entry points and the legal
  footer "Representación impresa del comprobante electrónico"
* ir.actions.report records wire them to account.move (codDoc 01/03/04/05)
  and account.retention (codDoc 07)
* the report files are registered in the l10n_ec_edi manifest (otherwise
  they silently never load)
* both RIDEs show the SRI identity block: clave de acceso, número de
  autorización, RUC and the document totals
"""
import ast
import os
import unittest
import xml.dom.minidom

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

EDI_REPORTS = {
    "invoice": "l10n_ec_edi/report/ride_invoice_report.xml",
    "retention": "l10n_ec_edi/report/ride_retention_report.xml",
}
ACTIONS_FILE = "l10n_ec_edi/report/ride_actions.xml"

FOOTER = "Representación impresa del comprobante electrónico"

# report xml file -> (document template id, entry point template id)
EXPECTED_TEMPLATES = {
    "invoice": ("report_ride_invoice_document", "report_ride_invoice"),
    "retention": ("report_ride_retention_document", "report_ride_retention"),
}

# ir.actions.report xml id -> (model, report_name)
EXPECTED_ACTIONS = {
    "action_ride_invoice": ("account.move", "l10n_ec_edi.report_ride_invoice"),
    "action_ride_retention": ("account.retention", "l10n_ec_edi.report_ride_retention"),
}

# Every RIDE must show these SRI identity/total labels.
REQUIRED_LABELS = (
    "CLAVE DE ACCESO",
    "NÚMERO DE AUTORIZACIÓN",
    "RUC:",
    FOOTER,
)


def _rel(relpath):
    return os.path.join(_REPO_ROOT, relpath)


def _parse(relpath):
    return xml.dom.minidom.parse(_rel(relpath))


def _manifest(module):
    path = os.path.join(_REPO_ROOT, module, "__manifest__.py")
    with open(path, encoding="utf-8") as handle:
        return ast.literal_eval(handle.read())


def _template_nodes(dom, template_id):
    return [
        node for node in dom.getElementsByTagName("template")
        if node.getAttribute("id") == template_id
    ]


def _record_by_id(dom, record_id):
    return [
        node for node in dom.getElementsByTagName("record")
        if node.getAttribute("id") == record_id
    ]


class TestRideFilesRegistered(unittest.TestCase):
    def test_report_files_exist_and_are_well_formed(self):
        for relpath in list(EDI_REPORTS.values()) + [ACTIONS_FILE]:
            self.assertTrue(os.path.isfile(_rel(relpath)), "missing %s" % relpath)
            _parse(relpath)  # raises on malformed XML

    def test_report_files_listed_in_edi_manifest(self):
        data = set(_manifest("l10n_ec_edi")["data"])
        for relpath in list(EDI_REPORTS.values()) + [ACTIONS_FILE]:
            self.assertIn(
                relpath.replace("l10n_ec_edi/", "", 1),
                data,
                "l10n_ec_edi manifest must load %s" % relpath,
            )


class TestRideTemplates(unittest.TestCase):
    def test_expected_templates_exist(self):
        for key, (doc_id, entry_id) in EXPECTED_TEMPLATES.items():
            dom = _parse(EDI_REPORTS[key])
            self.assertTrue(_template_nodes(dom, doc_id), "missing %s" % doc_id)
            self.assertTrue(_template_nodes(dom, entry_id), "missing %s" % entry_id)

    def test_entry_point_calls_html_container(self):
        for key, (_doc_id, entry_id) in EXPECTED_TEMPLATES.items():
            dom = _parse(EDI_REPORTS[key])
            node = _template_nodes(dom, entry_id)[0]
            self.assertIn(
                "web.html_container",
                node.toxml(),
                "%s must wrap the body in web.html_container" % entry_id,
            )

    def test_ride_has_legal_footer_and_identity_labels(self):
        for key, relpath in EDI_REPORTS.items():
            with open(_rel(relpath), encoding="utf-8") as handle:
                content = handle.read()
            for label in REQUIRED_LABELS:
                self.assertIn(
                    label, content, "%s must show %r" % (relpath, label)
                )

    def test_ride_shows_totals_and_taxes(self):
        with open(_rel(EDI_REPORTS["invoice"]), encoding="utf-8") as handle:
            content = handle.read()
        for label in (
            "FACTURA",
            "NOTA DE CRÉDITO",
            "NOTA DE DÉBITO",
            "LIQUIDACIÓN DE COMPRA",
            "TOTAL SIN IMPUESTOS",
            "IMPORTE TOTAL",
            "IVA",
            "ICE",
        ):
            self.assertIn(label, content, "invoice RIDE must show %r" % label)

    def test_retention_ride_shows_retention_breakdown(self):
        with open(_rel(EDI_REPORTS["retention"]), encoding="utf-8") as handle:
            content = handle.read()
        for label in (
            "COMPROBANTE DE RETENCIÓN",
            "SUJETO RETENIDO",
            "PERÍODO FISCAL",
            "DOCUMENTO SUSTENTO",
            "VALOR RETENIDO",
            "TOTAL RETENIDO",
        ):
            self.assertIn(label, content, "retention RIDE must show %r" % label)


class TestRideActions(unittest.TestCase):
    def _field_value(self, record, name):
        for field in record.getElementsByTagName("field"):
            if field.getAttribute("name") == name:
                return field
        return None

    def test_actions_wire_move_and_retention(self):
        dom = _parse(ACTIONS_FILE)
        for action_id, (model, report_name) in EXPECTED_ACTIONS.items():
            records = _record_by_id(dom, action_id)
            self.assertEqual(len(records), 1, action_id)
            record = records[0]
            self.assertEqual(record.getAttribute("model"), "ir.actions.report")

            model_field = self._field_value(record, "model")
            self.assertIsNotNone(model_field, action_id)
            self.assertEqual(model_field.firstChild.data.strip(), model)

            name_field = self._field_value(record, "report_name")
            self.assertIsNotNone(name_field, action_id)
            self.assertEqual(name_field.firstChild.data.strip(), report_name)

            binding = self._field_value(record, "binding_model_id")
            self.assertIsNotNone(
                binding, "%s must be bound to %s" % (action_id, model)
            )
            self.assertEqual(self._field_value(record, "report_type").firstChild.data.strip(), "qweb-pdf")

    def test_retention_binding_targets_account_retention(self):
        dom = _parse(ACTIONS_FILE)
        record = _record_by_id(dom, "action_ride_retention")[0]
        binding = self._field_value(record, "binding_model_id").toxml()
        self.assertIn("account.retention", binding)

    def test_retention_binding_reapplied_by_withholding(self):
        # l10n_ec_withholding owns account.retention and guarantees the
        # Print-menu binding regardless of install order.
        path = "l10n_ec_withholding/data/ride_retention_binding.xml"
        self.assertTrue(os.path.isfile(_rel(path)), "missing %s" % path)
        dom = _parse(path)
        records = _record_by_id(dom, "l10n_ec_edi.action_ride_retention")
        self.assertTrue(records, "%s must update the RIDE retention action" % path)
        self.assertIn("model_account_retention", records[0].toxml())


if __name__ == "__main__":
    unittest.main()
