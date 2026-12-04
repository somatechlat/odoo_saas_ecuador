# -*- coding: utf-8 -*-
"""Import IESS/employer loan planillas with REAL quota schedules.

Audit finding 11: the previous wizard fabricated one 1-installment loan
per row with a hardcoded ``loan_type="iess_qui"``. This wizard parses the
real quota schedule (``wizard/loan_import_parse.py``, standalone-tested
with a multi-quota CSV fixture): rows grouped per loan become ONE loan
with N ``l10n_ec.loan.line`` installments, and ``loan_type`` is derived
from the data.

Rules (no silent behaviour):
* Every invalid row aborts the import with its line number — nothing is
  dropped silently.
* Unknown employees are reported (cédula list) and abort the import.
* ``tasa_interes`` in the file sets the loan's explicit rate (> 0) or an
  explicit interest-free declaration (0). Without a rate column the loan
  is created DRAFT and flagged in the result: activation requires an
  explicit rate (no fallback exists).
* Loans are created ACTIVE only when the rate is resolved, so the
  deduction-cap hard stop (``l10n_ec.loan._check_loan_compliance``) runs
  on creation exactly as it does on activation.
"""
import base64

from odoo import models, fields, _, api
from odoo.exceptions import UserError

from . import loan_import_parse as parse


class L10nEcLoanImportWizard(models.TransientModel):
    _name = "l10n_ec.loan.import.wizard"
    _description = "Import IESS Loan Planilla"

    file_data = fields.Binary("File (CSV/TXT)", required=True)
    filename = fields.Char("Filename")
    delimiter = fields.Char("Delimiter", default=";")

    def action_import(self):
        self.ensure_one()
        decoded_data = base64.b64decode(self.file_data).decode("utf-8")
        loans, errors = parse.parse_planilla(decoded_data, delimiter=self.delimiter or ";")

        if errors:
            raise UserError(
                _(
                    "Planilla inválida — NO se importó ningún registro "
                    "(corrija las filas indicadas y vuelva a importar):\n\n"
                )
                + "\n".join(errors)
            )

        Employee = self.env["hr.employee"]
        missing_employees = []
        for loan in loans:
            employee = Employee.search(
                [("identification_id", "=", loan["identification"])], limit=1
            )
            if not employee:
                missing_employees.append(loan["identification"])
            loan["employee"] = employee

        if missing_employees:
            raise UserError(
                _(
                    "Empleados no encontrados — NO se importó ningún "
                    "registro. Registre los empleados con su identificación "
                    "o corrija la planilla:\n\n"
                )
                + "\n".join(sorted(set(missing_employees)))
            )

        source = "Planilla importada %s" % (self.filename or fields.Date.today())
        loans_created = 0
        installments_created = 0
        needs_rate = []

        for loan in loans:
            values = {
                "name": "IESS Import - %s (filas %s)"
                % (
                    fields.Date.today(),
                    ",".join(str(n) for n in loan["rows"]),
                ),
                "employee_id": loan["employee"].id,
                "loan_type": loan["loan_type"],
                "amount_total": loan["amount_total"],
                "date_start": loan["date_start"],
                "rate_source": source,
            }
            if loan["annual_interest_rate"]:
                values["annual_interest_rate"] = loan["annual_interest_rate"]
                values["state"] = "active"
            elif loan["interest_free"]:
                values["interest_free"] = True
                values["state"] = "active"
            else:
                # No rate in the file: draft, blocked from activation
                # until the rate is supplied explicitly (finding 12).
                values["state"] = "draft"
                needs_rate.append(loan["identification"])

            values["installment_ids"] = [
                (0, 0, {"date_due": item["date_due"], "amount": item["amount"]})
                for item in loan["installments"]
            ]

            self.env["l10n_ec.loan"].create(values)
            loans_created += 1
            installments_created += len(loan["installments"])

        message = _(
            "%(loans)s préstamo(s) importado(s) con %(installments)s cuotas "
            "reales desde la planilla."
        ) % {"loans": loans_created, "installments": installments_created}
        notification_type = "success"
        if needs_rate:
            message += _(
                "\n\nATENCIÓN: %s préstamo(s) importados en BORRADOR porque "
                "la planilla no incluye tasa de intereses: registre la tasa "
                "explícita (con su fuente) o la declaración de interés libre "
                "antes de activarlos. No existe tasa implícita."
            ) % len(needs_rate)
            notification_type = "warning"

        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Import Finished"),
                "message": message,
                "type": notification_type,
                "sticky": True,
            },
        }
