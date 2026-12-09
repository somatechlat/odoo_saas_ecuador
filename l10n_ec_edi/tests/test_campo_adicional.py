# -*- coding: utf-8 -*-
"""
campoAdicional sin marcado HTML — regresión detectada en la campaña V-1
(celcer, 2026-12-09):

* ``move.narration`` es fields.Html (``Markup``): ``t-out`` NO lo escapa y
  los ``<p>`` se colaban como ELEMENTOS XML dentro de ``<campoAdicional>``,
  cuyo XSD exige simpleType sin hijos — el SRI rechazó la nota de crédito
  con "35: ARCHIVO NO CUMPLE ESTRUCTURA XML" (cvc-complex-type.2.2);
* el export aporta ``narration_text`` (plano, colapsado, ≤300) y los
  templates lo consumen: el XML jamás debe llevar marcado dentro de
  ``campoAdicional``.
"""
import re

from odoo.tests import common, tagged


@tagged("post_install", "-at_install", "l10n_ec")
class TestCampoAdicionalPlain(common.TransactionCase):
    """XML firmable: campoAdicional = texto plano siempre."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.ecuador = cls.env.ref("base.ec")
        cls.company = cls.env.company
        cls.company.write({"l10n_ec_sri_environment": "test"})
        A = cls.env["account.account"]
        cls.account_income = A.create(
            {"name": "CA Income", "code": "CAINC",
             "account_type": "income", "company_ids": [(6, 0, [cls.company.id])]}
        )
        cls.account_receivable = A.create(
            {"name": "CA Receivable", "code": "CAREC",
             "account_type": "asset_receivable",
             "company_ids": [(6, 0, [cls.company.id])]}
        )
        cls.account_payable = A.create(
            {"name": "CA Payable", "code": "CAPAY",
             "account_type": "liability_payable",
             "company_ids": [(6, 0, [cls.company.id])]}
        )
        cls.tax_group = cls.env["account.tax.group"].create(
            {"name": "CA IVA", "company_id": cls.company.id, "country_id": cls.ecuador.id}
        )
        cls.tax_iva = cls.env["account.tax"].create(
            {"name": "CA IVA 15", "amount": 15.0, "amount_type": "percent",
             "type_tax_use": "sale", "company_id": cls.company.id,
             "tax_group_id": cls.tax_group.id}
        )
        cls.journal = cls.env["account.journal"].create(
            {"name": "CA Sales", "code": "CASAL", "type": "sale",
             "company_id": cls.company.id, "l10n_latam_use_documents": True}
        )
        cls.partner = cls.env["res.partner"].create(
            {"name": "Cliente Campo Adicional", "vat": "1710888882001",
             "country_id": cls.ecuador.id, "l10n_ec_identifier_type": "ruc",
             "property_account_receivable_id": cls.account_receivable.id,
             "property_account_payable_id": cls.account_payable.id}
        )

    def _invoice(self, narration):
        from datetime import date

        inv = (
            self.env["account.move"]
            .with_company(self.company)
            .create(
                {
                    "move_type": "out_invoice",
                    "partner_id": self.partner.id,
                    "invoice_date": date.today(),
                    "journal_id": self.journal.id,
                    "narration": narration,
                    "invoice_line_ids": [
                        (0, 0, {
                            "name": "Linea CA",
                            "quantity": 1,
                            "price_unit": 100.0,
                            "account_id": self.account_income.id,
                            "tax_ids": [(6, 0, [self.tax_iva.id])],
                        })
                    ],
                }
            )
        )
        inv._generate_access_key()
        return inv

    def test_01_narration_html_flattened_in_xml(self):
        """<p>/<b> de narration NUNCA aparecen como elementos XML."""
        inv = self._invoice(
            "<p>Anulacion <b>campana</b> V-1 & pruebas celcer</p>"
        )
        xml = self.env["account.edi.format"]._export_l10n_ec_edi(inv)
        m = re.search(r'<campoAdicional nombre="Notas"[^>]*>(.*?)</campoAdicional>', xml, re.S)
        self.assertTrue(m, "falta campoAdicional Notas")
        self.assertNotIn("<", m.group(1), "campoAdicional con elementos hijos")
        self.assertIn("Anulacion campana V-1", m.group(1))
        self.assertIn("&", xml, "el & debe quedar escapado en el XML")

    def test_02_no_markup_in_info_adicional(self):
        """Ningún tag dentro de <infoAdicional> salvo campoAdicional."""
        inv = self._invoice("<p>Nota con <i>formato</i></p>")
        xml = self.env["account.edi.format"]._export_l10n_ec_edi(inv)
        block = re.search(r"<infoAdicional>(.*?)</infoAdicional>", xml, re.S)
        self.assertTrue(block)
        inner = re.sub(r"</?campoAdicional[^>]*>", "", block.group(1))
        self.assertNotRegex(inner.strip(), r"<", "marcado residual en infoAdicional")

    def test_03_values_expose_plain_text(self):
        """narration_text del export es texto plano colapsado (≤300)."""
        inv = self._invoice("<p>  Muchas   lineas<br/>separadas  </p>")
        vals = self.env["account.edi.format"]._get_l10n_ec_edi_values(inv)
        self.assertNotIn("<", vals["narration_text"])
        self.assertLessEqual(len(vals["narration_text"]), 300)
        self.assertRegex(vals["narration_text"], r"^Muchas lineas ?separadas$")
