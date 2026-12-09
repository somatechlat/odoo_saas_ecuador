# -*- coding: utf-8 -*-
"""
Settings de zeep endurecidos — regresión detectada en la campaña V-1
(celcer, 2026-12-09):

* la zeep 4.2.1 instalada en el contenedor NO acepta el kwarg
  ``resolve_entities``; el código anterior lanzaba ``TypeError`` en TODA
  conexión SOAP con el SRI (emisión y consulta de autorización);
* ``zeep_settings()`` debe construir con la firma EXACTA de la zeep
  instalada y dejar aplicada la dureza anti billion-laughs con los
  parámetros disponibles;
* si la zeep instalada no permite control de entidades, error ruidoso
  (NFR-07), jamás conexión insegura ni skip silencioso;
* si zeep no está instalada, ``UserError`` explícito.
"""
import inspect

from odoo.exceptions import UserError
from odoo.tests import common, tagged

from odoo.addons.l10n_ec_edi.models import sri_service
from odoo.addons.l10n_ec_edi.models.sri_service import (
    _ZEEP_ENTITY_CONTROL,
    _ZEEP_HARDENING,
    zeep_settings,
)


@tagged("post_install", "-at_install", "l10n_ec")
class TestZeepSettings(common.TransactionCase):
    """La dureza XML se construye con la API real de la zeep instalada."""

    def test_01_settings_builds_with_installed_zeep(self):
        """Sin TypeError: kwargs exactos de la zeep del runtime."""
        settings = zeep_settings()  # lanzaría TypeError con kwargs fantasma
        self.assertIsNotNone(settings)

    def test_02_hardening_applied_where_supported(self):
        """Cada kwarg soportado queda con el valor endurecido exigido."""
        settings = zeep_settings()
        params = inspect.signature(sri_service.Settings.__init__).parameters
        applied = {k for k in _ZEEP_HARDENING if k in params}
        self.assertTrue(applied, "zeep instalada sin ningún kwarg endurecible")
        for key in applied:
            self.assertEqual(
                getattr(settings, key),
                _ZEEP_HARDENING[key],
                "la dureza %s no quedó aplicada" % key,
            )

    def test_03_entity_control_mandatory(self):
        """Control de entidades presente: si no, zeep_settings() habría
        lanzado UserError (no llegamos aquí)."""
        settings = zeep_settings()
        params = inspect.signature(sri_service.Settings.__init__).parameters
        supported = [k for k in _ZEEP_ENTITY_CONTROL if k in params]
        self.assertTrue(supported, "sin control de entidades debió fallar")
        for key in supported:
            self.assertEqual(getattr(settings, key), _ZEEP_HARDENING[key])

    def test_04_unsafe_zeep_fails_loudly(self):
        """zeep sin control de entidades => UserError, jamás conexión."""
        real_settings = sri_service.Settings

        class UnsafeSettings:  # solo kwargs viejos, sin control de entidades
            def __init__(self, strict=True, xml_huge_tree=False):
                self.strict = strict
                self.xml_huge_tree = xml_huge_tree

        try:
            sri_service.Settings = UnsafeSettings
            with self.assertRaises(UserError):
                zeep_settings()
        finally:
            sri_service.Settings = real_settings

    def test_05_missing_zeep_fails_loudly(self):
        """Sin zeep instalada => UserError con la causa, no NameError."""
        real_settings = sri_service.Settings
        try:
            sri_service.Settings = None
            with self.assertRaises(UserError):
                zeep_settings()
        finally:
            sri_service.Settings = real_settings
