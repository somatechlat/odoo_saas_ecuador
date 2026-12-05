# -*- coding: utf-8 -*-
"""
Tests del asistente de configuración (auditoría items 2-5):

* el asistente escribe configuración POR EMPRESA (res.company), nunca
  ir.config_parameter globales (salvo el PUENTE documentado
  ``l10n_ec.decimo_cuarto_region_default``, que l10n_ec_hr_payroll —fuera de
  nuestro alcance— lee como valor por defecto de la región del décimo
  cuarto);
* persiste estándar del plan de cuentas, tipo de persona, régimen y método
  de contabilización;
* persiste los antiguos "campos muertos" (certificado, establecimiento/
  punto de emisión, secuencia inicial, nómina, plantilla/tamaño de negocio);
* el hook de migración copia parámetros globales legados a la empresa.
"""
import json

from odoo.tests import common, tagged
from odoo.exceptions import ValidationError

from odoo.addons.l10n_ec_base.hooks import _migrate_legacy_config_params


@tagged("post_install", "-at_install")
class TestCompanySetupWizard(common.TransactionCase):

    def _make_wizard(self, **overrides):
        vals = {
            "company_ruc": "1792088887001",
            "company_name": "PRUEBA SRI S.A.",
            "sri_environment": "test",
            "obligado_contabilidad": True,
            "chart_template": "ecuador_niif",
            "accounting_method": "cash",
            "person_type": "juridica",
            "regimen": "general",
        }
        vals.update(overrides)
        return self.env["l10n_ec.company.setup.wizard"].create(vals)

    def test_configure_writes_company_not_config_params(self):
        wizard = self._make_wizard()
        wizard.action_configure_company()
        company = self.env.company

        # --- por empresa -------------------------------------------------
        self.assertEqual(company.l10n_ec_sri_environment, "test")
        self.assertTrue(company.l10n_ec_forced_accounting)
        self.assertEqual(company.l10n_ec_chart_standard, "ecuador_niif")
        self.assertEqual(company.l10n_ec_accounting_method, "cash")
        self.assertEqual(company.l10n_ec_person_type, "juridica")
        self.assertEqual(company.l10n_ec_regimen, "general")

        # --- NO globales -------------------------------------------------
        ICP = self.env["ir.config_parameter"].sudo()
        self.assertFalse(
            ICP.get_param("l10n_ec.sri_environment"),
            "El asistente aún escribe el ambiente SRI como parámetro global",
        )
        self.assertFalse(ICP.get_param("l10n_ec.obligado_contabilidad"))

    def test_configure_installs_chart_when_missing(self):
        company = self.env.company
        if company.chart_template == "ec":
            self.skipTest("La empresa ya tiene el plan de cuentas NEC")
        wizard = self._make_wizard()
        wizard.action_configure_company()
        self.assertEqual(company.chart_template, "ec")

    def test_configure_enables_latam_documents_on_journals(self):
        """Ecuador: diarios de compras/ventas numeran documentos tributarios
        (FACTURA 001-001-000000001, codDoc SRI, RIDE)."""
        Journal = self.env["account.journal"]
        if "l10n_latam_use_documents" not in Journal._fields:
            self.skipTest("l10n_latam_invoice_document no instalado")
        # Empresa limpia (sin facturas validadas): el único momento en que
        # latam permite activar la numeración de documentos.
        company = self.env["res.company"].create({"name": "EMPRESA DOCS EC"})
        Journal.create(
            {"name": "Ventas DOCS", "type": "sale", "code": "DVE", "company_id": company.id}
        )
        Journal.create(
            {
                "name": "Compras DOCS",
                "type": "purchase",
                "code": "DCO",
                "company_id": company.id,
            }
        )
        wizard = self._make_wizard()
        enabled, skipped = wizard._l10n_ec_enable_latam_documents(company)
        self.assertEqual(enabled, 2)
        self.assertEqual(skipped, 0)
        for journal in Journal.search(
            [("company_id", "=", company.id), ("type", "in", ("sale", "purchase"))]
        ):
            self.assertTrue(
                journal.l10n_latam_use_documents,
                "El diario %s debe numerar documentos tributarios" % journal.name,
            )
        # Idempotente: una segunda pasada no activa nada más.
        self.assertEqual(wizard._l10n_ec_enable_latam_documents(company), (0, 0))

    def test_contribuyente_especial_writes_resolution(self):
        wizard = self._make_wizard(
            contribuyente_especial="CAR-12345",
            agente_retencion="AG-000123",
        )
        wizard.action_configure_company()
        company = self.env.company
        self.assertEqual(company.l10n_ec_special_resolution, "CAR-12345")
        self.assertEqual(company.l10n_ec_withhold_resolution, "AG-000123")
        self.assertTrue(company.l10n_ec_withhold_agent)
        self.assertEqual(company.l10n_ec_taxpayer_type, "special")

    def test_guess_regimen_rimpe(self):
        wizard = self._make_wizard(regimen_rimpe="RIMPE NEGOCIO POPULAR")
        self.assertEqual(wizard._guess_regimen(), "rimpe_negocio_popular")
        wizard.regimen_rimpe = "RIMPE"
        self.assertEqual(wizard._guess_regimen(), "rimpe_empresario")
        wizard.regimen_rimpe = ""
        wizard.contribuyente_especial = "CAR-1"
        self.assertEqual(wizard._guess_regimen(), "contribuyente_especial")

    def test_person_type_from_ruc(self):
        wizard = self._make_wizard(company_ruc="1710888882001")
        wizard._onchange_company_ruc()  # sin red: sólo deduce tipo de persona
        # 3er dígito '1' → persona natural
        self.assertEqual(wizard.person_type, "natural")

    # ------------------------------------------------------------------
    # Persistencia de los antiguos "campos muertos" (auditoría item 2)
    # ------------------------------------------------------------------
    def test_configure_persists_sri_emission_and_payroll_fields(self):
        wizard = self._make_wizard(
            establecimiento="002",
            punto_emision="003",
            secuencia_inicio=50,
            payroll_region="costa",
            payroll_period="biweekly",
            fondos_reserva_mode="accumulated",
            needs_inventory=True,
            needs_purchases=True,
        )
        wizard.action_configure_company()
        company = self.env.company

        self.assertEqual(company.l10n_ec_establishment, "002")
        self.assertEqual(company.l10n_ec_emission_point, "003")
        self.assertEqual(company.l10n_ec_document_sequence_start, 50)
        self.assertEqual(company.l10n_ec_payroll_region, "costa")
        self.assertEqual(company.l10n_ec_payroll_period, "biweekly")
        self.assertEqual(company.l10n_ec_fondos_reserva_mode, "accumulated")
        self.assertTrue(company.l10n_ec_needs_inventory)
        self.assertTrue(company.l10n_ec_needs_purchases)

        # Puente documentado hacia l10n_ec_hr_payroll (lee este parámetro)
        ICP = self.env["ir.config_parameter"].sudo()
        self.assertEqual(
            ICP.get_param("l10n_ec.decimo_cuarto_region_default"), "costa"
        )

    def test_establishment_requires_three_digits(self):
        wizard = self._make_wizard(establecimiento="00")
        with self.assertRaises(ValidationError):
            wizard.action_configure_company()

    def test_configure_persists_business_template(self):
        template = self.env["l10n_ec.business.template"].create(
            {
                "name": "Tienda de Prueba",
                "code": "tienda_prueba",
                "category": "retail",
            }
        )
        wizard = self._make_wizard(
            business_template_id=template.id,
            business_size="medium",
        )
        wizard.action_configure_company()
        company = self.env.company
        self.assertEqual(company.l10n_ec_business_template_id, template)
        self.assertEqual(company.l10n_ec_business_size, "medium")

    def test_fondos_reserva_mode_feeds_contract_default(self):
        employee = self.env["hr.employee"].create({"name": "Empleado EC"})
        self.env.company.l10n_ec_fondos_reserva_mode = "accumulated"
        contract = self.env["hr.contract"].create(
            {
                "name": "Contrato EC",
                "employee_id": employee.id,
                "date_start": "2026-01-01",
                "wage": 500.0,
            }
        )
        self.assertTrue(contract.l10n_ec_accumulate_reserve)

    # ------------------------------------------------------------------
    # Búsqueda por nombre: resultados seleccionables (auditoría item 1)
    # ------------------------------------------------------------------
    def test_ruc_search_result_select_fills_wizard(self):
        wizard = self._make_wizard()
        row = {
            "ruc": "1792088887001",
            "razon_social": "PRUEBA SRI S.A.",
            "nombre_comercial": "PRUEBA",
            "estado": "ACTIVO",
            "actividad_economica": "COMERCIO AL POR MAYOR",
            "obligado_contabilidad": "SI",
        }
        result = self.env["l10n_ec.ruc.search.result"].create(
            {
                "wizard_id": wizard.id,
                "name": row["razon_social"],
                "ruc": row["ruc"],
                "estado": row["estado"],
                "actividad": row["actividad_economica"],
                "payload": json.dumps(row, ensure_ascii=False),
            }
        )
        action = result.action_select()
        self.assertEqual(wizard.company_ruc, "1792088887001")
        self.assertEqual(wizard.company_name, "PRUEBA SRI S.A.")
        self.assertEqual(wizard.commercial_name, "PRUEBA")
        self.assertEqual(wizard.sri_estado, "ACTIVO")
        self.assertTrue(wizard.sri_loaded)
        self.assertEqual(wizard.person_type, "juridica")
        self.assertEqual(action["res_model"], "l10n_ec.company.setup.wizard")

    def test_fill_from_sri_data_is_shared_helper(self):
        # El mismo helper alimenta el onchange y los botones (en un botón los
        # onchange no se disparan, por eso el llenado vive en un método).
        wizard = self._make_wizard()
        wizard._fill_from_sri_data(
            {
                "ruc": "1792088887001",
                "razon_social": "ACME CIA. LTDA.",
                "estado": "ACTIVO",
                "regimen_rimpe": "RIMPE NEGOCIO POPULAR",
            }
        )
        self.assertEqual(wizard.company_name, "ACME CIA. LTDA.")
        self.assertEqual(wizard.regimen, "rimpe_negocio_popular")
        self.assertTrue(wizard.sri_loaded)


@tagged("post_install", "-at_install")
class TestLegacyParamMigration(common.TransactionCase):

    def test_migration_copies_params_to_company(self):
        ICP = self.env["ir.config_parameter"].sudo()
        ICP.set_param("l10n_ec.sri_environment", "production")
        ICP.set_param("l10n_ec.obligado_contabilidad", "True")
        ICP.set_param("l10n_ec.contribuyente_especial", "CAR-777")
        ICP.set_param("l10n_ec.agente_retencion", "AG-999")

        company = self.env.company
        company.l10n_ec_sri_environment = False
        company.l10n_ec_forced_accounting = False
        company.l10n_ec_special_resolution = False
        company.l10n_ec_withhold_resolution = False

        _migrate_legacy_config_params(self.env)

        self.assertEqual(company.l10n_ec_sri_environment, "production")
        self.assertTrue(company.l10n_ec_forced_accounting)
        self.assertEqual(company.l10n_ec_special_resolution, "CAR-777")
        self.assertEqual(company.l10n_ec_withhold_resolution, "AG-999")

    def test_migration_does_not_override_company_values(self):
        ICP = self.env["ir.config_parameter"].sudo()
        ICP.set_param("l10n_ec.sri_environment", "production")

        company = self.env.company
        company.l10n_ec_sri_environment = "test"

        _migrate_legacy_config_params(self.env)
        self.assertEqual(
            company.l10n_ec_sri_environment, "test",
            "La migración pisó un valor ya configurado en la empresa",
        )
