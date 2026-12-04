# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
"""Portal de empleado (l10n_ec_portal): control de propiedad.

Cada empleado solo puede ver SUS roles de pagos y SUS préstamos; cualquier
otro registro redirige a /my y las reglas de registro impiden leerlo
también por RPC.
"""
import re
import time
import unittest

import requests

from odoo.exceptions import AccessError
from odoo.tests import common, tagged
from odoo.tools import config


@tagged("post_install", "-at_install")
class TestPortalAccess(common.HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if "l10n_ec.tax.table" not in cls.env.registry:
            # Ver test_payslip_report: crear roles de pagos requiere los
            # modelos de l10n_ec_income_tax usados por la nómina.
            raise unittest.SkipTest("l10n_ec_income_tax no está instalado")
        group_portal = cls.env.ref("base.group_portal")
        cls.user_a = cls.env["res.users"].create(
            {
                "name": "Empleado Portal A",
                "login": "portal_a",
                "groups_id": [(6, 0, group_portal.ids)],
            }
        )
        cls.user_b = cls.env["res.users"].create(
            {
                "name": "Empleado Portal B",
                "login": "portal_b",
                "groups_id": [(6, 0, group_portal.ids)],
            }
        )
        cls.employee_a = cls.env["hr.employee"].create(
            {"name": "Empleado Portal A", "user_id": cls.user_a.id}
        )
        cls.employee_b = cls.env["hr.employee"].create(
            {"name": "Empleado Portal B", "user_id": cls.user_b.id}
        )
        cls.payslip_a = cls._create_payslip(cls.employee_a)
        cls.payslip_b = cls._create_payslip(cls.employee_b)
        cls.payslip_a.write({"state": "done"})
        cls.payslip_b.write({"state": "done"})
        cls.loan_a = cls.env["l10n_ec.loan"].create(
            {
                "name": "Préstamo Portal A",
                "employee_id": cls.employee_a.id,
                "loan_type": "company",
                "amount_total": 500.0,
                "date_start": "2026-01-01",
                "installment_ids": [
                    (0, 0, {"date_due": "2026-02-01", "amount": 250.0})
                ],
            }
        )
        cls.loan_b = cls.env["l10n_ec.loan"].create(
            {
                "name": "Préstamo Portal B",
                "employee_id": cls.employee_b.id,
                "loan_type": "company",
                "amount_total": 300.0,
                "date_start": "2026-01-01",
            }
        )
        # El servidor HTTP de pruebas hereda el dbfilter del odoo.conf del
        # contenedor (p. ej. "odooec.*"), que no cubre la BD de pruebas.
        # Mientras la BD queda sin resolver, cada request pierde su registro y
        # TODAS las rutas del portal responden 404 (solo existen las rutas
        # auth='none'). Alineamos dbfilter con la BD de pruebas únicamente
        # durante esta clase para ejercitar las rutas reales por HTTP real.
        cls._original_dbfilter = config["dbfilter"]
        config["dbfilter"] = "^%s$" % re.escape(cls.env.cr.dbname)

    @classmethod
    def tearDownClass(cls):
        config["dbfilter"] = cls._original_dbfilter
        super().tearDownClass()

    @classmethod
    def _create_payslip(cls, employee):
        contract = cls.env["hr.contract"].create(
            {
                "name": "Contrato Portal %s" % employee.name,
                "employee_id": employee.id,
                "wage": 800.0,
                "date_start": "2026-01-01",
            }
        )
        return cls.env["l10n_ec.payslip"].create(
            {
                "employee_id": employee.id,
                "contract_id": contract.id,
                "date_start": "2026-01-01",
                "date_end": "2026-01-31",
            }
        )

    def url_open(self, url, *args, **kwargs):
        """``HttpCase.url_open`` con UN reintento de infraestructura.

        En corridas ``--test-enable`` completas bajo el límite de memoria
        del contenedor (PHASE E, E5) el Werkzeug threaded server puede
        agotar hilos ("RuntimeError: can't start new thread" en el server)
        y el cliente recibe ``ConnectionError``/``RemoteDisconnected``. El
        reintento vuelve a pedir la MISMA URL y las aserciones se aplican
        sobre la respuesta real; si el segundo intento falla, el test
        falla con la señal completa.
        """
        try:
            return super().url_open(url, *args, **kwargs)
        except requests.exceptions.ConnectionError:
            time.sleep(5)
            return super().url_open(url, *args, **kwargs)

    def _assert_redirect_to_my(self, url):
        response = self.url_open(url, allow_redirects=False)
        self.assertIn(response.status_code, (302, 303))
        self.assertTrue(
            response.headers.get("Location", "").endswith("/my"),
            "Se esperaba redirección a /my para %s" % url,
        )

    # ------------------------------------------------------------------
    # Roles de pagos
    # ------------------------------------------------------------------
    def test_payslip_detail_own(self):
        self.authenticate(self.user_a.login, "cualquier-clave")
        response = self.url_open("/my/payslips/%d" % self.payslip_a.id)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Net Pay", response.content)
        self.assertIn(
            b"/report/pdf/l10n_ec_portal.report_payslip/", response.content
        )

    def test_payslip_detail_other_employee_redirects(self):
        self.authenticate(self.user_a.login, "cualquier-clave")
        self._assert_redirect_to_my("/my/payslips/%d" % self.payslip_b.id)

    def test_payslip_list_renders(self):
        self.authenticate(self.user_a.login, "cualquier-clave")
        response = self.url_open("/my/payslips")
        self.assertEqual(response.status_code, 200)
        self.assertIn(
            ("/my/payslips/%d" % self.payslip_a.id).encode(), response.content
        )
        self.assertNotIn(
            ("/my/payslips/%d" % self.payslip_b.id).encode(), response.content
        )

    # ------------------------------------------------------------------
    # Préstamos
    # ------------------------------------------------------------------
    def test_loan_detail_own(self):
        self.authenticate(self.user_a.login, "cualquier-clave")
        response = self.url_open("/my/loans/%d" % self.loan_a.id)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Installments", response.content)

    def test_loan_detail_other_employee_redirects(self):
        self.authenticate(self.user_a.login, "cualquier-clave")
        self._assert_redirect_to_my("/my/loans/%d" % self.loan_b.id)

    def test_loan_list_renders(self):
        self.authenticate(self.user_a.login, "cualquier-clave")
        response = self.url_open("/my/loans")
        self.assertEqual(response.status_code, 200)
        self.assertIn(("/my/loans/%d" % self.loan_a.id).encode(), response.content)
        self.assertIn(self.loan_a.name.encode(), response.content)
        self.assertNotIn(("/my/loans/%d" % self.loan_b.id).encode(), response.content)

    # ------------------------------------------------------------------
    # Reglas de registro
    # ------------------------------------------------------------------
    def test_record_rules_block_other_employee_data(self):
        with self.assertRaises(AccessError):
            self.payslip_b.with_user(self.user_a).read(["name"])
        with self.assertRaises(AccessError):
            self.loan_b.with_user(self.user_a).read(["name"])
