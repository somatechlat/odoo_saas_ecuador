# -*- coding: utf-8 -*-
"""
Unit Tests: LOPDP pure logic — standalone
==================================================

PURE PYTHON (stdlib ``unittest`` only) — no Odoo runtime required.  These
tests exercise the REAL pure-logic module of the LOPDP localization,
``l10n_ec_lopdp/lopdp_logic.py`` (loaded by path with ``importlib`` so the
Odoo package ``__init__`` is never imported), which is also the code executed
by the Odoo models.  They PIN the law arithmetic so any future change must
keep this contract.

Ley Orgánica de Protección de Datos Personales (LOPDP, R.O. 459 de
26-V-2021):

* Arts. 8-9 (consentimiento): ciclo otorgar → revocar, re-otorgar = nuevo
  consentimiento con nueva fecha; el otorgamiento vigente conserva su fecha
  (evidencia).
* Arts. 15-18 (derechos ARCO) + art. 32 (plazos): fecha de respuesta =
  recepción + 15 días; plazo interno solo puede ser más estricto (1..15).
* Arts. 45-46 (retención): retención = última actividad + 7 años
  (29-feb → 28-feb en año no bisiesto).

Run directly:
    python3 tests/unit/test_lopdp_standalone.py
or via pytest:
    python3 -m pytest tests/unit/test_lopdp_standalone.py
"""
import importlib.util
import os
import unittest
from collections import namedtuple
from datetime import date, datetime

# l10n_ec_lopdp/lopdp_logic.py — única fuente de la aritmética LOPDP.
_LOGIC_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "..", "..", "l10n_ec_lopdp", "lopdp_logic.py",
)
_SPEC = importlib.util.spec_from_file_location("l10n_ec_lopdp_logic", _LOGIC_PATH)
lopdp_logic = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(lopdp_logic)


class TestLopdpLawConstants(unittest.TestCase):
    """Los valores de la ley están fijos: 15 días (art. 32), 7 años (arts. 45-46)."""

    def test_arco_deadline_days_is_15(self):
        self.assertEqual(lopdp_logic.LOPDP_ARCO_DEADLINE_DAYS, 15)

    def test_retention_years_is_7(self):
        self.assertEqual(lopdp_logic.LOPDP_RETENTION_YEARS, 7)

    def test_consent_purposes_are_the_specific_purposes(self):
        self.assertEqual(
            lopdp_logic.CONSENT_PURPOSES,
            ("marketing", "analytics", "third_party", "employment", "other"),
        )

    def test_arco_request_types_are_the_four_rights(self):
        self.assertEqual(
            lopdp_logic.ARCO_REQUEST_TYPES,
            ("access", "rectification", "cancellation", "opposition"),
        )


class TestConsentLifecycle(unittest.TestCase):
    """Arts. 8-9: el consentimiento se otorga y puede revocarse."""

    NOW = datetime(2026, 6, 1, 12, 0, 0)
    LATER = datetime(2026, 7, 1, 9, 30, 0)
    INITIAL = {"granted": False, "granted_date": None, "revoked_date": None}

    def test_grant_from_initial(self):
        state = lopdp_logic.apply_consent_action(self.INITIAL, "grant", self.NOW)
        self.assertEqual(
            state,
            {"granted": True, "granted_date": self.NOW, "revoked_date": None},
        )

    def test_grant_is_idempotent_and_preserves_evidence_date(self):
        granted = lopdp_logic.apply_consent_action(self.INITIAL, "grant", self.NOW)
        again = lopdp_logic.apply_consent_action(granted, "grant", self.LATER)
        self.assertEqual(again["granted_date"], self.NOW,
                         "el consentimiento vigente conserva su fecha de "
                         "otorgamiento (evidencia, art. 9)")
        self.assertTrue(again["granted"])
        self.assertIsNone(again["revoked_date"])

    def test_grant_revoke(self):
        granted = lopdp_logic.apply_consent_action(self.INITIAL, "grant", self.NOW)
        revoked = lopdp_logic.apply_consent_action(granted, "revoke", self.LATER)
        self.assertEqual(
            revoked,
            {"granted": False, "granted_date": self.NOW, "revoked_date": self.LATER},
        )

    def test_revoke_keeps_grant_date_as_history(self):
        granted = lopdp_logic.apply_consent_action(self.INITIAL, "grant", self.NOW)
        revoked = lopdp_logic.apply_consent_action(granted, "revoke", self.LATER)
        self.assertEqual(revoked["granted_date"], self.NOW)

    def test_revoke_is_idempotent(self):
        granted = lopdp_logic.apply_consent_action(self.INITIAL, "grant", self.NOW)
        revoked = lopdp_logic.apply_consent_action(granted, "revoke", self.LATER)
        again = lopdp_logic.apply_consent_action(revoked, "revoke", self.NOW)
        self.assertEqual(again["revoked_date"], self.LATER,
                         "la segunda revocatoria conserva la fecha original")

    def test_revoke_never_granted_records_the_revocation(self):
        state = lopdp_logic.apply_consent_action(self.INITIAL, "revoke", self.NOW)
        self.assertEqual(
            state,
            {"granted": False, "granted_date": None, "revoked_date": self.NOW},
        )

    def test_regrant_after_revoke_is_a_new_consent(self):
        granted = lopdp_logic.apply_consent_action(self.INITIAL, "grant", self.NOW)
        revoked = lopdp_logic.apply_consent_action(granted, "revoke", self.LATER)
        regranted = lopdp_logic.apply_consent_action(revoked, "grant", self.LATER)
        self.assertEqual(
            regranted,
            {"granted": True, "granted_date": self.LATER, "revoked_date": None},
            "re-otorgar tras revocar es un consentimiento nuevo (fecha nueva)",
        )

    def test_unknown_action_rejected(self):
        with self.assertRaises(ValueError):
            lopdp_logic.apply_consent_action(self.INITIAL, "delete", self.NOW)


class TestArcoDeadline(unittest.TestCase):
    """Art. 32: respuesta en 15 días desde la recepción de la solicitud."""

    RECEIVED = datetime(2026, 6, 1, 12, 0, 0)

    def test_deadline_is_15_days_from_reception(self):
        self.assertEqual(
            lopdp_logic.arco_deadline(self.RECEIVED),
            datetime(2026, 6, 16, 12, 0, 0),
        )

    def test_deadline_works_with_dates_too(self):
        self.assertEqual(
            lopdp_logic.arco_deadline(date(2026, 6, 1)), date(2026, 6, 16)
        )

    def test_no_reception_no_deadline(self):
        self.assertIsNone(lopdp_logic.arco_deadline(None))

    def test_stricter_internal_sla_allowed(self):
        self.assertEqual(
            lopdp_logic.arco_deadline(self.RECEIVED, days=10),
            datetime(2026, 6, 11, 12, 0, 0),
        )

    def test_deadline_cannot_exceed_legal_maximum(self):
        for days in (0, -1, 16, 100):
            with self.assertRaises(ValueError, msg="days=%s" % days):
                lopdp_logic.arco_deadline(self.RECEIVED, days=days)

    def test_boundary_days_1_and_15(self):
        self.assertEqual(
            lopdp_logic.arco_deadline(self.RECEIVED, days=1),
            datetime(2026, 6, 2, 12, 0, 0),
        )
        self.assertEqual(
            lopdp_logic.arco_deadline(self.RECEIVED, days=15),
            datetime(2026, 6, 16, 12, 0, 0),
        )


class TestDataRetention(unittest.TestCase):
    """Arts. 45-46: retención = última actividad + 7 años."""

    LAST_ACTIVITY = datetime(2026, 6, 1, 8, 30, 0)

    def test_retention_is_last_activity_plus_7_years(self):
        self.assertEqual(
            lopdp_logic.data_retention_date(self.LAST_ACTIVITY),
            datetime(2033, 6, 1, 8, 30, 0),
        )

    def test_retention_preserves_date_type(self):
        self.assertEqual(
            lopdp_logic.data_retention_date(date(2026, 6, 1)), date(2033, 6, 1)
        )

    def test_no_activity_no_retention_date(self):
        self.assertIsNone(lopdp_logic.data_retention_date(None))

    def test_custom_retention_period(self):
        self.assertEqual(
            lopdp_logic.data_retention_date(date(2026, 6, 1), years=3),
            date(2029, 6, 1),
        )

    def test_negative_years_rejected(self):
        with self.assertRaises(ValueError):
            lopdp_logic.data_retention_date(self.LAST_ACTIVITY, years=-1)

    def test_leap_day_falls_back_to_end_of_february(self):
        """29-feb + años hacia un año no bisiesto → 28-feb."""
        self.assertEqual(
            lopdp_logic.data_retention_date(date(2024, 2, 29), years=7),
            date(2031, 2, 28),
        )

    def test_leap_day_kept_when_target_year_is_leap(self):
        self.assertEqual(
            lopdp_logic.data_retention_date(date(2024, 2, 29), years=4),
            date(2028, 2, 29),
        )


class TestConsentStatusDerivation(unittest.TestCase):
    """Estado del titular derivado de sus registros de consentimiento."""

    Consent = namedtuple("Consent", ["granted", "revoked_date"])
    T0 = datetime(2026, 6, 1, 12, 0, 0)
    T1 = datetime(2026, 7, 1, 12, 0, 0)

    def test_no_records_is_none(self):
        self.assertEqual(lopdp_logic.consent_status([]), "none")

    def test_single_effective_consent_is_granted(self):
        self.assertEqual(lopdp_logic.consent_status([(True, None)]), "granted")

    def test_revoked_consent_is_revoked(self):
        self.assertEqual(
            lopdp_logic.consent_status([(True, self.T1)]), "revoked"
        )

    def test_denied_consent_is_revoked(self):
        self.assertEqual(lopdp_logic.consent_status([(False, None)]), "revoked")

    def test_mixed_purposes_effective_consent_wins(self):
        self.assertEqual(
            lopdp_logic.consent_status([(True, self.T1), (True, None), (False, None)]),
            "granted",
            "basta un consentimiento vigente en alguna finalidad",
        )

    def test_all_revoked_is_revoked(self):
        self.assertEqual(
            lopdp_logic.consent_status([(True, self.T0), (False, self.T1)]),
            "revoked",
        )

    def test_records_may_be_objects(self):
        self.assertEqual(
            lopdp_logic.consent_status(
                [self.Consent(True, None), self.Consent(False, self.T0)]
            ),
            "granted",
        )


class TestIsValidIp(unittest.TestCase):
    """La IP de origen es parte de la evidencia del consentimiento (art. 9)."""

    def test_valid_ipv4_and_ipv6(self):
        self.assertTrue(lopdp_logic.is_valid_ip("192.168.10.25"))
        self.assertTrue(lopdp_logic.is_valid_ip("2001:db8::1"))

    def test_invalid_values(self):
        for value in ("999.1.2.3", "192.168.001.001", "not-an-ip", "", None):
            self.assertFalse(lopdp_logic.is_valid_ip(value), value)


if __name__ == "__main__":
    unittest.main()
