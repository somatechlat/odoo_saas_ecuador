# -*- coding: utf-8 -*-
"""
Test Odoo de carga del plan de cuentas NEC (l10n_ec_base).

Valida en base real que el template 'ec' instala el plan NEC completo:
cuentas/grupos/impuestos oficiales con códigos punteados, cuentas de
propiedad genéricas y el impuesto ISD.

Ruta real del producto: el asistente de configuración de empresa
(l10n_ec/wizard/l10n_ec_company_setup_wizard.py, ``action_configure_company``)
llama ``account.chart.template.try_loading("ec", company)``. Este test ejerce
exactamente esa MISMA llamada y valida el plan resultante.
"""
from odoo.tests import common, tagged


@tagged("post_install", "-at_install")
class TestEcChartTemplate(common.TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Empresa LIMPIA y propia, por dos razones verificadas en vivo:
        #
        # 1. El "clean slate" de account.chart.template._load sólo alcanza los
        #    registros de ESTA empresa (chart_template.py:207-217). Con una
        #    empresa sin movimientos no hay nada que borrar; recargar el plan
        #    sobre env.company cuando la DB ya tiene asientos conciliados
        #    (p.ej. demo de l10n_ec_pos: POSS/...) muere en
        #    _check_reconciliation.
        # 2. account.account.code es company_dependent (se almacena por raíz
        #    de empresa en code_store), así que TODA lectura de códigos y
        #    propiedades debe hacerse con ESTA empresa activa
        #    (allowed_company_ids); con otra empresa activa el código se lee
        #    como False aunque el plan se haya creado bien.
        cls.company = cls.env["res.company"].create(
            {
                "name": "EC Chart Test Co",
                "currency_id": cls.env.ref("base.USD").id,
            }
        )
        cls.env = cls.env(
            context=dict(cls.env.context, allowed_company_ids=[cls.company.id])
        )
        # Reenlazar el recordset al nuevo env: los recordsets capturan su env
        # al crearse y las propiedades company_dependent (property_account_*)
        # se leen según la empresa ACTIVA del env del recordset.
        cls.company = cls.company.with_env(cls.env)
        cls.ChartTemplate = cls.env["account.chart.template"]
        cls.ChartTemplate.sudo().try_loading("ec", cls.company)
        cls.env.flush_all()

    def _account(self, code):
        return self.env["account.account"].sudo().search(
            [("code", "=", code), ("company_ids", "in", self.company.ids)],
            limit=1,
        )

    def test_chart_loaded(self):
        self.assertEqual(
            self.company.chart_template,
            "ec",
            "El template 'ec' no quedó registrado en la empresa",
        )

    def test_required_accounts_exist(self):
        for code in (
            "1.01.01.01", "1.01.01.02", "1.01.04.01", "1.01.04.02",
            "1.01.04.03", "2.01.04", "2.01.05", "2.01.06.01", "2.01.06.02",
            "2.01.06.03", "2.01.07.01", "2.01.07.02", "2.01.07.03",
            "2.01.08", "4.01.01", "4.01.02", "4.01.03", "4.01.04",
            "6.01.01.01",
        ):
            account = self._account(code)
            self.assertTrue(account, f"Cuenta NEC oficial no creada: {code}")

    def test_six_groups_loaded(self):
        groups = self.env["account.group"].sudo().search(
            [
                ("code_prefix_start", "in", list("123456")),
                ("company_id", "=", self.company.id),
            ]
        )
        prefixes = set(groups.mapped("code_prefix_start"))
        for digit in "123456":
            self.assertIn(digit, prefixes, f"Grupo NEC clase {digit} no creado")

    def test_property_accounts_point_to_nec(self):
        receivable = self.company.partner_id.property_account_receivable_id
        payable = self.company.partner_id.property_account_payable_id
        # Defaults GENÉRICOS (auditoría): "Clientes" / "Proveedores" — no las
        # cuentas de nicho "Clientes No Relacionados"/"Proveedores del Exterior".
        self.assertEqual(receivable.code, "1.01.02.01")
        self.assertEqual(payable.code, "2.01.01.01")

    def test_expense_default_is_generic_not_cogs(self):
        # property_account_expense_categ_id alimenta la categoría de producto
        # Y el default_account_id del diario de compras al cargar el chart:
        # debe apuntar al gasto genérico 5.01.01.17, nunca a Costo de Ventas.
        purchase_journal = self.env["account.journal"].search(
            [("type", "=", "purchase"), ("company_id", "=", self.company.id)],
            limit=1,
        )
        self.assertTrue(purchase_journal, "No existe diario de compras")
        self.assertEqual(purchase_journal.default_account_id.code, "5.01.01.17")

    def test_taxes_loaded_with_groups(self):
        tax = self.env["account.tax"].sudo().search(
            [("name", "=", "IVA 15% (Ventas)"), ("company_id", "=", self.company.id)],
            limit=1,
        )
        self.assertTrue(tax, "Impuesto IVA 15% (Ventas) no creado")
        self.assertEqual(tax.tax_group_id.name, "IVA 15%")
        # la repartition de impuesto apunta a 2.01.04 IVA por Pagar
        tax_line = tax.invoice_repartition_line_ids.filtered(
            lambda line: line.repartition_type == "tax"
        )
        self.assertEqual(tax_line.account_id.code, "2.01.04")

    def test_isd_tax_and_group_loaded(self):
        tax = self.env["account.tax"].sudo().search(
            [("name", "=", "ISD 5% (Salida de Divisas)"),
             ("company_id", "=", self.company.id)],
            limit=1,
        )
        self.assertTrue(tax, "Impuesto ISD 5% no creado")
        self.assertEqual(tax.tax_group_id.name, "ISD")

    def test_unaffected_earnings_account(self):
        account = self.company.get_unaffected_earnings_account()
        self.assertTrue(account, "No existe cuenta equity_unaffected (3.01.03.01)")
        self.assertEqual(account.code, "3.01.03.01")
