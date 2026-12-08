# -*- coding: utf-8 -*-
"""Tests for crop compliance (ARCSA/MAGAP/MAATE expedientes, certificaciones
y reporte de residuos Acuerdo 367).

F-02: ``state`` es un campo de flujo regular (no computado) y los
indicadores de vencimiento son computes SIN almacenar.  Estos tests
bloquean esas invariantes, el cron diario de vencimientos con
``mail.activity`` (sin duplicados) y las validaciones del Acuerdo 367.
"""
from datetime import date, timedelta

from odoo.tests import TransactionCase
from odoo.exceptions import ValidationError


class TestCropCompliance(TransactionCase):

    def setUp(self):
        super().setUp()
        self.record_model = self.env["l10n_ec.crop.compliance.record"]
        self.cert_model = self.env["l10n_ec.crop.certification"]
        self.residue_model = self.env["l10n_ec.crop.residue.report"]
        self.activity_model = self.env["mail.activity"].sudo()
        crop = self.env["l10n_ec.crop.catalog"].search(
            [("code", "=", "banana")], limit=1)
        self.plot = self.env["l10n_ec.crop.plot"].create({
            "name": "P-COMP",
            "crop_id": crop.id,
            "area_ha": 5.0,
        })

    # ---------------------------------------------------------------
    # Expediente de cumplimiento
    # ---------------------------------------------------------------
    def test_01_create_defaults(self):
        """Al crear, state=draft y tipo=arcsa por defecto."""
        rec = self.record_model.create({
            "plot_id": self.plot.id,
            "tipo": "arcsa",
            "numero": "ARCSA-001",
            "fecha_emision": date.today(),
            "fecha_vencimiento": date.today() + timedelta(days=365),
        })
        self.assertEqual(rec.state, "draft")
        self.assertEqual(rec.tipo, "arcsa")
        self.assertEqual(rec.crop_id, self.plot.crop_id)
        self.assertIn("ARCSA-001", rec.name)

    def test_02_tipo_selection_values(self):
        """El tipo cubre ARCSA/MAGAP_BPA/MAATE/certificación."""
        selection = dict(self.record_model._fields["tipo"].get_description(
            self.env)["selection"])
        for key in ("arcsa", "magap_bpa", "maate", "certificacion"):
            self.assertIn(key, selection)

    def test_03_action_activate_and_expire(self):
        """action_activate/action_expire escriben state explícitamente."""
        rec = self.record_model.create({
            "plot_id": self.plot.id,
            "tipo": "magap_bpa",
            "numero": "BPA-001",
            "fecha_emision": date.today(),
            "fecha_vencimiento": date.today() + timedelta(days=180),
        })
        rec.action_activate()
        self.assertEqual(rec.state, "active")
        rec.action_expire()
        self.assertEqual(rec.state, "expired")

    def test_04_action_renew_default_extension(self):
        """action_renew sin fecha extiende según l10n_ec.arcsa_renewal_months."""
        old_expiry = date.today() + timedelta(days=10)
        rec = self.record_model.create({
            "plot_id": self.plot.id,
            "tipo": "maate",
            "numero": "MAATE-001",
            "fecha_emision": date.today() - timedelta(days=355),
            "fecha_vencimiento": old_expiry,
        })
        rec.action_activate()
        rec.action_renew()
        self.assertEqual(rec.state, "active")
        self.assertEqual(rec.renewal_date, date.today())
        self.assertGreater(rec.fecha_vencimiento, old_expiry)
        months = rec._l10n_ec_renewal_months()
        self.assertGreaterEqual(
            (rec.fecha_vencimiento - old_expiry).days, months * 28)

    def test_05_action_renew_explicit_date(self):
        """action_renew con fecha usa la fecha indicada."""
        rec = self.record_model.create({
            "plot_id": self.plot.id,
            "tipo": "certificacion",
            "numero": "CERT-001",
            "fecha_emision": date.today() - timedelta(days=300),
            "fecha_vencimiento": date.today() + timedelta(days=65),
        })
        new_date = date.today() + timedelta(days=400)
        rec.action_renew(new_date)
        self.assertEqual(rec.fecha_vencimiento, new_date)
        self.assertEqual(rec.state, "active")

    def test_06_dates_constraint(self):
        """fecha_vencimiento debe ser posterior a fecha_emision."""
        with self.assertRaises(ValidationError):
            self.record_model.create({
                "plot_id": self.plot.id,
                "tipo": "arcsa",
                "numero": "BAD-001",
                "fecha_emision": date.today(),
                "fecha_vencimiento": date.today() - timedelta(days=1),
            })

    def test_07_state_is_regular_field(self):
        """F-02: state es Selection regular con default draft (no compute)."""
        field = self.record_model._fields["state"]
        self.assertEqual(field.type, "selection")
        self.assertFalse(field.compute, "state no debe ser computado")
        self.assertEqual(field.default(self.record_model), "draft")
        rec = self.record_model.create({
            "plot_id": self.plot.id,
            "tipo": "arcsa",
            "numero": "ST-001",
            "fecha_emision": date.today(),
            "fecha_vencimiento": date.today() + timedelta(days=30),
        })
        rec.write({"state": "active"})
        rec.invalidate_recordset(["state"])
        self.assertEqual(rec.state, "active", "el write de state no se pierde")

    def test_08_days_until_expiry(self):
        """days_until_expiry = fecha_vencimiento - hoy."""
        rec = self.record_model.create({
            "plot_id": self.plot.id,
            "tipo": "arcsa",
            "numero": "D-001",
            "fecha_emision": date.today(),
            "fecha_vencimiento": date.today() + timedelta(days=45),
        })
        self.assertEqual(rec.days_until_expiry, 45)

    def test_09_is_expiring_soon_window(self):
        """is_expiring_soon dentro de la ventana months × 30 días."""
        soon = self.record_model.create({
            "plot_id": self.plot.id,
            "tipo": "arcsa",
            "numero": "S-001",
            "fecha_emision": date.today(),
            "fecha_vencimiento": date.today() + timedelta(days=20),
            "months_before_expiry_alert": 3,
        })
        far = self.record_model.create({
            "plot_id": self.plot.id,
            "tipo": "arcsa",
            "numero": "S-002",
            "fecha_emision": date.today(),
            "fecha_vencimiento": date.today() + timedelta(days=200),
            "months_before_expiry_alert": 3,
        })
        self.assertTrue(soon.is_expiring_soon)
        self.assertFalse(far.is_expiring_soon)

    def test_10_alert_fields_not_stored(self):
        """F-02: indicadores de vencimiento SIN almacenar (nunca se congelan)."""
        fields_map = self.record_model._fields
        for fname in ("is_expiring_soon", "days_until_expiry", "expiry_status"):
            self.assertFalse(
                fields_map[fname].store,
                "%s no debe estar almacenado" % fname)
            self.assertTrue(
                fields_map[fname].compute,
                "%s debe ser computado en cada lectura" % fname)

    def test_11_expiry_status_derived(self):
        """expiry_status se deriva de las fechas."""
        rec = self.record_model.create({
            "plot_id": self.plot.id,
            "tipo": "maate",
            "numero": "E-001",
            "fecha_emision": date.today() - timedelta(days=100),
            "fecha_vencimiento": date.today() - timedelta(days=10),
        })
        self.assertEqual(rec.expiry_status, "expired")
        rec2 = self.record_model.create({
            "plot_id": self.plot.id,
            "tipo": "maate",
            "numero": "E-002",
            "fecha_emision": date.today(),
            "fecha_vencimiento": date.today() + timedelta(days=100),
        })
        self.assertEqual(rec2.expiry_status, "current")

    # ---------------------------------------------------------------
    # Cron diario de vencimientos
    # ---------------------------------------------------------------
    def _make_active_record(self, numero, days_to_expiry):
        return self.record_model.create({
            "plot_id": self.plot.id,
            "tipo": "magap_bpa",
            "numero": numero,
            "fecha_emision": date.today() - timedelta(days=300),
            "fecha_vencimiento": date.today() + timedelta(days=days_to_expiry),
            "months_before_expiry_alert": 3,
        })

    def test_12_cron_expires_and_notifies(self):
        """El cron marca vencidos y programa mail.activity al responsable."""
        rec = self._make_active_record("CRON-001", -5)
        rec.action_activate()
        self.record_model._l10n_ec_check_expirations()
        self.assertEqual(rec.state, "expired")
        activities = self.activity_model.search([
            ("res_model_id", "=",
             self.env["ir.model"]._get(self.record_model._name).id),
            ("res_id", "=", rec.id),
        ])
        self.assertTrue(activities, "debe existir mail.activity de vencimiento")
        self.assertEqual(activities.user_id, rec.user_id)

    def test_13_cron_duplicate_suppression(self):
        """Ejecutar el cron dos veces no duplica la actividad."""
        rec = self._make_active_record("CRON-002", -5)
        rec.action_activate()
        self.record_model._l10n_ec_check_expirations()
        self.record_model._l10n_ec_check_expirations()
        activities = self.activity_model.search([
            ("res_model_id", "=",
             self.env["ir.model"]._get(self.record_model._name).id),
            ("res_id", "=", rec.id),
        ])
        self.assertEqual(
            len(activities), 1,
            "la alerta de vencimiento debe suprimir duplicados")

    def test_14_cron_renewal_window_alert_once(self):
        """Dentro de la ventana de renovación se alerta una sola vez."""
        rec = self._make_active_record("CRON-003", 60)
        rec.action_activate()
        self.record_model._l10n_ec_check_expirations()
        self.record_model._l10n_ec_check_expirations()
        activities = self.activity_model.search([
            ("res_model_id", "=",
             self.env["ir.model"]._get(self.record_model._name).id),
            ("res_id", "=", rec.id),
        ])
        self.assertEqual(rec.state, "active")
        self.assertEqual(
            len(activities), 1,
            "la alerta de renovación debe suprimir duplicados")

    def test_15_config_thresholds_with_fallback(self):
        """Umbrales vía ir.config_parameter con respaldo codificado (3/6)."""
        rec = self._make_active_record("CFG-001", 100)
        self.assertEqual(rec._l10n_ec_alert_months(), 3)
        self.assertEqual(rec._l10n_ec_renewal_months(), 6)
        self.env["ir.config_parameter"].sudo().set_param(
            "l10n_ec.arcsa_alert_months", "9")
        self.env["ir.config_parameter"].sudo().set_param(
            "l10n_ec.arcsa_renewal_months", "4")
        self.assertEqual(rec._l10n_ec_alert_months(), 9)
        self.assertEqual(rec._l10n_ec_renewal_months(), 4)

    # ---------------------------------------------------------------
    # Certificaciones
    # ---------------------------------------------------------------
    def _make_cert(self, **kwargs):
        vals = {
            "plot_id": self.plot.id,
            "esquema": "globalgap",
            "entidad": "ECOCERT",
            "numero": "GG-001",
            "fecha_emision": date.today() - timedelta(days=300),
            "fecha_vencimiento": date.today() + timedelta(days=65),
            "vigencia_months": 12,
        }
        vals.update(kwargs)
        return self.cert_model.create(vals)

    def test_16_certification_create_defaults(self):
        """Certificación por lote con esquema/entidad y nombre derivado."""
        cert = self._make_cert()
        self.assertEqual(cert.state, "draft")
        self.assertEqual(cert.esquema, "globalgap")
        self.assertEqual(cert.crop_id, self.plot.crop_id)
        self.assertIn("GlobalG.A.P.", cert.name)

    def test_17_certification_workflow_and_renew(self):
        """Flujo explícito: activate → renew (vigencia) → expire."""
        cert = self._make_cert()
        cert.action_activate()
        self.assertEqual(cert.state, "active")
        old_expiry = cert.fecha_vencimiento
        cert.action_renew()
        self.assertEqual(cert.state, "active")
        self.assertGreater(cert.fecha_vencimiento, old_expiry)
        self.assertEqual(cert.renewal_date, date.today())
        cert.action_expire()
        self.assertEqual(cert.state, "expired")

    def test_18_certification_constraints(self):
        """Fechas coherentes y vigencia no negativa."""
        with self.assertRaises(ValidationError):
            self._make_cert(fecha_vencimiento=date.today() - timedelta(days=301))
        with self.assertRaises(ValidationError):
            self._make_cert(vigencia_months=-1)

    def test_19_certification_cron_expires(self):
        """El cron marca vencidas las certificaciones y notifica."""
        cert = self._make_cert(
            fecha_emision=date.today() - timedelta(days=400),
            fecha_vencimiento=date.today() - timedelta(days=1))
        cert.action_activate()
        self.cert_model._l10n_ec_check_expirations()
        self.assertEqual(cert.state, "expired")
        activities = self.activity_model.search([
            ("res_model_id", "=",
             self.env["ir.model"]._get(self.cert_model._name).id),
            ("res_id", "=", cert.id),
        ])
        self.assertTrue(activities)

    # ---------------------------------------------------------------
    # Reporte de residuos — MAATE Acuerdo 367
    # ---------------------------------------------------------------
    def test_20_residue_report_acuerdo_367(self):
        """Envases por lote: validación de cantidad y totalización."""
        r1 = self.residue_model.create({
            "plot_id": self.plot.id,
            "fecha": date.today() - timedelta(days=10),
            "cantidad_envases": 5,
            "destino": "acopio",
        })
        self.residue_model.create({
            "plot_id": self.plot.id,
            "fecha": date.today(),
            "cantidad_envases": 7,
            "destino": "gestor",
            "numero_acta": "ACTA-001",
        })
        self.assertEqual(r1.destino, "acopio")
        self.assertEqual(r1.crop_id, self.plot.crop_id)
        self.assertIn("Acuerdo 367", r1.name)
        self.assertEqual(
            self.residue_model._l10n_ec_total_envases_plot(self.plot), 12)
        with self.assertRaises(ValidationError):
            self.residue_model.create({
                "plot_id": self.plot.id,
                "fecha": date.today(),
                "cantidad_envases": -3,
                "destino": "acopio",
            })
