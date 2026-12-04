# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
"""
Resultados de la búsqueda de contribuyentes por nombre en el SRI.

Modelo transitorio que materializa la lista devuelta por
``l10n_ec.sri.ruc.service.consultar_por_nombre`` para que el usuario elija
el contribuyente correcto. La fila completa devuelta por el SRI se conserva
serializada en ``payload`` y se reinyecta en el asistente con el mismo
mecanismo de llenado usado por la consulta de RUC
(``l10n_ec.company.setup.wizard._fill_from_sri_data``): los onchange NO se
disparan dentro de métodos de botón, por lo que el llenado debe vivir en un
método callable.
"""
import json

from odoo import fields, models


class L10nEcRucSearchResult(models.TransientModel):
    _name = "l10n_ec.ruc.search.result"
    _description = "Resultado de Búsqueda de RUC (SRI)"
    _order = "name, ruc"

    wizard_id = fields.Many2one(
        "l10n_ec.company.setup.wizard",
        string="Asistente",
        required=True,
        ondelete="cascade",
        index=True,
    )
    name = fields.Char(
        string="Razón Social",
        required=True,
        help="Razón social devuelta por el SRI",
    )
    ruc = fields.Char(string="RUC", required=True)
    estado = fields.Char(
        string="Estado",
        help="Estado del contribuyente en el SRI (ACTIVO, SUSPENDIDO, ...)",
    )
    actividad = fields.Char(
        string="Actividad Económica",
        help="Actividad económica principal declarada al SRI",
    )
    payload = fields.Text(
        string="Datos SRI (JSON)",
        help="Fila completa devuelta por el SRI, serializada. Se reutiliza "
             "íntegra al seleccionar el resultado.",
    )

    def action_select(self):
        """Carga este resultado en el asistente que originó la búsqueda.

        Devuelve la vista del asistente para que el usuario continúe la
        configuración con los datos ya llenados.
        """
        self.ensure_one()
        wizard = self.wizard_id
        data = json.loads(self.payload) if self.payload else {}
        if self.ruc:
            data["ruc"] = self.ruc
        wizard.company_ruc = self.ruc
        wizard._fill_from_sri_data(data)
        return wizard._get_wizard_action()
