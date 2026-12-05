# -*- coding: utf-8 -*-
"""
Guarda de fecha de emisión vs calendario ecuatoriano (evidencia en vivo,
celcer.sri.gob.ec, 2026-12-04):

El SRI rechaza en recepción con error 65 (FECHA EMISIÓN EXTEMPORANEA) si la
fecha de emisión es futura para su servidor o está fuera de la tolerancia de
129600 minutos (90 días).  El calendario de referencia es America/Guayaquil:
con el día UTC ya avanzado (después de las 19:00 EC) ``fields.Date.today()``
produce exactamente ese rechazo.

* fecha futura para Ecuador → ``ValidationError`` (antes de consumir
  secuencial);
* fecha con más de 90 días → ``ValidationError``;
* hoy en Ecuador → genera la clave de 49 dígitos.
"""
import datetime
from zoneinfo import ZoneInfo

from odoo.exceptions import ValidationError
from odoo.tests import common, tagged


def _ec_today():
    return datetime.datetime.now(ZoneInfo("America/Guayaquil")).date()


@tagged("post_install", "-at_install")
class TestAccessKeyDateGuard(common.TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.company.write(
            {
                "country_id": cls.env.ref("base.ec").id,
                "vat": "1793125212001",
                "l10n_ec_establishment": "001",
                "l10n_ec_emission_point": "001",
            }
        )
        cls.journal = (
            cls.env["account.journal"].search(
                [("type", "=", "sale"), ("company_id", "=", cls.company.id)],
                limit=1,
            )
            or cls.env["account.journal"].create(
                {"name": "Ventas EC", "type": "sale", "code": "VGEC"}
            )
        )

    def _make_move(self, invoice_date):
        return self.env["account.move"].create(
            {
                "move_type": "out_invoice",
                "company_id": self.company.id,
                "journal_id": self.journal.id,
                "invoice_date": invoice_date,
            }
        )

    def test_future_date_rejected(self):
        move = self._make_move(_ec_today() + datetime.timedelta(days=1))
        with self.assertRaises(ValidationError):
            move._generate_access_key()
        self.assertFalse(move.l10n_ec_sri_access_key)

    def test_date_beyond_sri_tolerance_rejected(self):
        move = self._make_move(_ec_today() - datetime.timedelta(days=91))
        with self.assertRaises(ValidationError):
            move._generate_access_key()
        self.assertFalse(move.l10n_ec_sri_access_key)

    def test_ecuador_today_generates_access_key(self):
        move = self._make_move(_ec_today())
        move._generate_access_key()
        key = move.l10n_ec_sri_access_key
        self.assertEqual(len(key), 49)
        self.assertTrue(key.isdigit())
        # Los primeros 8 dígitos son ddMMaaaa de la fecha de emisión.
        self.assertTrue(key.startswith(move.invoice_date.strftime("%d%m%Y")))
