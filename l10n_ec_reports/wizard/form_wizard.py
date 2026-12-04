# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

"""
SRI forms wizard with REAL calculations: 101, 102, 103, 104, 107, 108 and
Gastos Personales (GP).  Every number comes from report_lib (pure python,
unit-tested); this wizard only extracts ORM data and supplies configurable
parameters (rates, caps, brackets).
"""

from odoo import api, fields, models, _
from odoo.exceptions import UserError

from .. import report_lib as lib


FORM_SELECTIONS = [
    ("101", "Formulario 101 - Impuesto a la Renta (sociedades)"),
    ("102", "Formulario 102 - Impuesto a la Renta (personas naturales)"),
    ("103", "Formulario 103 - Retenciones en la fuente"),
    ("104", "Formulario 104 - IVA y ICE"),
    ("107", "Formulario 107 - Renta personas naturales"),
    ("108", "Formulario 108 - Notas de credito emitidas"),
    ("gp", "Gastos Personales - Deducciones y topes"),
]

FORM_TITLES = dict(FORM_SELECTIONS)


class L10nEcFormWizard(models.TransientModel):
    _name = "l10n_ec.form.wizard"
    _inherit = ["l10n.ec.report.common"]
    _description = "Formularios SRI (101/102/103/104/107/108/GP)"

    form = fields.Selection(FORM_SELECTIONS, required=True, default="104")
    date_from = fields.Date(
        required=True, default=lambda self: fields.Date.today().replace(day=1)
    )
    date_to = fields.Date(required=True, default=fields.Date.context_today)
    company_id = fields.Many2one(
        "res.company", required=True, default=lambda self: self.env.company
    )

    # --- editable fiscal inputs (annual forms) --------------------------
    pagos_previos = fields.Float("Pagos previos / anticipos")
    aportes_iess = fields.Float("Aportes personales IESS")
    retenciones_fuente = fields.Float(
        "Retenciones en la fuente (ingresos)",
        help="Si es 0 se calcula automaticamente desde las ventas del "
             "periodo seleccionado.",
    )

    # --- Form 101 / 102 conciliation inputs (Art. 46 RALRTI) ----------
    # The trial income already CONTAINS the exempt / non-taxable income,
    # so those two fields are carved out of book income before the base is
    # computed (they are shown in 6999 and subtracted in the conciliation:
    # net effect = they are never taxed).
    ingresos_no_gravados = fields.Float(
        "Ingresos exentos / no gravados",
        help="Rentas exentas incluidas en los ingresos contables del "
             "periodo (se excluyen de la base imponible).",
    )
    ingresos_no_sujetos = fields.Float(
        "Ingresos no sujetos (no objeto)",
        help="Ingresos no objeto de la renta incluidos en los ingresos "
             "contables del periodo (se excluyen de la base imponible).",
    )
    otros_ingresos = fields.Float("Otros ingresos (conciliacion)")
    otros_gastos = fields.Float("Otros gastos")
    participacion_trabajadores = fields.Float(
        "Participacion a trabajadores",
        help="Casillero 803 (F101) / 804 (F102): se resta de la renta.",
    )
    dividendos_exentos = fields.Float(
        "Dividendos / participaciones exentas",
        help="Casillero 804 (F101): se resta de la renta.",
    )
    gastos_no_deducibles = fields.Float(
        "Gastos no deducibles (locales)",
        help="Casillero 807 (F101) / 806 (F102): se suman a la renta.",
    )
    gastos_no_deducibles_exterior = fields.Float(
        "Gastos no deducibles (exterior)",
        help="Casillero 808 (F101) / 807 (F102): se suman a la renta.",
    )
    gastos_ingresos_exentos = fields.Float(
        "Gastos para generar ingresos exentos",
        help="Casillero 809 (F101): se suman a la renta.",
    )

    # --- Form 107 income inputs ----------------------------------------
    ingreso_trabajo = fields.Float("Ingresos trabajo (relacion dependencia)")
    ingreso_tercera = fields.Float("Ingresos tercera categoria")
    ingreso_cuarta = fields.Float("Ingresos cuarta categoria")
    ingreso_capital = fields.Float("Ingresos de capital")
    ingreso_otros = fields.Float("Otros ingresos")

    # --- Gastos personales ---------------------------------------------
    g_vivienda = fields.Float("Vivienda")
    g_salud = fields.Float("Salud")
    g_educacion = fields.Float("Educacion, arte y cultura")
    g_alimentacion = fields.Float("Alimentacion")
    g_vestimenta = fields.Float("Vestimenta y calzado")
    g_turismo = fields.Float("Turismo nacional")
    cargas_familiares = fields.Integer("Cargas familiares")
    enfermedad_catastrofica = fields.Boolean("Enfermedad catastrofica")

    # ==================================================================
    # COMPUTATION - all math delegated to report_lib
    # ==================================================================
    @api.model
    def _year(self, date_value):
        return (date_value or fields.Date.context_today(self)).year

    def _gastos_map(self):
        return {
            "vivienda": self.g_vivienda,
            "salud": self.g_salud,
            "educacion": self.g_educacion,
            "alimentacion": self.g_alimentacion,
            "vestimenta": self.g_vestimenta,
            "turismo": self.g_turismo,
        }

    def _gastos_result(self):
        return lib.gastos_personales_calculate(
            self._gastos_map(),
            self._get_gastos_caps(),
            self._get_sbu(self._year(self.date_to)),
        )

    def _retenciones_on_sales(self):
        """IR withheld from us by customers on our sales in the period."""
        rows = self._sales_rows(self.date_from, self.date_to, self.company_id)
        normalized = [lib.invoice_report_row(r) for r in rows]
        return round(sum(r["ret_ir"] for r in normalized), 2)

    def _renta_data(self, er):
        """P4 input dict for Forms 101/102 from the Estado de Resultados
        plus the manual Art. 46 RALRTI conciliation inputs.

        ``er['total_ingresos']`` is the book income of the period and it
        ALREADY contains the exempt / non-taxable income entered below, so
        those two are carved out of ``ingresos_gravados``: the shared
        formula then shows them in TOTAL INGRESOS (6999) and subtracts
        them in the conciliation - i.e. they are never taxed (P4
        invariant "los exentos no gravan").
        """
        nog = self.ingresos_no_gravados
        nosuj = self.ingresos_no_sujetos
        return {
            "ingresos_gravados": er["total_ingresos"] - nog - nosuj,
            "ingresos_no_gravados": nog,
            "ingresos_no_sujetos": nosuj,
            "otros_ingresos": self.otros_ingresos,
            "costos_ventas": er["total_costos"],
            "gastos_operacionales": er["total_gastos"],
            "otros_gastos": self.otros_gastos,
            "aportes_iess": self.aportes_iess,
            "participacion_trabajadores": self.participacion_trabajadores,
            "dividendos_exentos": self.dividendos_exentos,
            "gastos_no_deducibles": self.gastos_no_deducibles,
            "gastos_no_deducibles_exterior": self.gastos_no_deducibles_exterior,
            "gastos_ingresos_exentos": self.gastos_ingresos_exentos,
            "retenciones": self.retenciones_fuente
            or self._retenciones_on_sales(),
            "pagos_previos": self.pagos_previos,
        }

    def _build_data(self):
        self.ensure_one()
        date_from, date_to, company = self.date_from, self.date_to, self.company_id
        year = self._year(date_to)
        period = "%s - %s" % (date_from, date_to)

        if self.form == "104":
            result = lib.form104_calculate(
                self._sales_rows(date_from, date_to, company),
                self._purchase_rows(date_from, date_to, company),
                iva_rate=self._get_iva_rate(),
            )
        elif self.form == "101":
            er = lib.estado_resultados(
                self._trial(company, date_from, date_to)["rows"],
                tax_rate=self._get_corporate_rate(),
            )
            result = lib.form101_calculate(
                self._renta_data(er),
                corporate_rate=self._get_corporate_rate(),
            )
        elif self.form == "102":
            er = lib.estado_resultados(
                self._trial(company, date_from, date_to)["rows"],
                tax_rate=self._get_corporate_rate(),
            )
            result = lib.form102_calculate(
                self._renta_data(er),
                brackets=self._get_tax_brackets(year),
            )
        elif self.form == "103":
            rows = self._retention_flat_rows(date_from, date_to, company)
            result = lib.form103_calculate(rows)
            result["columns"] = [
                ("code", "Codigo"),
                ("label", "Concepto (casillero)"),
                ("base", "Base imponible"),
                ("percent", "Tarifa %"),
                ("amount", "Valor retenido"),
            ]
            result["rows"] = result["rows"]
            result["totals"] = {
                "base": result["total_base"],
                "amount": result["total_amount"],
                "percent": 0.0,
            }
        elif self.form == "107":
            gastos = self._gastos_result()
            rebaja = {
                "expenses": gastos["total_spent"],
                "n_baskets": lib.n_baskets_for_loads(
                    self.cargas_familiares, self.enfermedad_catastrofica
                ),
                "basket_cost": self._get_basket_cost(year),
            }
            result = lib.form107_calculate(
                {
                    "ingresos": {
                        "trabajo": self.ingreso_trabajo,
                        "tercera": self.ingreso_tercera,
                        "cuarta": self.ingreso_cuarta,
                        "capital": self.ingreso_capital,
                        "otros": self.ingreso_otros,
                    },
                    "aportes_iess": self.aportes_iess,
                    "gastos_personales": gastos["total_deducible"],
                    "retenciones": self.retenciones_fuente,
                    "pagos_previos": self.pagos_previos,
                    "rebaja": rebaja if rebaja["basket_cost"] else None,
                },
                brackets=self._get_tax_brackets(year),
            )
        elif self.form == "108":
            rows = self._sales_rows(
                date_from, date_to, company, state="posted"
            )
            credit_notes = [
                r for r in rows if r["move_type"] == "out_refund"
            ]
            result = lib.form108_calculate(credit_notes)
            result["columns"] = [
                ("fecha", "Fecha"),
                ("identificacion", "Identificacion"),
                ("razon_social", "Cliente"),
                ("doc_code", "codDoc"),
                ("clave_acceso", "Clave de acceso"),
                ("total", "Valor NC"),
            ]
            result["totals"] = {"total": result["total"]}
        elif self.form == "gp":
            result = self._gastos_result()
            result["columns"] = [
                ("label", "Categoria"),
                ("spent", "Gasto proyectado"),
                ("cap_sbu", "Tope (veces SBU)"),
                ("cap_usd", "Tope USD"),
                ("deducible", "Deducible"),
            ]
            result["totals"] = {
                "spent": result["total_spent"],
                "deducible": result["total_deducible"],
            }
        else:  # pragma: no cover - selection is closed
            raise UserError(_("Unknown form: %s") % self.form)

        result["form"] = self.form
        result["title"] = FORM_TITLES.get(self.form, self.form)
        result["period"] = period
        return result

    def get_form_data(self):
        """Called from the QWeb templates as ``o.get_form_data()``."""
        return self._build_data()

    def action_print(self):
        self.ensure_one()
        data = self._build_data()  # fail early on bad config
        report_xmlid = {
            "101": "l10n_ec_reports.action_report_form_101",
            "102": "l10n_ec_reports.action_report_form_102",
            "103": "l10n_ec_reports.action_report_form_103",
            "104": "l10n_ec_reports.action_report_form_104",
            "107": "l10n_ec_reports.action_report_form_107",
            "108": "l10n_ec_reports.action_report_form_108",
            "gp": "l10n_ec_reports.action_report_form_gastos_personales",
        }[self.form]
        if self.form == "gp" and data.get("unconfigured"):
            # not an error: report clearly flags the missing caps
            pass
        return self.env.ref(report_xmlid).report_action(self)
