# -*- coding: utf-8 -*-
"""Ecuadorian leave type classification.

Every leave in Ecuador falls into a legally-defined category with specific
pay rules, IESS treatment, and job-protection guarantees.  This model
classifies Odoo ``hr.leave.type`` records so the payroll engine knows how
to treat each absence.

Legal base (Código del Trabajo, Codificación 2005-017):
  * Art. 45: paid personal leave (marriage, death, illness, civic duty)
  * Art. 46: unpaid leave (licencia sin goce de sueldo)
  * Arts. 152-154: maternity/paternity (paid, IESS subsidio)
  * LSS Arts. 42-44: sickness/injury (IESS subsidio 75% from day 4)
  * Art. 47: work schedule — leave affects days_worked
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class L10nEcLeaveType(models.Model):
    """Ecuadorian legal classification for leave types.

    Extends ``hr.leave.type`` with the legal category that drives
    payroll treatment: paid/unpaid, IESS subsidio, days_worked impact.
    """
    _inherit = "hr.leave.type"

    l10n_ec_leave_category = fields.Selection(
        [
            ("paid_personal", "Permiso Remunerado (Art. 45)"),
            ("unpaid_personal", "Licencia Sin Goce (Art. 46)"),
            ("sick_leave", "Incapacidad Temporal / Descanso Médico (LSS 42-44)"),
            ("maternity", "Licencia Maternidad (Art. 152)"),
            ("paternity", "Licencia Paternidad (Art. 152)"),
            ("work_accident", "Accidente de Trabajo (LSS 42-44)"),
            ("occupational_disease", "Enfermedad Profesional (LSS 42-44)"),
            ("vacation", "Vacaciones (Art. 69)"),
            ("civic_duty", "Deber Cívico / Servicio Militar (Art. 45)"),
            ("training", "Capacitación (Art. 42.2)"),
            ("union", "Actividad Sindical (Art. 45)"),
        ],
        string="Ecuadorian Leave Category",
        default="paid_personal",
        help="Legal classification that determines payroll treatment:\n"
        "- Paid personal (Art. 45): fully paid, counts as days_worked\n"
        "- Unpaid (Art. 46): no pay, reduces days_worked\n"
        "- Sick leave (LSS 42-44): IESS subsidio 75% from day 4\n"
        "- Maternity (Art. 152): 12 weeks, IESS subsidio\n"
        "- Paternity (Art. 152): 15 days paid\n"
        "- Work accident (LSS): IESS subsidio 75% from day 1\n"
        "- Vacation (Art. 69): counts as days_worked, not additional",
    )

    l10n_ec_is_paid = fields.Boolean(
        string="Paid Leave",
        compute="_compute_ec_pay_rules",
        store=True,
        help="Whether the leave is paid by employer or IESS subsidio.",
    )

    l10n_ec_counts_as_worked = fields.Boolean(
        string="Counts as Days Worked",
        compute="_compute_ec_pay_rules",
        store=True,
        help="Whether leave days count toward décimos, vacation accrual, "
        "and IESS contribution base. Art. 45/152: yes. Art. 46: no.",
    )

    l10n_ec_iess_subsidy = fields.Boolean(
        string="IESS Subsidy Applies",
        compute="_compute_ec_pay_rules",
        store=True,
        help="Whether IESS pays a subsidio during this leave "
        "(LSS Arts. 42-44: 75% from day 4 for sickness; "
        "100% from day 1 for work accident).",
    )

    l10n_ec_max_days_per_year = fields.Integer(
        string="Max Days Per Year",
        default=0,
        help="Legal maximum days per year for this leave type. "
        "0 = no explicit limit. Art. 45: marriage=3, death=3, "
        "illness=15, civic=per law.",
    )

    l10n_ec_requires_certificate = fields.Boolean(
        string="Requires Medical Certificate",
        default=False,
        help="Sick leave, work accident, occupational disease: "
        "medical certificate is mandatory (LSS Art. 43).",
    )

    l10n_ec_job_protection = fields.Boolean(
        string="Job Protection",
        compute="_compute_ec_pay_rules",
        store=True,
        help="Whether dismissal during this leave is prohibited. "
        "Art. 155: maternity/paternity = 12 months protection. "
        "Art. 177: work accident = full protection.",
    )

    @api.depends("l10n_ec_leave_category")
    def _compute_ec_pay_rules(self):
        """Derive pay/IESS/protection rules from the legal category."""
        rules = {
            "paid_personal": {
                "paid": True, "worked": True, "iess": False,
                "protection": False,
            },
            "unpaid_personal": {
                "paid": False, "worked": False, "iess": False,
                "protection": False,
            },
            "sick_leave": {
                "paid": True, "worked": False, "iess": True,
                "protection": True,
            },
            "maternity": {
                "paid": True, "worked": True, "iess": True,
                "protection": True,
            },
            "paternity": {
                "paid": True, "worked": True, "iess": False,
                "protection": True,
            },
            "work_accident": {
                "paid": True, "worked": False, "iess": True,
                "protection": True,
            },
            "occupational_disease": {
                "paid": True, "worked": False, "iess": True,
                "protection": True,
            },
            "vacation": {
                "paid": True, "worked": True, "iess": False,
                "protection": False,
            },
            "civic_duty": {
                "paid": True, "worked": True, "iess": False,
                "protection": True,
            },
            "training": {
                "paid": True, "worked": True, "iess": False,
                "protection": False,
            },
            "union": {
                "paid": True, "worked": True, "iess": False,
                "protection": True,
            },
        }
        for rec in self:
            r = rules.get(rec.l10n_ec_leave_category, rules["paid_personal"])
            rec.l10n_ec_is_paid = r["paid"]
            rec.l10n_ec_counts_as_worked = r["worked"]
            rec.l10n_ec_iess_subsidy = r["iess"]
            rec.l10n_ec_job_protection = r["protection"]

    @api.constrains("l10n_ec_leave_category", "l10n_ec_requires_certificate")
    def _check_medical_certificate(self):
        """LSS Art. 43: medical leave requires certificate."""
        cert_required = (
            "sick_leave", "work_accident", "occupational_disease",
        )
        for rec in self:
            if (
                rec.l10n_ec_leave_category in cert_required
                and not rec.l10n_ec_requires_certificate
            ):
                raise ValidationError(
                    _(
                        "LSS Art. 43: las incapacidades temporales, "
                        "accidentes de trabajo y enfermedades profesionales "
                        "requieren certificado médico obligatorio."
                    )
                )
