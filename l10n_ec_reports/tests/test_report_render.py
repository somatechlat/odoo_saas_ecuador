# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

"""Odoo-side render smoke tests (P1 and P7).

The pure-python contracts live in ``tests/test_audit_fixes.py`` (standalone,
no Odoo runtime).  These TransactionCase tests verify that the QWeb
templates really RENDER against the ORM:

* P1: ``report_form_sections_body`` used to crash because ``data`` was
  never set - every form report must render through the wizard;
* P7: the Libro de Socios / Libro de Actas printable reports must render
  the real fields of their records.
"""

from odoo.tests import TransactionCase


class TestFormReportRender(TransactionCase):
    def _render(self, report_name, records):
        html, _fmt = self.env["ir.actions.report"]._render_qweb_html(
            report_name, records.ids
        )
        return html.decode("utf-8") if isinstance(html, bytes) else str(html)

    def _wizard(self, form):
        return self.env["l10n_ec.form.wizard"].create({
            "form": form,
            "date_from": "2026-01-01",
            "date_to": "2026-12-31",
        })

    def test_form_101_sections_body_renders(self):
        # P1 regression: before the fix the render crashed on the undefined
        # `data` variable inside report_form_sections_body.
        html = self._render(
            "l10n_ec_reports.report_form_101", self._wizard("101"))
        self.assertIn("TOTAL INGRESOS", html)
        self.assertIn("6999", html)   # casillero of TOTAL INGRESOS

    def test_form_102_sections_body_renders(self):
        html = self._render(
            "l10n_ec_reports.report_form_102", self._wizard("102"))
        self.assertIn("BASE IMPONIBLE GRAVADA", html)
        self.assertIn("832", html)    # casillero of BASE IMPONIBLE GRAVADA

    def test_form_103_rows_body_renders(self):
        # report_form_rows_body path (rows-based form)
        html = self._render(
            "l10n_ec_reports.report_form_103", self._wizard("103"))
        self.assertIn("Retenciones", html)

    def test_form_104_sections_body_renders(self):
        html = self._render(
            "l10n_ec_reports.report_form_104", self._wizard("104"))
        self.assertTrue(html.strip())


class TestSociosActasRender(TransactionCase):
    def _render(self, report_name, records):
        html, _fmt = self.env["ir.actions.report"]._render_qweb_html(
            report_name, records.ids
        )
        return html.decode("utf-8") if isinstance(html, bytes) else str(html)

    def test_partner_share_report_renders(self):
        partner = self.env["res.partner"].create({"name": "Socio Prueba"})
        share = self.env["l10n_ec.partner.share"].create({
            "partner_id": partner.id,
            "date": "2026-03-01",
            "share_type": "cuota",
            "share_count": 10.0,
            "nominal_value": 25.0,
            "operation": "emision",
        })
        html = self._render("l10n_ec_reports.report_partner_share", share)
        self.assertIn("Libro de Socios", html)
        self.assertIn("Socio Prueba", html)
        self.assertIn("250", html)  # total_value = 10 x 25

    def test_assembly_minute_report_renders(self):
        minute = self.env["l10n_ec.assembly.minute"].create({
            "date": "2026-03-01",
            "assembly_type": "junta_general",
            "place": "Quito",
            "president": "Juan Presidente",
            "secretary": "Maria Secretaria",
            "attendees": "Juan Presidente\nMaria Secretaria",
            "agreements": "Aprobar estados financieros 2025.",
        })
        html = self._render("l10n_ec_reports.report_assembly_minute", minute)
        self.assertIn("Libro de Actas", html)
        self.assertIn("Junta General de Accionistas", html)
        self.assertIn("Aprobar estados financieros 2025.", html)
        self.assertIn("Maria Secretaria", html)
