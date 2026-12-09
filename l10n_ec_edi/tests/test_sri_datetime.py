# -*- coding: utf-8 -*-
"""
Normalización de fechas del SRI — regresión detectada en la campaña V-1
(celcer, 2026-12-09):

* zeep devuelve ``fechaAutorizacion`` como datetime CON tz (-05:00) y el
  ``action_check_sri`` real lanza ``ValueError: Datetime field expects a
  naive datetime`` — el sincronismo de autorización estaba roto en vivo;
* ``normalize_sri_datetime`` convierte a UTC naive (convención Odoo) y deja
  pasar sin tocar lo que no es ``datetime`` (nunca inventa);
* la hora local de autorización se conserva al renderizar (tz del usuario).
"""
import datetime

from odoo.tests import common, tagged

from odoo.addons.l10n_ec_edi.models.sri_service import normalize_sri_datetime


@tagged("post_install", "-at_install", "l10n_ec")
class TestSriDatetimeNormalization(common.TransactionCase):
    """Fechas del SRI -> fields.Datetime de Odoo sin ValueError."""

    def test_01_aware_becomes_naive_utc(self):
        """-05:00 -> UTC naive (la hora local se recupera por tz usuario)."""
        aware = datetime.datetime(
            2026, 12, 9, 12, 23, 46, tzinfo=datetime.timezone(datetime.timedelta(hours=-5))
        )
        out = normalize_sri_datetime(aware)
        self.assertIsNone(out.tzinfo, "debe ser naive para Odoo")
        self.assertEqual(out, datetime.datetime(2026, 12, 9, 17, 23, 46))

    def test_02_naive_untouched(self):
        naive = datetime.datetime(2026, 12, 9, 12, 23, 46)
        self.assertEqual(normalize_sri_datetime(naive), naive)

    def test_03_none_and_non_datetime_pass_through(self):
        self.assertIsNone(normalize_sri_datetime(None))
        self.assertEqual(normalize_sri_datetime("2026-12-09"), "2026-12-09")
        self.assertEqual(normalize_sri_datetime(123), 123)

    def test_04_datetime_value_accepted_by_fields(self):
        """El resultado pasa fields.Datetime.to_datetime — el MISMO método
        que lanzó ValueError con tz-aware en vivo (l10n_ec_authorization_date).
        Los valores crudos con tz deben seguir siendo rechazados."""
        from odoo.fields import Datetime as OdooDatetime

        aware = datetime.datetime(
            2026, 12, 9, 12, 23, 46, tzinfo=datetime.timezone(datetime.timedelta(hours=-5))
        )
        normalized = normalize_sri_datetime(aware)
        self.assertEqual(
            OdooDatetime.to_datetime(normalized),
            datetime.datetime(2026, 12, 9, 17, 23, 46),
        )
        with self.assertRaises(ValueError):
            OdooDatetime.to_datetime(aware)
