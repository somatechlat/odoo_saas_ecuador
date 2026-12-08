# -*- coding: utf-8 -*-
"""Ecuadorian leave request extensions.

Links Odoo ``hr.leave`` to payroll: computes days_not_worked,
IESS subsidio amount, and unpaid deduction for payroll integration.

Legal base:
  * CT Art. 45: paid personal leave — full pay, counts as worked
  * CT Art. 46: unpaid leave — no pay, reduces days_worked
  * LSS Arts. 42-44: IESS subsidio (75% from day 4 sickness;
    100% from day 1 work accident)
  * CT Art. 152: maternity 12 weeks, paternity 15 days
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class HrLeaveEC(models.Model):
    """Ecuadorian extensions to ``hr.leave`` for payroll integration."""
    _inherit = "hr.leave"

    # --- Ecuadorian computed fields for payroll ---

    l10n_ec_is_paid = fields.Boolean(
        related="holiday_status_id.l10n_ec_is_paid",
        string="Paid Leave (EC)",
    )

    l10n_ec_counts_as_worked = fields.Boolean(
        related="holiday_status_id.l10n_ec_counts_as_worked",
        string="Counts as Worked (EC)",
    )

    l10n_ec_iess_subsidy = fields.Boolean(
        related="holiday_status_id.l10n_ec_iess_subsidy",
        string="IESS Subsidy (EC)",
    )

    l10n_ec_unpaid_days = fields.Float(
        string="Unpaid Days",
        compute="_compute_ec_payroll_impact",
        store=True,
        help="Days that reduce the salary (Art. 46: licencia sin goce).",
    )

    l10n_ec_iess_subsidy_base = fields.Float(
        string="IESS Subsidy Base",
        compute="_compute_ec_payroll_impact",
        store=True,
        help="Daily wage used for IESS subsidio calculation "
        "(LSS Art. 43: 75% of average remuneration).",
    )

    l10n_ec_iess_subsidy_amount = fields.Float(
        string="IESS Subsidy Amount",
        compute="_compute_ec_payroll_impact",
        store=True,
        help="Total IESS subsidio for this leave period.",
    )

    l10n_ec_medical_certificate = fields.Binary(
        string="Medical Certificate",
        help="Required for sick leave, work accident, "
        "occupational disease (LSS Art. 43).",
    )

    l10n_ec_certificate_number = fields.Char(
        string="Certificate Number",
    )

    @api.depends(
        "number_of_days",
        "holiday_status_id",
        "holiday_status_id.l10n_ec_is_paid",
        "holiday_status_id.l10n_ec_counts_as_worked",
        "holiday_status_id.l10n_ec_iess_subsidy",
        "employee_id",
    )
    def _compute_ec_payroll_impact(self):
        """Compute payroll impact of this leave.

        * Unpaid days → salary deduction (Art. 46)
        * IESS subsidy → paid by IESS (LSS Art. 43)
        * Paid days → no deduction
        """
        for leave in self:
            days = float(leave.number_of_days or 0.0)
            is_paid = leave.holiday_status_id.l10n_ec_is_paid
            iess = leave.holiday_status_id.l10n_ec_iess_subsidy

            # Unpaid days: Art. 46 — full deduction
            leave.l10n_ec_unpaid_days = 0.0 if is_paid else days

            # IESS subsidio base: average daily wage
            if iess and leave.employee_id:
                contract = leave.employee_id.contract_id
                monthly_wage = float(contract.wage if contract else 0.0)
                daily_wage = monthly_wage / 30.0
                leave.l10n_ec_iess_subsidy_base = daily_wage

                # LSS Art. 43: sickness 75% from day 4;
                # work accident 75% from day 1 (some cases 100%)
                category = leave.holiday_status_id.l10n_ec_leave_category
                if category == "work_accident":
                    # Work accident: subsidio from day 1
                    leave.l10n_ec_iess_subsidy_amount = (
                        daily_wage * 0.75 * days
                    )
                elif category == "sick_leave":
                    # Sickness: subsidio from day 4 (first 3 days unpaid
                    # or employer-paid per LSS Art. 43)
                    if days > 3:
                        subsidy_days = days - 3
                        leave.l10n_ec_iess_subsidy_amount = (
                            daily_wage * 0.75 * subsidy_days
                        )
                    else:
                        leave.l10n_ec_iess_subsidy_amount = 0.0
                else:
                    # Maternity, occupational disease: 75% for full period
                    leave.l10n_ec_iess_subsidy_amount = (
                        daily_wage * 0.75 * days
                    )
            else:
                leave.l10n_ec_iess_subsidy_base = 0.0
                leave.l10n_ec_iess_subsidy_amount = 0.0

    @api.constrains(
        "holiday_status_id",
        "l10n_ec_medical_certificate",
        "l10n_ec_certificate_number",
    )
    def _check_medical_certificate(self):
        """LSS Art. 43: medical leave requires certificate."""
        cert_required = (
            "sick_leave", "work_accident", "occupational_disease",
        )
        for leave in self:
            category = (
                leave.holiday_status_id.l10n_ec_leave_category
            )
            if category in cert_required:
                if (
                    not leave.l10n_ec_medical_certificate
                    and not leave.l10n_ec_certificate_number
                ):
                    raise ValidationError(
                        _(
                            "LSS Art. 43: las incapacidades requieren "
                            "certificado médico adjunto o número de "
                            "certificado."
                        )
                    )

    @api.constrains("holiday_status_id", "number_of_days")
    def _check_max_days(self):
        """Enforce per-year legal maximums (CT Art. 45)."""
        for leave in self:
            max_days = leave.holiday_status_id.l10n_ec_max_days_per_year
            if max_days > 0 and leave.number_of_days > max_days:
                raise ValidationError(
                    _(
                        "CT Art. 45: el máximo legal para este permiso "
                        "es de %d días por año. Solicitados: %.1f días."
                    )
                    % (max_days, leave.number_of_days)
                )

    @api.model
    def _l10n_ec_validate_leaves_cron(self):
        """Daily cron: validate leave certificates and flag issues.

        Finds approved leaves in medical categories without certificates
        and posts activities to HR managers for follow-up.
        """
        cert_required = (
            "sick_leave", "work_accident", "occupational_disease",
        )
        domain = [
            ("state", "=", "validate"),
            ("holiday_status_id.l10n_ec_leave_category", "in", cert_required),
            ("l10n_ec_medical_certificate", "=", False),
            ("l10n_ec_certificate_number", "=", False),
        ]
        problem_leaves = self.search(domain)
        for leave in problem_leaves:
            # Post activity to HR manager for missing certificate
            leave.activity_schedule(
                "mail.mail_activity_data_warning",
                summary=_(
                    "Falta certificado médico — %s (%s)"
                ) % (leave.employee_id.name, leave.holiday_status_id.name),
                note=_(
                    "LSS Art. 43: la incapacidad registrada no tiene "
                    "certificado médico adjunto. Solicitar al trabajador."
                ),
                user_id=self.env.user.id,
            )
        return True
