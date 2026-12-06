# -*- coding: utf-8 -*-
"""Pruebas Odoo del módulo l10n_ec_lopdp (LOPDP, R.O. 459 de 26-V-2021).

Cobertura:
* Consentimiento (arts. 8-9): creación con sello de otorgamiento, ciclo
  otorgar → revocar → re-otorgar, evidencia obligatoria, validación de fechas
  y de IP de origen.
* Derechos ARCO (arts. 15-18): plazo de respuesta de 15 días (art. 32),
  ciclo borrador → en curso → atendida/rechazada y respuesta fundada.
* Retención (arts. 45-46): última actividad + 7 años, parametrizable.

La aritmética pura está en ``lopdp_logic.py`` y se prueba standalone en
``tests/unit/test_lopdp_standalone.py``; aquí se verifica el cableado Odoo.
"""
import datetime
import unittest

from odoo.tests import common, tagged
from odoo.exceptions import ValidationError

from .. import lopdp_logic

D = datetime.datetime


@tagged("post_install", "-at_install")
class TestLopdp(common.TransactionCase):

    @classmethod
    def setUpClass(cls):
        super(TestLopdp, cls).setUpClass()
        cls.partner = cls.env["res.partner"].create(
            {"name": "Titular LOPDP", "country_id": cls.env.ref("base.ec").id}
        )

    # =================================================================
    # Consentimiento (arts. 8-9)
    # =================================================================
    def _create_consent(self, **extra):
        vals = {
            "partner_id": self.partner.id,
            "purpose": "marketing",
            "granted": True,
            "evidence": "Formulario web de la tienda, aceptación de términos.",
            "ip_address": "192.168.10.25",
        }
        vals.update(extra)
        return self.env["lopdp.consent"].create(vals)

    def test_consent_create_granted_stamps_date(self):
        """Un consentimiento vigente nace con fecha de otorgamiento."""
        consent = self._create_consent()
        self.assertTrue(consent.name)
        self.assertTrue(consent.granted)
        self.assertTrue(consent.granted_date)
        self.assertFalse(consent.revoked_date)

    def test_consent_lifecycle_grant_revoke_regrant(self):
        """Ciclo otorgar → revocar → re-otorgar (art. 8: revocable)."""
        consent = self._create_consent(granted=False, evidence="Denegado por escrito.")
        self.assertEqual(self.partner.lopdp_consent_status, "revoked")

        consent.action_grant()
        first_grant = consent.granted_date
        self.assertTrue(consent.granted)
        self.assertTrue(first_grant)
        self.assertFalse(consent.revoked_date)
        self.assertEqual(self.partner.lopdp_consent_status, "granted")

        # Re-otorgar siendo vigente: idempotente, conserva la evidencia.
        consent.action_grant()
        self.assertEqual(consent.granted_date, first_grant)

        consent.action_revoke()
        self.assertFalse(consent.granted)
        self.assertEqual(consent.granted_date, first_grant)
        self.assertTrue(consent.revoked_date)
        self.assertEqual(self.partner.lopdp_consent_status, "revoked")

        # Revocar dos veces: idempotente.
        revoked_at = consent.revoked_date
        consent.action_revoke()
        self.assertEqual(consent.revoked_date, revoked_at)

        # Re-otorgar tras revocar: nuevo consentimiento, nueva fecha.
        consent.action_grant()
        self.assertTrue(consent.granted)
        self.assertFalse(consent.revoked_date)
        self.assertTrue(consent.granted_date >= first_grant)
        self.assertEqual(self.partner.lopdp_consent_status, "granted")

    def test_consent_status_derivation(self):
        """Estado del titular: none / granted / revoked."""
        self.assertEqual(self.partner.lopdp_consent_status, "none")

        revoked = self._create_consent(purpose="analytics", granted=False)
        self.assertEqual(self.partner.lopdp_consent_status, "revoked")
        revoked.action_grant()
        self.assertEqual(self.partner.lopdp_consent_status, "granted")

        active = self._create_consent(purpose="third_party")
        revoked.action_revoke()
        # Sigue 'granted': queda un consentimiento vigente.
        self.assertEqual(self.partner.lopdp_consent_status, "granted")
        active.action_revoke()
        self.assertEqual(self.partner.lopdp_consent_status, "revoked")

    def test_consent_granted_requires_evidence(self):
        """Art. 9: el responsable debe poder demostrar el consentimiento."""
        with self.assertRaises(ValidationError):
            self._create_consent(evidence="  ")

    def test_consent_cannot_clear_flag_without_revocation(self):
        """Un consentimiento otorgado solo queda sin efecto por revocatoria."""
        consent = self._create_consent()
        with self.assertRaises(ValidationError):
            consent.write({"granted": False})
        consent.action_revoke()
        self.assertFalse(consent.granted)

    def test_consent_revocation_before_grant_invalid(self):
        with self.assertRaises(ValidationError):
            self._create_consent(
                granted=True,
                granted_date=D(2026, 6, 1, 10, 0, 0),
                revoked_date=D(2026, 5, 1, 10, 0, 0),
            )

    def test_consent_invalid_ip_rejected(self):
        with self.assertRaises(ValidationError):
            self._create_consent(ip_address="999.1.2.3")

    # =================================================================
    # Derechos ARCO (arts. 15-18) y plazo (art. 32)
    # =================================================================
    def _create_request(self, **extra):
        vals = {
            "partner_id": self.partner.id,
            "request_type": "access",
            "requested_date": D(2026, 6, 1, 12, 0, 0),
        }
        vals.update(extra)
        return self.env["lopdp.data.request"].create(vals)

    def test_arco_deadline_15_days(self):
        """Art. 32: 15 días desde la recepción."""
        request = self._create_request()
        self.assertEqual(
            request.deadline, D(2026, 6, 16, 12, 0, 0),
            "el plazo de respuesta es de 15 días desde la recepción (art. 32)",
        )

    def test_arco_lifecycle_complete(self):
        request = self._create_request()
        self.assertEqual(request.status, "draft")
        with self.assertRaises(ValidationError):
            request.action_complete()

        request.action_start()
        self.assertEqual(request.status, "in_progress")
        request.write({"response": "Copia de los datos entregada al titular."})
        request.action_complete()
        self.assertEqual(request.status, "completed")
        self.assertTrue(request.response_date)
        self.assertEqual(
            lopdp_logic.arco_deadline(request.requested_date), request.deadline
        )

        # Estado final: no se re-cierra ni se reinicia sin reabrir.
        with self.assertRaises(ValidationError):
            request.action_start()
        request.action_reset()
        self.assertEqual(request.status, "draft")
        self.assertFalse(request.response_date)

    def test_arco_reject_requires_founded_response(self):
        request = self._create_request(request_type="opposition")
        request.action_start()
        with self.assertRaises(ValidationError):
            request.action_reject()
        request.write({"response": "Negativa fundada: dato exigido por ley."})
        request.action_reject()
        self.assertEqual(request.status, "rejected")
        self.assertTrue(request.response_date)

    def test_arco_response_before_reception_invalid(self):
        with self.assertRaises(ValidationError):
            self._create_request(response_date=D(2026, 5, 1, 0, 0, 0))

    def test_arco_request_types_and_deadline_semantics(self):
        """Cada derecho ARCO (arts. 15-18) comparte el plazo del art. 32."""
        for request_type in lopdp_logic.ARCO_REQUEST_TYPES:
            request = self._create_request(
                request_type=request_type,
                requested_date=D(2026, 1, 1, 0, 0, 0),
            )
            self.assertEqual(request.deadline, D(2026, 1, 16, 0, 0, 0))

    # =================================================================
    # Retención (arts. 45-46)
    # =================================================================
    def test_retention_date_last_activity_plus_7_years(self):
        """Última actividad + 7 años por defecto."""
        self._create_consent(granted_date=D(2030, 1, 15, 8, 30, 0))
        self.env.flush_all()
        self.assertEqual(
            self.partner.lopdp_data_retention_date,
            datetime.date(2037, 1, 15),
            "retención = última actividad + 7 años (arts. 45-46)",
        )

    def test_retention_date_revocation_is_last_activity(self):
        """La revocatoria es actividad posterior: mueve la retención."""
        consent = self._create_consent(granted_date=D(2020, 1, 1, 8, 30, 0))
        consent.action_revoke()
        self.env.flush_all()
        self.assertEqual(
            self.partner.lopdp_data_retention_date,
            lopdp_logic.data_retention_date(consent.revoked_date).date(),
        )

    def test_retention_date_param_override(self):
        """La política de retención es configurable (lopdp.retention_years)."""
        self._create_consent(granted_date=D(2030, 1, 15, 8, 30, 0))
        self.env["ir.config_parameter"].sudo().set_param("lopdp.retention_years", 3)
        self.partner.invalidate_recordset()
        self.assertEqual(self.partner.lopdp_data_retention_date, datetime.date(2033, 1, 15))

    def test_retention_date_no_records_uses_partner_activity(self):
        self.partner.invalidate_recordset()
        self.assertEqual(
            self.partner.lopdp_data_retention_date,
            lopdp_logic.data_retention_date(self.partner.write_date).date(),
        )

    def test_retention_years_parameter_is_the_law_default(self):
        """El dato semilla de la política es el plazo legal: 7 años."""
        param = self.env["ir.config_parameter"].sudo().get_param("lopdp.retention_years")
        self.assertEqual(int(param), lopdp_logic.LOPDP_RETENTION_YEARS)
        self.assertEqual(lopdp_logic.LOPDP_RETENTION_YEARS, 7)


if __name__ == "__main__":
    unittest.main()
