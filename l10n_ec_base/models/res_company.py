# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
"""
Campos de configuración ecuatoriana POR EMPRESA (res.company).

Históricamente el asistente guardaba sri_environment / obligado_contabilidad /
contribuyente_especial / agente_retencion como ``ir.config_parameter`` GLOBALES
del servidor — incorrecto en bases multiempresa. Esos valores ahora viven aquí
(como los campos l10n_ec_*, que l10n_ec_edi define para facturación
electrónica). El hook post_init_hook de este módulo migra los parámetros
legados a la primera empresa al instalar.
"""
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class ResCompany(models.Model):
    _inherit = "res.company"

    # =========================================================================
    # TIPO DE CONTRIBUYENTE / RÉGIMEN (por empresa)
    # =========================================================================
    l10n_ec_taxpayer_type = fields.Selection(
        [
            ("general", "Régimen General"),
            ("special", "Contribuyente Especial"),
            ("rimpe_e", "RIMPE Emprendedor"),
            ("rimpe_p", "RIMPE Negocio Popular"),
            ("exporter", "Exportador Habitual"),
            ("nonprofit", "Sin Fines de Lucro"),
            ("zede", "ZEDE"),
            ("public_sector", "Sector Público"),
        ],
        string="Tipo de Contribuyente (EC)",
        default="general",
        help="Régimen tributario de la empresa para efectos SRI (retenciones, "
             "facturación electrónica). Misma selección que res.partner."
    )

    l10n_ec_regimen = fields.Selection(
        [
            ("general", "Régimen General"),
            ("rimpe_empresario", "RIMPE - Empresario"),
            ("rimpe_negocio_popular", "RIMPE - Negocio Popular"),
            ("contribuyente_especial", "Contribuyente Especial"),
            ("regimen_especial", "Régimen Especial (entidades sin fines de lucro)"),
            ("zede", "ZEDE"),
            ("public_sector", "Sector Público"),
        ],
        string="Régimen Tributario (EC)",
        default="general",
        help="Régimen aplicado por el SRI. Se autocompleta desde el RUC en el "
             "asistente de configuración."
    )

    l10n_ec_person_type = fields.Selection(
        [
            ("natural", "Persona Natural"),
            ("juridica", "Persona Jurídica"),
        ],
        string="Tipo de Persona (EC)",
        compute="_compute_l10n_ec_person_type",
        store=True,
        readonly=False,
        help="Derivado del 3er dígito del RUC (0-5 natural, 6-9 jurídica).",
    )

    l10n_ec_contribuyente_especial = fields.Char(
        string="Nº Resolución Contribuyente Especial",
        help="Número de resolución de contribuyente especial (SRI). "
             "Equivalente al antiguo parámetro global "
             "l10n_ec.contribuyente_especial.",
    )

    # =========================================================================
    # MÉTODO DE CONTABILIZACIÓN (por empresa)
    # =========================================================================
    l10n_ec_accounting_method = fields.Selection(
        [
            ("accrual", "Devengado"),
            ("cash", "Caja (lo percibido)"),
        ],
        string="Método de Contabilización (EC)",
        default="accrual",
        help="Elección del contribuyente: contabilizar por lo devengado o por "
             "lo percibido (método de caja, Art. 12 LORI). Los impuestos "
             "electrónicos pueden exigir lo percibido.",
    )

    # =========================================================================
    # ESTÁNDAR DEL PLAN DE CUENTAS (elección del asistente, item auditoría)
    # =========================================================================
    l10n_ec_chart_standard = fields.Selection(
        [
            ("ecuador_niif", "Ecuador — NIIF PYMES (NEC)"),
            ("ecuador_nif", "Ecuador — NIF (NEC)"),
        ],
        string="Estándar de Presentación (EC)",
        default="ecuador_niif",
        help="Estándar elegido en el asistente de configuración. Hoy existe un "
             "único plan de cuentas NEC implementado (l10n_ec_base); el campo "
             "persiste la elección y servirá para distinguir futuras variantes."
    )

    @api.depends("vat")
    def _compute_l10n_ec_person_type(self):
        for company in self:
            vat = (company.vat or "").strip()
            if len(vat) == 13 and vat.isdigit() and vat[2] in "012345":
                company.l10n_ec_person_type = "natural"
            else:
                # RUC jurídica (3er dígito 6-9) o aún sin RUC cargado.
                company.l10n_ec_person_type = "juridica"

    # =========================================================================
    # HOOK CONTABLE — método caja vs devengado (item 5, sólo gancho documentado)
    # =========================================================================
    def _l10n_ec_accounting_criterion(self):
        """Devuelve 'cash' o 'accrual' según la elección de la empresa.

        GANCHO DOCUMENTADO: los módulos de impuestos electrónicos (SRI 2026,
        Res. NAC-DGERCGC-2025-00000017) deben llamar a este método para decidir
        el reconocimiento de ingresos/deducibilidad de gastos. Este módulo base
        NO altera la contabilización por sí mismo; sólo expone la elección.
        """
        self.ensure_one()
        return self.l10n_ec_accounting_method or "accrual"

    # =========================================================================
    # FACTURACIÓN ELECTRÓNICA — establecimiento / punto de emisión (asistente)
    # =========================================================================
    # DEFINICIÓN ÚNICA de estos campos sobre res.company (single owner:
    # l10n_ec_base). l10n_ec_edi los consume sin redefinirlos; viven aquí
    # para que el asistente pueda persistirlos incluso sin l10n_ec_edi
    # instalado. El constraint de 3 dígitos se aplica desde este módulo.
    l10n_ec_establishment = fields.Char(
        string="Establecimiento SRI",
        size=3,
        default="001",
        help="Código de establecimiento SRI (3 dígitos, ej. 001). Se usa en "
             "la clave de acceso y en el bloque <estab> del comprobante.",
    )
    l10n_ec_emission_point = fields.Char(
        string="Punto de Emisión SRI",
        size=3,
        default="001",
        help="Punto de emisión SRI (3 dígitos, ej. 001). Se usa en el bloque "
             "<ptoEmi> del comprobante.",
    )
    l10n_ec_document_sequence_start = fields.Integer(
        string="Secuencia Inicial de Documentos",
        default=1,
        help="Primer número de secuencia de los comprobantes emitidos desde "
             "este establecimiento/punto de emisión.",
    )

    @api.constrains("l10n_ec_establishment", "l10n_ec_emission_point")
    def _check_l10n_ec_sri_point(self):
        for company in self:
            for fname, label in (
                ("l10n_ec_establishment", "establecimiento"),
                ("l10n_ec_emission_point", "punto de emisión"),
            ):
                value = company[fname] or ""
                if not (value.isdigit() and len(value) == 3):
                    raise ValidationError(
                        _(
                            "El %(label)s SRI de %(company)s debe tener "
                            "exactamente 3 dígitos (valor: %(value)r)."
                        )
                        % {
                            "label": label,
                            "company": company.name,
                            "value": value,
                        }
                    )

    # =========================================================================
    # P3.4: Multi-currency enforcement — Ecuadorian law mandates USD
    # =========================================================================
    l10n_ec_currency_enforced = fields.Boolean(
        string="USD Enforcement Active",
        default=True,
        help="When active, SRI documents are always generated in USD "
             "(company currency). Foreign-currency invoices are converted "
             "to USD using the exchange rate at document date.",
    )

    @api.constrains("currency_id", "l10n_ec_currency_enforced")
    def _check_l10n_ec_currency_usd(self):
        """Warn when Ecuadorian company currency is not USD.

        Ecuador uses USD as legal tender (Ley de Régimen Monetario,
        art. 7 — dolarización). All SRI documents must be in USD.
        Foreign-currency operations are allowed but must be converted
        to USD for reporting.
        """
        ecuador = self.env.ref("base.ec", raise_if_not_found=False)
        usd = self.env.ref("base.USD", raise_if_not_found=False)
        for company in self:
            if (
                ecuador
                and company.country_id == ecuador
                and usd
                and company.currency_id
                and company.currency_id != usd
                and company.l10n_ec_currency_enforced
            ):
                raise ValidationError(
                    _(
                        "La moneda de la empresa ecuatoriana %(company)s debe "
                        "ser USD (dólar estadounidense). Ecuador utiliza el "
                        "dólar como moneda de curso legal (Ley de Régimen "
                        "Monetario, art. 7). Si necesita operar con moneda "
                        "extranjera, desactive 'USD Enforcement Active' y "
                        "asegúrese de que los libros contables y documentos "
                        "SRI se generen en USD."
                    ) % {"company": company.name}
                )

    # =========================================================================
    # NÓMINA / IESS — configuración POR EMPRESA (asistente de configuración)
    # =========================================================================
    l10n_ec_payroll_region = fields.Selection(
        [
            ("sierra", "Sierra / Oriente"),
            ("costa", "Costa / Galápagos"),
        ],
        string="Región Laboral (EC)",
        default="sierra",
        help="Define la fecha del Décimo Cuarto: Sierra=Agosto, Costa=Marzo. "
             "Se replica al parámetro global "
             "l10n_ec.decimo_cuarto_region_default porque "
             "l10n_ec_hr_payroll lee ese parámetro como valor por defecto de "
             "los empleados sin región declarada.",
    )
    l10n_ec_payroll_period = fields.Selection(
        [
            ("monthly", "Mensual"),
            ("biweekly", "Quincenal"),
        ],
        string="Período de Pago (EC)",
        default="monthly",
    )
    l10n_ec_fondos_reserva_mode = fields.Selection(
        [
            ("monthly", "Pago Mensual (vía IESS)"),
            ("accumulated", "Acumulado (pago directo)"),
        ],
        string="Fondos de Reserva (EC)",
        default="monthly",
        help="Forma de pago de fondos de reserva después del primer año. "
             "Semántica idéntica a hr.contract.l10n_ec_accumulate_reserve "
             "(l10n_ec_hr_payroll): monthly → False (depósito mensual vía "
             "IESS); accumulated → True (el empleador retiene el 8.33% y lo "
             "paga en la liquidación).",
    )
    l10n_ec_needs_inventory = fields.Boolean(
        string="Necesita Control de Inventario (EC)",
        help="Elección registrada por el asistente de configuración.",
    )
    l10n_ec_needs_purchases = fields.Boolean(
        string="Compra a Proveedores con Factura (EC)",
        help="Elección registrada por el asistente de configuración.",
    )
    # P3.3: Per-company legal constants (override global ir.config_parameter)
    l10n_ec_sbu = fields.Float(
        string="SBU (EC)",
        help="Salario Básico Unificado para esta empresa. Si es 0, usa el "
             "valor global de ir.config_parameter 'l10n_ec.sbu'.",
    )
    l10n_ec_iva_rate = fields.Float(
        string="Tasa IVA (%)",
        help="Tasa de IVA vigente para esta empresa. Si es 0, usa el valor "
             "global de ir.config_parameter 'l10n_ec.iva_rate'.",
    )
    l10n_ec_decimo_cuarto_region = fields.Selection(
        [("sierra", "Sierra"), ("costa", "Costa"), ("galapagos", "Galápagos")],
        string="Región Décimo Cuarto",
        default="sierra",
        help="Región para cálculo de décimo cuarto.",
    )

    def l10n_ec_get_legal_param(self, param_key, company_field=None):
        """Return per-company override or fall back to global ICP."""
        if company_field:
            val = getattr(self, company_field, None)
            if val:
                return val
        ICP = self.env["ir.config_parameter"].sudo()
        return ICP.get_param(param_key)
