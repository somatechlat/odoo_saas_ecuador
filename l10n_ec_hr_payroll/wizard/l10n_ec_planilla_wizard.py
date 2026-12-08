# -*- coding: utf-8 -*-
"""IESS planilla electrónica — export wizard (PHASE D: internal extract).

Aggregates confirmed payslips of a period into planilla rows and exports
them as CSV. The row math, cédula mod-10 validation, totals block and CSV
rendering live in the pure module ``models/planilla_export.py`` (single
source of truth, standalone-testable).

HONESTY (PHASE D gate): the OFFICIAL IESS "planilla electrónica" file
layout is an external specification that cannot be verified inside this
repository. Every artifact produced here is labelled
``EXTRACTO INTERNO — FORMATO OFICIAL IESS PENDIENTE DE VERIFICACIÓN
(PHASE D)`` — no "official format" claim is made anywhere. The internal
data model is complete and correct: cédula (mod-10), apellidos y nombres,
cargo, días trabajados, sueldo (materia gravada = FULL remuneration, LSS
art. 11 — no ceiling), aporte personal 9.45%, aporte patronal 11.15%,
SECAP 0.5%, IECE 0.5% and total aporte, plus the totals block.

One row is produced per confirmed payslip of the period (a period holding
several payslips of the same worker yields one row per payslip).
"""
import base64

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

from ..models import planilla_export


class L10nEcPayrollPlanillaWizard(models.TransientModel):
    _name = "l10n_ec.hr.payroll.planilla.wizard"
    _description = "IESS Planilla Electrónica — Extracto Interno (PHASE D)"

    date_start = fields.Date(required=True, default=fields.Date.today)
    date_end = fields.Date(required=True, default=fields.Date.today)
    company_id = fields.Many2one(
        "res.company",
        string="Company",
        help="Optional filter: only payslips of employees of this company.",
    )
    disclaimer = fields.Text(
        string="Honesty Label",
        default=planilla_export.PLANILLA_DISCLAIMER,
        readonly=True,
    )
    line_ids = fields.One2many(
        "l10n_ec.hr.payroll.planilla.line", "wizard_id", string="Rows"
    )
    attachment_id = fields.Many2one("ir.attachment", readonly=True)
    row_count = fields.Integer(readonly=True)
    total_dias = fields.Float("Total Days", readonly=True)
    total_sueldo = fields.Float("Total Materia Gravada", readonly=True)
    total_aporte_personal = fields.Float("Total Personal 9.45%", readonly=True)
    total_aporte_patronal = fields.Float("Total Patronal 11.15%", readonly=True)
    total_secap = fields.Float("Total SECAP 0.5%", readonly=True)
    total_iece = fields.Float("Total IECE 0.5%", readonly=True)
    total_fondos_reserva = fields.Float("Total Fondos de Reserva", readonly=True)
    total_aporte = fields.Float("Total Aporte", readonly=True)

    # ------------------------------------------------------------------
    # Data gathering
    # ------------------------------------------------------------------
    @api.model
    def _planilla_rates(self):
        """Live rates from ir.config_parameter (verified: 9.45/11.15/.5/.5)."""
        ICP = self.env["ir.config_parameter"].sudo()
        keys = {
            "personal": "l10n_ec.iess_aporte_personal",
            "patronal": "l10n_ec.iess_aporte_patronal",
            "secap": "l10n_ec.iess_secap",
            "iece": "l10n_ec.iess_iece",
        }
        rates = {}
        missing = []
        for name, key in keys.items():
            raw = ICP.get_param(key)
            if raw is None or raw == "":
                missing.append(key)
                continue
            rates[name] = float(raw)
        if missing:
            raise UserError(
                _("Parámetros IESS faltantes: %s") % ", ".join(missing)
            )
        return rates

    @api.model
    def _gather_records(self, date_start, date_end, company_id=None):
        """Confirmed payslips of the period → planilla input records."""
        domain = [
            ("state", "=", "done"),
            ("date_start", ">=", date_start),
            ("date_end", "<=", date_end),
        ]
        if company_id:
            domain.append(("employee_id.company_id", "=", company_id))
        payslips = self.env["l10n_ec.payslip"].search(domain, order="date_start")
        records = []
        for slip in payslips:
            employee = slip.employee_id
            job = slip.contract_id.job_id or employee.job_id
            # SRI/IESS tipo de identificación: 02 = cédula, 03 = pasaporte.
            if employee.identification_id:
                ident = employee.identification_id
                id_type = planilla_export.ID_TYPE_CEDULA
            else:
                ident = employee.passport_id or ""
                id_type = planilla_export.ID_TYPE_PASSPORT
            records.append(
                {
                    "cedula": ident,
                    "tipo_identificacion": id_type,
                    "apellidos_nombres": employee.name or "",
                    "cargo": job.name if job else "",
                    "dias_trabajados": slip.days_worked,
                    # Materia gravada: the stored contribution base is the
                    # FULL remuneration of the period (LSS art. 11).
                    "sueldo": slip.iess_contribution_base,
                    # FRO of the period (CT arts. 196/197), already computed
                    # by l10n_ec_payroll_calc.fondos_reserva_amount in the
                    # payslip (8.33%, born after the first year of service).
                    "fondos_reserva": slip.reserve_funds,
                }
            )
        return records

    @api.model
    def _build_rows(self, date_start, date_end, company_id=None):
        """Gather + build + validate rows. Bad rows are REJECTED."""
        records = self._gather_records(date_start, date_end, company_id)
        try:
            rows = planilla_export.build_planilla_rows(
                records, self._planilla_rates()
            )
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc
        errors = planilla_export.validate_planilla_rows(rows)
        if errors:
            raise ValidationError(
                _("Planilla rechazada — filas inválidas:\n%s")
                % "\n".join(errors)
            )
        return rows

    # ------------------------------------------------------------------
    # UI actions
    # ------------------------------------------------------------------
    def action_compute(self):
        """Populate the row lines and the totals block."""
        for wizard in self:
            if not wizard.date_end >= wizard.date_start:
                raise UserError(_("La fecha final debe ser posterior a la inicial."))
            rows = self._build_rows(
                wizard.date_start, wizard.date_end,
                wizard.company_id.id if wizard.company_id else None,
            )
            wizard.line_ids.unlink()
            Line = self.env["l10n_ec.hr.payroll.planilla.line"]
            for row in rows:
                Line.create(dict(row, wizard_id=wizard.id))
            totals = planilla_export.planilla_totals(rows)
            wizard.write(
                {
                    "row_count": totals["registros"],
                    "total_dias": totals["dias_trabajados"],
                    "total_sueldo": totals["sueldo"],
                    "total_aporte_personal": totals["aporte_personal"],
                    "total_aporte_patronal": totals["aporte_patronal"],
                    "total_secap": totals["secap"],
                    "total_iece": totals["iece"],
                    "total_fondos_reserva": totals["fondos_reserva"],
                    "total_aporte": totals["total_aporte"],
                }
            )
        return True

    def action_export(self):
        """Compute rows and attach the CSV extract for download."""
        self.action_compute()
        rows = [
            {
                "tipo_identificacion": line.tipo_identificacion,
                "cedula": line.cedula,
                "apellidos_nombres": line.apellidos_nombres,
                "cargo": line.cargo,
                "dias_trabajados": line.dias_trabajados,
                "sueldo": line.sueldo,
                "aporte_personal": line.aporte_personal,
                "aporte_patronal": line.aporte_patronal,
                "secap": line.secap,
                "iece": line.iece,
                "fondos_reserva": line.fondos_reserva,
                "total_aporte": line.total_aporte,
            }
            for line in self.line_ids
        ]
        csv_text = planilla_export.planilla_csv(
            rows,
            {
                "registros": self.row_count,
                "dias_trabajados": self.total_dias,
                "sueldo": self.total_sueldo,
                "aporte_personal": self.total_aporte_personal,
                "aporte_patronal": self.total_aporte_patronal,
                "secap": self.total_secap,
                "iece": self.total_iece,
                "fondos_reserva": self.total_fondos_reserva,
                "total_aporte": self.total_aporte,
            },
        )
        attachment = self.env["ir.attachment"].create(
            {
                "name": "planilla_iess_%s_%s.csv"
                % (self.date_start, self.date_end),
                "mimetype": "text/csv",
                "datas": base64.b64encode(
                    csv_text.encode(planilla_export.CSV_ENCODING)
                ),
                "res_model": self._name,
                "res_id": self.id,
            }
        )
        self.attachment_id = attachment
        return {
            "type": "ir.actions.act_url",
            "url": "/web/content/%d?download=true" % attachment.id,
            "target": "self",
        }

    # ------------------------------------------------------------------
    # Programmatic export (MCP bridge / external callers)
    # ------------------------------------------------------------------
    @api.model
    def export_planilla(self, date_start, date_end, company_id=None):
        """Build the planilla extract and return it as plain data.

        Returns a JSON-able dict: ``rows``, ``totals``, ``csv``,
        ``disclaimer``, ``format_note``, ``delimiter`` and ``encoding``.
        The honesty label is ALWAYS present — never claim an official
        format (PHASE D).
        """
        date_start = fields.Date.to_date(date_start)
        date_end = fields.Date.to_date(date_end)
        if not date_start or not date_end or date_end < date_start:
            raise UserError(
                _("Rango de fechas inválido (date_start / date_end).")
            )
        rows = self._build_rows(date_start, date_end, company_id)
        totals = planilla_export.planilla_totals(rows)
        # LSS Art. 73: planilla must be submitted by the 15th of the
        # following month.  Compute the deadline for informational output.
        from datetime import date as _date
        deadline_month = date_end.month + 1
        deadline_year = date_end.year
        if deadline_month > 12:
            deadline_month = 1
            deadline_year += 1
        deadline = _date(deadline_year, deadline_month, 15)
        days_remaining = (deadline - _date.today()).days
        return {
            "rows": rows,
            "totals": totals,
            "csv": planilla_export.planilla_csv(rows, totals),
            "disclaimer": planilla_export.PLANILLA_DISCLAIMER,
            "format_note": planilla_export.PLANILLA_DISCLAIMER,
            "delimiter": planilla_export.CSV_DELIMITER,
            "encoding": planilla_export.CSV_ENCODING,
            "deadline": deadline.isoformat(),
            "deadline_legal": "LSS Art. 73: presentar hasta el 15 del mes siguiente",
            "days_remaining": days_remaining,
            "is_overdue": days_remaining < 0,
        }


class L10nEcPayrollPlanillaLine(models.TransientModel):
    _name = "l10n_ec.hr.payroll.planilla.line"
    _description = "IESS Planilla Row (internal extract, PHASE D)"
    _order = "id"

    wizard_id = fields.Many2one(
        "l10n_ec.hr.payroll.planilla.wizard",
        required=True,
        ondelete="cascade",
    )
    tipo_identificacion = fields.Char("Tipo Identificación (02/03)")
    cedula = fields.Char("Cédula / Pasaporte")
    apellidos_nombres = fields.Char("Apellidos y Nombres")
    cargo = fields.Char("Cargo")
    dias_trabajados = fields.Float("Días Trabajados")
    sueldo = fields.Float("Sueldo (Materia Gravada)")
    aporte_personal = fields.Float("Aporte Personal 9.45%")
    aporte_patronal = fields.Float("Aporte Patronal 11.15%")
    secap = fields.Float("SECAP 0.5%")
    iece = fields.Float("IECE 0.5%")
    fondos_reserva = fields.Float("Fondos de Reserva 8.33%")
    total_aporte = fields.Float("Total Aporte")
