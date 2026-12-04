# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
"""Líneas del Rol de Pagos para el reporte QWeb ``l10n_ec_portal.report_payslip``."""

from odoo import models, _

from odoo.addons.l10n_ec_hr_payroll.models import l10n_ec_payroll_calc as calc


class L10nEcPayslip(models.Model):
    _inherit = "l10n_ec.payslip"

    def _payslip_report_data(self):
        """Devuelve las líneas del Rol de Pagos para el reporte en PDF.

        Los recargos de horas se calculan con el mismo módulo
        ``l10n_ec_payroll_calc`` y los mismos parámetros que usa la nómina,
        por lo que las líneas cuadran exactamente con los totales del rol
        (``total_income``, ``net_wage``).
        """
        self.ensure_one()
        recargos = self._get_required_param(
            "l10n_ec.horas_suplementarias_recargo",
            "l10n_ec.horas_extraordinarias_recargo",
            "l10n_ec.trabajo_nocturno_recargo",
        )
        earnings = [
            {"name": _("Sueldo base"), "amount": self.wage},
            {
                "name": _("Horas suplementarias (+50%%): %.2f h")
                % self.overtime_hours,
                "amount": calc.overtime_amount(
                    self.overtime_hours,
                    self.wage,
                    recargos["l10n_ec.horas_suplementarias_recargo"],
                ),
            },
            {
                "name": _("Horas extraordinarias (+100%%): %.2f h")
                % self.supplementary_hours,
                "amount": calc.overtime_amount(
                    self.supplementary_hours,
                    self.wage,
                    recargos["l10n_ec.horas_extraordinarias_recargo"],
                ),
            },
            {
                "name": _("Recargo nocturno (+25%%): %.2f h") % self.night_hours,
                "amount": calc.overtime_amount(
                    self.night_hours,
                    self.wage,
                    recargos["l10n_ec.trabajo_nocturno_recargo"],
                ),
            },
            {"name": _("Comisiones"), "amount": self.commission},
            {"name": _("Bonificaciones"), "amount": self.bonus},
        ]
        deductions = [
            {
                "name": _("Aporte personal IESS (9.45%)"),
                "amount": self.iess_personal,
            },
            {"name": _("Impuesto a la renta"), "amount": self.income_tax},
            {"name": _("Anticipos de sueldo"), "amount": self.advances},
            {"name": _("Pensión alimenticia"), "amount": self.pension_alimenticia},
            {
                "name": _("Préstamos IESS / empresa"),
                "amount": self.loan_deduction,
            },
        ]
        employer = [
            {
                "name": _("Aporte patronal IESS (12.15%)"),
                "amount": self.iess_employer_total,
            },
            {"name": _("Fondos de reserva"), "amount": self.reserve_funds},
        ]
        return {
            "earnings": earnings,
            "benefits": [
                {
                    "name": _("Décimos pagados en efectivo"),
                    "amount": self.total_benefits_cash,
                },
            ],
            "deductions": deductions,
            "employer": employer,
            "total_earnings": self.total_income,
            "total_benefits": self.total_benefits_cash,
            "total_deductions": sum(line["amount"] for line in deductions),
            "net_wage": self.net_wage,
        }
