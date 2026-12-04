# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
"""
Puente entre la configuración POR EMPRESA de fondos de reserva y los
contratos (auditoría: ``fondos_reserva_mode`` nunca se guardaba).

``res.company.l10n_ec_fondos_reserva_mode`` (l10n_ec_base) es la fuente de
verdad; ``hr.contract.l10n_ec_accumulate_reserve`` (l10n_ec_hr_payroll) es el
campo que consume la nómina. Semántica: "monthly" (pago mensual vía IESS) →
False; "accumulated" (acumulado, pago en liquidación) → True.
"""
from odoo import api, models


class HrContract(models.Model):
    _inherit = "hr.contract"

    @api.model_create_multi
    def create(self, vals_list):
        companies = self.env["res.company"]
        for vals in vals_list:
            if "l10n_ec_accumulate_reserve" not in vals:
                company = (
                    companies.browse(vals["company_id"])
                    if vals.get("company_id")
                    else self.env.company
                )
                vals["l10n_ec_accumulate_reserve"] = (
                    company.l10n_ec_fondos_reserva_mode == "accumulated"
                )
        return super().create(vals_list)
