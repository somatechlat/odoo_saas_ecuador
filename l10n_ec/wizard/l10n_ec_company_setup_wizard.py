# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

import json

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class L10nEcCompanySetupWizard(models.TransientModel):
    """
    Wizard para configurar la empresa ecuatoriana después de instalar la localización.
    Auto-carga datos del SRI cuando se ingresa el RUC.
    """

    _name = "l10n_ec.company.setup.wizard"
    _description = "Asistente de Configuración de Empresa Ecuador"

    # Search Options
    search_type = fields.Selection(
        [
            ("ruc", "Buscar por RUC"),
            ("name", "Buscar por Nombre"),
        ],
        string="Tipo de Búsqueda",
        default="ruc",
    )

    search_name = fields.Char(
        string="Buscar por Nombre",
        help="Ingrese el nombre de la empresa para buscar en el SRI",
    )

    # Company Info (auto-loaded from SRI)
    company_ruc = fields.Char(
        string="RUC",
        size=13,
        help="Ingrese el RUC y los datos se cargarán automáticamente del SRI",
    )
    company_name = fields.Char(
        string="Razón Social", help="Se carga automáticamente del SRI"
    )
    commercial_name = fields.Char(
        string="Nombre Comercial", help="Se carga automáticamente del SRI"
    )

    # Status from SRI
    sri_estado = fields.Char(string="Estado SRI", readonly=True)
    sri_tipo_contribuyente = fields.Char(string="Tipo Contribuyente", readonly=True)
    sri_clase_contribuyente = fields.Char(string="Clase Contribuyente", readonly=True)
    sri_actividad = fields.Char(string="Actividad Económica", readonly=True)

    # Address (auto-loaded)
    street = fields.Char(string="Dirección")
    city = fields.Char(string="Ciudad")
    province = fields.Char(string="Provincia")
    phone = fields.Char(string="Teléfono")
    email = fields.Char(string="Correo Electrónico")
    website = fields.Char(string="Sitio Web")

    # SRI Settings
    sri_environment = fields.Selection(
        [
            ("test", "Pruebas (Desarrollo)"),
            ("production", "Producción (Real)"),
        ],
        string="Ambiente SRI",
        default="test",
        required=True,
    )

    obligado_contabilidad = fields.Boolean(
        string="Obligado a Llevar Contabilidad", help="Se carga automáticamente del SRI"
    )

    contribuyente_especial = fields.Char(
        string="Nº Contribuyente Especial", help="Se carga automáticamente del SRI"
    )

    agente_retencion = fields.Char(
        string="Nº Agente de Retención", help="Se carga automáticamente del SRI"
    )

    regimen_rimpe = fields.Char(string="Régimen RIMPE", readonly=True)

    # =========================================================================
    # CONFIGURACIÓN POR EMPRESA (antes parámetros globales — auditoría item 2)
    # =========================================================================
    person_type = fields.Selection(
        [
            ("natural", "Persona Natural"),
            ("juridica", "Persona Jurídica"),
        ],
        string="Tipo de Persona",
        default="juridica",
        help="Se deduce del 3er dígito del RUC (0-5 natural, 6-9 jurídica).",
    )

    regimen = fields.Selection(
        [
            ("general", "Régimen General"),
            ("rimpe_empresario", "RIMPE - Empresario"),
            ("rimpe_negocio_popular", "RIMPE - Negocio Popular"),
            ("contribuyente_especial", "Contribuyente Especial"),
            ("regimen_especial", "Régimen Especial (sin fines de lucro)"),
            ("zede", "ZEDE"),
            ("public_sector", "Sector Público"),
        ],
        string="Régimen Tributario",
        default="general",
        help="Se autocompleta desde los datos del SRI; puede ajustarlo.",
    )

    accounting_method = fields.Selection(
        [
            ("accrual", "Devengado"),
            ("cash", "Caja (lo percibido)"),
        ],
        string="Método de Contabilización",
        default="accrual",
        help="Elección del contribuyente: devengado o lo percibido (caja).",
    )

    # =========================================================================
    # MULTI-STEP WIZARD CONTROL
    # =========================================================================
    current_step = fields.Integer(
        string="Paso Actual",
        default=1,
        help="Control de navegación del wizard: 1=Negocio, 2=Tamaño, 3=Empresa, "
             "4=Datos, 5=Confirmar",
    )

    # =========================================================================
    # PASO 1: TIPO DE NEGOCIO (Business Template)
    # =========================================================================
    business_template_id = fields.Many2one(
        "l10n_ec.business.template",
        string="Tipo de Negocio",
        help="Seleccione el tipo de negocio para cargar productos y proveedores",
    )

    # =========================================================================
    # PASO 2: TAMAÑO DEL NEGOCIO
    # =========================================================================
    business_size = fields.Selection(
        [
            ("simple", "Pequeño (1-3 empleados, solo vender)"),
            ("medium", "Mediano (4-15 empleados, con inventario)"),
            ("enterprise", "Grande (16+ empleados, ERP completo)"),
        ],
        string="Tamaño del Negocio",
        default="simple",
        help="Define qué módulos y funcionalidades se activarán",
    )
    employee_count = fields.Selection(
        [
            ("1-3", "1-3 empleados"),
            ("4-10", "4-10 empleados"),
            ("11-15", "11-15 empleados"),
            ("16+", "Más de 15 empleados"),
        ],
        string="Número de Empleados",
    )
    location_count = fields.Selection(
        [
            ("1", "1 local"),
            ("2-3", "2-3 locales"),
            ("4+", "Más de 3 locales"),
        ],
        string="Número de Locales",
        default="1",
    )
    needs_inventory = fields.Boolean(
        string="Necesito Control de Inventario",
        default=False,
    )
    needs_purchases = fields.Boolean(
        string="Compro a Proveedores con Factura",
        default=False,
    )

    # =========================================================================
    # PASO 2: PLAN DE CUENTAS
    # =========================================================================
    chart_template = fields.Selection(
        [
            ("ecuador_niif", "Plan Ecuador NIIF PYMES (Recomendado)"),
            ("ecuador_nif", "Plan Ecuador NIF"),
        ],
        string="Plan de Cuentas",
        default="ecuador_niif",
        help="Seleccione el plan de cuentas a instalar",
    )

    # =========================================================================
    # PASO 3: FACTURACIÓN ELECTRÓNICA
    # =========================================================================
    certificate_file = fields.Binary(
        string="Certificado Digital (.p12)",
        help="Archivo .p12 del certificado de firma electrónica (BCE, Security Data, etc.)",
    )
    certificate_filename = fields.Char(string="Nombre Certificado")
    certificate_password = fields.Char(
        string="Contraseña Certificado",
        help="Contraseña del certificado .p12",
    )
    certificate_valid = fields.Boolean(
        string="Certificado Válido",
        readonly=True,
        help="Se valida automáticamente al subir el archivo",
    )
    certificate_owner = fields.Char(
        string="Titular Certificado",
        readonly=True,
        help="Nombre del titular detectado del certificado",
    )
    certificate_expiry = fields.Date(
        string="Vencimiento Certificado",
        readonly=True,
    )

    # Punto de emisión
    establecimiento = fields.Char(
        string="Establecimiento",
        default="001",
        size=3,
        help="Código de establecimiento SRI (3 dígitos)",
    )
    punto_emision = fields.Char(
        string="Punto de Emisión",
        default="001",
        size=3,
        help="Código de punto de emisión SRI (3 dígitos)",
    )
    secuencia_inicio = fields.Integer(
        string="Secuencia Inicial",
        default=1,
        help="Número inicial para la secuencia de documentos",
    )

    # =========================================================================
    # PASO 4: NÓMINA / IESS
    # =========================================================================
    payroll_region = fields.Selection(
        [
            ("sierra", "Sierra / Oriente"),
            ("costa", "Costa / Galápagos"),
        ],
        string="Región Laboral",
        default="sierra",
        help="Define la fecha del Décimo Cuarto: Sierra=Agosto, Costa=Marzo",
    )
    payroll_period = fields.Selection(
        [
            ("monthly", "Mensual"),
            ("biweekly", "Quincenal"),
        ],
        string="Período de Pago",
        default="monthly",
    )
    fondos_reserva_mode = fields.Selection(
        [
            ("monthly", "Pago Mensual (vía IESS)"),
            ("accumulated", "Acumulado (pago directo)"),
        ],
        string="Fondos de Reserva",
        default="monthly",
        help="Forma de pago de fondos de reserva después del primer año",
    )

    # Demo Data Options - User controlled
    install_demo_data = fields.Boolean(
        string="Instalar Datos de Demostración",
        default=False,
        help="Habilita la instalación de datos de prueba",
    )
    demo_customers = fields.Boolean(
        string="Clientes Demo",
        default=True,
        help="Clientes de prueba: Natural, Sociedad, RIMPE, Especial, Exportador",
    )
    demo_suppliers = fields.Boolean(
        string="Proveedores Demo",
        default=True,
        help="Proveedores para probar retenciones: Profesional, Comercial, Inmuebles",
    )
    demo_employees = fields.Boolean(
        string="Empleados Demo",
        default=True,
        help="Empleados para nómina: Sierra, Costa, Galápagos",
    )
    demo_foreign = fields.Boolean(
        string="Partners Extranjeros Demo",
        default=True,
        help="Partners del exterior para probar ISD y exportaciones",
    )

    # Status
    sri_loaded = fields.Boolean(string="Datos Cargados del SRI", default=False)
    sri_message = fields.Char(string="Mensaje SRI", readonly=True)

    def _fill_from_sri_data(self, data):
        """Completa el asistente con una fila de datos devuelta por el SRI.

        MEZCLA COMPARTIDA por el onchange del RUC, la búsqueda por nombre
        (resultado único) y la selección de resultados: dentro de un método
        de botón los onchange NO se disparan, así que el llenado debe vivir
        en un método callable.
        """
        self.ensure_one()
        ruc = (data.get("ruc") or self.company_ruc or "").strip()
        if len(ruc) == 13 and ruc.isdigit():
            # Deducir tipo de persona del RUC aunque el SRI no responda
            # (3er dígito: 0-5 persona natural, 6-9 jurídica)
            self.person_type = "natural" if ruc[2] in "012345" else "juridica"

        # Auto-completar campos
        self.company_name = data.get("razon_social", "")
        self.commercial_name = data.get("nombre_comercial", "")
        self.street = data.get("direccion", "")
        self.city = data.get("canton", "")
        self.province = data.get("provincia", "")
        self.phone = data.get("telefono", "")
        self.email = data.get("email", "")

        # Datos del SRI
        self.sri_estado = data.get("estado", "")
        self.sri_tipo_contribuyente = data.get("tipo_contribuyente", "")
        self.sri_clase_contribuyente = data.get("clase_contribuyente", "")
        self.sri_actividad = data.get("actividad_economica", "")
        self.obligado_contabilidad = data.get("obligado_contabilidad", False)
        self.contribuyente_especial = data.get("contribuyente_especial", "")
        self.agente_retencion = data.get("agente_retencion", "")
        self.regimen_rimpe = data.get("regimen_rimpe", "")

        # Autocompletar régimen tributario desde el SRI
        self.regimen = self._guess_regimen()

        self.sri_loaded = True
        self.sri_message = (
            f"✅ Datos cargados del SRI - Estado: {data.get('estado', 'N/A')}"
        )

    @api.onchange("company_ruc")
    def _onchange_company_ruc(self):
        """Auto-cargar datos del SRI cuando se ingresa un RUC válido."""
        if not self.company_ruc:
            return

        ruc = self.company_ruc.strip()

        # Solo consultar si tiene 13 dígitos
        if len(ruc) != 13 or not ruc.isdigit():
            self.sri_message = "Ingrese un RUC válido de 13 dígitos"
            self.sri_loaded = False
            return

        # Deducir tipo de persona del RUC aunque el SRI no responda
        # (3er dígito: 0-5 persona natural, 6-9 jurídica)
        self.person_type = "natural" if ruc[2] in "012345" else "juridica"

        # Consultar SRI
        try:
            service = self.env["l10n_ec.sri.ruc.service"]
            result = service.consultar_ruc(ruc)

            if result["success"]:
                data = result["data"]
                self._fill_from_sri_data(data)

                # Advertir si no está ACTIVO
                if data.get("estado", "").upper() != "ACTIVO":
                    return {
                        "warning": {
                            "title": "Contribuyente No Activo",
                            "message": f"El contribuyente tiene estado: {data.get('estado')}. Verifique en el SRI.",
                        }
                    }
            else:
                self.sri_loaded = False
                self.sri_message = f"❌ {result.get('error', 'Error desconocido')}"

        except Exception as e:
            self.sri_loaded = False
            self.sri_message = f"❌ Error al consultar SRI: {str(e)}"

    def action_search_by_name(self):
        """Buscar contribuyentes por nombre en el SRI y seleccionar uno.

        Un solo resultado se carga directamente en el asistente; varios se
        materializan como registros ``l10n_ec.ruc.search.result`` y el
        usuario elige con el botón "Seleccionar" de cada fila.
        """
        self.ensure_one()

        if not self.search_name or len(self.search_name) < 3:
            raise ValidationError(_("Ingrese al menos 3 caracteres para buscar"))

        service = self.env["l10n_ec.sri.ruc.service"]
        result = service.consultar_por_nombre(self.search_name)

        if not result["success"]:
            raise ValidationError(_(result.get("error", "Error en búsqueda")))

        resultados = result["data"]

        if len(resultados) == 1:
            # Un solo candidato: cargarlo directamente. El llenado vive en
            # _fill_from_sri_data porque los onchange no se disparan aquí.
            self.company_ruc = resultados[0].get("ruc") or ""
            self._fill_from_sri_data(resultados[0])
            return self._get_wizard_action()

        # Varios candidatos: materializarlos como transitorios para que el
        # usuario elija (botón "Seleccionar" por fila).
        Result = self.env["l10n_ec.ruc.search.result"]
        Result.search([("wizard_id", "=", self.id)]).unlink()
        for row in resultados:
            Result.create(
                {
                    "wizard_id": self.id,
                    "name": row.get("razon_social") or row.get("ruc") or "",
                    "ruc": row.get("ruc") or "",
                    "estado": row.get("estado") or "",
                    "actividad": row.get("actividad_economica") or "",
                    "payload": json.dumps(row, ensure_ascii=False, default=str),
                }
            )

        return {
            "type": "ir.actions.act_window",
            "name": f"Resultados: {self.search_name}",
            "res_model": "l10n_ec.ruc.search.result",
            "view_mode": "tree",
            "target": "new",
            "domain": [("wizard_id", "=", self.id)],
            "context": {"wizard_id": self.id},
        }

    def _guess_regimen(self):
        """Deriva el régimen tributario a partir de los datos cargados del SRI."""
        self.ensure_one()
        if self.contribuyente_especial:
            return "contribuyente_especial"
        rimpe = (self.regimen_rimpe or "").lower()
        if "popular" in rimpe:
            return "rimpe_negocio_popular"
        if "rimpe" in rimpe or "emprendedor" in rimpe:
            return "rimpe_empresario"
        tipo = (self.sri_tipo_contribuyente or "").lower()
        if "sector público" in tipo or "sector publico" in tipo:
            return "public_sector"
        return "general"

    def action_configure_company(self):
        """Aplica la configuración a la empresa (campos POR EMPRESA).

        Auditoría item 2: los valores que antes se escribían como
        ir.config_parameter GLOBALES (ambiente SRI, obligado a llevar
        contabilidad, contribuyente especial, agente de retención) se guardan
        ahora en res.company — la base es multiempresa.
        Auditoría items 3-5: se persiste el estándar del plan de cuentas
        elegido, el tipo de persona/régimen y el método de contabilización, y
        se instala el plan de cuentas NEC si la empresa aún no tiene uno.
        """
        self.ensure_one()

        if not self.company_ruc or not self.company_name:
            raise ValidationError(_("Debe ingresar el RUC y la Razón Social"))

        company = self.env.company
        ecuador = self.env.ref("base.ec")

        # Buscar o crear provincia
        province_id = False
        if self.province:
            province = self.env["res.country.state"].search(
                [("name", "ilike", self.province), ("country_id.code", "=", "EC")],
                limit=1,
            )
            province_id = province.id if province else False

        # Update company (datos generales)
        company.write(
            {
                "name": self.company_name,
                "vat": self.company_ruc,
                "company_registry": self.commercial_name or self.company_name,
                "street": self.street,
                "city": self.city,
                "state_id": province_id,
                "country_id": ecuador.id,
                "phone": self.phone,
                "email": self.email,
                "website": self.website,
            }
        )

        # --- Configuración ecuatoriana POR EMPRESA -----------------------
        company_vals = {
            # l10n_ec_edi define ambiente/agente/resoluciones:
            "l10n_ec_sri_environment": self.sri_environment,
            "l10n_ec_forced_accounting": self.obligado_contabilidad,
            # l10n_ec_base define tipo/régimen/método/estándar:
            "l10n_ec_person_type": self.person_type or "juridica",
            "l10n_ec_regimen": self.regimen or self._guess_regimen(),
            "l10n_ec_accounting_method": self.accounting_method or "accrual",
            "l10n_ec_chart_standard": self.chart_template or "ecuador_niif",
            "l10n_ec_taxpayer_type": (
                "special" if self.contribuyente_especial
                else (
                    "rimpe_p" if (self.regimen or "") == "rimpe_negocio_popular"
                    else "rimpe_e" if (self.regimen or "") == "rimpe_empresario"
                    else "general"
                )
            ),
        }
        if self.contribuyente_especial:
            # Sólo escribir resoluciones si el usuario/SRI las informó
            # (equivalente al viejo guard `if self.contribuyente_especial:`).
            company_vals["l10n_ec_special_resolution"] = self.contribuyente_especial
        if self.agente_retencion:
            company_vals["l10n_ec_withhold_resolution"] = self.agente_retencion
            company_vals["l10n_ec_withhold_agent"] = True

        # --- Facturación electrónica (auditoría: campos muertos) --------
        # Certificado digital: crear el registro real de firma
        # (l10n_ec.certificate, definido en l10n_ec_edi) y enlazarlo.
        if self.certificate_file:
            if not self.certificate_valid:
                raise ValidationError(_("El certificado no es válido"))
            certificate = (
                self.env["l10n_ec.certificate"]
                .sudo()
                .create(
                    {
                        "name": self.certificate_filename or self.company_name,
                        "content": self.certificate_file,
                        "password": self.certificate_password or "",
                        "company_id": company.id,
                    }
                )
            )
            certificate.action_validate()
            company_vals["l10n_ec_certificate_id"] = certificate.id

        # Establecimiento / punto de emisión / secuencia inicial
        company_vals["l10n_ec_establishment"] = self.establecimiento or "001"
        company_vals["l10n_ec_emission_point"] = self.punto_emision or "001"
        company_vals["l10n_ec_document_sequence_start"] = self.secuencia_inicio or 1

        # --- Nómina / IESS (auditoría: campos muertos) ------------------
        company_vals["l10n_ec_payroll_region"] = self.payroll_region or "sierra"
        company_vals["l10n_ec_payroll_period"] = self.payroll_period or "monthly"
        company_vals["l10n_ec_fondos_reserva_mode"] = (
            self.fondos_reserva_mode or "monthly"
        )
        company_vals["l10n_ec_needs_inventory"] = self.needs_inventory
        company_vals["l10n_ec_needs_purchases"] = self.needs_purchases

        # --- Tamaño/plantilla de negocio (auditoría: campos muertos) ----
        if self.business_template_id:
            company_vals["l10n_ec_business_template_id"] = self.business_template_id.id
        if self.business_size:
            company_vals["l10n_ec_business_size"] = self.business_size

        company.write(company_vals)

        # Puente de compatibilidad: l10n_ec_hr_payroll (fuera de nuestro
        # alcance de edición) lee la región del décimo cuarto desde este
        # parámetro global (hr_employee_ec.py); la fuente de verdad es
        # res.company.l10n_ec_payroll_region.
        if self.payroll_region:
            self.env["ir.config_parameter"].sudo().set_param(
                "l10n_ec.decimo_cuarto_region_default", self.payroll_region
            )

        # --- Plan de cuentas NEC (auditoría items 1 y 3) ------------------
        # Nota: Odoo 18 auto-instala `generic_coa`; sólo se salta si el plan
        # NEC ('ec') ya está cargado en la empresa.
        chart_message = ""
        if company.chart_template != "ec":
            try:
                self.env["account.chart.template"].sudo().try_loading(
                    "ec", company
                )
                chart_message = " Plan de cuentas NEC instalado."
            except Exception as exc:  # pragma: no cover - entorno sin CoA
                chart_message = f" (Plan de cuentas no instalado: {exc})"

        # --- Documentos tributarios (l10n_latam) ------------------------
        # Ecuador: los diarios de compras/ventas deben numerar con
        # documentos tributarios (FACTURA 001-001-000000001, codDoc SRI,
        # RIDE).
        enabled_docs, skipped_docs = self._l10n_ec_enable_latam_documents(company)
        docs_message = ""
        if enabled_docs:
            docs_message = " Documentos tributarios activados en %d diario(s)." % (
                enabled_docs
            )
        if skipped_docs:
            docs_message += (
                " %d diario(s) ya emitieron documentos validados y conservan "
                "su numeración." % skipped_docs
            )

        # --- Plantilla de negocio: cargar productos/proveedores ---------
        template_message = ""
        if self.business_template_id:
            counts = self.business_template_id.action_load_template(
                company, self.business_size or "simple"
            )
            template_message = (
                " Plantilla '%s': %d productos, %d proveedores."
                % (
                    self.business_template_id.name,
                    counts.get("products_created", 0),
                    counts.get("suppliers_created", 0),
                )
            )

        # Install demo data if selected
        demo_message = ""
        if self.install_demo_data:
            demo_count = self._install_demo_data(company)
            demo_message = f" Se instalaron {demo_count} partners de demostración."

        # Success notification
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("✅ Empresa Configurada"),
                "message": _(
                    "La empresa %s ha sido configurada correctamente para Ecuador.%s%s%s%s"
                )
                % (
                    self.company_name,
                    chart_message,
                    docs_message,
                    template_message,
                    demo_message,
                ),
                "type": "success",
                "sticky": False,
                "next": {
                    "type": "ir.actions.act_window",
                    "res_model": "res.config.settings",
                    "view_mode": "form",
                    "target": "current",
                },
            },
        }

    def _l10n_ec_enable_latam_documents(self, company):
        """Activa la numeración de documentos tributarios (l10n_latam) en
        los diarios de compras/ventas de la empresa.

        En Ecuador los diarios de compras/ventas deben emitir documentos
        tributarios (FACTURA 001-001-000000001, codDoc SRI, RIDE).  El campo
        ``l10n_latam_use_documents`` solo puede activarse ANTES de que el
        diario tenga facturas validadas (constraint de
        l10n_latam_invoice_document): los diarios que ya emitieron
        documentos se reportan como omitidos, nunca se fuerza la
        numeración retroactiva.

        :return: ``(activados, omitidos)``.
        """
        Journal = self.env["account.journal"]
        if "l10n_latam_use_documents" not in Journal._fields:
            return 0, 0
        journals = Journal.search(
            [
                ("company_id", "=", company.id),
                ("type", "in", ("sale", "purchase")),
                ("l10n_latam_use_documents", "=", False),
            ]
        )
        enabled = skipped = 0
        for journal in journals:
            try:
                journal.l10n_latam_use_documents = True
                enabled += 1
            except ValidationError:
                skipped += 1
        return enabled, skipped

    def _install_demo_data(self, company):
        """
        Instala datos de demostración controlados por el usuario.
        Carga partners de prueba según categorías seleccionadas.
        """
        import os
        from lxml import etree

        # Path to demo data file
        demo_file = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
            'l10n_ec_base', 'demo', 'l10n_ec_demo_partners.xml'
        )

        if not os.path.exists(demo_file):
            return 0

        # Define which xml_ids belong to each category
        # CHG-2026-006: sólo identidades reales/aprobadas (D-04).
        # Empleados y extranjeros: sin datos aprobados -> lista vacía.
        customer_ids = [
            'demo_customer_final', 'demo_customer_cadena_pena',
        ]
        supplier_ids = [
            'demo_supplier_cadena_pena',
        ]
        employee_ids = []
        foreign_ids = []

        # Build list of allowed xml_ids based on user selection
        allowed_ids = []
        if self.demo_customers:
            allowed_ids.extend(customer_ids)
        if self.demo_suppliers:
            allowed_ids.extend(supplier_ids)
        if self.demo_employees:
            allowed_ids.extend(employee_ids)
        if self.demo_foreign:
            allowed_ids.extend(foreign_ids)

        if not allowed_ids:
            return 0

        # Load via ir.model.data
        count = 0
        Partner = self.env['res.partner'].with_company(company)

        # Parse XML and create records
        tree = etree.parse(demo_file)
        root = tree.getroot()

        for record in root.findall(".//record[@model='res.partner']"):
            xml_id = record.get('id')

            # Skip if not in allowed categories
            if xml_id not in allowed_ids:
                continue

            full_xml_id = f"l10n_ec_base.{xml_id}"

            # Check if already exists
            existing = self.env.ref(full_xml_id, raise_if_not_found=False)
            if existing:
                continue

            # Build values from XML
            vals = {'company_id': company.id}
            for field in record.findall('field'):
                fname = field.get('name')
                fref = field.get('ref')
                feval = field.get('eval')

                if fref:
                    ref_record = self.env.ref(fref, raise_if_not_found=False)
                    vals[fname] = ref_record.id if ref_record else False
                elif feval:
                    vals[fname] = eval(feval)
                else:
                    vals[fname] = field.text

            try:
                partner = Partner.create(vals)
                # Register xml_id
                self.env['ir.model.data'].create({
                    'name': xml_id,
                    'module': 'l10n_ec_base',
                    'model': 'res.partner',
                    'res_id': partner.id,
                    'noupdate': True,
                })
                count += 1
            except Exception:
                pass  # Skip if error

        return count

    # =========================================================================
    # MULTI-STEP NAVIGATION
    # =========================================================================
    def action_next_step(self):
        """Avanza al siguiente paso del wizard."""
        self.ensure_one()

        # Validar paso actual antes de avanzar
        if self.current_step == 1:
            if not self.company_ruc or not self.company_name:
                raise ValidationError(_("Complete los datos de la empresa antes de continuar"))

        elif self.current_step == 3:
            # Validar certificado si fue subido
            if self.certificate_file and not self.certificate_valid:
                raise ValidationError(_("El certificado no es válido"))

        if self.current_step < 6:
            self.current_step += 1

        return self._get_wizard_action()

    def action_previous_step(self):
        """Retrocede al paso anterior del wizard."""
        self.ensure_one()
        if self.current_step > 1:
            self.current_step -= 1
        return self._get_wizard_action()

    def action_go_to_step(self, step):
        """Ir a un paso específico."""
        self.ensure_one()
        if 1 <= step <= 6:
            self.current_step = step
        return self._get_wizard_action()

    def _get_wizard_action(self):
        """Devuelve la acción del wizard para recargar la vista."""
        return {
            "type": "ir.actions.act_window",
            "res_model": self._name,
            "res_id": self.id,
            "view_mode": "form",
            "target": "new",
            "context": self.env.context,
        }

    @api.onchange("certificate_file", "certificate_password")
    def _onchange_certificate(self):
        """Valida el certificado cuando se sube o cambia la contraseña."""
        if not self.certificate_file or not self.certificate_password:
            self.certificate_valid = False
            self.certificate_owner = ""
            self.certificate_expiry = False
            return

        # Validate certificate using cryptography library
        import base64
        try:
            from cryptography.hazmat.primitives.serialization import pkcs12
            from cryptography import x509

            cert_data = base64.b64decode(self.certificate_file)
            private_key, certificate, additional = pkcs12.load_key_and_certificates(
                cert_data, self.certificate_password.encode()
            )

            if certificate:
                # Extract owner name
                subject = certificate.subject
                for attr in subject:
                    if attr.oid == x509.oid.NameOID.COMMON_NAME:
                        self.certificate_owner = attr.value
                        break

                # Extract expiry date
                self.certificate_expiry = certificate.not_valid_after_utc.date()
                self.certificate_valid = True
            else:
                self.certificate_valid = False
                self.sri_message = "Certificado no contiene información válida"

        except Exception as e:
            self.certificate_valid = False
            self.certificate_owner = ""
            self.certificate_expiry = False
            self.sri_message = f"Error al validar certificado: {str(e)}"

    def action_skip_wizard(self):
        """Permite saltar el wizard y configurar después."""
        return {"type": "ir.actions.act_window_close"}
