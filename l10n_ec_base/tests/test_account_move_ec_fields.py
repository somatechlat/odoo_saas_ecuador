# -*- coding: utf-8 -*-
"""
Test Odoo de los campos SRI de account.move (auditoría item 9):

* ``l10n_ec_forma_pago`` con regla de valor por defecto: diario de caja
  ("efectivo") → catálogo 01; otro → catálogo 20; valor explícito se respeta;
* ``l10n_ec_supplier_authorization`` existente y escribible.
"""
from odoo.tests import common, tagged


@tagged("post_install", "-at_install")
class TestAccountMoveEcFields(common.TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Sin try_loading aquí: solo necesita diarios + el catálogo de
        # formas de pago (datos del módulo). El "clean slate" de
        # chart.template._load borraría los asientos existentes de la
        # empresa (chart_template.py:207-217) y revienta sobre asientos
        # conciliados cuando la DB ya tiene datos (ruta -u con demo).
        cls.company = cls.env.company
        Journal = cls.env["account.journal"]
        cls.cash_journal = Journal.search(
            [("type", "=", "cash"), ("company_id", "=", cls.company.id)],
            limit=1,
        ) or Journal.create({"name": "Caja EC", "type": "cash", "code": "CJEC"})
        cls.sale_journal = Journal.search(
            [("type", "=", "sale"), ("company_id", "=", cls.company.id)],
            limit=1,
        ) or Journal.create({"name": "Ventas EC", "type": "sale", "code": "VTEC"})
        cls.payment_01 = cls.env["l10n_ec.payment.method"].search(
            [("code", "=", "01")], limit=1
        )
        cls.payment_20 = cls.env["l10n_ec.payment.method"].search(
            [("code", "=", "20")], limit=1
        )

    def _make_move(self, journal, move_type="out_invoice", **extra):
        vals = {
            "move_type": move_type,
            "company_id": self.company.id,
            "journal_id": journal.id,
        }
        vals.update(extra)
        return self.env["account.move"].create(vals)

    def test_cash_journal_defaults_to_code_01(self):
        # Odoo sólo admite asientos tipo 'entry' en diarios de caja
        # (_check_journal_move_type): un movimiento de caja ES "efectivo" y
        # por eso recibe el código 01 del catálogo.
        move = self._make_move(self.cash_journal, move_type="entry")
        self.assertEqual(move.l10n_ec_forma_pago, self.payment_01)

    def test_other_journal_defaults_to_code_20(self):
        move = self._make_move(self.sale_journal)
        self.assertEqual(move.l10n_ec_forma_pago, self.payment_20)

    def test_explicit_value_is_respected(self):
        move = self._make_move(
            self.cash_journal,
            move_type="entry",
            l10n_ec_forma_pago=self.payment_20.id,
        )
        self.assertEqual(move.l10n_ec_forma_pago, self.payment_20)

    def test_supplier_authorization_is_free_char(self):
        move = self._make_move(self.sale_journal)
        move.l10n_ec_supplier_authorization = "2456789012"
        self.assertEqual(move.l10n_ec_supplier_authorization, "2456789012")
